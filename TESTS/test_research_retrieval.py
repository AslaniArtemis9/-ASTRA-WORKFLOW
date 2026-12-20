import json
import math
import tempfile
import unittest
from pathlib import Path

from TOOLS.research_retrieval import bm25, search, source_documents, tokenize


class ResearchRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        sources = [
            {
                "source_id": "S-1", "title": "Black hole accretion and event horizon",
                "source_type": "primary", "verification_status": "content_reviewed",
                "methods": "X-ray telescope observations", "limitations": "Limited sample",
                "claims_supported": ["C-1"],
            },
            {
                "source_id": "S-2", "title": "Plant photosynthesis under light",
                "source_type": "review", "verification_status": "metadata_checked",
                "methods": "Laboratory experiment", "limitations": "Greenhouse conditions",
                "claims_supported": ["C-2"],
            },
        ]
        claims = [
            {
                "claim_id": "C-1",
                "statement": "Matter heats in an accretion disk near a black hole",
                "rationale": "High-energy emission can be observed.",
            },
            {
                "claim_id": "C-2",
                "statement": "Chlorophyll absorbs light energy",
            },
        ]
        (self.root / "sources.json").write_text(
            json.dumps(sources), encoding="utf-8"
        )
        (self.root / "claims.json").write_text(
            json.dumps(claims), encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_title_and_linked_claims_retrieve_relevant_source(self):
        results = search(self.root, "black hole accretion disk", limit=5)
        self.assertEqual(results[0]["source"]["source_id"], "S-1")
        self.assertIn("accretion", results[0]["matched_terms"])
        self.assertEqual(results[0]["source"]["source_id"], "S-1")

    def test_filters_apply_before_ranking(self):
        results = search(self.root, "light", source_type="review")
        self.assertEqual([r["source"]["source_id"] for r in results], ["S-2"])

    def test_empty_query_and_invalid_limits(self):
        with self.assertRaises(ValueError):
            search(self.root, "   ")
        for invalid_limit in (0, 101, True, 1.5):
            with self.subTest(limit=invalid_limit):
                with self.assertRaises(ValueError):
                    search(self.root, "light", limit=invalid_limit)

    def test_persian_character_normalization(self):
        self.assertEqual(tokenize("كيهان"), tokenize("کیهان"))

    def test_field_specific_average_length_normalization(self):
        filler = ["background"] * 100
        documents = [
            {"fields": {
                "title": ["needle"], "authors": [], "methods": [],
                "limitations": [], "claims": filler,
            }},
            {"fields": {
                "title": ["needle", "extra", "extra", "extra"],
                "authors": [], "methods": [], "limitations": [], "claims": [],
            }},
        ]
        scores = bm25(["needle"], documents)
        score_by_index = {index: score for score, index, _ in scores}
        average_title_length = 2.5
        denominator = 1 + 1.5 * (1 - 0.75 + 0.75 * (1 / average_title_length))
        expected = 3.0 * math.log(1.2) * 2.5 / denominator
        self.assertAlmostEqual(score_by_index[0], expected, places=10)

    def test_bm25_parameters_are_validated(self):
        documents = source_documents(self.root)
        with self.assertRaises(ValueError):
            bm25(["light"], documents, k1=0)
        with self.assertRaises(ValueError):
            bm25(["light"], documents, b=1.1)

    def test_invalid_workspace_shapes_are_rejected(self):
        (self.root / "sources.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            source_documents(self.root)

        (self.root / "sources.json").write_text(
            json.dumps([{"source_id": "S-1", "claims_supported": "C-1"}]),
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            source_documents(self.root)

        (self.root / "sources.json").write_text(
            json.dumps([{"source_id": "S-1"}]), encoding="utf-8"
        )
        (self.root / "claims.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            source_documents(self.root)


if __name__ == "__main__":
    unittest.main()
