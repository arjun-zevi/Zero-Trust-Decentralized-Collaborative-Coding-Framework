"""Evaluate structural anomaly baselines on paired, controlled security edits.

The benchmark never executes downloaded code and exports feature rows rather
than third-party source text. Its injected cases are controlled examples, not
real-world vulnerability labels.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, train_test_split
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM
from sklearn.neural_network import MLPRegressor

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR.parent))

from app.services.anomaly_detection.engine import CodeAnomalyDetector, extract_features

DATA_FILE = APP_DIR / "data" / "normal_python_2000.json"
OUTPUT_DIR = APP_DIR / "data" / "security_benchmark"
RANDOM_SEED = 42
FEATURE_NAMES = [
    "loops",
    "branches",
    "nodes",
    "functions",
    "async_functions",
    "calls",
    "imports",
    "assignments",
    "returns",
    "raises",
    "try_blocks",
    "with_blocks",
    "comprehensions",
    "awaits",
    "lambdas",
    "yields",
]
METRICS = ("accuracy", "precision", "recall", "f1", "roc_auc")
MODEL_NAMES = ("Isolation Forest", "Autoencoder", "One-Class SVM", "Local Outlier Factor", "Hybrid")
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
PUBLISHED_ROC_AUC = (
    ("Isolation Forest", 0.836, 0.013, "Xu et al. 2023 · 10 tabular datasets"),
    ("Autoencoder ensemble (eRECON)", 0.853, 0.004, "Xu et al. 2023 · 10 tabular datasets"),
)


@dataclass
class BenchmarkSample:
    sample_id: str
    group_id: str
    base_sample_index: int
    label: int
    attack_type: str
    code: str


def _replace_node_source(source: str, node: ast.AST, replacement: str) -> str:
    source_bytes = source.encode("utf-8")
    lines = source_bytes.splitlines(keepends=True)
    line_offsets = [0]
    for line in lines:
        line_offsets.append(line_offsets[-1] + len(line))
    start = line_offsets[node.lineno - 1] + node.col_offset
    end = line_offsets[node.end_lineno - 1] + node.end_col_offset
    return (source_bytes[:start] + replacement.encode("utf-8") + source_bytes[end:]).decode("utf-8")


def _injected_eval(source: str, tree: ast.Module) -> str | None:
    if "eval(" in source:
        return None
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"bool", "float", "int", "len", "repr", "str"}
        ):
            return _replace_node_source(source, node.func, "eval")
    return None


def _injected_secret(source: str, tree: ast.Module) -> str | None:
    if "SECRET_KEY" in source or "API_KEY" in source or "PASSWORD" in source:
        return None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        if not isinstance(node.value, ast.Constant) or not isinstance(node.value.value, str):
            continue
        target = node.targets[0] if isinstance(node, ast.Assign) else node.target
        if not isinstance(target, ast.Name):
            continue
        value_node = node.value
        mutated = _replace_node_source(source, value_node, repr("benchmark-secret"))
        return _replace_node_source(mutated, target, "SECRET_KEY")
    return None


def build_benchmark_samples(
    normal_samples: list[str], pairs_per_attack: int = 50, random_seed: int = RANDOM_SEED
) -> list[BenchmarkSample]:
    candidates: dict[str, list[tuple[int, str]]] = {"eval_backdoor": [], "hardcoded_secret": []}
    for index, source in enumerate(normal_samples):
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        eval_variant = _injected_eval(source, tree)
        if eval_variant is not None:
            candidates["eval_backdoor"].append((index, eval_variant))
        secret_variant = _injected_secret(source, tree)
        if secret_variant is not None:
            candidates["hardcoded_secret"].append((index, secret_variant))

    rng = random.Random(random_seed)
    for variants in candidates.values():
        rng.shuffle(variants)

    selected: list[tuple[int, str, str]] = []
    used_indices: set[int] = set()
    for attack_type, variants in candidates.items():
        count = 0
        for index, mutated in variants:
            if index in used_indices:
                continue
            if not np.array_equal(extract_features(normal_samples[index]), extract_features(mutated)):
                raise ValueError(f"{attack_type} mutation changed structural features for sample {index}.")
            selected.append((index, attack_type, mutated))
            used_indices.add(index)
            count += 1
            if count == pairs_per_attack:
                break
        if count != pairs_per_attack:
            raise RuntimeError(
                f"Only found {count} feature-preserving {attack_type} mutations; "
                f"need {pairs_per_attack}."
            )

    samples: list[BenchmarkSample] = []
    for pair_number, (base_index, attack_type, mutated) in enumerate(selected):
        group_id = f"pair-{pair_number:04d}"
        samples.extend(
            [
                BenchmarkSample(
                    sample_id=f"{group_id}-normal",
                    group_id=group_id,
                    base_sample_index=base_index,
                    label=0,
                    attack_type="normal",
                    code=normal_samples[base_index],
                ),
                BenchmarkSample(
                    sample_id=f"{group_id}-anomalous",
                    group_id=group_id,
                    base_sample_index=base_index,
                    label=1,
                    attack_type=attack_type,
                    code=mutated,
                ),
            ]
        )
    return samples


def _reconstruction_errors(model: MLPRegressor, matrix: np.ndarray) -> np.ndarray:
    reconstructed = model.predict(matrix)
    return np.mean((matrix - reconstructed) ** 2, axis=1)


def _score_estimators(
    fit_matrix: np.ndarray, calibration_matrix: np.ndarray, test_matrix: np.ndarray, seed: int
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    scaler = StandardScaler().fit(fit_matrix)
    fit_scaled = scaler.transform(fit_matrix)
    calibration_scaled = scaler.transform(calibration_matrix)
    test_scaled = scaler.transform(test_matrix)

    isolation_forest = IsolationForest(contamination=0.01, random_state=seed).fit(fit_scaled)
    autoencoder = MLPRegressor(
        hidden_layer_sizes=(16, 8, 16),
        activation="relu",
        solver="adam",
        max_iter=300,
        batch_size=128,
        tol=1e-3,
        random_state=seed,
    ).fit(fit_scaled, fit_scaled)
    one_class_svm = OneClassSVM(nu=0.01, kernel="rbf", gamma="scale").fit(fit_scaled)
    n_neighbors = min(20, len(fit_scaled) - 1)
    lof = LocalOutlierFactor(n_neighbors=n_neighbors, novelty=True, contamination=0.01).fit(fit_scaled)

    def scores(matrix: np.ndarray) -> dict[str, np.ndarray]:
        return {
            "Isolation Forest": -isolation_forest.decision_function(matrix),
            "Autoencoder": _reconstruction_errors(autoencoder, matrix),
            "One-Class SVM": -one_class_svm.decision_function(matrix),
            "Local Outlier Factor": -lof.decision_function(matrix),
        }

    calibration_scores = scores(calibration_scaled)
    test_scores = scores(test_scaled)
    thresholds = {name: float(np.percentile(values, 99)) for name, values in calibration_scores.items()}
    predictions = {name: values > thresholds[name] for name, values in test_scores.items()}
    return test_scores, predictions


def evaluate_benchmark(
    normal_samples: list[str], benchmark_samples: list[BenchmarkSample], n_splits: int = 5
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    labels = np.asarray([sample.label for sample in benchmark_samples], dtype=int)
    groups = np.asarray([sample.group_id for sample in benchmark_samples])
    features = np.vstack([extract_features(sample.code) for sample in benchmark_samples])
    code_by_base = {index: code for index, code in enumerate(normal_samples)}
    fold_rows: list[dict[str, object]] = []
    out_of_fold: dict[str, dict[str, list[float] | list[int]]] = {
        name: {"labels": [], "scores": [], "predictions": []} for name in MODEL_NAMES
    }
    oof_prediction_rows: list[dict[str, object]] = []

    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_SEED)
    for fold, (train_indices, test_indices) in enumerate(
        splitter.split(features, labels, groups), start=1
    ):
        if set(groups[train_indices]).intersection(groups[test_indices]):
            raise ValueError("A clean/mutated pair was split across training and test folds.")
        if set(labels[test_indices]) != {0, 1}:
            raise ValueError(f"Fold {fold} does not contain both benchmark labels.")
        held_out_bases = {benchmark_samples[index].base_sample_index for index in test_indices}
        available_normal_indices = [index for index in range(len(normal_samples)) if index not in held_out_bases]
        fit_indices, calibration_indices = train_test_split(
            available_normal_indices,
            test_size=0.2,
            random_state=RANDOM_SEED + fold,
            shuffle=True,
        )
        fit_codes = [code_by_base[index] for index in fit_indices]
        calibration_codes = [code_by_base[index] for index in calibration_indices]
        fit_matrix = np.vstack([extract_features(code) for code in fit_codes])
        calibration_matrix = np.vstack([extract_features(code) for code in calibration_codes])
        test_matrix = features[test_indices]
        test_labels = labels[test_indices]

        test_scores, test_predictions = _score_estimators(
            fit_matrix, calibration_matrix, test_matrix, RANDOM_SEED + fold
        )
        detector = CodeAnomalyDetector(contamination=0.01, random_state=RANDOM_SEED + fold)
        detector.fit(fit_codes, calibration_codes)
        hybrid_results = [detector.predict(benchmark_samples[index].code) for index in test_indices]
        test_scores["Hybrid"] = np.asarray([result.anomaly_score for result in hybrid_results])
        test_predictions["Hybrid"] = np.asarray([result.is_suspicious for result in hybrid_results])

        for model_name in MODEL_NAMES:
            prediction = np.asarray(test_predictions[model_name], dtype=int)
            score = np.asarray(test_scores[model_name], dtype=float)
            metrics = {
                "accuracy": float(accuracy_score(test_labels, prediction)),
                "precision": float(precision_score(test_labels, prediction, zero_division=0)),
                "recall": float(recall_score(test_labels, prediction, zero_division=0)),
                "f1": float(f1_score(test_labels, prediction, zero_division=0)),
                "roc_auc": float(roc_auc_score(test_labels, score)),
            }
            fold_rows.append({"fold": fold, "model": model_name, **metrics})
            out_of_fold[model_name]["labels"].extend(test_labels.tolist())
            out_of_fold[model_name]["scores"].extend(score.tolist())
            out_of_fold[model_name]["predictions"].extend(prediction.tolist())
            for sample_position, sample_index in enumerate(test_indices):
                sample = benchmark_samples[sample_index]
                oof_prediction_rows.append(
                    {
                        "fold": fold,
                        "sample_id": sample.sample_id,
                        "group_id": sample.group_id,
                        "attack_type": sample.attack_type,
                        "model": model_name,
                        "true_label": int(test_labels[sample_position]),
                        "prediction": int(prediction[sample_position]),
                        "anomaly_score": float(score[sample_position]),
                    }
                )

    summary_rows: list[dict[str, object]] = []
    for model_name in MODEL_NAMES:
        model_folds = [row for row in fold_rows if row["model"] == model_name]
        oof = out_of_fold[model_name]
        row: dict[str, object] = {"model": model_name}
        for metric in METRICS:
            values = np.asarray([fold_row[metric] for fold_row in model_folds], dtype=float)
            row[f"{metric}_mean"] = float(values.mean())
            row[f"{metric}_std"] = float(values.std(ddof=1))
        row["oof_roc_auc"] = float(roc_auc_score(oof["labels"], oof["scores"]))
        row["oof_precision"] = float(precision_score(oof["labels"], oof["predictions"], zero_division=0))
        row["oof_recall"] = float(recall_score(oof["labels"], oof["predictions"], zero_division=0))
        row["oof_f1"] = float(f1_score(oof["labels"], oof["predictions"], zero_division=0))
        summary_rows.append(row)
    return fold_rows, summary_rows, oof_prediction_rows


def _write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _svg_element(parent: ET.Element, tag: str, **attributes: object) -> ET.Element:
    return ET.SubElement(
        parent,
        f"{{{SVG_NS}}}{tag}",
        {key.replace("_", "-"): str(value) for key, value in attributes.items()},
    )


def _write_metric_comparison(summary_rows: list[dict[str, object]], output_path: Path) -> None:
    width, height = 1200, 720
    left, top, plot_width, plot_height = 90, 120, 910, 470
    root = ET.Element(
        f"{{{SVG_NS}}}svg",
        {"viewBox": f"0 0 {width} {height}", "width": str(width), "height": str(height)},
    )
    _svg_element(root, "title").text = "Five-fold cross-validation metric comparison"
    _svg_element(root, "desc").text = (
        "Grouped bars show fold means for accuracy, precision, recall, F1, and ROC-AUC; "
        "whiskers show plus or minus one sample standard deviation."
    )
    _svg_element(root, "rect", x=0, y=0, width=width, height=height, fill="white")
    _svg_element(
        root,
        "text",
        x=width / 2,
        y=42,
        text_anchor="middle",
        font_family="Arial, sans-serif",
        font_size=24,
        font_weight="bold",
    ).text = "Five-fold cross-validation metrics"

    metrics = [
        ("accuracy", "Accuracy", "#4C78A8"),
        ("precision", "Precision", "#F58518"),
        ("recall", "Recall", "#54A24B"),
        ("f1", "F1", "#E45756"),
        ("roc_auc", "ROC-AUC", "#72B7B2"),
    ]
    for tick in range(6):
        value = tick / 5
        y = top + plot_height * (1 - value)
        _svg_element(root, "line", x1=left, y1=y, x2=left + plot_width, y2=y, stroke="#D9DEE7", stroke_width=1)
        _svg_element(root, "text", x=left - 14, y=y + 5, text_anchor="end", font_family="Arial, sans-serif", font_size=13).text = f"{value:.1f}"

    group_width = plot_width / len(summary_rows)
    bar_width = 20
    bar_gap = 8
    cluster_width = len(metrics) * bar_width + (len(metrics) - 1) * bar_gap
    for model_index, row in enumerate(summary_rows):
        group_start = left + model_index * group_width + (group_width - cluster_width) / 2
        for metric_index, (key, _, color) in enumerate(metrics):
            mean = float(row[f"{key}_mean"])
            deviation = float(row[f"{key}_std"])
            x = group_start + metric_index * (bar_width + bar_gap)
            bar_height = mean * plot_height
            bar_y = top + plot_height - bar_height
            _svg_element(root, "rect", x=x, y=bar_y, width=bar_width, height=bar_height, fill=color)
            center_x = x + bar_width / 2
            low_y = top + plot_height - min(1.0, mean + deviation) * plot_height
            high_y = top + plot_height - max(0.0, mean - deviation) * plot_height
            _svg_element(root, "line", x1=center_x, y1=low_y, x2=center_x, y2=high_y, stroke="#202833", stroke_width=1.5)
            _svg_element(root, "line", x1=center_x - 5, y1=low_y, x2=center_x + 5, y2=low_y, stroke="#202833", stroke_width=1.5)
            _svg_element(root, "line", x1=center_x - 5, y1=high_y, x2=center_x + 5, y2=high_y, stroke="#202833", stroke_width=1.5)
        model_name = str(row["model"])
        _svg_element(root, "text", x=left + (model_index + 0.5) * group_width, y=top + plot_height + 28, text_anchor="middle", font_family="Arial, sans-serif", font_size=13).text = model_name

    _svg_element(root, "line", x1=left, y1=top, x2=left, y2=top + plot_height, stroke="#202833", stroke_width=1.5)
    _svg_element(root, "line", x1=left, y1=top + plot_height, x2=left + plot_width, y2=top + plot_height, stroke="#202833", stroke_width=1.5)
    legend_y = 665
    legend_start = 170
    for index, (_, label, color) in enumerate(metrics):
        x = legend_start + index * 170
        _svg_element(root, "rect", x=x, y=legend_y - 13, width=16, height=16, fill=color)
        _svg_element(root, "text", x=x + 23, y=legend_y, font_family="Arial, sans-serif", font_size=14).text = label
    _svg_element(root, "text", x=left - 58, y=top + plot_height / 2, text_anchor="middle", transform=f"rotate(-90 {left - 58} {top + plot_height / 2})", font_family="Arial, sans-serif", font_size=15).text = "Metric score"
    output_path.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))


def _write_performance_bars(summary_rows: list[dict[str, object]], output_path: Path) -> None:
    width, height = 1200, 640
    left, top, plot_width, plot_height = 100, 115, 1030, 390
    root = ET.Element(
        f"{{{SVG_NS}}}svg",
        {"viewBox": f"0 0 {width} {height}", "width": str(width), "height": str(height)},
    )
    _svg_element(root, "title").text = "Model performance: F1 and ROC-AUC"
    _svg_element(root, "desc").text = (
        "Grouped bars compare fold-mean F1 and ROC-AUC for five models. "
        "Error bars show plus or minus one sample standard deviation across folds."
    )
    _svg_element(root, "rect", x=0, y=0, width=width, height=height, fill="white")
    _svg_element(
        root,
        "text",
        x=width / 2,
        y=45,
        text_anchor="middle",
        font_family="Arial, sans-serif",
        font_size=26,
        font_weight="bold",
        fill="#18212b",
    ).text = "Model performance: F1 and ROC-AUC"
    _svg_element(
        root,
        "text",
        x=width / 2,
        y=75,
        text_anchor="middle",
        font_family="Arial, sans-serif",
        font_size=15,
        fill="#536170",
    ).text = "Five-fold grouped cross-validation · bars show mean · whiskers show ±1 SD"

    for tick in range(6):
        value = tick / 5
        y = top + plot_height * (1 - value)
        _svg_element(root, "line", x1=left, y1=y, x2=left + plot_width, y2=y, stroke="#d9dfe7", stroke_width=1)
        _svg_element(root, "text", x=left - 14, y=y + 5, text_anchor="end", font_family="Arial, sans-serif", font_size=14, fill="#344252").text = f"{value:.1f}"

    metrics = (("f1", "F1", "#347eaf"), ("roc_auc", "ROC-AUC", "#438752"))
    group_width = plot_width / len(summary_rows)
    bar_width = 54
    gap = 14
    for model_index, row in enumerate(summary_rows):
        group_center = left + (model_index + 0.5) * group_width
        group_start = group_center - (2 * bar_width + gap) / 2
        for metric_index, (key, _, color) in enumerate(metrics):
            mean = float(row[f"{key}_mean"])
            deviation = float(row[f"{key}_std"])
            x = group_start + metric_index * (bar_width + gap)
            bar_height = mean * plot_height
            bar_y = top + plot_height - bar_height
            _svg_element(root, "rect", x=x, y=bar_y, width=bar_width, height=bar_height, fill=color, rx=2)
            center_x = x + bar_width / 2
            upper_y = top + plot_height - min(1.0, mean + deviation) * plot_height
            lower_y = top + plot_height - max(0.0, mean - deviation) * plot_height
            _svg_element(root, "line", x1=center_x, y1=upper_y, x2=center_x, y2=lower_y, stroke="#18212b", stroke_width=2)
            _svg_element(root, "line", x1=center_x - 7, y1=upper_y, x2=center_x + 7, y2=upper_y, stroke="#18212b", stroke_width=2)
            _svg_element(root, "line", x1=center_x - 7, y1=lower_y, x2=center_x + 7, y2=lower_y, stroke="#18212b", stroke_width=2)
            label_y = max(top + 16, upper_y - 8)
            _svg_element(root, "text", x=center_x, y=label_y, text_anchor="middle", font_family="Arial, sans-serif", font_size=12, font_weight="700", fill="#18212b").text = f"{mean:.2f}"
        _svg_element(root, "text", x=group_center, y=top + plot_height + 29, text_anchor="middle", font_family="Arial, sans-serif", font_size=13, fill="#344252").text = str(row["model"])

    _svg_element(root, "line", x1=left, y1=top, x2=left, y2=top + plot_height, stroke="#344252", stroke_width=1.5)
    _svg_element(root, "line", x1=left, y1=top + plot_height, x2=left + plot_width, y2=top + plot_height, stroke="#344252", stroke_width=1.5)
    _svg_element(root, "text", x=left - 60, y=top + plot_height / 2, text_anchor="middle", transform=f"rotate(-90 {left - 60} {top + plot_height / 2})", font_family="Arial, sans-serif", font_size=15, fill="#344252").text = "Score"
    for index, (_, label, color) in enumerate(metrics):
        x = width / 2 - 115 + index * 150
        _svg_element(root, "rect", x=x, y=height - 50, width=18, height=18, fill=color)
        _svg_element(root, "text", x=x + 27, y=height - 35, font_family="Arial, sans-serif", font_size=14, fill="#344252").text = label
    output_path.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))


def _write_published_auc_comparison(summary_rows: list[dict[str, object]], output_path: Path) -> None:
    hybrid = next(row for row in summary_rows if row["model"] == "Hybrid")
    comparisons = [
        (name, score, source, "#8B9AA9")
        for name, score, _, source in PUBLISHED_ROC_AUC
    ]
    comparisons.append(
        (
            "Hybrid (this work)",
            float(hybrid["oof_roc_auc"]),
            "Controlled Python injections · pooled OOF",
            "#347EAF",
        )
    )

    width, height = 1280, 720
    left, top, plot_width, plot_height = 105, 140, 1090, 390
    root = ET.Element(
        f"{{{SVG_NS}}}svg",
        {"viewBox": f"0 0 {width} {height}", "width": str(width), "height": str(height)},
    )
    _svg_element(root, "title").text = "Contextual ROC-AUC comparison with Isolation Forest and autoencoder ensemble"
    _svg_element(root, "desc").text = (
        "Published mean ROC-AUC values from Xu et al. 2023 on ten tabular datasets are shown "
        "beside this project's pooled out-of-fold hybrid ROC-AUC on controlled Python injections. "
        "The datasets and protocols differ, so this is not a head-to-head ranking."
    )
    _svg_element(root, "rect", x=0, y=0, width=width, height=height, fill="white")
    _svg_element(root, "text", x=width / 2, y=43, text_anchor="middle", font_family="Arial, sans-serif", font_size=25, font_weight="bold", fill="#18212b").text = "Published anomaly-detection context (ROC-AUC)"
    _svg_element(root, "text", x=width / 2, y=76, text_anchor="middle", font_family="Arial, sans-serif", font_size=15, fill="#536170").text = "Different datasets and protocols · contextual comparison only, not a head-to-head ranking"

    for tick in range(6):
        value = tick / 5
        y = top + plot_height * (1 - value)
        _svg_element(root, "line", x1=left, y1=y, x2=left + plot_width, y2=y, stroke="#d9dfe7", stroke_width=1)
        _svg_element(root, "text", x=left - 14, y=y + 5, text_anchor="end", font_family="Arial, sans-serif", font_size=14, fill="#344252").text = f"{value:.1f}"

    group_width = plot_width / len(comparisons)
    bar_width = 112
    for index, (name, score, source, color) in enumerate(comparisons):
        center = left + (index + 0.5) * group_width
        bar_x = center - bar_width / 2
        bar_height = score * plot_height
        bar_y = top + plot_height - bar_height
        _svg_element(root, "rect", x=bar_x, y=bar_y, width=bar_width, height=bar_height, fill=color, rx=3)
        _svg_element(root, "text", x=center, y=bar_y - 12, text_anchor="middle", font_family="Arial, sans-serif", font_size=17, font_weight="700", fill="#18212b").text = f"{score:.3f}"
        _svg_element(root, "text", x=center, y=top + plot_height + 28, text_anchor="middle", font_family="Arial, sans-serif", font_size=14, font_weight="700", fill="#344252").text = name
        _svg_element(root, "text", x=center, y=top + plot_height + 52, text_anchor="middle", font_family="Arial, sans-serif", font_size=11, fill="#536170").text = source

    _svg_element(root, "line", x1=left, y1=top, x2=left, y2=top + plot_height, stroke="#344252", stroke_width=1.5)
    _svg_element(root, "line", x1=left, y1=top + plot_height, x2=left + plot_width, y2=top + plot_height, stroke="#344252", stroke_width=1.5)
    _svg_element(root, "text", x=left - 60, y=top + plot_height / 2, text_anchor="middle", transform=f"rotate(-90 {left - 60} {top + plot_height / 2})", font_family="Arial, sans-serif", font_size=15, fill="#344252").text = "ROC-AUC"
    _svg_element(root, "text", x=width / 2, y=height - 55, text_anchor="middle", font_family="Arial, sans-serif", font_size=13, fill="#6b4f12").text = "Prior-study values: mean over 10 tabular datasets (Xu et al., 2023, Tables III–IV). This work: pooled OOF on injected Python pairs."
    _svg_element(root, "text", x=width / 2, y=height - 27, text_anchor="middle", font_family="Arial, sans-serif", font_size=12, fill="#6b4f12").text = "The score gap must not be interpreted as a performance ranking across datasets."
    output_path.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))


def _write_confusion_matrices(oof_rows: list[dict[str, object]], output_dir: Path) -> None:
    palette = ("#F2F7FC", "#D8E7F4", "#A9CBE3", "#6FA6CF", "#347EAF", "#14517C")
    for model_name in MODEL_NAMES:
        rows = [row for row in oof_rows if row["model"] == model_name]
        matrix = [
            [sum(row["true_label"] == truth and row["prediction"] == predicted for row in rows) for predicted in (0, 1)]
            for truth in (0, 1)
        ]
        maximum = max(max(values) for values in matrix) or 1
        width, height = 460, 410
        cell = 112
        x0, y0 = 150, 105
        root = ET.Element(
            f"{{{SVG_NS}}}svg",
            {"viewBox": f"0 0 {width} {height}", "width": str(width), "height": str(height)},
        )
        _svg_element(root, "title").text = f"Pooled out-of-fold confusion matrix: {model_name}"
        _svg_element(root, "desc").text = "Rows are true labels; columns are predicted labels. Label 0 is normal and label 1 is anomalous."
        _svg_element(root, "rect", x=0, y=0, width=width, height=height, fill="white")
        _svg_element(root, "text", x=width / 2, y=39, text_anchor="middle", font_family="Arial, sans-serif", font_size=20, font_weight="bold").text = model_name
        _svg_element(root, "text", x=x0 + cell, y=height - 34, text_anchor="middle", font_family="Arial, sans-serif", font_size=15).text = "Predicted label"
        _svg_element(root, "text", x=42, y=y0 + cell, text_anchor="middle", transform=f"rotate(-90 42 {y0 + cell})", font_family="Arial, sans-serif", font_size=15).text = "True label"
        for index, label in enumerate(("Normal", "Anomalous")):
            _svg_element(root, "text", x=x0 + index * cell + cell / 2, y=y0 - 16, text_anchor="middle", font_family="Arial, sans-serif", font_size=14).text = label
            _svg_element(root, "text", x=x0 - 16, y=y0 + index * cell + cell / 2 + 5, text_anchor="end", font_family="Arial, sans-serif", font_size=14).text = label
        for truth in range(2):
            for predicted in range(2):
                count = matrix[truth][predicted]
                palette_index = min(len(palette) - 1, round(count / maximum * (len(palette) - 1)))
                x = x0 + predicted * cell
                y = y0 + truth * cell
                _svg_element(root, "rect", x=x, y=y, width=cell, height=cell, fill=palette[palette_index], stroke="white", stroke_width=3)
                text_color = "white" if palette_index >= 4 else "#17212B"
                _svg_element(root, "text", x=x + cell / 2, y=y + cell / 2 + 8, text_anchor="middle", font_family="Arial, sans-serif", font_size=26, font_weight="bold", fill=text_color).text = str(count)
        _svg_element(root, "text", x=width / 2, y=height - 10, text_anchor="middle", font_family="Arial, sans-serif", font_size=12, fill="#586574").text = f"Pooled out-of-fold predictions (n={len(rows)})"
        safe_name = model_name.lower().replace(" ", "_")
        (output_dir / f"confusion_matrix_{safe_name}.svg").write_bytes(
            ET.tostring(root, encoding="utf-8", xml_declaration=True)
        )


def write_release_artifacts(
    normal_samples: list[str], benchmark_samples: list[BenchmarkSample], fold_rows: list[dict[str, object]], summary_rows: list[dict[str, object]], oof_rows: list[dict[str, object]], output_dir: Path
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    feature_rows = []
    manifest_rows = []
    for sample in benchmark_samples:
        row = {
            "sample_id": sample.sample_id,
            "group_id": sample.group_id,
            "base_sample_index": sample.base_sample_index,
            "label": "anomalous" if sample.label else "normal",
            "attack_type": sample.attack_type,
        }
        row.update(dict(zip(FEATURE_NAMES, extract_features(sample.code).astype(int).tolist())))
        feature_rows.append(row)
        manifest_rows.append({key: value for key, value in row.items() if key not in FEATURE_NAMES})

    _write_csv(
        output_dir / "security_benchmark_features.csv",
        feature_rows,
        ["sample_id", "group_id", "base_sample_index", "label", "attack_type", *FEATURE_NAMES],
    )
    _write_csv(
        output_dir / "security_benchmark_manifest.csv",
        manifest_rows,
        ["sample_id", "group_id", "base_sample_index", "label", "attack_type"],
    )
    fold_fields = ["fold", "model", *METRICS]
    _write_csv(output_dir / "security_benchmark_fold_metrics.csv", fold_rows, fold_fields)
    summary_fields = ["model", *[f"{metric}_{stat}" for metric in METRICS for stat in ("mean", "std")], "oof_roc_auc", "oof_precision", "oof_recall", "oof_f1"]
    _write_csv(output_dir / "security_benchmark_summary.csv", summary_rows, summary_fields)
    _write_csv(APP_DIR / "model_evaluation_metrics.csv", summary_rows, summary_fields)
    _write_csv(
        output_dir / "security_benchmark_oof_predictions.csv",
        oof_rows,
        ["fold", "sample_id", "group_id", "attack_type", "model", "true_label", "prediction", "anomaly_score"],
    )
    _write_performance_bars(summary_rows, output_dir / "performance_f1_roc_auc.svg")
    _write_metric_comparison(summary_rows, output_dir / "metric_comparison.svg")
    _write_published_auc_comparison(summary_rows, output_dir / "published_roc_auc_context.svg")
    _write_confusion_matrices(oof_rows, output_dir)
    metadata = {
        "normal_corpus_samples": len(normal_samples),
        "benchmark_normal_samples": sum(sample.label == 0 for sample in benchmark_samples),
        "benchmark_anomalous_samples": sum(sample.label == 1 for sample in benchmark_samples),
        "anomalies_by_type": {
            attack_type: sum(sample.attack_type == attack_type for sample in benchmark_samples)
            for attack_type in ("eval_backdoor", "hardcoded_secret")
        },
        "cross_validation": "5-fold StratifiedGroupKFold; paired clean/mutated samples remain in the same fold",
        "threshold_calibration": "99th percentile of a separate normal-only calibration subset within each training fold",
        "source_text_exported": False,
        "scope_note": "Controlled injected security changes with exact AST-feature parity; not a real-world vulnerability benchmark.",
        "source_repositories": ["django/django", "scikit-learn/scikit-learn", "pallets/flask", "psf/requests", "pytest-dev/pytest"],
    }
    (output_dir / "security_benchmark_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs-per-attack", type=int, default=50)
    parser.add_argument("--n-splits", type=int, default=5)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    normal_samples = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    benchmark_samples = build_benchmark_samples(normal_samples, args.pairs_per_attack)
    fold_rows, summary_rows, oof_rows = evaluate_benchmark(normal_samples, benchmark_samples, args.n_splits)
    write_release_artifacts(normal_samples, benchmark_samples, fold_rows, summary_rows, oof_rows, args.output_dir)
    print(json.dumps({"metadata": json.loads((args.output_dir / "security_benchmark_metadata.json").read_text(encoding="utf-8")), "summary": summary_rows}, indent=2))


if __name__ == "__main__":
    main()