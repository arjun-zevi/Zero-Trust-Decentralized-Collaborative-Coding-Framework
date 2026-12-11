# Anomaly Benchmark

## Dataset

`app/data/normal_python_2000.json` contains 2,000 unique Python functions treated as normal and zero labeled anomalies. `app/train_code_flow_detector.py` downloads Python files from Django, scikit-learn, Flask, Requests, and pytest; keeps functions with 80-25,000 characters; takes up to 450 functions per repository; deduplicates; and selects 2,000 with seed 42. Files are AST-parsed, never imported or executed. The exact per-repository counts were not stored in the original JSON corpus.

The generated security benchmark has 100 clean functions and 100 controlled injected variants: 50 replace an existing benign conversion call with `eval`, and 50 convert a string assignment into a hard-coded `SECRET_KEY`. Each mutation is rejected unless all 16 AST-count features remain exactly equal to its clean pair. This design tests the feature-leakage concern; it is not a real-world vulnerability dataset.

## Evaluation

Run from the workspace root:

```powershell
.\.venv\Scripts\python.exe ai-services\app\benchmark_security_anomalies.py
```

The benchmark uses five-fold `StratifiedGroupKFold`; each clean/mutated pair remains together. Held-out base functions are excluded from training. Thresholds are calibrated from a separate normal-only subset of each fold's training data. It reports fold mean and sample standard deviation for accuracy, precision, recall, F1, and ROC-AUC, plus pooled out-of-fold metrics.

The four structural baselines are Isolation Forest, an autoencoder, One-Class SVM, and Local Outlier Factor. The hybrid includes the application's explicit security signatures. Since every injected mutation has an identical feature vector to its clean counterpart, structural-only ROC-AUC of 0.50 is the expected result. A higher hybrid score measures the signatures used in this fixture, not general-purpose vulnerability detection.

## Release files

The run creates `app/data/security_benchmark/` with a feature-only CSV, sample manifest, fold metrics, summary metrics, pooled out-of-fold predictions, an SVG F1/ROC-AUC performance bar chart, an all-metrics SVG chart, a contextual published ROC-AUC chart, five SVG confusion matrices, and metadata. The contextual chart uses published Isolation Forest and autoencoder-ensemble (eRECON) mean ROC-AUC values from Xu et al. (2023, Tables III-IV); its note explicitly warns that these use different datasets/protocols and are not a head-to-head ranking. It does not export third-party source text. The corpus JSON itself contains snippets from upstream projects; check and preserve each upstream license before redistributing that file. This workspace is not initialized as a Git repository and has no configured release destination, so these artifacts are prepared locally but have not been uploaded to GitHub or Zenodo.

Real vulnerable commits or a verified vulnerability dataset, with repository/commit-level separation, remain necessary before making real-world security performance claims.