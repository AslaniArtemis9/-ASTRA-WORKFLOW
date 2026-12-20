import json
import tempfile
import unittest
from pathlib import Path

from TOOLS.research_retrieval_benchmark import (
    _validate_threshold,
    benchmark,
    main,
    score_ranking,
    validate_dataset,
)


class RetrievalBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        sources = [
            {
                "source_id": "S-A",
                "title": "Black hole accretion disk",
                "source_type": "primary",
                "verification_status": "content_reviewed",
                "methods": "X-ray telescope observations",
                "claims_supported": ["C-A"],
            },
            {
                "source_id": "S-B",
                "title": "Plant photosynthesis and chlorophyll",
                "source_type": "review",
                "verification_status": "metadata_checked",
                "methods": "Laboratory measurements",
                "claims_supported": ["C-B"],
            },
        ]
        claims = [
            {"claim_id": "C-A", "statement": "Accretion disk around a black hole"},
            {"claim_id": "C-B", "statement": "Chlorophyll absorbs light"},
        ]
        (self.root / "sources.json").write_text(
            json.dumps(sources), encoding="utf-8"
        )
        (self.root / "claims.json").write_text(
            json.dumps(claims), encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_ranking_metrics_known_values(self):
        metrics = score_ranking(["S-A", "S-B", "S-C"], ["S-B", "S-C"], 2)
        self.assertAlmostEqual(metrics["precision_at_k"], 0.5)
        self.assertAlmostEqual(metrics["recall_at_k"], 0.5)
        self.assertAlmostEqual(metrics["average_precision_at_k"], 0.25)
        self.assertAlmostEqual(metrics["reciprocal_rank"], 0.5)
        self.assertTrue(metrics["hit"])

    def test_benchmark_end_to_end_and_aggregate_metrics(self):
        dataset = {
            "cases": [
                {
                    "case_id": "black-hole",
                    "query": "black hole accretion",
                    "relevant_source_ids": ["S-A"],
                },
                {
                    "case_id": "photosynthesis",
                    "query": "photosynthesis chlorophyll",
                    "relevant_source_ids": ["S-B"],
                },
            ]
        }
        report = benchmark(self.root, dataset, k=1)
        aggregate = report["aggregate"]
        self.assertEqual(report["retrieval_method"], "field_weighted_bm25")
        self.assertFalse(report["semantic_embeddings"])
        self.assertEqual(aggregate["query_count"], 2)
        self.assertEqual(aggregate["mrr"], 1.0)
        self.assertEqual(aggregate["mean_recall_at_k"], 1.0)
        self.assertEqual(aggregate["map_at_k"], 1.0)
        self.assertEqual(aggregate["hit_rate_at_k"], 1.0)

    def test_unknown_gold_source_is_rejected(self):
        dataset = {
            "cases": [{
                "case_id": "unknown",
                "query": "black hole",
                "relevant_source_ids": ["S-NOT-FOUND"],
            }]
        }
        with self.assertRaisesRegex(ValueError, "unknown source IDs"):
            benchmark(self.root, dataset)

    def test_duplicate_case_ids_are_rejected(self):
        dataset = {
            "cases": [
                {"case_id": "same", "query": "black hole", "relevant_source_ids": ["S-A"]},
                {"case_id": "same", "query": "photosynthesis", "relevant_source_ids": ["S-B"]},
            ]
        }
        with self.assertRaisesRegex(ValueError, "duplicate case_id"):
            validate_dataset(dataset)

    def test_invalid_dataset_shapes_are_rejected(self):
        for dataset in (None, {}, {"cases": []}, {"cases": [None]}):
            with self.subTest(dataset=dataset):
                with self.assertRaises(ValueError):
                    validate_dataset(dataset)

    def test_duplicate_and_empty_relevance_labels_are_rejected(self):
        for relevant in ([], ["S-A", "S-A"], ["S-A", " "]):
            with self.subTest(relevant=relevant):
                with self.assertRaises(ValueError):
                    validate_dataset({
                        "cases": [{
                            "case_id": "x",
                            "query": "black hole",
                            "relevant_source_ids": relevant,
                        }]
                    })

    def test_relevance_filter_mismatch_is_rejected(self):
        dataset = {
            "cases": [{
                "case_id": "filter-mismatch",
                "query": "black hole",
                "relevant_source_ids": ["S-A"],
                "source_type": "review",
            }]
        }
        with self.assertRaisesRegex(ValueError, "conflict with source_type"):
            benchmark(self.root, dataset)

    def test_k_and_threshold_validation(self):
        for invalid_k in (0, 101, True, 1.5):
            with self.subTest(k=invalid_k):
                with self.assertRaises(ValueError):
                    score_ranking(["S-A"], ["S-A"], invalid_k)
        for invalid in (-0.1, 1.1, float("nan"), float("inf"), True):
            with self.subTest(threshold=invalid):
                with self.assertRaises(ValueError):
                    _validate_threshold(invalid, "min-mrr")

    def test_cli_writes_report_and_enforces_threshold(self):
        dataset = {
            "cases": [{
                "case_id": "miss",
                "query": "a term not present in the corpus",
                "relevant_source_ids": ["S-A"],
            }]
        }
        dataset_path = self.root / "dataset.json"
        dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
        output_path = self.root / "reports" / "benchmark.json"

        status = main([
            "--workspace", str(self.root),
            "--dataset", str(dataset_path),
            "--k", "1",
            "--min-mrr", "0.5",
            "--output", str(output_path),
        ])
        self.assertEqual(status, 1)
        saved = json.loads(output_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["aggregate"]["mrr"], 0.0)

    def test_repository_synthetic_fixture(self):
        repo_root = Path(__file__).resolve().parents[1]
        fixture_workspace = repo_root / "EXAMPLES" / "research_benchmark_workspace"
        fixture_dataset = repo_root / "EXAMPLES" / "research_retrieval_benchmark.json"
        dataset = json.loads(fixture_dataset.read_text(encoding="utf-8"))
        report = benchmark(fixture_workspace, dataset, k=1)
        self.assertEqual(report["aggregate"]["mrr"], 1.0)
        self.assertEqual(report["aggregate"]["mean_recall_at_k"], 1.0)
        self.assertEqual(report["aggregate"]["query_count"], 4)


if __name__ == "__main__":
    unittest.main()
