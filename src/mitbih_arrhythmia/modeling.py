"""Nested grouped cross-validation for patient-robust beat classification."""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedGroupKFold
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
RECORD_RELATIVE_SUFFIX = "__record_z"


def feature_columns(table: pd.DataFrame, feature_view: str = "all") -> list[str]:
    """Select raw, record-relative, or combined engineered features."""
    raw = [
        column
        for column in table.columns
        if column not in METADATA_COLUMNS
        and not column.endswith(RECORD_RELATIVE_SUFFIX)
    ]
    relative = [
        column
        for column in table.columns
        if column.endswith(RECORD_RELATIVE_SUFFIX)
    ]
    if feature_view == "raw":
        return raw
    if feature_view == "relative":
        return relative
    if feature_view == "all":
        return raw + relative
    raise ValueError(f"Unknown feature view: {feature_view}")


def model_definitions() -> dict[str, dict[str, object]]:
    """Return candidate models and their allowed feature representation."""
    return {
        "majority_baseline": {
            "feature_view": "raw",
            "estimator": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("model", DummyClassifier(strategy="most_frequent")),
                ]
            ),
            "description": "Majority-class reference.",
        },
        "logistic_balanced_raw": {
            "feature_view": "raw",
            "estimator": Pipeline(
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
            "description": "Linear model with balanced class weights.",
        },
        "hist_gradient_boosting_all": {
            "feature_view": "all",
            "estimator": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "model",
                        HistGradientBoostingClassifier(
                            max_iter=250,
                            learning_rate=0.06,
                            max_leaf_nodes=31,
                            min_samples_leaf=40,
                            l2_regularization=1.0,
                            random_state=RANDOM_STATE,
                        ),
                    ),
                ]
            ),
            "description": "Histogram gradient boosting on raw and relative features.",
        },
        "extratrees_balanced_all": {
            "feature_view": "all",
            "estimator": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "model",
                        ExtraTreesClassifier(
                            n_estimators=350,
                            min_samples_leaf=2,
                            max_features="sqrt",
                            class_weight="balanced_subsample",
                            n_jobs=-1,
                            random_state=RANDOM_STATE,
                        ),
                    ),
                ]
            ),
            "description": "Extremely randomized trees with balanced class weights.",
        },
        "extratrees_unweighted_all": {
            "feature_view": "all",
            "estimator": Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "model",
                        ExtraTreesClassifier(
                            n_estimators=350,
                            min_samples_leaf=2,
                            max_features="sqrt",
                            n_jobs=-1,
                            random_state=RANDOM_STATE,
                        ),
                    ),
                ]
            ),
            "description": "Extremely randomized trees without class reweighting.",
        },
    }


def _safe_auc(metric, y_true: np.ndarray, scores: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return float("nan")
    return float(metric(y_true, scores))


def threshold_search(
    labels: np.ndarray | pd.Series,
    probabilities: np.ndarray,
) -> pd.DataFrame:
    """Evaluate a dense abnormal-probability threshold grid."""
    y_true = np.asarray(labels, dtype=int)
    rows = []
    for threshold in np.linspace(0.05, 0.95, 181):
        predictions = (probabilities >= threshold).astype(int)
        true_positive = int(np.sum((predictions == 1) & (y_true == 1)))
        false_positive = int(np.sum((predictions == 1) & (y_true == 0)))
        false_negative = int(np.sum((predictions == 0) & (y_true == 1)))
        true_negative = int(np.sum((predictions == 0) & (y_true == 0)))
        rows.append(
            {
                "threshold": float(threshold),
                "macro_f1": float(
                    f1_score(y_true, predictions, average="macro", zero_division=0)
                ),
                "abnormal_f1": float(
                    f1_score(y_true, predictions, pos_label=1, zero_division=0)
                ),
                "balanced_accuracy": float(
                    balanced_accuracy_score(y_true, predictions)
                ),
                "f0_5": float(
                    fbeta_score(y_true, predictions, beta=0.5, zero_division=0)
                ),
                "precision": float(
                    precision_score(y_true, predictions, zero_division=0)
                ),
                "recall": float(
                    recall_score(y_true, predictions, zero_division=0)
                ),
                "specificity": true_negative / max(true_negative + false_positive, 1),
                "false_positive_rate": false_positive
                / max(false_positive + true_negative, 1),
                "TP": true_positive,
                "FP": false_positive,
                "FN": false_negative,
                "TN": true_negative,
            }
        )
    return pd.DataFrame(rows)


def select_decision_threshold(
    labels: np.ndarray | pd.Series,
    probabilities: np.ndarray,
) -> tuple[float, pd.DataFrame]:
    """Choose threshold by macro-F1, then abnormal F1 and balanced accuracy."""
    table = threshold_search(labels, probabilities)
    best = table.sort_values(
        ["macro_f1", "abnormal_f1", "balanced_accuracy"],
        ascending=False,
    ).iloc[0]
    return float(best["threshold"]), table


def metrics_from_predictions(
    labels: np.ndarray | pd.Series,
    predictions: np.ndarray,
    probabilities: np.ndarray,
) -> dict[str, float | int]:
    """Compute discrimination, calibration-sensitive, and error-rate metrics."""
    y_true = np.asarray(labels, dtype=int)
    matrix = confusion_matrix(y_true, predictions, labels=[0, 1])
    tn, fp, fn, tp = (int(value) for value in matrix.ravel())
    return {
        "n_beats": int(len(y_true)),
        "n_abnormal": int(np.sum(y_true == 1)),
        "n_normal": int(np.sum(y_true == 0)),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predictions)),
        "macro_f1": float(
            f1_score(y_true, predictions, average="macro", zero_division=0)
        ),
        "abnormal_precision": float(
            precision_score(y_true, predictions, pos_label=1, zero_division=0)
        ),
        "abnormal_recall": float(
            recall_score(y_true, predictions, pos_label=1, zero_division=0)
        ),
        "abnormal_f1": float(
            f1_score(y_true, predictions, pos_label=1, zero_division=0)
        ),
        "f0_5": float(
            fbeta_score(y_true, predictions, beta=0.5, zero_division=0)
        ),
        "specificity": float(tn / max(tn + fp, 1)),
        "false_positive_rate": float(fp / max(tn + fp, 1)),
        "roc_auc": _safe_auc(roc_auc_score, y_true, probabilities),
        "pr_auc": _safe_auc(average_precision_score, y_true, probabilities),
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "TN": tn,
    }


def evaluate_model_at_threshold(
    model_name: str,
    model,
    features: pd.DataFrame,
    columns: list[str],
    threshold: float,
) -> tuple[dict[str, float | int | str], np.ndarray, np.ndarray]:
    """Evaluate one fitted model at a fixed threshold."""
    y_true = features["label"].to_numpy(dtype=int)
    probability = model.predict_proba(features[columns])[:, 1]
    predictions = (probability >= threshold).astype(int)
    metrics = {
        "model": model_name,
        "decision_threshold": float(threshold),
        **metrics_from_predictions(y_true, predictions, probability),
    }
    return metrics, predictions, probability


def run_nested_grouped_cv(
    table: pd.DataFrame,
    model_name: str,
    estimator,
    feature_view: str,
    outer_splits: int = 5,
    inner_splits: int = 4,
) -> tuple[dict[str, float | int | str], pd.DataFrame, pd.DataFrame]:
    """Tune each fold's threshold on inner subjects and score outer subjects."""
    columns = feature_columns(table, feature_view)
    X = table[columns]
    y = table["label"].to_numpy(dtype=int)
    groups = table["subject"].to_numpy()
    outer_cv = StratifiedGroupKFold(
        n_splits=outer_splits,
        shuffle=True,
        random_state=RANDOM_STATE,
    )
    outer_probability = np.full(len(table), np.nan)
    outer_prediction = np.zeros(len(table), dtype=int)
    outer_fold = np.zeros(len(table), dtype=int)
    fold_rows: list[dict[str, float | int | str]] = []

    for fold_number, (train_index, test_index) in enumerate(
        outer_cv.split(X, y, groups),
        start=1,
    ):
        X_train = X.iloc[train_index]
        y_train = y[train_index]
        train_groups = groups[train_index]
        inner_cv = StratifiedGroupKFold(
            n_splits=inner_splits,
            shuffle=True,
            random_state=100 + fold_number,
        )
        inner_probability = np.zeros(len(train_index), dtype=float)
        for inner_train, inner_validation in inner_cv.split(
            X_train,
            y_train,
            train_groups,
        ):
            inner_model = clone(estimator)
            inner_model.fit(X_train.iloc[inner_train], y_train[inner_train])
            inner_probability[inner_validation] = inner_model.predict_proba(
                X_train.iloc[inner_validation]
            )[:, 1]
        fold_threshold, _ = select_decision_threshold(
            y_train,
            inner_probability,
        )

        outer_model = clone(estimator)
        outer_model.fit(X_train, y_train)
        probability = outer_model.predict_proba(X.iloc[test_index])[:, 1]
        prediction = (probability >= fold_threshold).astype(int)
        outer_probability[test_index] = probability
        outer_prediction[test_index] = prediction
        outer_fold[test_index] = fold_number

        fold_metrics = metrics_from_predictions(
            y[test_index],
            prediction,
            probability,
        )
        fold_metrics.update(
            {
                "model": model_name,
                "outer_fold": fold_number,
                "decision_threshold": fold_threshold,
                "n_subjects": int(len(np.unique(groups[test_index]))),
                "records": ",".join(
                    sorted(table.iloc[test_index]["record"].astype(str).unique())
                ),
            }
        )
        fold_rows.append(fold_metrics)
        print(
            f"[cv] {model_name} outer {fold_number}/{outer_splits} "
            f"threshold={fold_threshold:.3f} "
            f"macro_f1={fold_metrics['macro_f1']:.3f} "
            f"precision={fold_metrics['abnormal_precision']:.3f} "
            f"recall={fold_metrics['abnormal_recall']:.3f}",
            flush=True,
        )

    if not np.all(np.isfinite(outer_probability)):
        raise AssertionError("Some beats did not receive an outer-fold prediction.")
    pooled_metrics = metrics_from_predictions(
        y,
        outer_prediction,
        outer_probability,
    )
    fold_metrics_table = pd.DataFrame(fold_rows)
    pooled_metrics.update(
        {
            "model": model_name,
            "decision_threshold_mean": float(
                fold_metrics_table["decision_threshold"].mean()
            ),
            "decision_threshold_sd": float(
                fold_metrics_table["decision_threshold"].std(ddof=0)
            ),
        }
    )
    predictions = table[
        ["record", "subject", "sample", "annotation", "aami_group", "label"]
    ].copy()
    predictions["outer_fold"] = outer_fold
    predictions["probability"] = outer_probability
    predictions["prediction"] = outer_prediction
    return pooled_metrics, fold_metrics_table, predictions


def _per_record_metrics(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        for (record, subject), group in predictions.groupby(["record", "subject"]):
            metrics = metrics_from_predictions(
                group["label"].to_numpy(dtype=int),
                group["prediction"].to_numpy(dtype=int),
                group["probability"].to_numpy(dtype=float),
            )
            metrics.update({"record": str(record), "subject": str(subject)})
            rows.append(metrics)
    return pd.DataFrame(rows)


def run_modeling_experiment(
    table: pd.DataFrame,
    results_dir: Path,
    figures_dir: Path,
) -> dict[str, object]:
    """Compare candidates with nested grouped CV and fit a full-data model."""
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    comparison_rows: list[dict[str, float | int | str]] = []
    fold_tables: list[pd.DataFrame] = []
    prediction_tables: dict[str, pd.DataFrame] = {}
    for model_name, spec in model_definitions().items():
        metrics, fold_table, predictions = run_nested_grouped_cv(
            table=table,
            model_name=model_name,
            estimator=spec["estimator"],
            feature_view=str(spec["feature_view"]),
        )
        comparison_rows.append(metrics)
        fold_tables.append(fold_table)
        prediction_tables[model_name] = predictions

    comparison = pd.DataFrame(comparison_rows).sort_values(
        ["macro_f1", "pr_auc", "abnormal_precision"],
        ascending=False,
    ).reset_index(drop=True)
    comparison.to_csv(results_dir / "metrics_cv_models.csv", index=False)
    all_folds = pd.concat(fold_tables, ignore_index=True)
    all_folds.to_csv(results_dir / "cv_fold_metrics.csv", index=False)

    selected_name = str(comparison.iloc[0]["model"])
    selected_spec = model_definitions()[selected_name]
    selected_predictions = prediction_tables[selected_name]
    selected_predictions.to_csv(results_dir / "cv_predictions.csv", index=False)
    selected_folds = all_folds[all_folds["model"] == selected_name].copy()
    selected_folds.to_csv(results_dir / "selected_fold_metrics.csv", index=False)
    per_record = _per_record_metrics(selected_predictions)
    per_record.to_csv(results_dir / "cv_metrics_by_record.csv", index=False)

    pooled_threshold, threshold_table = select_decision_threshold(
        selected_predictions["label"],
        selected_predictions["probability"].to_numpy(),
    )
    threshold_table.to_csv(results_dir / "threshold_selection.csv", index=False)
    pooled_predictions = (
        selected_predictions["probability"].to_numpy() >= pooled_threshold
    ).astype(int)
    pooled_metrics = metrics_from_predictions(
        selected_predictions["label"],
        pooled_predictions,
        selected_predictions["probability"].to_numpy(),
    )
    pooled_metrics["decision_threshold"] = pooled_threshold

    columns = feature_columns(table, str(selected_spec["feature_view"]))
    final_model = clone(selected_spec["estimator"])
    final_model.fit(table[columns], table["label"])
    joblib.dump(final_model, results_dir / "selected_model.joblib")

    selected_metrics = comparison[comparison["model"] == selected_name].iloc[0]
    matrix = confusion_matrix(
        selected_predictions["label"],
        selected_predictions["prediction"],
        labels=[0, 1],
    )
    plot_model_comparison(comparison, figures_dir)
    plot_confusion_matrix(matrix, selected_name, figures_dir)
    plot_curves(
        selected_predictions["label"],
        selected_predictions["probability"],
        figures_dir,
    )
    plot_threshold_selection(threshold_table, pooled_threshold, figures_dir)
    save_model_importance(final_model, columns, results_dir, figures_dir)

    summary: dict[str, object] = {
        "evaluation_protocol": (
            "Nested stratified grouped cross-validation: five outer patient "
            "folds and four inner patient folds for threshold selection."
        ),
        "selected_model": selected_name,
        "model_description": str(selected_spec["description"]),
        "deployment_threshold": pooled_threshold,
        "cross_validation": selected_metrics.to_dict(),
        "pooled_oof_at_deployment_threshold": pooled_metrics,
        "models": comparison.to_dict(orient="records"),
        "fold_metrics": selected_folds.to_dict(orient="records"),
        "dataset": {
            "records": int(table["record"].nunique()),
            "subjects": int(table["subject"].nunique()),
            "beats": int(len(table)),
            "normal": int((table["label"] == 0).sum()),
            "abnormal": int((table["label"] == 1).sum()),
            "features_raw": len(feature_columns(table, "raw")),
            "features_record_relative": len(feature_columns(table, "relative")),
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
        value_vars=[
            "macro_f1",
            "abnormal_precision",
            "abnormal_recall",
            "specificity",
        ],
        var_name="Metric",
        value_name="Score",
    )
    plt.figure(figsize=(12, 5.4))
    sns.barplot(data=plot_data, x="model", y="Score", hue="Metric")
    plt.ylim(0, 1.04)
    plt.xticks(rotation=18, ha="right")
    plt.title("Nested grouped cross-validation by model")
    plt.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), borderaxespad=0)
    plt.tight_layout(rect=(0, 0, 0.82, 1))
    plt.savefig(
        figures_dir / "model_comparison.png",
        dpi=220,
        bbox_inches="tight",
    )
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
    plt.title(f"Nested-CV confusion matrix: {model_name}")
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
    axes[0].set_title("Out-of-fold ROC curve")
    axes[0].legend()
    axes[1].plot(
        recall,
        precision,
        label=f"AP={average_precision_score(y_true, probabilities):.3f}",
    )
    axes[1].set(xlabel="Recall", ylabel="Precision")
    axes[1].set_title("Out-of-fold precision-recall curve")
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
        label=f"Pooled OOF={selected_threshold:.3f}",
    )
    plt.xlabel("Abnormal-probability threshold")
    plt.ylabel("Out-of-fold score")
    plt.title("Pooled out-of-fold threshold analysis")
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
    plt.title("Top 20 extremely randomized-tree features")
    plt.tight_layout()
    plt.savefig(figures_dir / "feature_importance.png", dpi=220)
    plt.close()
