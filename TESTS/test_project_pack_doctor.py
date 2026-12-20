import json
import tempfile
import unittest
from pathlib import Path

from TOOLS.project_pack_doctor import validate_pack


class ProjectPackDoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project_dir = self.root / "CHATGPT_PROJECT"
        self.project_dir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def write_pack(self, entries):
        for entry in entries:
            path = self.root / entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Reference file\n", encoding="utf-8")
        manifest = {
            "schema_version": "1.0",
            "pack_version": "1.1.0",
            "astra_version": "1.2.1",
            "files": entries,
        }
        target = self.project_dir / "PROJECT_REFERENCE_MANIFEST.json"
        target.write_text(json.dumps(manifest), encoding="utf-8")
        return target

    def entry(self, file_id="instructions", path="INSTRUCTIONS.md"):
        return {"id": file_id, "path": path, "role": "Instructions", "required": True}

    def test_valid_pack_passes(self):
        result = validate_pack(self.write_pack([self.entry()]))
        self.assertEqual(result["status"], "PASS")

    def test_missing_required_file_fails(self):
        manifest = self.write_pack([self.entry()])
        (self.root / "INSTRUCTIONS.md").unlink()
        result = validate_pack(manifest)
        self.assertEqual(result["status"], "FAIL")

    def test_duplicate_id_and_path_fail(self):
        result = validate_pack(self.write_pack([self.entry(), self.entry()]))
        self.assertEqual(result["status"], "FAIL")

    def test_path_traversal_fails(self):
        result = validate_pack(self.write_pack([self.entry(path="../outside.md")]))
        self.assertEqual(result["status"], "FAIL")

    def test_invalid_version_fails(self):
        manifest = self.write_pack([self.entry()])
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["pack_version"] = "latest"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        result = validate_pack(manifest)
        self.assertEqual(result["status"], "FAIL")

    def test_invalid_utf8_fails(self):
        manifest = self.write_pack([self.entry()])
        (self.root / "INSTRUCTIONS.md").write_bytes(bytes([0xFF]))
        result = validate_pack(manifest)
        self.assertEqual(result["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
