from __future__ import annotations

import csv
from pathlib import Path

from docx import Document

OUTPUT_DIR = Path(__file__).resolve().parent
DOCUMENT_PATH = OUTPUT_DIR / "evaluation_report.docx"

summary_text = [
    "Evaluation Results for Secure Collaborative Coding Anomaly Detection",
    "",
    "The training corpus contains 2,000 unique normal Python functions and zero labeled anomalies. The controlled benchmark contains 100 normal functions and 100 injected variants (50 eval substitutions and 50 hard-coded-secret substitutions). Each pair has identical AST-count features.",
    "Evaluation uses five-fold StratifiedGroupKFold with paired samples kept in the same fold and a separate normal-only calibration subset. These injected cases are not real vulnerable commits or a CVE dataset.",
    "",
    "The structural baselines score at chance because the injected changes preserve every feature they receive. Hybrid performance reflects explicit eval and credential signatures; it is not evidence of general-purpose vulnerability detection.",
    "The old five-example hand-labeled charts are excluded from this report.",
    "",
    "Key observations:",
    "- Report precision, recall, F1, and ROC-AUC alongside accuracy.",
    "- Real vulnerability datasets and commit-level splits are still required for security-performance claims.",
]

metrics_table = [
    ["Model", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC"],
]


def add_summary(doc: Document) -> None:
    doc.add_heading("Results", level=1)
    for paragraph in summary_text:
        doc.add_paragraph(paragraph)


def add_metrics_table(doc: Document) -> None:
    doc.add_heading("Evaluation Metrics", level=2)
    table_data = [metrics_table[0]]
    summary_path = OUTPUT_DIR / "data" / "security_benchmark" / "security_benchmark_summary.csv"
    if summary_path.exists():
        with summary_path.open("r", encoding="utf-8", newline="") as input_file:
            for row in csv.DictReader(input_file):
                table_data.append(
                    [
                        row["model"],
                        f"{float(row['accuracy_mean']):.3f} +/- {float(row['accuracy_std']):.3f}",
                        f"{float(row['precision_mean']):.3f} +/- {float(row['precision_std']):.3f}",
                        f"{float(row['recall_mean']):.3f} +/- {float(row['recall_std']):.3f}",
                        f"{float(row['f1_mean']):.3f} +/- {float(row['f1_std']):.3f}",
                        f"{float(row['roc_auc_mean']):.3f} +/- {float(row['roc_auc_std']):.3f}",
                    ]
                )
    else:
        doc.add_paragraph("Benchmark not run. See app/benchmark_security_anomalies.py.")
        return

    table = doc.add_table(rows=1, cols=len(table_data[0]))
    hdr_cells = table.rows[0].cells
    for idx, heading in enumerate(table_data[0]):
        hdr_cells[idx].text = heading
    for row in table_data[1:]:
        row_cells = table.add_row().cells
        for idx, item in enumerate(row):
            row_cells[idx].text = item
    doc.add_paragraph("The table above summarizes each model’s classification and anomaly score performance.")


def add_figures(doc: Document) -> None:
    doc.add_heading("Visual Results", level=2)
    doc.add_paragraph("No figures from the legacy five-sample evaluation are included.")


def main() -> None:
    doc = Document()
    add_summary(doc)
    add_metrics_table(doc)
    add_figures(doc)
    doc.save(DOCUMENT_PATH)
    print(f"Saved Word report to: {DOCUMENT_PATH}")


if __name__ == "__main__":
    main()
