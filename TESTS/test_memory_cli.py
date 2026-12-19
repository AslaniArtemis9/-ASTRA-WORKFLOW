import sqlite3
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
