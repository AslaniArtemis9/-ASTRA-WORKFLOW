import tempfile
import unittest
from pathlib import Path

from TOOLS.doctor_cli import run_doctor
from TOOLS.engineering_cli import init_workspace as init_engineering
from TOOLS.memory_cli import init_memory
from TOOLS.research_cli import paths, save


REPO_ROOT = Path(__file__).resolve().parents[1]


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name) / "workspace"

    def tearDown(self):
        self.tmp.cleanup()

    def initialize_all(self):
        research_root, sources, claims = paths(self.workspace / "research")
        research_root.mkdir(parents=True, exist_ok=True)
        save(sources, [])
        save(claims, [])
        init_engineering(self.workspace / "engineering")
        init_memory(self.workspace / "memory")

    def test_uninitialized_workspace_is_warning_not_failure(self):
        result = run_doctor(REPO_ROOT, self.workspace)
        self.assertEqual(result["status"], "WARN")
        self.assertEqual(result["summary"]["failures"], 0)

    def test_initialized_workspace_passes(self):
        self.initialize_all()
        result = run_doctor(REPO_ROOT, self.workspace)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["summary"]["failures"], 0)
        self.assertEqual(result["summary"]["warnings"], 0)

    def test_doctor_checks_hosted_adapter_contract(self):
        self.initialize_all()
        result = run_doctor(REPO_ROOT, self.workspace)
        check = next(x for x in result["checks"] if x["name"] == "hosted-api-contract")
        self.assertEqual(check["status"], "PASS")

    def test_missing_repository_root_fails_required_files(self):
        result = run_doctor(self.workspace, self.workspace)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(any(x["name"] == "repository-files" and x["status"] == "FAIL" for x in result["checks"]))


if __name__ == "__main__":
    unittest.main()
