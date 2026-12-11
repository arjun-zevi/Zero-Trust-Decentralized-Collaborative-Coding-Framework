from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path
import sys

import numpy as np
import matplotlib.pyplot as plt

# Ensure the parent directory is on sys.path so `app` imports work reliably.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.anomaly_detection.engine import CodeAnomalyDetector


ScoreRow = dict[str, str | float]
CodeSample = tuple[str, str]


def _to_percent(score: float) -> float:
    return score * 100.0


def build_sample_results(normal_samples: list[str], modified_samples: list[CodeSample]) -> list[ScoreRow]:
    detector = CodeAnomalyDetector().fit(normal_samples)
    rows: list[ScoreRow] = []

    for sample_index, (description, modified_code) in enumerate(modified_samples, start=1):
        result = detector.predict(modified_code)
        rows.append(
            {
                "sample": f"Sample {sample_index}",
                "description": description,
                "prediction": result.label,
                "suspicious": result.is_suspicious,
                "num_loops": result.features["num_loops"],
                "num_branches": result.features["num_branches"],
                "num_nodes": result.features["num_nodes"],
                "isolation_forest_error": result.scores["isolation_forest"],
                "autoencoder_reconstruction_error": result.scores["autoencoder_reconstruction_error"],
                "isolation_forest_threshold": result.thresholds["isolation_forest"],
                "autoencoder_threshold": result.thresholds["autoencoder_reconstruction_error"],
                "isolation_forest_detection_percent": _to_percent(
                    result.scores["isolation_forest_score"]
                ),
                "autoencoder_detection_percent": _to_percent(result.scores["autoencoder_score"]),
                "hybrid_detection_percent": _to_percent(result.scores["hybrid_score"]),
            }
        )

    return rows


def build_score_rows(normal_samples: list[str], modified_samples: list[CodeSample]) -> list[ScoreRow]:
    sample_rows = build_sample_results(normal_samples, modified_samples)
    methods = [
        ("Isolation Forest", "isolation_forest_detection_percent"),
        ("Autoencoder", "autoencoder_detection_percent"),
        ("Hybrid", "hybrid_detection_percent"),
    ]

    return [
        {
            "method": method_name,
            **{
                f"sample_{sample_index}_percent": sample_row[score_key]
                for sample_index, sample_row in enumerate(sample_rows, start=1)
            },
        }
        for method_name, score_key in methods
    ]


def _format_cell(value: str | float | bool) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, str):
        return value
    return f"{value:.2f}"


def _format_feature_cell(value: str | float | bool) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, str):
        return value
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}"


def format_sample_results_table(sample_rows: list[ScoreRow]) -> str:
    headers = [
        "Sample",
        "Description",
        "Prediction",
        "Suspicious",
        "Loops",
        "Branches",
        "Nodes",
        "Hybrid (%)",
    ]
    table_lines = [
        "| " + " | ".join(headers) + " |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in sample_rows:
        table_lines.append(
            "| "
            + " | ".join(
                [
                    _format_feature_cell(row["sample"]),
                    _format_feature_cell(row["description"]),
                    _format_feature_cell(row["prediction"]),
                    _format_feature_cell(row["suspicious"]),
                    _format_feature_cell(row["num_loops"]),
                    _format_feature_cell(row["num_branches"]),
                    _format_feature_cell(row["num_nodes"]),
                    _format_feature_cell(row["hybrid_detection_percent"]),
                ]
            )
            + " |"
        )
    return "\n".join(table_lines)


def format_average_score_table(rows: list[ScoreRow]) -> str:
    headers = ["Method", "Average score (%)", "Minimum score (%)", "Maximum score (%)"]
    table_lines = [
        "| " + " | ".join(headers) + " |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in rows:
        values = [
            row[column]
            for column in sorted(row.keys())
            if column.startswith("sample_")
        ]
        table_lines.append(
            "| "
            + " | ".join(
                [
                    _format_feature_cell(row["method"]),
                    _format_feature_cell(np.mean(values)),
                    _format_feature_cell(np.min(values)),
                    _format_feature_cell(np.max(values)),
                ]
            )
            + " |"
        )
    return "\n".join(table_lines)


def format_per_sample_detail_section(sample_rows: list[ScoreRow]) -> str:
    lines: list[str] = ["## Per-sample anomaly details", ""]
    for row in sample_rows:
        lines.extend([
            f"### {row['sample']}: {row['description']}",
            "",
            f"- Prediction: **{row['prediction']}" + (" (suspicious)" if row['suspicious'] else "") + "**",
            f"- Hybrid score: **{_format_feature_cell(row['hybrid_detection_percent'])}%**",
            f"- IsolationForest score: {_format_feature_cell(row['isolation_forest_detection_percent'])}%",
            f"- Autoencoder score: {_format_feature_cell(row['autoencoder_detection_percent'])}%",
            f"- Loops: {_format_feature_cell(row['num_loops'])}",
            f"- Branches: {_format_feature_cell(row['num_branches'])}",
            f"- AST nodes: {_format_feature_cell(row['num_nodes'])}",
            f"- IsolationForest threshold: {_format_feature_cell(row['isolation_forest_threshold'])}",
            f"- Autoencoder threshold: {_format_feature_cell(row['autoencoder_threshold'])}",
            "",
        ])
    return "\n".join(lines)


def format_score_table(rows: list[ScoreRow]) -> str:
    sample_count = max(len(rows[0]) - 1, 0) if rows else 0
    columns = ["method"] + [
        f"sample_{sample_index}_percent"
        for sample_index in range(1, sample_count + 1)
    ]
    headers = ["method"] + [
        f"Sample {sample_index} (%)"
        for sample_index in range(1, sample_count + 1)
    ]

    table_lines = [
        "| " + " | ".join(headers) + " |",
        "| --- | " + " | ".join("---:" for _ in range(sample_count)) + " |",
    ]
    table_lines += [
        "| " + " | ".join(_format_cell(row[column]) for column in columns) + " |"
        for row in rows
    ]
    return "\n".join(table_lines)


def build_score_table(normal_samples: list[str], modified_samples: list[CodeSample]) -> str:
    return format_score_table(build_score_rows(normal_samples, modified_samples))


def format_score_csv(rows: list[ScoreRow]) -> str:
    sample_count = max(len(rows[0]) - 1, 0) if rows else 0
    columns = ["method"] + [
        f"sample_{sample_index}_percent"
        for sample_index in range(1, sample_count + 1)
    ]

    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def build_score_csv(normal_samples: list[str], modified_samples: list[CodeSample]) -> str:
    return format_score_csv(build_score_rows(normal_samples, modified_samples))


def _ensure_output_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def save_plots(rows: list[ScoreRow], output_dir: Path) -> dict[str, Path]:
    _ensure_output_dir(output_dir)
    sample_count = max(len(rows[0]) - 1, 0) if rows else 0
    if sample_count == 0:
        return {}

    samples = [f"Sample {i}" for i in range(1, sample_count + 1)]
    methods = [row["method"] for row in rows]
    values = [
        [row[f"sample_{sample_index}_percent"] for sample_index in range(1, sample_count + 1)]
        for row in rows
    ]

    bar_path = output_dir / "anomaly_score_barchart.png"
    fig, ax = plt.subplots(figsize=(10, 5))
    bar_width = 0.2
    indices = np.arange(sample_count)

    for idx, method_values in enumerate(values):
        ax.bar(indices + idx * bar_width, method_values, bar_width, label=methods[idx])

    ax.set_xticks(indices + bar_width)
    ax.set_xticklabels(samples)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Anomaly score (%)")
    ax.set_title("Anomaly Score Comparison by Method")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(bar_path, dpi=150)
    plt.close(fig)

    line_path = output_dir / "anomaly_score_linechart.png"
    fig, ax = plt.subplots(figsize=(10, 5))
    for method_values, method in zip(values, methods):
        ax.plot(samples, method_values, marker="o", linewidth=2, label=method)

    ax.set_ylim(0, 100)
    ax.set_ylabel("Anomaly score (%)")
    ax.set_title("Anomaly Score Trend by Method")
    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(line_path, dpi=150)
    plt.close(fig)

    print(f"Saved anomaly score charts to: {bar_path}, {line_path}")
    return {"bar": bar_path, "line": line_path}


def format_results_markdown(rows: list[ScoreRow], sample_rows: list[ScoreRow], chart_paths: dict[str, Path]) -> str:
    lines = [
        "# Anomaly Detection Results",
        "",
        "This page shows the anomaly score results as a table and visual charts.",
        "",
    ]

    if chart_paths.get("bar"):
        lines.append(f"![Anomaly score bar chart]({chart_paths['bar'].name})")
        lines.append("")
    if chart_paths.get("line"):
        lines.append(f"![Anomaly score line chart]({chart_paths['line'].name})")
        lines.append("")

    lines.extend([
        "## Score Table",
        "",
        format_score_table(rows),
        "",
        "## Sample-level results",
        "",
        format_sample_results_table(sample_rows),
        "",
        "## Summary statistics",
        "",
        format_average_score_table(rows),
        "",
        format_per_sample_detail_section(sample_rows),
        "",
        "**Notes:** Bar and line charts are generated from the same anomaly score table above.",
    ])
    return "\n".join(lines)


def save_text(content: str, path: Path) -> None:
    path.write_text(content, encoding="utf-8")
    print(f"Saved anomaly score table to: {path}")


if __name__ == "__main__":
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

    output_dir = Path(__file__).resolve().parent
    sample_rows = build_sample_results(normal_samples, modified_samples)
    rows = build_score_rows(normal_samples, modified_samples)
    chart_paths = save_plots(rows, output_dir)
    save_text(format_results_markdown(rows, sample_rows, chart_paths), output_dir / "anomaly_scores_results.md")
    save_text(format_score_csv(rows), output_dir / "anomaly_scores_table.csv")
