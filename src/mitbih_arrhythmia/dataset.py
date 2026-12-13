"""Dataset discovery and MIT-BIH record loading."""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import wfdb

from .config import binary_label


@dataclass(frozen=True)
class BeatRecord:
    """A single MIT-BIH record with beat-level labels."""

    record_name: str
    subject_id: str
    signal: np.ndarray
    sampling_rate: float
    lead_names: tuple[str, ...]
    samples: np.ndarray
    symbols: np.ndarray
    rhythm_labels: np.ndarray
    labels: np.ndarray
    aami_groups: np.ndarray


def find_data_root(candidate: str | Path | None = None) -> Path:
    """Find the directory that directly contains RECORDS and record headers."""
    if candidate is not None:
        path = Path(candidate).expanduser().resolve()
        if (path / "RECORDS").is_file() and any(path.glob("*.hea")):
            return path
        matches = sorted(path.rglob("RECORDS"))
        valid = [
            parent
            for marker in matches
            if (parent := marker.parent).name.lower() != "x_mitdb"
            and any(parent.glob("*.hea"))
        ]
        if valid:
            return valid[0]
        raise FileNotFoundError(
            f"Could not find MIT-BIH RECORDS below {path}. "
            "Pass the directory containing RECORDS with --data-dir."
        )

    known = Path("mitdb-1.0.0/mit-bih-arrhythmia-database-1.0.0")
    if (known / "RECORDS").is_file():
        return known.resolve()
    raise FileNotFoundError(
        "MIT-BIH data was not found. Pass --data-dir with the directory "
        "that contains RECORDS."
    )


def read_record_names(data_root: Path) -> list[str]:
    records = [
        line.strip()
        for line in (data_root / "RECORDS").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(records) != 48:
        raise ValueError(f"Expected 48 MIT-BIH records, found {len(records)}.")
    return records


def subject_id_for_record(record_name: str) -> str:
    """Return a subject ID that does not merge unrelated patients.

    MIT-BIH contains 48 records from 47 subjects. Records 201 and 202 are
    two recordings from the same subject; all other record numbers are used
    as unique subject identifiers. Age and sex alone are not unique.
    """
    if record_name in {"201", "202"}:
        return "subject_201_202"
    return f"subject_{record_name}"


def load_beat_record(data_root: Path, record_name: str) -> BeatRecord:
    """Load signal and annotation metadata for one MIT-BIH record."""
    record_path = str(data_root / record_name)
    signal, fields = wfdb.rdsamp(record_path)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        annotation = wfdb.rdann(record_path, "atr")

    samples = np.asarray(annotation.sample, dtype=np.int64)
    symbols = np.asarray(annotation.symbol, dtype="<U1")
    labels = np.asarray(
        [binary_label(symbol) for symbol in symbols],
        dtype=object,
    )
    keep = np.asarray([label is not None for label in labels], dtype=bool)
    if not keep.any():
        raise ValueError(f"No mapped beat annotations found in record {record_name}.")

    labels_int = labels[keep].astype(np.int8)
    groups = np.asarray(
        [
            next(
                group
                for group, group_symbols in {
                    "N": {"N", "L", "R", "e", "j"},
                    "S": {"a", "J", "A", "S"},
                    "V": {"V", "E"},
                    "F": {"F"},
                    "Q": {"/", "f", "Q"},
                }.items()
                if symbol in group_symbols
            )
            for symbol in symbols[keep]
        ],
        dtype="<U1",
    )

    return BeatRecord(
        record_name=record_name,
        subject_id=subject_id_for_record(record_name),
        signal=np.asarray(signal, dtype=np.float64),
        sampling_rate=float(fields["fs"]),
        lead_names=tuple(fields["sig_name"]),
        samples=samples[keep],
        symbols=symbols[keep],
        rhythm_labels=labels_int,
        labels=labels_int,
        aami_groups=groups,
    )

