import json
import tempfile
import unittest
from pathlib import Path

from TOOLS.workflow_engine import run_workflow, validate_manifest


class WorkflowEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "case.json").write_text(json.dumps({
            "case_id": "CASE-1", "title": "Sample", "decision_question": "Choose",
            "objective": "Test orchestration",
            "criteria": [{"id": "cost", "name": "Cost", "weight": 1, "direction": "minimize"}],
            "alternatives": [
                {"id": "a", "name": "A", "scores": {"cost": 2}},
                {"id": "b", "name": "B", "scores": {"cost": 4}}
            ],
            "assumptions": [], "constraints": [], "limitations": []
        }), encoding="utf-8")
        (self.root / "research_source.json").write_text(json.dumps({
            "source_id": "SRC-1", "title": "Synthetic source fixture",
            "authors_or_institution": "ASTRA tests", "publication_date": "2026",
            "url_or_doi": "https://example.org/fixture", "source_type": "primary",
            "claims_supported": ["CLM-1"], "methods": "Synthetic test data",
            "limitations": "Not a real publication", "verification_status": "metadata_checked"
        }), encoding="utf-8")
        (self.root / "research_claim.json").write_text(json.dumps({
            "claim_id": "CLM-1", "statement": "The test claim links to its source.",
            "confidence": "medium", "supporting_sources": ["SRC-1"],
            "contradicting_sources": [], "rationale": "Synthetic integration fixture."
        }), encoding="utf-8")
        (self.root / "project.json").write_text(json.dumps({
            "project_id": "ASTRA-06", "name": "ASTRA", "objective": "Test", "status": "active"
        }), encoding="utf-8")
        (self.root / "issue.json").write_text(json.dumps({
            "issue_id": "ISSUE-01", "project_id": "ASTRA-06", "title": "Example",
            "description": "Example issue", "severity": "low", "status": "open"
        }), encoding="utf-8")
        (self.root / "memory_project.json").write_text(json.dumps({
            "project_id": "MEM-01", "name": "Memory sample", "objective": "Test searchable records", "status": "active"
        }), encoding="utf-8")
        (self.root / "memory_record.json").write_text(json.dumps({
            "record_id": "REC-01", "project_id": "MEM-01", "record_type": "note",
            "title": "Evidence traceability", "content": "Store source references and uncertainty"
        }), encoding="utf-8")
        (self.root / "memory_task.json").write_text(json.dumps({
            "task_id": "TASK-01", "project_id": "MEM-01", "title": "Verify source links",
            "description": "Test central-memory task storage", "priority": "high"
        }), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_manifest_validation_accepts_known_operations(self):
        manifest = {"workflow_id": "WF-1", "title": "Test", "steps": [
            {"id": "s1", "engine": "engineering", "operation": "init"}
        ]}
        self.assertEqual(validate_manifest(manifest), [])

    def test_manifest_rejects_unknown_and_shell_operations(self):
        manifest = {"workflow_id": "WF-1", "title": "Test", "steps": [
            {"id": "s1", "engine": "system", "operation": "exec", "command": "echo unsafe"}
        ]}
        self.assertTrue(validate_manifest(manifest))

    def test_manifest_rejects_duplicate_step_ids(self):
        manifest = {"workflow_id": "WF-1", "title": "Test", "steps": [
            {"id": "same", "engine": "engineering", "operation": "init"},
            {"id": "same", "engine": "research", "operation": "init"}
        ]}
        self.assertTrue(any("duplicate step id" in e for e in validate_manifest(manifest)))

    def test_full_workflow_runs_research_reasoning_and_engineering(self):
        manifest = {
            "workflow_id": "WF-INTEGRATION", "title": "Four-engine integration with research evidence",
            "workspace": "runtime",
            "required_engines": ["research", "reasoning", "engineering", "memory"],
            "steps": [
                {"id": "research-init", "engine": "research", "operation": "init"},
                {"id": "research-source", "engine": "research", "operation": "add-source", "input": "research_source.json"},
                {"id": "research-claim", "engine": "research", "operation": "add-claim", "input": "research_claim.json"},
                {"id": "research-check", "engine": "research", "operation": "validate"},
                {"id": "research-report", "engine": "research", "operation": "report", "output": "reports/research.md"},
                {"id": "reasoning-analysis", "engine": "reasoning", "operation": "analyze",
                 "input": "case.json", "output": "reports/decision.md", "json_output": "reports/decision.json"},
                {"id": "engineering-init", "engine": "engineering", "operation": "init"},
                {"id": "engineering-project", "engine": "engineering", "operation": "add-project", "input": "project.json"},
                {"id": "engineering-issue", "engine": "engineering", "operation": "add-issue", "input": "issue.json"},
                {"id": "engineering-check", "engine": "engineering", "operation": "validate"},
                {"id": "engineering-report", "engine": "engineering", "operation": "report", "output": "reports/engineering.md"},
                {"id": "memory-init", "engine": "memory", "operation": "init"},
                {"id": "memory-project", "engine": "memory", "operation": "add-project", "input": "memory_project.json"},
                {"id": "memory-record", "engine": "memory", "operation": "add-record", "input": "memory_record.json"},
                {"id": "memory-task", "engine": "memory", "operation": "add-task", "input": "memory_task.json"},
                {"id": "memory-search", "engine": "memory", "operation": "search", "query": "traceability"},
                {"id": "memory-check", "engine": "memory", "operation": "validate"},
                {"id": "memory-report", "engine": "memory", "operation": "report", "output": "reports/memory.md"}
            ]
        }
        result = run_workflow(manifest, self.root)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["summary"]["failed"], 0)
        self.assertEqual(result["summary"]["success"], 18)
        self.assertEqual(result["quality"]["status"], "PASS")
        self.assertTrue((self.root / "runtime/reports/research.md").exists())
        self.assertTrue((self.root / "runtime/reports/decision.md").exists())
        self.assertTrue((self.root / "runtime/reports/decision.json").exists())
        self.assertTrue((self.root / "runtime/reports/engineering.md").exists())
        self.assertTrue((self.root / "runtime/reports/memory.md").exists())
        research_step = next(step for step in result["steps"] if step["step_id"] == "research-check")
        self.assertEqual(research_step["result"], {"sources": 1, "claims": 1})
        research_report = (self.root / "runtime/reports/research.md").read_text(encoding="utf-8")
        self.assertIn("The test claim links to its source.", research_report)
        memory_step = next(step for step in result["steps"] if step["step_id"] == "memory-search")
        self.assertEqual(memory_step["result"]["count"], 1)

    def test_failure_stops_following_steps_by_default(self):
        manifest = {
            "workflow_id": "WF-FAIL", "title": "Failure propagation",
            "steps": [
                {"id": "bad", "engine": "reasoning", "operation": "validate", "input": "missing.json"},
                {"id": "later", "engine": "engineering", "operation": "init"}
            ]
        }
        result = run_workflow(manifest, self.root)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["steps"][0]["status"], "failed")
        self.assertEqual(result["steps"][1]["status"], "skipped")

    def test_path_traversal_is_rejected(self):
        manifest = {
            "workflow_id": "WF-PATH", "title": "Path policy",
            "steps": [{"id": "r", "engine": "reasoning", "operation": "validate", "input": "../outside.json"}]
        }
        with self.assertRaisesRegex(ValueError, "Invalid workflow manifest"):
            run_workflow(manifest, self.root)

    def test_partial_run_is_not_reported_as_success(self):
        manifest = {
            "workflow_id": "WF-PARTIAL", "title": "Partial",
            "stop_on_error": False,
            "steps": [
                {"id": "bad", "engine": "reasoning", "operation": "validate", "input": "missing.json"},
                {"id": "ok", "engine": "engineering", "operation": "init"}
            ]
        }
        result = run_workflow(manifest, self.root)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["steps"][1]["status"], "success")


if __name__ == "__main__":
    unittest.main()
