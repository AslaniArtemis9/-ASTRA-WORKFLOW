import json
import tempfile
import unittest
from pathlib import Path

from TOOLS.project_pack_consistency import check_pack


class ProjectPackConsistencyTests(unittest.TestCase):
    def make_pack(self, root: Path):
        (root / "CHATGPT_PROJECT").mkdir()
        (root / "CHATGPT_PROJECT" / "PROJECT_REFERENCE_MANIFEST.json").write_text(
            json.dumps({
                "astra_version": "1.2.1",
                "pack_version": "1.1.0",
                "files": [
                    {"path": "ASTRA_PROJECT_INSTRUCTIONS_FA.md", "required": True},
                    {"path": "CHATGPT_PROJECT/ASTRA_PROJECT_HANDBOOK_FA.md", "required": True},
                    {"path": "CHATGPT_PROJECT/ASTRA_CAPABILITY_REGISTER_FA.md", "required": True},
                    {"path": "CHATGPT_PROJECT/ASTRA_REFERENCE_GOVERNANCE_FA.md", "required": True},
                ],
            }), encoding="utf-8")
        (root / "ASTRA_PROJECT_INSTRUCTIONS_FA.md").write_text(
            "ASTRA_PROJECT_INSTRUCTIONS_FA.md ASTRA_PROJECT_HANDBOOK_FA.md "
            "ASTRA_CAPABILITY_REGISTER_FA.md ASTRA_REFERENCE_GOVERNANCE_FA.md",
            encoding="utf-8")
        (root / "CHATGPT_PROJECT/ASTRA_PROJECT_HANDBOOK_FA.md").write_text("ASTRA WORKFLOW 1.2.1 pack 1.1.0", encoding="utf-8")
        (root / "CHATGPT_PROJECT/ASTRA_CAPABILITY_REGISTER_FA.md").write_text(
            "ASTRA WORKFLOW 1.2.1 pack 1.1.0", encoding="utf-8")
        (root / "CHATGPT_PROJECT/ASTRA_REFERENCE_GOVERNANCE_FA.md").write_text(
            "ASTRA WORKFLOW 1.2.1 pack 1.1.0", encoding="utf-8")

    def test_consistent_pack_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_pack(root)
            self.assertEqual(check_pack(root)["status"], "PASS")

    def test_missing_required_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_pack(root)
            (root / "CHATGPT_PROJECT/ASTRA_REFERENCE_GOVERNANCE_FA.md").unlink()
            self.assertEqual(check_pack(root)["status"], "FAIL")

    def test_missing_instruction_reference_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_pack(root)
            path = root / "ASTRA_PROJECT_INSTRUCTIONS_FA.md"
            path.write_text("only one file", encoding="utf-8")
            self.assertEqual(check_pack(root)["status"], "FAIL")

    def test_handbook_pack_version_drift_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_pack(root)
            path = root / "CHATGPT_PROJECT/ASTRA_PROJECT_HANDBOOK_FA.md"
            path.write_text("ASTRA WORKFLOW 1.2.1 pack 1.0.0", encoding="utf-8")
            self.assertEqual(check_pack(root)["status"], "FAIL")

    def test_version_drift_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_pack(root)
            path = root / "CHATGPT_PROJECT/ASTRA_CAPABILITY_REGISTER_FA.md"
            path.write_text("ASTRA WORKFLOW 1.2.0 pack 1.0.0", encoding="utf-8")
            self.assertEqual(check_pack(root)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
