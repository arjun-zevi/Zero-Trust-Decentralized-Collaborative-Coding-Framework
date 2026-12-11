# Results

## Dataset composition

The training corpus contains 2,000 unique Python functions, all treated as normal; it contains zero labeled anomalies. The training script downloads Python files from Django, scikit-learn, Flask, Requests, and pytest, parses them with `ast`, extracts functions between 80 and 25,000 characters, takes up to 450 functions per source, deduplicates, and selects 2,000 using seed 42. It does not execute downloaded code. The exact per-repository sample counts were not retained in the original corpus, so they cannot be reconstructed from that JSON file alone.

The separate controlled security benchmark contains 100 normal functions and 100 injected variants: 50 `eval` substitutions and 50 hard-coded-secret substitutions. Each mutation preserves the detector's 16 AST-count features exactly. The cases are security-relevant test fixtures, not examples from real vulnerable commits or a CVE dataset.

## Evaluation protocol

The paired benchmark is evaluated with five-fold `StratifiedGroupKFold`. A clean sample and its injected variant always stay in the same fold. Each test fold contains 20 pairs (20 normal and 20 anomalous); their 20 clean base functions are excluded from that fold's training and calibration data. The remaining normal functions are split into model-fit and separate normal-only threshold-calibration subsets (80/20). Each unsupervised detector's threshold is set at the 99th percentile of its calibration scores. Reported values are the mean and sample standard deviation across folds. The export includes fold-level results and pooled out-of-fold metrics.

## Cross-validation results

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Isolation Forest | 0.500 +/- 0.000 | 0.300 +/- 0.274 | 0.050 +/- 0.061 | 0.083 +/- 0.095 | 0.500 +/- 0.000 |
| Autoencoder | 0.500 +/- 0.000 | 0.200 +/- 0.274 | 0.040 +/- 0.065 | 0.064 +/- 0.101 | 0.500 +/- 0.000 |
| One-Class SVM | 0.500 +/- 0.000 | 0.300 +/- 0.274 | 0.040 +/- 0.042 | 0.070 +/- 0.071 | 0.500 +/- 0.000 |
| Local Outlier Factor | 0.500 +/- 0.000 | 0.000 +/- 0.000 | 0.000 +/- 0.000 | 0.000 +/- 0.000 | 0.500 +/- 0.000 |
| Hybrid | 0.925 +/- 0.064 | 0.932 +/- 0.077 | 0.920 +/- 0.057 | 0.925 +/- 0.062 | 0.883 +/- 0.095 |

![Contextual ROC-AUC comparison with published Isolation Forest and autoencoder-ensemble results and this hybrid](data/security_benchmark/published_roc_auc_context.svg)

The hybrid achieved mean accuracy of 92.5% (SD 6.4 percentage points) and pooled ROC-AUC of 87.6% on controlled Python injections. Xu et al. (2023) report mean ROC-AUCs of 83.6% for Isolation Forest and 85.3% for the autoencoder ensemble eRECON across ten tabular datasets. Since the datasets and protocols differ, this is contextual evidence, not a head-to-head comparison.

Published context: Xu, Pang, Wang, and Wang, “Deep Isolation Forest for Anomaly Detection,” *IEEE Transactions on Knowledge and Data Engineering*, 35(12), 12591–12604, 2023, DOI: [10.1109/TKDE.2023.3270293](https://doi.org/10.1109/TKDE.2023.3270293). Their Tables III–IV report these Isolation Forest and eRECON mean ROC-AUC results across ten tabular datasets. This work's plotted value is pooled out-of-fold ROC-AUC 0.876 on controlled injected Python pairs. Datasets and protocols differ; these values are context, not a direct ranking.

![Comparison of prior-study scope, structural baselines, and the hybrid benchmark](data/security_benchmark/evidence_scope_comparison.svg)

![Five-fold F1 and ROC-AUC performance comparison with standard-deviation error bars](data/security_benchmark/performance_f1_roc_auc.svg)

![Five-fold comparison of all reported metrics](data/security_benchmark/metric_comparison.svg)

Pooled out-of-fold confusion matrices (normal = 0; anomalous = 1):

![Isolation Forest pooled out-of-fold confusion matrix](data/security_benchmark/confusion_matrix_isolation_forest.svg)

![Autoencoder pooled out-of-fold confusion matrix](data/security_benchmark/confusion_matrix_autoencoder.svg)

![One-Class SVM pooled out-of-fold confusion matrix](data/security_benchmark/confusion_matrix_one-class_svm.svg)

![Local Outlier Factor pooled out-of-fold confusion matrix](data/security_benchmark/confusion_matrix_local_outlier_factor.svg)

![Hybrid pooled out-of-fold confusion matrix](data/security_benchmark/confusion_matrix_hybrid.svg)

The structural baselines are at chance on purpose: the paired changes have identical values for every feature they receive. The hybrid's higher result comes from its explicit `eval` and credential signatures, not evidence that the AST-count models detect a backdoor. Pooled out-of-fold hybrid ROC-AUC is 0.876.

## Limitations

These results are a controlled leakage-resistant test of feature dependence, not a real-world security benchmark. No claim is made about generalization to vulnerable commits, backdoors without these signatures, or other programming languages. Real vulnerability datasets with verified labels and commit-level splits are still needed before making a security-detection accuracy claim. The old five-example hand-labeled charts are excluded from this evaluation.

The reproducible script is `app/benchmark_security_anomalies.py`. It writes release-safe feature and manifest CSVs, fold metrics, summary metrics, and benchmark metadata under `app/data/security_benchmark/`; source text is not included in those exports.
