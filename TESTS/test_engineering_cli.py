import tempfile
import unittest
from pathlib import Path

from TOOLS.engineering_cli import (
    add_change, add_issue, add_project, build_report, init_workspace,
    validate_issue, validate_project, validate_workspace,
)


class EngineeringEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = self.tmp.name
        init_workspace(self.ws)

    def tearDown(self):
        self.tmp.cleanup()

    def project(self):
        return {"project_id": "ASTRA-01", "name": "ASTRA", "objective": "Build a reliable workflow", "status": "active"}

    def issue(self):
        return {"issue_id": "BUG-01", "project_id": "ASTRA-01", "title": "Example defect", "description": "A reproducible example", "severity": "medium", "status": "open", "reproduction_steps": ["Run test"]}

    def test_init_creates_three_stores(self):
        root = Path(self.ws)
        self.assertTrue((root / "projects.json").exists())
        self.assertTrue((root / "issues.json").exists())
        self.assertTrue((root / "changes.json").exists())

    def test_add_project_and_duplicate_rejected(self):
        add_project(self.ws, self.project())
        with self.assertRaises(ValueError):
            add_project(self.ws, self.project())

    def test_issue_requires_existing_project(self):
        with self.assertRaisesRegex(ValueError, "unknown project_id"):
            add_issue(self.ws, self.issue())

    def test_add_issue_and_change(self):
        add_project(self.ws, self.project())
        add_issue(self.ws, self.issue())
        add_change(self.ws, {"change_id": "CHG-01", "project_id": "ASTRA-01", "title": "Add engineering register", "change_type": "feature", "summary": "Add project and issue tracking"})
        self.assertEqual(validate_workspace(self.ws), [])

    def test_invalid_severity_rejected(self):
        issue = self.issue(); issue["severity"] = "catastrophic-ish"
        self.assertIn("invalid severity", validate_issue(issue))

    def test_report_contains_records(self):
        add_project(self.ws, self.project())
        add_issue(self.ws, self.issue())
        report = build_report(self.ws)
        self.assertIn("ASTRA", report)
        self.assertIn("BUG-01", report)

    def test_project_validation(self):
        self.assertEqual(validate_project(self.project()), [])
        self.assertTrue(validate_project({"project_id": "x", "name": "", "objective": "", "status": "unknown"}))

    def test_workspace_validation_reports_non_object_records_without_crashing(self):
        root = Path(self.ws)
        (root / "projects.json").write_text('[null, {"project_id": [], "name": "Bad", "objective": "Bad", "status": "active"}]', encoding="utf-8")
        (root / "issues.json").write_text('[false]', encoding="utf-8")
        (root / "changes.json").write_text('[42]', encoding="utf-8")

        errors = validate_workspace(self.ws)

        self.assertTrue(any("project[0]: record must be a JSON object" in error for error in errors))
        self.assertTrue(any("project_id must be 2-64 safe characters" in error for error in errors))
        self.assertTrue(any("issue[0]: record must be a JSON object" in error for error in errors))
        self.assertTrue(any("change[0]: record must be a JSON object" in error for error in errors))

    def test_duplicate_change_rejected(self):
        add_project(self.ws, self.project())
        change = {"change_id": "CHG-01", "project_id": "ASTRA-01", "title": "Doc update", "change_type": "docs", "summary": "Update docs"}
        add_change(self.ws, change)
        with self.assertRaises(ValueError):
            add_change(self.ws, change)


if __name__ == "__main__":
    unittest.main()
