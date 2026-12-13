"""Dataset and signal-processing figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .config import BINARY_NAMES
from .dataset import BeatRecord
from .features import bandpass_filter


def plot_class_distribution(table: pd.DataFrame, output_path: Path) -> None:
    counts = (
        table.groupby(["aami_group"])
        .size()
        .reindex(["N", "S", "V", "F", "Q"])
        .dropna()
        .rename(
            index={
                "N": "N: normal",
                "S": "S: supraventricular",
                "V": "V: ventricular",
                "F": "F: fusion",
                "Q": "Q: paced/other",
            }
        )
    )
    plt.figure(figsize=(7.5, 4.5))
    axis = sns.barplot(x=counts.index, y=counts.values, color="#2b7bba")
    for container in axis.containers:
        axis.bar_label(container, fmt="%d", padding=3)
    plt.ylabel("Annotated beats")
    plt.xlabel("AAMI group")
    plt.title("MIT-BIH beat distribution")
    plt.xticks(rotation=12, ha="right")
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=220)
    plt.close()


def plot_signal_example(record: BeatRecord, output_path: Path) -> None:
    start = max(0, int(4.0 * record.sampling_rate))
    stop = min(len(record.signal), int(14.0 * record.sampling_rate))
    offset = np.arange(start, stop) / record.sampling_rate
    raw = record.signal[start:stop, 0]
    filtered_full = bandpass_filter(record.signal[:, [0]], record.sampling_rate)[:, 0]
    filtered = filtered_full[start:stop]
    beat_mask = (record.samples >= start) & (record.samples < stop)
    beat_times = record.samples[beat_mask] / record.sampling_rate
    beat_values = record.signal[record.samples[beat_mask], 0]
    abnormal = record.labels[beat_mask] == 1

    figure, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    axes[0].plot(offset, raw, color="#1f4e79", linewidth=0.9, label="Raw ECG")
    axes[0].scatter(
        beat_times[abnormal],
        beat_values[abnormal],
        color="#c0392b",
        s=28,
        label="Abnormal annotation",
        zorder=3,
    )
    axes[0].scatter(
        beat_times[~abnormal],
        beat_values[~abnormal],
        color="#2e8b57",
        s=18,
        label="Normal annotation",
        zorder=3,
    )
    axes[0].set_ylabel("Amplitude")
    axes[0].set_title(f"Record {record.record_name}: raw ECG and reference beats")
    axes[0].legend(loc="upper right", ncol=3, fontsize=8)
    axes[1].plot(offset, filtered, color="#8e44ad", linewidth=0.9)
    axes[1].set_xlabel("Time (s)")
    axes[1].set_ylabel("Filtered")
    axes[1].set_title("0.5-40 Hz zero-phase Butterworth band-pass output")
    figure.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=220)
    plt.close(figure)

