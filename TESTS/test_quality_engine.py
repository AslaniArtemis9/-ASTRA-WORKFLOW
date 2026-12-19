import unittest

from TOOLS.quality_engine import audit_execution, render_markdown


def success_step(step_id, engine="engineering", operation="validate", result=None):
    return {
        "step_id": step_id, "engine": engine, "operation": operation,
        "status": "success", "started_at": "2026-01-01T00:00:00+00:00",
        "finished_at": "2026-01-01T00:00:01+00:00", "duration_seconds": 1.0,
        "result": result if result is not None else {"valid": True},
    }


class QualityEngineTests(unittest.TestCase):
    def report(self):
        steps = [
            success_step("r", "research", "validate", {"sources": 0, "claims": 0}),
            success_step("d", "reasoning", "analyze", {"human_review_required": True}),
            success_step("e", "engineering", "validate", {"valid": True}),
            success_step("m", "memory", "validate", {"valid": True}),
        ]
        return {
            "workflow_id": "WF-QUALITY", "status": "success",
            "summary": {"total": 4, "success": 4, "failed": 0, "skipped": 0},
            "steps": steps,
        }

    def test_complete_workflow_passes(self):
        result = audit_execution(self.report(), ["research", "reasoning", "engineering", "memory"])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["counts"]["findings"], 0)

    def test_failed_step_fails_gate(self):
        report = self.report()
        report["steps"][0]["status"] = "failed"
        report["steps"][0]["error"] = "Example failure"
        report["summary"].update({"success": 3, "failed": 1})
        report["status"] = "failed"
        self.assertEqual(audit_execution(report)["status"], "FAIL")

    def test_missing_required_engine_fails_gate(self):
        report = self.report()
        report["steps"] = report["steps"][:3]
        report["summary"] = {"total": 3, "success": 3, "failed": 0, "skipped": 0}
        result = audit_execution(report, ["memory"])
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("REQUIRED_ENGINE_MISSING", [x["code"] for x in result["findings"]])

    def test_reasoning_without_human_review_flag_fails(self):
        report = self.report()
        report["steps"][1]["result"] = {"winner_ids": ["A"]}
        result = audit_execution(report)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("HUMAN_REVIEW_FLAG_MISSING", [x["code"] for x in result["findings"]])

    def test_skipped_step_warns(self):
        report = self.report()
        report["steps"][3]["status"] = "skipped"
        report["steps"][3]["reason"] = "Not selected"
        report["summary"].update({"success": 3, "skipped": 1})
        result = audit_execution(report)
        self.assertEqual(result["status"], "WARN")

    def test_summary_mismatch_fails(self):
        report = self.report()
        report["summary"]["total"] = 99
        self.assertEqual(audit_execution(report)["status"], "FAIL")

    def test_duplicate_step_identifier_fails(self):
        report = self.report()
        report["steps"][1]["step_id"] = "r"
        result = audit_execution(report)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("STEP_ID_DUPLICATE", [x["code"] for x in result["findings"]])

    def test_rendered_report_contains_limitations(self):
        result = audit_execution(self.report())
        markdown = render_markdown(result)
        self.assertIn("PASS", markdown)
        self.assertIn("does not prove scientific claims", markdown)

    def test_invalid_report_rejected(self):
        with self.assertRaises(ValueError):
            audit_execution([])

    def test_unhashable_status_is_reported_not_crashed(self):
        report = self.report()
        report["steps"][0]["status"] = ["success"]
        result = audit_execution(report)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("STEP_STATUS_INVALID", [x["code"] for x in result["findings"]])


if __name__ == "__main__":
    unittest.main()
