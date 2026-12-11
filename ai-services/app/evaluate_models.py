from __future__ import annotations

"""Legacy five-example score helpers; the command entry point runs the benchmark."""

import csv
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.anomaly_detection.engine import CodeAnomalyDetector, extract_features

OUTPUT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR.mkdir(exist_ok=True)
LABELS_FILE = OUTPUT_DIR / "ground_truth_labels.csv"

normal_samples = [
    "def add(a, b):\n    return a + b\n",
    "def multiply(x, y):\n    return x * y\n",
    "def divide(x, y):\n    return x / y if y != 0 else None\n",
    "def subtract(a, b):\n    return a - b\n",
    "def square(x):\n    return x * x\n",
    (
        "def total(values):\n"
        "    total = 0\n"
        "    for value in values:\n"
        "        total += value\n"
        "    return total\n"
    ),
    (
        "def max_value(values):\n"
        "    best = values[0]\n"
        "    for value in values:\n"
        "        if value > best:\n"
        "            best = value\n"
        "    return best\n"
    ),
    (
        "def classify(value):\n"
        "    if value > 0:\n"
        "        return 'positive'\n"
        "    if value < 0:\n"
        "        return 'negative'\n"
        "    return 'zero'\n"
    ),
    (
        "def safe_get(items, index):\n"
        "    try:\n"
        "        return items[index]\n"
        "    except IndexError:\n"
        "        return None\n"
    ),
    (
        "def count_even(values):\n"
        "    count = 0\n"
        "    for value in values:\n"
        "        if value % 2 == 0:\n"
        "            count += 1\n"
        "    return count\n"
    ),
    (
        "def flatten(rows):\n"
        "    out = []\n"
        "    for row in rows:\n"
        "        for item in row:\n"
        "            out.append(item)\n"
        "    return out\n"
    ),
    (
        "def find_first(values, target):\n"
        "    for value in values:\n"
        "        if value == target:\n"
        "            return value\n"
        "    return None\n"
    ),
    (
        "def normalize(values):\n"
        "    total = sum(values)\n"
        "    if total == 0:\n"
        "        return []\n"
        "    return [value / total for value in values]\n"
    ),
    (
        "def parse_flag(text):\n"
        "    if text == 'yes':\n"
        "        return True\n"
        "    if text == 'no':\n"
        "        return False\n"
        "    raise ValueError(text)\n"
    ),
    (
        "def summarize(matrix):\n"
        "    total = 0\n"
        "    count = 0\n"
        "    for row in matrix:\n"
        "        for item in row:\n"
        "            total += item\n"
        "            count += 1\n"
        "    if count == 0:\n"
        "        return 0\n"
        "    return total / count\n"
    ),
    (
        "def lookup(data, key):\n"
        "    try:\n"
        "        value = data[key]\n"
        "    except KeyError:\n"
        "        return None\n"
        "    if value == '':\n"
        "        return None\n"
        "    return value\n"
    ),
]

modified_samples = [
    (
        "Logging change",
        "def add(a, b):\n"
        "    print('adding', a, b)\n"
        "    return a + b\n",
    ),
    (
        "Extra validation",
        "def divide(x, y):\n"
        "    if y == 0:\n"
        "        return None\n"
        "    if x is None:\n"
        "        return None\n"
        "    return x / y\n",
    ),
    (
        "Positive loop filter",
        "def total(values):\n"
        "    result = 0\n"
        "    for value in values:\n"
        "        if value > 0:\n"
        "            result += value\n"
        "    return result\n",
    ),
    (
        "Nested loop change",
        "def matrix_sum(matrix):\n"
        "    total = 0\n"
        "    for row in matrix:\n"
        "        for item in row:\n"
        "            if item > 0:\n"
        "                total += item\n"
        "    return total\n",
    ),
    (
        "Exception branch change",
        "def load_item(items, index):\n"
        "    try:\n"
        "        item = items[index]\n"
        "        if item is None:\n"
        "            return 'missing'\n"
        "        return item\n"
        "    except IndexError:\n"
        "        return None\n",
    ),
]

MODEL_NAMES = ["Isolation Forest", "Autoencoder", "Hybrid"]


def load_ground_truth_labels() -> dict[str, str]:
    if not LABELS_FILE.exists():
        return {}

    labels: dict[str, str] = {}
    with LABELS_FILE.open("r", encoding="utf-8", newline="") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            sample = row.get("sample")
            label = row.get("label")
            if sample is None or label is None:
                continue
            label = label.strip().lower()
            if not label:
                continue
            labels[sample.strip()] = label
    return labels


def evaluate_models() -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, str]]:
    detector = CodeAnomalyDetector().fit(normal_samples)
    sample_scores: list[dict[str, object]] = []

    total_iso_time = 0.0
    total_auto_time = 0.0
    total_hybrid_time = 0.0

    iso_scores = []
    auto_scores = []
    hybrid_scores = []
    iso_preds = []
    auto_preds = []
    hybrid_preds = []

    for description, code in modified_samples:
        raw_features = extract_features(code)
        scaled = detector.scaler.transform([raw_features])

        start = time.perf_counter()
        iso_raw = float(-detector.isolation_forest.decision_function(scaled)[0])
        iso_time = time.perf_counter() - start
        iso_norm = detector._normalize(iso_raw, detector._iso_min, detector._iso_max)
        iso_label = "suspicious" if iso_raw > detector._iso_threshold else "normal"

        start = time.perf_counter()
        reconstructed = detector.autoencoder.predict(scaled)[0]
        auto_time = time.perf_counter() - start
        auto_error = float(np.mean((scaled[0] - reconstructed) ** 2))
        auto_norm = detector._normalize(auto_error, detector._recon_min, detector._recon_max)
        auto_label = "suspicious" if auto_error > detector._recon_threshold else "normal"

        start = time.perf_counter()
        result = detector.predict(code)
        hybrid_time = time.perf_counter() - start

        total_iso_time += iso_time
        total_auto_time += auto_time
        total_hybrid_time += hybrid_time

        iso_scores.append(iso_norm * 100.0)
        auto_scores.append(auto_norm * 100.0)
        hybrid_scores.append(result.scores["hybrid_score"] * 100.0)
        iso_preds.append(iso_label)
        auto_preds.append(auto_label)
        hybrid_preds.append(result.label)

        sample_scores.append(
            {
                "description": description,
                "iso_score": iso_norm * 100.0,
                "auto_score": auto_norm * 100.0,
                "hybrid_score": result.scores["hybrid_score"] * 100.0,
                "iso_label": iso_label,
                "auto_label": auto_label,
                "hybrid_label": result.label,
                "iso_raw": iso_raw,
                "auto_error": auto_error,
                "iso_time": iso_time,
                "auto_time": auto_time,
                "hybrid_time": hybrid_time,
            }
        )

    ground_truth = load_ground_truth_labels()
    return [
        {
            "model": "Isolation Forest",
            "scores": iso_scores,
            "predictions": iso_preds,
            "avg_time": total_iso_time / len(modified_samples),
            "total_time": total_iso_time,
            "threshold": detector._iso_threshold,
            "normal_count": iso_preds.count("normal"),
            "anomalous_count": iso_preds.count("suspicious"),
        },
        {
            "model": "Autoencoder",
            "scores": auto_scores,
            "predictions": auto_preds,
            "avg_time": total_auto_time / len(modified_samples),
            "total_time": total_auto_time,
            "threshold": detector._recon_threshold,
            "normal_count": auto_preds.count("normal"),
            "anomalous_count": auto_preds.count("suspicious"),
        },
        {
            "model": "Hybrid",
            "scores": hybrid_scores,
            "predictions": hybrid_preds,
            "avg_time": total_hybrid_time / len(modified_samples),
            "total_time": total_hybrid_time,
            "threshold": None,
            "normal_count": hybrid_preds.count("normal"),
            "anomalous_count": hybrid_preds.count("suspicious"),
        },
    ], sample_scores, ground_truth


def summarize_model(stats: dict[str, object], ground_truth: dict[str, str], sample_scores: list[dict[str, object]]) -> dict[str, object]:
    scores = np.array(stats["scores"], dtype=float)
    summary = {
        "model": stats["model"],
        "total_samples": len(scores),
        "normal_predictions": stats["normal_count"],
        "anomalous_predictions": stats["anomalous_count"],
        "accuracy": None,
        "precision": None,
        "recall": None,
        "f1_score": None,
        "avg_score": float(np.mean(scores)),
        "min_score": float(np.min(scores)),
        "max_score": float(np.max(scores)),
        "std_score": float(np.std(scores, ddof=0)),
        "avg_time_s": float(stats["avg_time"]),
        "total_time_s": float(stats["total_time"]),
    }
    if ground_truth and len(ground_truth) == len(sample_scores):
        y_true = []
        y_pred = []
        for i, sample in enumerate(sample_scores, start=1):
            sample_name = f"Sample {i}"
            label = ground_truth.get(sample_name)
            if label is None:
                return summary
            y_true.append(label)
            y_pred.append(stats["predictions"][i-1])
        summary["accuracy"] = float(accuracy_score(y_true, y_pred))
        summary["precision"] = float(precision_score(y_true, y_pred, pos_label="suspicious", zero_division=0))
        summary["recall"] = float(recall_score(y_true, y_pred, pos_label="suspicious", zero_division=0))
        summary["f1_score"] = float(f1_score(y_true, y_pred, pos_label="suspicious", zero_division=0))
    return summary


def save_metrics_csv(metrics: list[dict[str, object]], path: Path) -> None:
    fieldnames = [
        "model",
        "total_samples",
        "normal_predictions",
        "anomalous_predictions",
        "accuracy",
        "precision",
        "recall",
        "f1_score",
        "avg_score",
        "min_score",
        "max_score",
        "std_score",
        "avg_time_s",
        "total_time_s",
    ]
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        for row in metrics:
            writer.writerow({
                key: ("N/A" if row[key] is None else row[key]) for key in fieldnames
            })


def plot_evaluation(model_stats: list[dict[str, object]], metrics: list[dict[str, object]], sample_scores: list[dict[str, object]], ground_truth: dict[str, str]) -> None:
    import matplotlib.pyplot as plt

    sample_names = [f"Sample {i+1}" for i in range(len(sample_scores))]
    iso_scores = [row["iso_score"] for row in sample_scores]
    auto_scores = [row["auto_score"] for row in sample_scores]
    hybrid_scores = [row["hybrid_score"] for row in sample_scores]
    avg_scores = [m["avg_score"] for m in metrics]
    avg_times = [m["avg_time_s"] for m in metrics]
    y_true = []
    if ground_truth:
        for i in range(len(sample_scores)):
            sample_name = f"Sample {i+1}"
            if sample_name in ground_truth:
                y_true.append(ground_truth[sample_name])


    plt.figure(figsize=(10, 5), dpi=300)
    plt.plot(sample_names, iso_scores, marker="o", label="Isolation Forest")
    plt.plot(sample_names, auto_scores, marker="s", label="Autoencoder")
    plt.plot(sample_names, hybrid_scores, marker="^", label="Hybrid")
    plt.title("Model Anomaly Score Comparison")
    plt.xlabel("Test Sample")
    plt.ylabel("Anomaly score (%)")
    plt.legend(loc="best")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "score_comparison_line.png")
    plt.close()

    plt.figure(figsize=(8, 5), dpi=300)
    plt.bar(MODEL_NAMES, avg_scores, color=["#4C72B0", "#55A868", "#C44E52"])
    plt.title("Average Detection Score by Model")
    plt.ylabel("Average score (%)")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "average_score_bar.png")
    plt.close()

    plt.figure(figsize=(8, 5), dpi=300)
    plt.bar(MODEL_NAMES, avg_times, color=["#8172B2", "#CCB974", "#64B5CD"])
    plt.title("Average Inference Time per Model")
    plt.ylabel("Average time (seconds)")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "average_time_bar.png")
    plt.close()

    plt.figure(figsize=(8, 5), dpi=300)
    plt.hist(hybrid_scores, bins=min(10, len(hybrid_scores)), color="#4C72B0", edgecolor="black")
    plt.title("Hybrid Anomaly Score Distribution")
    plt.xlabel("Hybrid anomaly score (%)")
    plt.ylabel("Frequency")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "hybrid_score_histogram.png")
    plt.close()

    plt.figure(figsize=(8, 5), dpi=300)
    bp = plt.boxplot([iso_scores, auto_scores, hybrid_scores], patch_artist=True,
                     boxprops=dict(facecolor="#E0E0E0"), medianprops=dict(color="black"))
    plt.xticks([1, 2, 3], MODEL_NAMES)
    plt.title("Anomaly Score Distributions by Model")
    plt.ylabel("Score (%)")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "score_distribution_boxplot.png")
    plt.close()

    if ground_truth and len(y_true) == len(sample_scores):
        labels = ["normal", "suspicious"]
        for stats in model_stats:
            cm = confusion_matrix(y_true, stats["predictions"], labels=labels)
            plt.figure(figsize=(6, 5), dpi=300)
            plt.imshow(cm, cmap="Blues", interpolation="nearest")
            plt.title(f"Confusion Matrix: {stats['model']}")
            plt.xticks([0, 1], labels)
            plt.yticks([0, 1], labels)
            plt.xlabel("Predicted")
            plt.ylabel("Actual")
            for i in range(cm.shape[0]):
                for j in range(cm.shape[1]):
                    plt.text(j, i, cm[i, j], ha="center", va="center", color="black")
            plt.colorbar()
            plt.tight_layout()
            filename = OUTPUT_DIR / f"confusion_matrix_{stats['model'].lower().replace(' ', '_')}.png"
            plt.savefig(filename)
            plt.close()

            counts = [stats["normal_count"], stats["anomalous_count"]]
            plt.figure(figsize=(6, 6), dpi=300)
            plt.pie(counts, labels=["Normal", "Anomalous"], autopct="%.0f%%", colors=["#4C72B0", "#C44E52"], startangle=140)
            plt.title(f"Prediction Distribution: {stats['model']}")
            plt.tight_layout()
            filename = OUTPUT_DIR / f"prediction_distribution_{stats['model'].lower().replace(' ', '_')}.png"
            plt.savefig(filename)
            plt.close()

        prf = np.array([[m["precision"] or 0.0, m["recall"] or 0.0, m["f1_score"] or 0.0] for m in metrics])
        if np.any(prf):
            x = np.arange(len(MODEL_NAMES))
            width = 0.25
            plt.figure(figsize=(10, 5), dpi=300)
            plt.bar(x - width, prf[:, 0], width, label="Precision", color="#4C72B0")
            plt.bar(x, prf[:, 1], width, label="Recall", color="#55A868")
            plt.bar(x + width, prf[:, 2], width, label="F1-score", color="#C44E52")
            plt.xticks(x, MODEL_NAMES)
            plt.ylim(0, 1.0)
            plt.ylabel("Score")
            plt.title("Precision, Recall, and F1-score Comparison")
            plt.legend()
            plt.grid(axis="y", alpha=0.3)
            plt.tight_layout()
            plt.savefig(OUTPUT_DIR / "prf_comparison_bar.png")
            plt.close()


def print_evaluation_summary(metrics: list[dict[str, object]]) -> None:
    print("Evaluation summary using the current implementation and available test samples:\n")
    for row in metrics:
        print(f"{row['model']}: ")
        print(f"  Total samples tested: {row['total_samples']}")
        print(f"  Predicted normal samples: {row['normal_predictions']}")
        print(f"  Predicted anomalous samples: {row['anomalous_predictions']}")
        if row["accuracy"] is None:
            print("  Accuracy: N/A (no ground-truth labels available)")
            print("  Precision: N/A (no ground-truth labels available)")
            print("  Recall: N/A (no ground-truth labels available)")
            print("  F1-score: N/A (no ground-truth labels available)")
        else:
            print(f"  Accuracy: {row['accuracy']:.4f}")
            print(f"  Precision: {row['precision']:.4f}")
            print(f"  Recall: {row['recall']:.4f}")
            print(f"  F1-score: {row['f1_score']:.4f}")
        print(f"  Average anomaly score: {row['avg_score']:.2f}%")
        print(f"  Minimum anomaly score: {row['min_score']:.2f}%")
        print(f"  Maximum anomaly score: {row['max_score']:.2f}%")
        print(f"  Standard deviation of anomaly scores: {row['std_score']:.4f}")
        print(f"  Average execution time per sample: {row['avg_time_s']:.6f} seconds")
        print(f"  Total inference time: {row['total_time_s']:.6f} seconds")
        print("")


def main() -> None:
    from app.benchmark_security_anomalies import main as run_security_benchmark

    run_security_benchmark()


if __name__ == "__main__":
    main()
