# Anomaly Detection Results

> Legacy five-example structural-score illustration only. These hand-labeled examples are not a security benchmark and must not be used to claim classification performance. Use `ieee_results_section.md` and the reproducible five-fold benchmark instead.

This page preserves the historical scores and charts for the five illustrative code changes below.

![Anomaly score bar chart](anomaly_score_barchart.png)

![Anomaly score line chart](anomaly_score_linechart.png)

## Score Table

| method | Sample 1 (%) | Sample 2 (%) | Sample 3 (%) | Sample 4 (%) | Sample 5 (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Isolation Forest | 19.19 | 41.22 | 3.19 | 57.71 | 56.77 |
| Autoencoder | 70.60 | 0.00 | 14.91 | 73.74 | 5.97 |
| Hybrid | 77.43 | 44.16 | 21.75 | 89.45 | 61.38 |

## Sample-level results

| Sample | Description | Prediction | Suspicious | Loops | Branches | Nodes | Hybrid (%) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| Sample 1 | Logging change | suspicious | Yes | 0 | 0 | 21 | 77.43 |
| Sample 2 | Extra validation | normal | No | 0 | 2 | 28 | 44.16 |
| Sample 3 | Positive loop filter | normal | No | 1 | 1 | 28 | 21.75 |
| Sample 4 | Nested loop change | suspicious | Yes | 2 | 1 | 33 | 89.45 |
| Sample 5 | Exception branch change | normal | No | 0 | 2 | 31 | 61.38 |

## Summary statistics

| Method | Average score (%) | Minimum score (%) | Maximum score (%) |
| --- | ---: | ---: | ---: |
| Isolation Forest | 35.62 | 3.19 | 57.71 |
| Autoencoder | 33.05 | 0 | 73.74 |
| Hybrid | 58.83 | 21.75 | 89.45 |

## Per-sample anomaly details

### Sample 1: Logging change

- Prediction: **suspicious (suspicious)**
- Hybrid score: **77.43%**
- IsolationForest score: 19.19%
- Autoencoder score: 70.60%
- Loops: 0
- Branches: 0
- AST nodes: 21
- IsolationForest threshold: 0.07
- Autoencoder threshold: 0.18

### Sample 2: Extra validation

- Prediction: **normal**
- Hybrid score: **44.16%**
- IsolationForest score: 41.22%
- Autoencoder score: 0%
- Loops: 0
- Branches: 2
- AST nodes: 28
- IsolationForest threshold: 0.07
- Autoencoder threshold: 0.18

### Sample 3: Positive loop filter

- Prediction: **normal**
- Hybrid score: **21.75%**
- IsolationForest score: 3.19%
- Autoencoder score: 14.91%
- Loops: 1
- Branches: 1
- AST nodes: 28
- IsolationForest threshold: 0.07
- Autoencoder threshold: 0.18

### Sample 4: Nested loop change

- Prediction: **suspicious (suspicious)**
- Hybrid score: **89.45%**
- IsolationForest score: 57.71%
- Autoencoder score: 73.74%
- Loops: 2
- Branches: 1
- AST nodes: 33
- IsolationForest threshold: 0.07
- Autoencoder threshold: 0.18

### Sample 5: Exception branch change

- Prediction: **normal**
- Hybrid score: **61.38%**
- IsolationForest score: 56.77%
- Autoencoder score: 5.97%
- Loops: 0
- Branches: 2
- AST nodes: 31
- IsolationForest threshold: 0.07
- Autoencoder threshold: 0.18


**Notes:** Bar and line charts are generated from the same anomaly score table above.