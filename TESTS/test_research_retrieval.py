import tempfile
import unittest
from pathlib import Path

from TOOLS.research_retrieval import search, tokenize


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
            {"claim_id": "C-1", "statement": "Matter heats in an accretion disk near a black hole",
             "rationale": "High-energy emission can be observed."},
            {"claim_id": "C-2", "statement": "Chlorophyll absorbs light energy"},
        ]
        (self.root / "sources.json").write_text(__import__("json").dumps(sources), encoding="utf-8")
        (self.root / "claims.json").write_text(__import__("json").dumps(claims), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_title_and_linked_claims_retrieve_relevant_source(self):
        results = search(self.root, "black hole accretion disk", limit=5)
        self.assertEqual(results[0]["source"]["source_id"], "S-1")
        self.assertIn("accretion", results[0]["matched_terms"])

    def test_filters_apply_before_ranking(self):
        results = search(self.root, "light", source_type="review")
        self.assertEqual([r["source"]["source_id"] for r in results], ["S-2"])

    def test_empty_or_invalid_query_and_limit(self):
        with self.assertRaises(ValueError):
            search(self.root, "   ")
        with self.assertRaises(ValueError):
            search(self.root, "light", limit=101)

    def test_persian_character_normalization(self):
        self.assertEqual(tokenize("كيهان"), tokenize("کیهان"))


if __name__ == "__main__":
    unittest.main()
