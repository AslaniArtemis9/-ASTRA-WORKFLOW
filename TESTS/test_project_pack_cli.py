import json
import tempfile
import unittest
from pathlib import Path

from TOOLS.project_pack_cli import validate_manifest


class ProjectPackManifestTests(unittest.TestCase):
    def _write_fixture(self, root: Path, *, required_files=None, canonical_order=None):
        (root / "CHATGPT_PROJECT").mkdir(exist_ok=True)
        (root / "VERSION").write_text("1.3.0\\n", encoding="utf-8")
        (root / "ASTRA_PROJECT_INSTRUCTIONS_FA.md").write_text("# Instructions\n", encoding="utf-8")
        (root / "CHATGPT_PROJECT" / "HANDBOOK.md").write_text("# Handbook\n", encoding="utf-8")
        required = required_files or [
            {"path": "ASTRA_PROJECT_INSTRUCTIONS_FA.md", "role": "instructions", "authority": 1},
            {"path": "CHATGPT_PROJECT/HANDBOOK.md", "role": "handbook", "authority": 2},
        ]
        data = {
            "schema_version": "1.0",
            "pack_version": "test",
            "astra_version": "1.3.0",
            "title": "Test pack",
            "canonical_order": canonical_order or [x["path"] for x in required],
            "required_files": required,
            "update_policy": {
                "verify_repository_version_before_upload": True,
                "replace_project_files_after_merge_only": True,
                "do_not_claim_automatic_project_sync": True,
                "do_not_claim_python_or_sqlite_execution_from_file_upload": True,
            },
            "compatibility": {"project_file_upload_is_context_only": True},
        }
        manifest = root / "CHATGPT_PROJECT" / "reference-pack.json"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        return manifest

    def test_valid_manifest_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self._write_fixture(root)
            self.assertEqual(validate_manifest(manifest), [])

    def test_missing_required_file_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self._write_fixture(
                root,
                required_files=[
                    {"path": "missing.md", "role": "missing", "authority": 1}
                ],
                canonical_order=["missing.md"],
            )
            self.assertTrue(any("missing" in error.lower() for error in validate_manifest(manifest)))

    def test_parent_traversal_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self._write_fixture(
                root,
                required_files=[{"path": "../escape.md", "role": "bad", "authority": 1}],
                canonical_order=["../escape.md"],
            )
            self.assertTrue(any("unsafe" in error.lower() for error in validate_manifest(manifest)))

    def test_version_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self._write_fixture(root)
            (root / "VERSION").write_text("1.2.1\\n", encoding="utf-8")
            self.assertTrue(any("VERSION" in error for error in validate_manifest(manifest)))

    def test_duplicate_canonical_order_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self._write_fixture(root, canonical_order=[
                "ASTRA_PROJECT_INSTRUCTIONS_FA.md",
                "ASTRA_PROJECT_INSTRUCTIONS_FA.md",
            ])
            self.assertTrue(any("duplicate" in error.lower() for error in validate_manifest(manifest)))


if __name__ == "__main__":
    unittest.main()
