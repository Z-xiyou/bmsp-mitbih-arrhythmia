"""End-to-end MIT-BIH feature extraction and classification."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from mitbih_arrhythmia.dataset import (
    find_data_root,
    load_beat_record,
    read_record_names,
)
from mitbih_arrhythmia.features import (
    build_feature_table,
    detect_r_peaks,
    match_peak_locations,
)
from mitbih_arrhythmia.modeling import run_modeling_experiment
from mitbih_arrhythmia.visualization import (
    plot_class_distribution,
    plot_signal_example,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Directory containing RECORDS and MIT-BIH .hea/.dat/.atr files.",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=ROOT / "results",
    )
    parser.add_argument(
        "--figures-dir",
        type=Path,
        default=ROOT / "figures",
    )
    parser.add_argument(
        "--max-records",
        type=int,
        default=None,
        help="Use only the first N records for a quick smoke test.",
    )
    parser.add_argument(
        "--skip-peak-evaluation",
        action="store_true",
        help="Skip the secondary R-peak detector evaluation.",
    )
    return parser.parse_args()


def evaluate_peak_detector(records) -> pd.DataFrame:
    rows = []
    for record in records:
        detected = detect_r_peaks(record.signal, record.sampling_rate)
        tolerance = int(round(0.10 * record.sampling_rate))
        true_positive, false_positive, false_negative = match_peak_locations(
            detected, record.samples, tolerance
        )
        sensitivity = true_positive / max(true_positive + false_negative, 1)
        positive_predictive_value = true_positive / max(
            true_positive + false_positive, 1
        )
        f1 = 2 * sensitivity * positive_predictive_value / max(
            sensitivity + positive_predictive_value, 1e-12
        )
        rows.append(
            {
                "record": record.record_name,
                "reference_beats": len(record.samples),
                "detected_peaks": len(detected),
                "true_positive": true_positive,
                "false_positive": false_positive,
                "false_negative": false_negative,
                "sensitivity": sensitivity,
                "positive_predictive_value": positive_predictive_value,
                "f1": f1,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    args = parse_args()
    data_root = find_data_root(args.data_dir)
    record_names = read_record_names(data_root)
    if args.max_records:
        record_names = record_names[: args.max_records]
    print(f"[data] root: {data_root}")
    print(f"[data] records: {len(record_names)}")

    records = [
        load_beat_record(data_root, record_name)
        for record_name in record_names
    ]
    table = build_feature_table(records)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    args.figures_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.results_dir / "feature_table.csv.gz", index=False)

    plot_class_distribution(table, args.figures_dir / "class_distribution.png")
    plot_signal_example(records[0], args.figures_dir / "signal_example.png")

    summary = run_modeling_experiment(
        table,
        args.results_dir,
        args.figures_dir,
    )

    if not args.skip_peak_evaluation:
        peak_table = evaluate_peak_detector(records)
        peak_table.to_csv(args.results_dir / "r_peak_evaluation.csv", index=False)
        summary["r_peak_detector"] = {
            "mean_sensitivity": float(peak_table["sensitivity"].mean()),
            "mean_positive_predictive_value": float(
                peak_table["positive_predictive_value"].mean()
            ),
            "mean_f1": float(peak_table["f1"].mean()),
        }
        (args.results_dir / "summary.json").write_text(
            json.dumps(summary, indent=2),
            encoding="utf-8",
        )

    print("[complete] results written to", args.results_dir)
    print("selected model:", summary["selected_model"])
    print("deployment threshold:", round(float(summary["deployment_threshold"]), 3))
    print(json.dumps(summary["cross_validation"], indent=2))


if __name__ == "__main__":
    main()

