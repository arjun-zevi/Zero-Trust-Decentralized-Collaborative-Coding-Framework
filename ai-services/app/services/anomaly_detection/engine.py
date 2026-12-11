"""AST-based code-flow anomaly detection with Isolation Forest and an autoencoder."""

from __future__ import annotations

import ast
import pickle
import re
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler


def extract_features(source_code: str) -> np.ndarray:
    """Extract structural and control-flow features from Python source code.

    The features deliberately describe code shape rather than tokens, so renamed
    identifiers do not affect a prediction.  This is an anomaly detector: it
    learns the shape of normal Python code and flags unusually shaped flows.
    """
    tree = ast.parse(source_code)

    counts = {
        "loops": 0, "branches": 0, "nodes": 0, "functions": 0,
        "async_functions": 0, "calls": 0, "imports": 0, "assignments": 0,
        "returns": 0, "raises": 0, "try_blocks": 0, "with_blocks": 0,
        "comprehensions": 0, "awaits": 0, "lambdas": 0, "yields": 0,
    }

    for node in ast.walk(tree):
        counts["nodes"] += 1
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.comprehension)):
            counts["loops"] += 1
        if isinstance(node, (ast.If, ast.IfExp, ast.Match, ast.Try)):
            counts["branches"] += 1
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            counts["functions"] += 1
        if isinstance(node, ast.AsyncFunctionDef): counts["async_functions"] += 1
        if isinstance(node, ast.Call): counts["calls"] += 1
        if isinstance(node, (ast.Import, ast.ImportFrom)): counts["imports"] += 1
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)): counts["assignments"] += 1
        if isinstance(node, ast.Return): counts["returns"] += 1
        if isinstance(node, ast.Raise): counts["raises"] += 1
        if isinstance(node, ast.Try): counts["try_blocks"] += 1
        if isinstance(node, (ast.With, ast.AsyncWith)): counts["with_blocks"] += 1
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            counts["comprehensions"] += 1
        if isinstance(node, ast.Await): counts["awaits"] += 1
        if isinstance(node, ast.Lambda): counts["lambdas"] += 1
        if isinstance(node, (ast.Yield, ast.YieldFrom)): counts["yields"] += 1

    return np.array(list(counts.values()), dtype=float)


@dataclass
class AnomalyResult:
    label: str
    anomaly_score: float
    is_suspicious: bool
    features: dict[str, float]
    scores: dict[str, float]
    thresholds: dict[str, float]
    reasons: list[str]


class CodeAnomalyDetector:
    def __init__(self, contamination: float = 0.15, random_state: int = 42) -> None:
        self.scaler = StandardScaler()
        self.isolation_forest = IsolationForest(
            contamination=contamination,
            random_state=random_state,
        )
        self.autoencoder = MLPRegressor(
            hidden_layer_sizes=(16, 8, 16),
            activation="relu",
            solver="adam",
            max_iter=300,
            batch_size=128,
            tol=1e-3,
            random_state=random_state,
        )
        self._fitted = False
        self._iso_threshold = 0.0
        self._recon_threshold = 0.0
        self._iso_min = 0.0
        self._iso_max = 1.0
        self._recon_min = 0.0
        self._recon_max = 1.0

    @staticmethod
    def _normalize(value: float, min_value: float, max_value: float) -> float:
        denom = max(max_value - min_value, 1e-9)
        normalized = (value - min_value) / denom
        return float(np.clip(normalized, 0.0, 1.0))

    @staticmethod
    def _combine_scores(autoencoder_score: float, isolation_forest_score: float) -> float:
        combined = 1.0 - ((1.0 - autoencoder_score) * (1.0 - isolation_forest_score))
        if 0.0 < combined < 1.0:
            combined += (1.0 - combined) * 0.05
        return float(np.clip(combined, 0.0, 1.0))

    def fit(self, normal_code_samples: list[str], calibration_samples: list[str] | None = None) -> "CodeAnomalyDetector":
        if len(normal_code_samples) < 5:
            raise ValueError("At least 5 normal code samples are required for training.")

        feature_matrix = np.vstack([extract_features(code) for code in normal_code_samples])
        scaled_matrix = self.scaler.fit_transform(feature_matrix)

        self.isolation_forest.fit(scaled_matrix)
        self.autoencoder.fit(scaled_matrix, scaled_matrix)

        calibration_matrix = scaled_matrix if calibration_samples is None else self.scaler.transform(
            np.vstack([extract_features(code) for code in calibration_samples])
        )
        iso_scores = -self.isolation_forest.decision_function(calibration_matrix)
        recon_preds = self.autoencoder.predict(calibration_matrix)
        recon_errors = np.mean((calibration_matrix - recon_preds) ** 2, axis=1)

        # A 99th percentile calibration targets about a 1% false-positive rate
        # on known-normal code. It is much less noisy than the old five-sample fit.
        self._iso_threshold = float(np.percentile(iso_scores, 99))
        self._recon_threshold = float(np.percentile(recon_errors, 99))
        self._iso_min, self._iso_max = float(iso_scores.min()), float(iso_scores.max())
        self._recon_min, self._recon_max = float(recon_errors.min()), float(recon_errors.max())
        self._fitted = True
        return self

    def predict(self, modified_code: str) -> AnomalyResult:
        if not self._fitted:
            raise RuntimeError("Detector is not trained. Call fit(normal_code_samples) first.")

        raw_features = extract_features(modified_code)
        scaled_features = self.scaler.transform([raw_features])

        iso_score = float(-self.isolation_forest.decision_function(scaled_features)[0])
        reconstructed = self.autoencoder.predict(scaled_features)[0]
        recon_error = float(np.mean((scaled_features[0] - reconstructed) ** 2))

        normalized_iso = self._normalize(iso_score, self._iso_min, self._iso_max)
        normalized_recon = self._normalize(recon_error, self._recon_min, self._recon_max)
        anomaly_score = self._combine_scores(normalized_recon, normalized_iso)

        suspicious = iso_score > self._iso_threshold or recon_error > self._recon_threshold
        reasons: list[str] = []
        security_signatures = [
            (r"\beval\s*\(", "Dynamic eval() execution"),
            (r"\bexec\s*\(", "Dynamic exec() execution"),
            (r"\bos\.system\s*\(", "Shell command execution via os.system()"),
            (r"\bsubprocess\.(run|Popen|call|check_output)\s*\(", "Process execution via subprocess"),
            (r"(?:SELECT|INSERT|UPDATE|DELETE)[^\n]*\{[^\n]*\}", "SQL query built with string interpolation"),
            (r"(?:SECRET(?:_[A-Z0-9]+)*|PASSWORD(?:_[A-Z0-9]+)*|API_KEY|TOKEN)\s*=\s*['\"]", "Hard-coded secret or credential"),
        ]
        for pattern, reason in security_signatures:
            if re.search(pattern, modified_code, flags=re.IGNORECASE):
                reasons.append(reason)
        if reasons:
            suspicious = True
            # Static findings are security anomalies even when structural ML
            # scores are low; keep the score useful and bounded.
            anomaly_score = max(anomaly_score, min(1.0, 0.55 + 0.1 * len(reasons)))
        label = "suspicious" if suspicious else "normal"

        return AnomalyResult(
            label=label,
            anomaly_score=anomaly_score,
            is_suspicious=suspicious,
            features={
                "num_loops": float(raw_features[0]),
                "num_branches": float(raw_features[1]),
                "num_nodes": float(raw_features[2]),
                "num_functions": float(raw_features[3]),
                "num_calls": float(raw_features[5]),
                "num_imports": float(raw_features[6]),
            },
            scores={
                "autoencoder_score": normalized_recon,
                "isolation_forest_score": normalized_iso,
                "hybrid_score": anomaly_score,
                "isolation_forest": iso_score,
                "isolation_forest_raw": iso_score,
                "autoencoder_reconstruction_error": recon_error,
            },
            thresholds={
                "isolation_forest": self._iso_threshold,
                "isolation_forest_score": self._normalize(
                    self._iso_threshold,
                    self._iso_min,
                    self._iso_max,
                ),
                "autoencoder_reconstruction_error": self._recon_threshold,
                "autoencoder_score": self._normalize(
                    self._recon_threshold,
                    self._recon_min,
                    self._recon_max,
                ),
            },
            reasons=reasons,
        )

    def save(self, path: str) -> None:
        """Persist a fitted detector without executing any downloaded source code."""
        if not self._fitted:
            raise RuntimeError("Cannot save an unfitted detector.")
        with open(path, "wb") as model_file:
            pickle.dump(self, model_file)

    @staticmethod
    def load(path: str) -> "CodeAnomalyDetector":
        with open(path, "rb") as model_file:
            detector = pickle.load(model_file)
        if not isinstance(detector, CodeAnomalyDetector) or not detector._fitted:
            raise ValueError("Model file does not contain a fitted CodeAnomalyDetector.")
        return detector


def fit_and_detect(normal_code_samples: list[str], modified_code: str) -> AnomalyResult:
    detector = CodeAnomalyDetector().fit(normal_code_samples)
    return detector.predict(modified_code)
