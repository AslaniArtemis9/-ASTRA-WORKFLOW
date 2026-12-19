import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from TOOLS.reasoning_engine import analyze_case, render_markdown, validate_case

ROOT = Path(__file__).resolve().parents[1]


def sample_case():
    return {
        "case_id": "DEMO-001",
        "title": "Selecting a learning platform",
        "decision_question": "Which platform best meets the stated needs?",
        "objective": "Choose a maintainable platform under the available constraints.",
        "constraints": ["Must support offline export", "Budget is limited"],
        "criteria": [
            {"id": "cost", "name": "Cost efficiency", "weight": 2, "direction": "maximize"},
            {"id": "support", "name": "Documentation and support", "weight": 3, "direction": "maximize"},
            {"id": "lockin", "name": "Vendor lock-in exposure", "weight": 1, "direction": "minimize"},
        ],
        "alternatives": [
            {"id": "A", "name": "Platform A", "scores": {"cost": 4, "support": 4, "lockin": 2}, "risks": ["Small support team"]},
            {"id": "B", "name": "Platform B", "scores": {"cost": 3, "support": 5, "lockin": 4}, "risks": []},
            {"id": "C", "name": "Platform C", "scores": {"cost": 5, "support": 2, "lockin": 1}, "risks": ["Limited documentation"]},
        ],
        "assumptions": [
            {"id": "ASM-1", "statement": "Export capability works as documented", "status": "unverified", "impact": "high", "evidence_refs": []}
        ],
        "limitations": ["Scores are preliminary analyst judgments."],
    }


class ReasoningEngineTests(unittest.TestCase):
    def test_valid_case(self):
        self.assertEqual(validate_case(sample_case()), [])

    def test_weight_normalization(self):
        result = analyze_case(sample_case())
        self.assertAlmostEqual(sum(result["normalized_weights"].values()), 1.0)

    def test_minimize_direction_is_inverted(self):
        result = analyze_case(sample_case())
        contributions = {row["alternative_id"]: row["contributions"]["lockin"]["adjusted_score"] for row in result["ranking"]}
        self.assertEqual(contributions["B"], 1.0)
        self.assertEqual(contributions["C"], 4.0)

    def test_duplicate_criterion_id_rejected(self):
        case = sample_case()
        case["criteria"][1]["id"] = "cost"
        self.assertTrue(any("unique" in error for error in validate_case(case)))

    def test_missing_score_rejected(self):
        case = sample_case()
        del case["alternatives"][0]["scores"]["support"]
        self.assertTrue(any("missing scores" in error for error in validate_case(case)))

    def test_high_impact_unverified_assumption_flagged(self):
        result = analyze_case(sample_case())
        self.assertEqual(result["high_impact_unverified_assumptions"], ["ASM-1"])

    def test_report_contains_caveats_and_sensitivity(self):
        report = render_markdown(analyze_case(sample_case()))
        self.assertIn("Sensitivity analysis", report)
        self.assertIn("not probabilities", report)
        self.assertIn("Human review", report)

    def test_zero_total_weights_rejected(self):
        case = sample_case()
        for criterion in case["criteria"]:
            criterion["weight"] = 0
        self.assertTrue(any("greater than zero" in error for error in validate_case(case)))

    def test_report_contains_raw_score_matrix_and_risks(self):
        report = render_markdown(analyze_case(sample_case()))
        self.assertIn("Score matrix", report)
        self.assertIn("Small support team", report)

    def test_non_string_limitations_rejected(self):
        case = sample_case()
        case["limitations"] = "not-a-list"
        self.assertTrue(any("limitations" in error for error in validate_case(case)))

    def test_cli_writes_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "case.json"
            report_path = Path(directory) / "report.md"
            json_path = Path(directory) / "result.json"
            input_path.write_text(json.dumps(sample_case()), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(ROOT / "TOOLS" / "reasoning_cli.py"), "analyze",
                 "--input", str(input_path), "--output", str(report_path), "--json-output", str(json_path)],
                cwd=ROOT, capture_output=True, text=True, check=False
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(report_path.exists())
            self.assertTrue(json_path.exists())


if __name__ == "__main__":
    unittest.main()
