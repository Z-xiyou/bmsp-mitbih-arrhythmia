"""Signal processing and interpretable beat feature extraction."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pywt
from scipy import signal, stats
from scipy.ndimage import uniform_filter1d

from .config import (
    DEFAULT_FILTER_HZ,
    DEFAULT_POST_SECONDS,
    DEFAULT_PRE_SECONDS,
    SIGNAL_BANDS_HZ,
)
from .dataset import BeatRecord


def bandpass_filter(
    signal_values: np.ndarray,
    sampling_rate: float,
    low_hz: float = DEFAULT_FILTER_HZ[0],
    high_hz: float = DEFAULT_FILTER_HZ[1],
    order: int = 4,
) -> np.ndarray:
    """Zero-phase Butterworth band-pass filtering along the time axis."""
    sos = signal.butter(
        order,
        [low_hz, high_hz],
        btype="bandpass",
        fs=sampling_rate,
        output="sos",
    )
    return signal.sosfiltfilt(sos, signal_values, axis=0)


def robust_record_normalization(signal_values: np.ndarray) -> np.ndarray:
    """Remove record-specific gain and offset without using label information."""
    median = np.median(signal_values, axis=0, keepdims=True)
    mad = np.median(np.abs(signal_values - median), axis=0, keepdims=True)
    scale = 1.4826 * mad
    scale = np.where(scale > 1e-9, scale, 1.0)
    return (signal_values - median) / scale


def _scalar_beat_features(segments: np.ndarray, sampling_rate: float) -> dict[str, np.ndarray]:
    """Extract vectorized amplitude, spectral, and wavelet features.

    The expected segment shape is (n_beats, n_samples, n_leads).
    """
    features: dict[str, np.ndarray] = {}
    for lead_index, lead_name in enumerate(("lead1", "lead2")):
        if lead_index >= segments.shape[2]:
            break
        values = segments[:, :, lead_index]
        abs_values = np.abs(values)
        diff = np.diff(values, axis=1)
        features[f"{lead_name}_mean"] = np.mean(values, axis=1)
        features[f"{lead_name}_std"] = np.std(values, axis=1)
        features[f"{lead_name}_min"] = np.min(values, axis=1)
        features[f"{lead_name}_max"] = np.max(values, axis=1)
        features[f"{lead_name}_ptp"] = np.ptp(values, axis=1)
        features[f"{lead_name}_rms"] = np.sqrt(np.mean(values**2, axis=1))
        features[f"{lead_name}_max_abs"] = np.max(abs_values, axis=1)
        features[f"{lead_name}_energy"] = np.sum(values**2, axis=1)
        features[f"{lead_name}_skew"] = stats.skew(values, axis=1, bias=False)
        features[f"{lead_name}_kurtosis"] = stats.kurtosis(
            values, axis=1, fisher=True, bias=False
        )
        features[f"{lead_name}_zero_crossings"] = np.mean(
            np.diff(np.signbit(values), axis=1), axis=1
        )
        features[f"{lead_name}_area_abs"] = np.mean(abs_values, axis=1)
        features[f"{lead_name}_derivative_energy"] = np.sum(diff**2, axis=1)
        features[f"{lead_name}_peak_to_mean"] = np.max(abs_values, axis=1) / (
            np.mean(abs_values, axis=1) + 1e-12
        )

        frequencies, power = signal.periodogram(
            values,
            fs=sampling_rate,
            window="hann",
            detrend="constant",
            scaling="density",
            axis=1,
        )
        full_band = (frequencies >= DEFAULT_FILTER_HZ[0]) & (
            frequencies <= DEFAULT_FILTER_HZ[1]
        )
        total_power = np.trapezoid(
            power[:, full_band], frequencies[full_band], axis=1
        )
        features[f"{lead_name}_total_power_0p5_40"] = total_power
        for band_name, (low_hz, high_hz) in SIGNAL_BANDS_HZ.items():
            band = (frequencies >= low_hz) & (frequencies < high_hz)
            band_power = np.trapezoid(power[:, band], frequencies[band], axis=1)
            features[f"{lead_name}_{band_name}_power"] = band_power
            features[f"{lead_name}_{band_name}_ratio"] = band_power / (
                total_power + 1e-12
            )

        coefficients = pywt.wavedec(values, "db4", level=4, axis=1)
        for level, coefficient in enumerate(coefficients):
            features[f"{lead_name}_wavelet_energy_L{level}"] = np.log1p(
                np.sum(coefficient**2, axis=1)
            )

        centered = values - np.mean(values, axis=1, keepdims=True)
        fft_power = np.abs(np.fft.rfft(centered, axis=1)) ** 2
        fft_probability = fft_power / (np.sum(fft_power, axis=1, keepdims=True) + 1e-12)
        features[f"{lead_name}_spectral_entropy"] = -np.sum(
            fft_probability * np.log2(fft_probability + 1e-12), axis=1
        )

    return features


def _rr_features(samples: np.ndarray) -> dict[str, np.ndarray]:
    rr = np.diff(samples).astype(float)
    previous = np.r_[np.nan, rr]
    following = np.r_[rr, np.nan]
    rr_filled = np.where(np.isfinite(previous), previous, np.nanmedian(rr))
    local_mean = uniform_filter1d(rr_filled, size=5, mode="nearest")
    local_square_mean = uniform_filter1d(rr_filled**2, size=5, mode="nearest")
    local_std = np.sqrt(np.maximum(local_square_mean - local_mean**2, 0))
    return {
        "rr_previous": previous,
        "rr_next": following,
        "rr_local_mean": local_mean,
        "rr_local_std": local_std,
        "rr_previous_ratio": previous / (local_mean + 1e-12),
        "rr_difference": previous - following,
    }


def _template_similarity_features(
    segments: np.ndarray,
) -> dict[str, np.ndarray]:
    """Compare every beat with the record's unlabeled median beat template."""
    features: dict[str, np.ndarray] = {}
    for lead_index, lead_name in enumerate(("lead1", "lead2")):
        if lead_index >= segments.shape[2]:
            break
        values = segments[:, :, lead_index]
        template = np.median(values, axis=0)
        centered_values = values - np.mean(values, axis=1, keepdims=True)
        centered_template = template - np.mean(template)
        numerator = np.sum(centered_values * centered_template, axis=1)
        denominator = np.sqrt(
            np.sum(centered_values**2, axis=1)
            * np.sum(centered_template**2)
        )
        features[f"{lead_name}_template_correlation"] = numerator / (
            denominator + 1e-12
        )
        features[f"{lead_name}_template_rmse"] = np.sqrt(
            np.mean((values - template) ** 2, axis=1)
        )
        features[f"{lead_name}_template_mae"] = np.mean(
            np.abs(values - template), axis=1
        )
    return features


def _record_relative_features(features: pd.DataFrame) -> pd.DataFrame:
    """Express every beat feature relative to its own recording.

    Medians and MADs are computed independently for each ECG record without
    using annotations or labels. This is intended for offline, record-level
    analysis in which all beats from the recording are available together.
    """
    medians = features.median(axis=0)
    deviations = (features - medians).abs().median(axis=0)
    scales = 1.4826 * deviations
    scales = scales.where(scales > 1e-9, 1.0)
    relative = (features - medians) / scales
    relative.columns = [f"{column}__record_z" for column in features.columns]
    return relative


def extract_record_features(record: BeatRecord) -> pd.DataFrame:
    """Filter ECG and return one interpretable feature row per annotated beat."""
    sampling_rate = record.sampling_rate
    pre_samples = int(round(DEFAULT_PRE_SECONDS * sampling_rate))
    post_samples = int(round(DEFAULT_POST_SECONDS * sampling_rate))
    minimum, maximum = pre_samples, len(record.signal) - post_samples
    valid = (record.samples >= minimum) & (record.samples < maximum)
    if valid.sum() < 5:
        return pd.DataFrame()

    anchors = record.samples[valid]
    filtered = bandpass_filter(record.signal, sampling_rate)
    filtered = robust_record_normalization(filtered)
    offsets = np.arange(-pre_samples, post_samples)
    segments = filtered[anchors[:, None] + offsets[None, :], :]

    values = _scalar_beat_features(segments, sampling_rate)
    values.update(_template_similarity_features(segments))
    rr_values = _rr_features(anchors)
    values.update(rr_values)

    raw_features = pd.DataFrame(values)
    relative_features = _record_relative_features(raw_features)
    table = pd.concat([raw_features, relative_features], axis=1)
    metadata = pd.DataFrame(
        {
            "record": record.record_name,
            "subject": record.subject_id,
            "sample": anchors,
            "annotation": record.symbols[valid],
            "aami_group": record.aami_groups[valid],
            "label": record.rhythm_labels[valid],
        }
    )
    table = pd.concat([metadata, table], axis=1)
    table["label_name"] = table["label"].map({0: "normal", 1: "abnormal"})
    return table


def build_feature_table(
    records: list[BeatRecord],
    progress: bool = True,
) -> pd.DataFrame:
    """Extract beat features from all records."""
    tables: list[pd.DataFrame] = []
    for index, record in enumerate(records, start=1):
        if progress:
            print(f"[features] {index:02d}/{len(records)} record {record.record_name}")
        table = extract_record_features(record)
        if not table.empty:
            tables.append(table)
    if not tables:
        raise ValueError("No beat features were extracted.")
    return pd.concat(tables, ignore_index=True)


def detect_r_peaks(
    signal_values: np.ndarray,
    sampling_rate: float,
) -> np.ndarray:
    """Run an energy-based detector inspired by the Pan-Tompkins pipeline."""
    lead = np.asarray(signal_values[:, 0], dtype=float)
    high_pass = bandpass_filter(lead, sampling_rate, 5.0, 15.0)
    derivative = np.gradient(high_pass)
    energy = uniform_filter1d(
        derivative**2,
        size=max(3, int(round(0.15 * sampling_rate))),
        mode="nearest",
    )
    initial_threshold = np.percentile(energy, 85)
    candidate_locations, _ = signal.find_peaks(
        energy,
        height=initial_threshold,
        distance=max(1, int(round(0.25 * sampling_rate))),
    )

    # Move each energy peak to the largest local high-pass deflection.
    search_radius = max(1, int(round(0.10 * sampling_rate)))
    refined: list[int] = []
    abs_high_pass = np.abs(high_pass)
    for location in candidate_locations:
        left = max(0, location - search_radius)
        right = min(len(high_pass), location + search_radius + 1)
        refined.append(left + int(np.argmax(abs_high_pass[left:right])))
    return np.asarray(refined, dtype=np.int64)


def match_peak_locations(
    detected: np.ndarray,
    reference: np.ndarray,
    tolerance_samples: int,
) -> tuple[int, int, int]:
    """Greedily match detected and reference peaks within a sample tolerance."""
    detected = np.sort(np.asarray(detected, dtype=np.int64))
    reference = np.sort(np.asarray(reference, dtype=np.int64))
    i = j = true_positive = 0
    while i < len(detected) and j < len(reference):
        difference = int(detected[i]) - int(reference[j])
        if abs(difference) <= tolerance_samples:
            true_positive += 1
            i += 1
            j += 1
        elif difference < 0:
            i += 1
        else:
            j += 1
    false_positive = len(detected) - true_positive
    false_negative = len(reference) - true_positive
    return true_positive, false_positive, false_negative

