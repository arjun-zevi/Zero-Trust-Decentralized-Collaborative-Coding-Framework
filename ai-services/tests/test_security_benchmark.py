import unittest

from app.benchmark_security_anomalies import build_benchmark_samples
from app.services.anomaly_detection.engine import extract_features


class SecurityBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.normal_samples = [
            "def total(items):\n    return len(items)\n",
            "def credential():\n    key = 'placeholder'\n    return key\n",
        ]

    def test_security_mutations_preserve_ast_feature_counts(self):
        samples = build_benchmark_samples(self.normal_samples, pairs_per_attack=1)

        self.assertEqual(len(samples), 4)
        for index in range(0, len(samples), 2):
            normal, anomalous = samples[index : index + 2]
            self.assertEqual(normal.label, 0)
            self.assertEqual(anomalous.label, 1)
            self.assertEqual(normal.group_id, anomalous.group_id)
            self.assertTrue((extract_features(normal.code) == extract_features(anomalous.code)).all())

    def test_security_benchmark_builds_requested_attack_counts(self):
        samples = build_benchmark_samples(self.normal_samples, pairs_per_attack=1)

        self.assertEqual(sum(sample.label == 0 for sample in samples), 2)
        self.assertEqual(sum(sample.label == 1 for sample in samples), 2)
        self.assertEqual(
            {sample.attack_type for sample in samples if sample.label == 1},
            {"eval_backdoor", "hardcoded_secret"},
        )


if __name__ == "__main__":
    unittest.main()