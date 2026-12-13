"""Project constants and MIT-BIH annotation mappings."""

from __future__ import annotations

RANDOM_STATE = 42
TARGET_SAMPLING_RATE = 360

# AAMI-style grouping of the PhysioNet/MIT-BIH beat annotations.
# Rhythm, signal-quality, and non-beat markers are not treated as beats.
AAMI_GROUPS: dict[str, frozenset[str]] = {
    "N": frozenset({"N", "L", "R", "e", "j"}),
    "S": frozenset({"a", "J", "A", "S"}),
    "V": frozenset({"V", "E"}),
    "F": frozenset({"F"}),
    "Q": frozenset({"/", "f", "Q"}),
}

SYMBOL_TO_AAMI: dict[str, str] = {
    symbol: group
    for group, symbols in AAMI_GROUPS.items()
    for symbol in symbols
}

BINARY_LABELS = {"normal": 0, "abnormal": 1}
BINARY_NAMES = {value: key for key, value in BINARY_LABELS.items()}

SIGNAL_BANDS_HZ = {
    "very_low": (0.5, 5.0),
    "qrs": (5.0, 15.0),
    "high": (15.0, 40.0),
}

DEFAULT_PRE_SECONDS = 0.35
DEFAULT_POST_SECONDS = 0.55
DEFAULT_FILTER_HZ = (0.5, 40.0)

DATASET_URL = "https://physionet.org/content/mitdb/1.0.0/"


def aami_group(symbol: str) -> str | None:
    """Return the AAMI superclass for a beat annotation symbol."""
    return SYMBOL_TO_AAMI.get(symbol)


def binary_label(symbol: str) -> int | None:
    """Map a MIT-BIH beat symbol to normal (0) or abnormal (1)."""
    group = aami_group(symbol)
    if group is None:
        return None
    return BINARY_LABELS["normal"] if group == "N" else BINARY_LABELS["abnormal"]

