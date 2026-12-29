import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from TOOLS.memory_cli import (
    add_project, add_record, add_task, backup_memory, build_report, init_memory,
    restore_memory, search_memory, validate_memory,
)


class CentralMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name) / "memory"
        init_memory(self.workspace)

    def tearDown(self):
        self.tmp.cleanup()

    def project(self):
        return {"project_id": "ASTRA-01", "name": "ASTRA Workflow", "objective": "Coordinate scientific research", "status": "active"}

    def test_init_creates_sqlite_database(self):
        self.assertTrue((self.workspace / "astra_memory.sqlite3").exists())
        self.assertEqual(validate_memory(self.workspace), [])

    def test_add_and_find_project_record_and_task(self):
        add_project(self.workspace, self.project())
        add_record(self.workspace, {
            "record_id": "DEC-001", "project_id": "ASTRA-01", "record_type": "decision",
            "title": "Research protocol", "content": "Use traceable scientific evidence",
            "confidence": "high", "tags": ["research", "evidence"]
        })
        add_task(self.workspace, {
            "task_id": "TASK-001", "project_id": "ASTRA-01", "title": "Review sources",
            "description": "Check methods and limitations", "priority": "high"
        })
        hits = search_memory(self.workspace, "evidence")
        self.assertTrue(any(hit["item_id"] == "DEC-001" for hit in hits))
        self.assertEqual(validate_memory(self.workspace), [])

    def test_duplicate_primary_key_rejected(self):
        add_project(self.workspace, self.project())
        with self.assertRaises(sqlite3.IntegrityError):
            add_project(self.workspace, self.project())

    def test_foreign_key_requires_project(self):
        with self.assertRaises(sqlite3.IntegrityError):
            add_record(self.workspace, {
                "record_id": "NOTE-001", "project_id": "MISSING", "title": "Orphan",
                "content": "Must not save"
            })

    def test_invalid_record_type_rejected(self):
        with self.assertRaises(ValueError):
            add_record(self.workspace, {"record_id": "NOTE-001", "title": "Invalid", "content": "x", "record_type": "made-up"})

    def test_report_contains_stored_data(self):
        add_project(self.workspace, self.project())
        add_record(self.workspace, {"record_id": "NOTE-001", "project_id": "ASTRA-01", "title": "Evidence note", "content": "A stored note"})
        report = build_report(self.workspace)
        self.assertIn("ASTRA Workflow", report)
        self.assertIn("Evidence note", report)

    def test_search_limit_is_validated(self):
        with self.assertRaises(ValueError):
            search_memory(self.workspace, "anything", 0)

    def test_task_status_and_priority_constraints(self):
        with self.assertRaises(ValueError):
            add_task(self.workspace, {"task_id": "TASK-001", "title": "Bad task", "status": "unknown"})

    def test_workspace_requires_initialization(self):
        missing = self.workspace.parent / "missing"
        self.assertTrue(validate_memory(missing))

    def test_committed_memory_survives_abrupt_process_exit_and_restart(self):
        workspace = self.workspace.parent / "process-restart-memory"
        repo_root = Path(__file__).resolve().parents[1]
        writer = (
            "import os, sys; "
            "from TOOLS.memory_cli import init_memory, add_project; "
            "root = sys.argv[1]; "
            "init_memory(root); "
            "add_project(root, {"
            "'project_id': 'PROCESS-01', "
            "'name': 'Process restart durability', "
            "'objective': 'Verify committed SQLite data after process exit', "
            "'status': 'active'}); "
            "os._exit(0)"
        )
        write_result = subprocess.run(
            [sys.executable, "-c", writer, str(workspace)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(write_result.returncode, 0, write_result.stderr)

        reader = (
            "import json, sys; "
            "from TOOLS.memory_cli import validate_memory, search_memory; "
            "root = sys.argv[1]; "
            "errors = validate_memory(root); "
            "hits = search_memory(root, 'Process restart durability'); "
            "print(json.dumps({"
            "'errors': errors, "
            "'found': any(hit['item_id'] == 'PROCESS-01' for hit in hits)}))"
        )
        read_result = subprocess.run(
            [sys.executable, "-c", reader, str(workspace)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(read_result.returncode, 0, read_result.stderr)
        outcome = json.loads(read_result.stdout)
        self.assertEqual(outcome["errors"], [])
        self.assertTrue(outcome["found"])

    def test_backup_and_restore_preserve_records(self):
        add_project(self.workspace, self.project())
        add_record(self.workspace, {
            "record_id": "BACKUP-01", "project_id": "ASTRA-01",
            "title": "Backup test", "content": "Persist this memory"
        })
        backup = backup_memory(self.workspace, self.workspace.parent / "memory-backup.sqlite3")
        restored_workspace = self.workspace.parent / "restored"
        restored_db = restore_memory(restored_workspace, backup)
        self.assertTrue(restored_db.exists())
        self.assertEqual(validate_memory(restored_workspace), [])
        hits = search_memory(restored_workspace, "Persist this memory")
        self.assertTrue(any(hit["item_id"] == "BACKUP-01" for hit in hits))

    def test_restore_refuses_overwrite_without_explicit_flag(self):
        backup = backup_memory(self.workspace, self.workspace.parent / "protected-backup.sqlite3")
        with self.assertRaises(FileExistsError):
            restore_memory(self.workspace, backup, overwrite=False)

    def test_restore_overwrite_requires_explicit_flag_and_succeeds(self):
        add_project(self.workspace, self.project())
        backup = backup_memory(self.workspace, self.workspace.parent / "replace-backup.sqlite3")
        restored = restore_memory(self.workspace, backup, overwrite=True)
        self.assertTrue(restored.exists())
        self.assertEqual(validate_memory(self.workspace), [])


if __name__ == "__main__":
    unittest.main()
