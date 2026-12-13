"""Grouped data splitting, model training, and evaluation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from imblearn.over_sampling import RandomOverSampler
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .config import RANDOM_STATE

METADATA_COLUMNS = {
    "record",
    "subject",
    "sample",
    "annotation",
    "aami_group",
    "label",
    "label_name",
}


@dataclass(frozen=True)
class DataSplits:
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


def group_three_way_split(
    table: pd.DataFrame,
    validation_fraction: float = 0.15,
    test_fraction: float = 0.15,
) -> DataSplits:
    """Split by subject so the same patient never crosses partitions."""
    first_split = GroupShuffleSplit(
        n_splits=1,
        test_size=test_fraction,
        random_state=RANDOM_STATE,
    )
    remaining_indices, test_indices = next(
        first_split.split(table, groups=table["subject"])
    )
    remaining = table.iloc[remaining_indices]
    relative_validation_fraction = validation_fraction / (
        1.0 - test_fraction
    )
    second_split = GroupShuffleSplit(
        n_splits=1,
        test_size=relative_validation_fraction,
        random_state=RANDOM_STATE + 1,
    )
    train_indices, validation_indices = next(
        second_split.split(remaining, groups=remaining["subject"])
    )
    splits = DataSplits(
        train=remaining.iloc[train_indices].reset_index(drop=True),
        validation=remaining.iloc[validation_indices].reset_index(drop=True),
        test=table.iloc[test_indices].reset_index(drop=True),
    )
    for name, split in (
        ("train", splits.train),
        ("validation", splits.validation),
        ("test", splits.test),
    ):
        counts = split["label"].value_counts()
        if len(counts) < 2:
            raise ValueError(f"{name} split does not contain both classes: {counts}")
    if (
        set(splits.train["subject"])
        & set(splits.validation["subject"])
        or set(splits.train["subject"]) & set(splits.test["subject"])
        or set(splits.validation["subject"]) & set(splits.test["subject"])
    ):
        raise AssertionError("Subject leakage across train/validation/test.")
    return splits


def feature_columns(table: pd.DataFrame) -> list[str]:
    return [column for column in table.columns if column not in METADATA_COLUMNS]


def model_definitions() -> dict[str, object]:
    """Return stable baseline and imbalance-aware model configurations."""
    return {
        "majority_baseline": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("model", DummyClassifier(strategy="most_frequent")),
            ]
        ),
        "logistic_unweighted": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scale", StandardScaler()),
                (
                    "model",
                    LogisticRegression(
                        max_iter=2000,
                        solver="lbfgs",
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "logistic_balanced": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scale", StandardScaler()),
                (
                    "model",
                    LogisticRegression(
                        max_iter=2000,
                        solver="lbfgs",
                        class_weight="balanced",
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "ros_random_forest": ImbPipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "sampler",
                    RandomOverSampler(random_state=RANDOM_STATE),
                ),
                (
                    "model",
                    RandomForestClassifier(
                        n_estimators=350,
                        min_samples_leaf=3,
                        max_features="sqrt",
                        n_jobs=-1,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
    }


def _safe_auc(metric, y_true: np.ndarray, scores: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return float("nan")
    return float(metric(y_true, scores))


def evaluate_model(
    model_name: str,
    model,
    features: pd.DataFrame,
    split_name: str,
    decision_threshold: float = 0.5,
) -> tuple[dict[str, float | int | str], np.ndarray, np.ndarray]:
    columns = feature_columns(features)
    y_true = features["label"].to_numpy(dtype=int)
    if hasattr(model, "predict_proba"):
        abnormal_probability = model.predict_proba(features[columns])[:, 1]
        predictions = (abnormal_probability >= decision_threshold).astype(int)
    else:
        predictions = model.predict(features[columns])
        abnormal_probability = predictions.astype(float)
    metrics = {
        "split": split_name,
        "model": model_name,
        "decision_threshold": float(decision_threshold),
        "n_beats": int(len(features)),
        "n_subjects": int(features["subject"].nunique()),
        "n_abnormal": int(np.sum(y_true)),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predictions)),
        "macro_f1": float(f1_score(y_true, predictions, average="macro")),
        "abnormal_precision": float(
            precision_score(y_true, predictions, pos_label=1, zero_division=0)
        ),
        "abnormal_recall": float(
            recall_score(y_true, predictions, pos_label=1, zero_division=0)
        ),
        "abnormal_f1": float(
            f1_score(y_true, predictions, pos_label=1, zero_division=0)
        ),
        "roc_auc": _safe_auc(roc_auc_score, y_true, abnormal_probability),
        "pr_auc": _safe_auc(average_precision_score, y_true, abnormal_probability),
    }
    return metrics, predictions, abnormal_probability


def select_decision_threshold(
    labels: np.ndarray | pd.Series,
    probabilities: np.ndarray,
) -> tuple[float, pd.DataFrame]:
    """Choose a threshold using validation labels only."""
    y_true = np.asarray(labels, dtype=int)
    rows = []
    for threshold in np.linspace(0.05, 0.95, 181):
        predictions = (probabilities >= threshold).astype(int)
        rows.append(
            {
                "threshold": float(threshold),
                "macro_f1": float(f1_score(y_true, predictions, average="macro")),
                "abnormal_f1": float(
                    f1_score(y_true, predictions, pos_label=1, zero_division=0)
                ),
                "balanced_accuracy": float(
                    balanced_accuracy_score(y_true, predictions)
                ),
            }
        )
    table = pd.DataFrame(rows)
    best = table.sort_values(
        ["macro_f1", "abnormal_f1", "balanced_accuracy"],
        ascending=False,
    ).iloc[0]
    return float(best["threshold"]), table


def run_modeling_experiment(
    table: pd.DataFrame,
    results_dir: Path,
    figures_dir: Path,
) -> dict[str, object]:
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    splits = group_three_way_split(table)
    columns = feature_columns(table)

    validation_rows: list[dict[str, float | int | str]] = []
    fitted_models = {}
    for model_name, model in model_definitions().items():
        print(f"[models] fitting {model_name}")
        model.fit(splits.train[columns], splits.train["label"])
        metrics, _, _ = evaluate_model(
            model_name, model, splits.validation, "validation"
        )
        validation_rows.append(metrics)
        fitted_models[model_name] = model

    validation_table = pd.DataFrame(validation_rows).sort_values(
        ["macro_f1", "abnormal_f1"], ascending=False
    )
    validation_table.to_csv(results_dir / "metrics_validation.csv", index=False)
    selected_name = str(validation_table.iloc[0]["model"])
    print(f"[models] selected {selected_name} by validation macro-F1")

    validation_model = model_definitions()[selected_name]
    validation_model.fit(splits.train[columns], splits.train["label"])
    validation_probabilities = validation_model.predict_proba(
        splits.validation[columns]
    )[:, 1]
    selected_threshold, threshold_table = select_decision_threshold(
        splits.validation["label"],
        validation_probabilities,
    )
    threshold_table.to_csv(
        results_dir / "threshold_selection.csv",
        index=False,
    )
    print(f"[models] validation-selected threshold {selected_threshold:.3f}")

    train_validation = pd.concat(
        [splits.train, splits.validation], ignore_index=True
    )
    selected_model = model_definitions()[selected_name]
    selected_model.fit(train_validation[columns], train_validation["label"])
    test_metrics, predictions, probabilities = evaluate_model(
        selected_name,
        selected_model,
        splits.test,
        "test",
        decision_threshold=selected_threshold,
    )
    test_table = pd.DataFrame([test_metrics])
    test_table.to_csv(results_dir / "metrics_test.csv", index=False)
    joblib.dump(selected_model, results_dir / "selected_model.joblib")

    prediction_table = splits.test[
        ["record", "subject", "sample", "annotation", "aami_group", "label"]
    ].copy()
    prediction_table["prediction"] = predictions
    prediction_table["abnormal_probability"] = probabilities
    prediction_table.to_csv(results_dir / "test_predictions.csv", index=False)
    test_by_record = (
        prediction_table.groupby(["record", "subject"], group_keys=False)
        .apply(
            lambda group: pd.Series(
                {
                    "n_beats": len(group),
                    "n_abnormal": int((group["label"] == 1).sum()),
                    "accuracy": float(
                        (group["label"] == group["prediction"]).mean()
                    ),
                    "abnormal_f1": float(
                        f1_score(
                            group["label"],
                            group["prediction"],
                            pos_label=1,
                            zero_division=0,
                        )
                    ),
                    "abnormal_recall": float(
                        recall_score(
                            group["label"],
                            group["prediction"],
                            pos_label=1,
                            zero_division=0,
                        )
                    ),
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )
    test_by_record.to_csv(results_dir / "test_metrics_by_record.csv", index=False)

    matrix = confusion_matrix(splits.test["label"], predictions, labels=[0, 1])
    plot_model_comparison(validation_table, figures_dir)
    plot_confusion_matrix(matrix, selected_name, figures_dir)
    plot_curves(splits.test["label"], probabilities, figures_dir)
    plot_threshold_selection(threshold_table, selected_threshold, figures_dir)
    save_model_importance(selected_model, columns, results_dir, figures_dir)

    summary = {
        "selected_model": selected_name,
        "decision_threshold": selected_threshold,
        "validation": validation_table.to_dict(orient="records"),
        "test": test_metrics,
        "split_summary": {
            name: {
                "beats": int(len(split)),
                "subjects": int(split["subject"].nunique()),
                "records": sorted(split["record"].unique().tolist()),
                "normal": int((split["label"] == 0).sum()),
                "abnormal": int((split["label"] == 1).sum()),
            }
            for name, split in (
                ("train", splits.train),
                ("validation", splits.validation),
                ("test", splits.test),
            )
        },
    }
    (results_dir / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    return summary


def plot_model_comparison(metrics: pd.DataFrame, figures_dir: Path) -> None:
    plot_data = metrics.melt(
        id_vars=["model"],
        value_vars=["macro_f1", "abnormal_f1", "balanced_accuracy"],
        var_name="Metric",
        value_name="Score",
    )
    plt.figure(figsize=(9, 5))
    sns.barplot(data=plot_data, x="model", y="Score", hue="Metric")
    plt.ylim(0, 1.04)
    plt.xticks(rotation=18, ha="right")
    plt.title("Validation performance by model")
    plt.tight_layout()
    plt.savefig(figures_dir / "model_comparison.png", dpi=220)
    plt.close()


def plot_confusion_matrix(
    matrix: np.ndarray,
    model_name: str,
    figures_dir: Path,
) -> None:
    plt.figure(figsize=(5.4, 4.6))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Blues",
        cbar=False,
        xticklabels=["Normal", "Abnormal"],
        yticklabels=["Normal", "Abnormal"],
    )
    plt.xlabel("Predicted label")
    plt.ylabel("True label")
    plt.title(f"Test confusion matrix: {model_name}")
    plt.tight_layout()
    plt.savefig(figures_dir / "confusion_matrix.png", dpi=220)
    plt.close()


def plot_curves(
    labels: pd.Series | np.ndarray,
    probabilities: np.ndarray,
    figures_dir: Path,
) -> None:
    y_true = np.asarray(labels, dtype=int)
    fpr, tpr, _ = roc_curve(y_true, probabilities)
    precision, recall, _ = precision_recall_curve(y_true, probabilities)
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    axes[0].plot(fpr, tpr, label=f"AUC={roc_auc_score(y_true, probabilities):.3f}")
    axes[0].plot([0, 1], [0, 1], linestyle="--", color="gray")
    axes[0].set(xlabel="False positive rate", ylabel="True positive rate")
    axes[0].set_title("ROC curve")
    axes[0].legend()
    axes[1].plot(
        recall,
        precision,
        label=f"AP={average_precision_score(y_true, probabilities):.3f}",
    )
    axes[1].set(xlabel="Recall", ylabel="Precision")
    axes[1].set_title("Precision-recall curve")
    axes[1].legend()
    figure.tight_layout()
    figure.savefig(figures_dir / "roc_pr_curves.png", dpi=220)
    plt.close(figure)


def plot_threshold_selection(
    threshold_table: pd.DataFrame,
    selected_threshold: float,
    figures_dir: Path,
) -> None:
    plt.figure(figsize=(7.5, 4.5))
    plt.plot(
        threshold_table["threshold"],
        threshold_table["macro_f1"],
        label="Macro-F1",
    )
    plt.plot(
        threshold_table["threshold"],
        threshold_table["abnormal_f1"],
        label="Abnormal F1",
    )
    plt.axvline(
        selected_threshold,
        color="#c0392b",
        linestyle="--",
        label=f"Selected={selected_threshold:.2f}",
    )
    plt.xlabel("Abnormal-probability threshold")
    plt.ylabel("Validation score")
    plt.title("Threshold selection on validation subjects")
    plt.legend()
    plt.tight_layout()
    plt.savefig(figures_dir / "threshold_selection.png", dpi=220)
    plt.close()


def save_model_importance(
    model,
    columns: list[str],
    results_dir: Path,
    figures_dir: Path,
) -> None:
    estimator = model.named_steps.get("model")
    if not hasattr(estimator, "feature_importances_"):
        return
    importance = pd.DataFrame(
        {
            "feature": columns,
            "importance": estimator.feature_importances_,
        }
    ).sort_values("importance", ascending=False)
    importance.to_csv(results_dir / "feature_importance.csv", index=False)
    top = importance.head(20).sort_values("importance")
    plt.figure(figsize=(8, 6))
    plt.barh(top["feature"], top["importance"], color="#2b7bba")
    plt.xlabel("Impurity-based importance")
    plt.title("Top 20 random-forest features")
    plt.tight_layout()
    plt.savefig(figures_dir / "feature_importance.png", dpi=220)
    plt.close()

