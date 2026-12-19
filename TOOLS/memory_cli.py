#!/usr/bin/env python3
"""ASTRA Central Memory Engine backed by Python's SQLite standard library."""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
PROJECT_STATUSES = {"planned", "active", "blocked", "completed", "cancelled"}
RECORD_TYPES = {"note", "decision", "assumption", "research", "lesson", "fact", "reference"}
CONFIDENCE_LEVELS = {"high", "medium", "low", "unknown"}
TASK_STATUSES = {"planned", "in_progress", "blocked", "completed", "cancelled"}
TASK_PRIORITIES = {"low", "medium", "high", "critical"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def database_path(workspace: str | Path) -> Path:
    return Path(workspace) / "astra_memory.sqlite3"


def _connect(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(f"memory database is not initialized: {path}")
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def init_memory(workspace: str | Path) -> Path:
    root = Path(workspace)
    root.mkdir(parents=True, exist_ok=True)
    path = database_path(root)
    with closing(sqlite3.connect(path, timeout=10)) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS projects (
            project_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            objective TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('planned','active','blocked','completed','cancelled')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS records (
            record_id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(project_id) ON DELETE SET NULL,
            record_type TEXT NOT NULL CHECK(record_type IN ('note','decision','assumption','research','lesson','fact','reference')),
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            source_ref TEXT NOT NULL DEFAULT '',
            confidence TEXT NOT NULL CHECK(confidence IN ('high','medium','low','unknown')),
            tags_json TEXT NOT NULL DEFAULT '[]',
            archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(project_id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL CHECK(status IN ('planned','in_progress','blocked','completed','cancelled')),
            priority TEXT NOT NULL CHECK(priority IN ('low','medium','high','critical')),
            due_date TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_records_project ON records(project_id);
        CREATE INDEX IF NOT EXISTS idx_records_type ON records(record_type);
        CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
        CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
        """)
        current = connection.execute("PRAGMA user_version").fetchone()[0]
        if current not in (0, SCHEMA_VERSION):
            raise ValueError(f"unsupported memory schema version: {current}")
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        connection.commit()
    return path


def _validate_id(value: Any, field: str) -> None:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ValueError(f"{field} must be 2-64 safe characters")


def add_project(workspace: str | Path, project: dict[str, Any]) -> None:
    _validate_id(project.get("project_id"), "project_id")
    for key in ("name", "objective"):
        if not isinstance(project.get(key), str) or not project[key].strip():
            raise ValueError(f"{key} is required")
    status = project.get("status", "active")
    if not isinstance(status, str) or status not in PROJECT_STATUSES:
        raise ValueError("invalid project status")
    timestamp = utc_now()
    with closing(_connect(database_path(workspace))) as connection:
        with connection:
            connection.execute(
                "INSERT INTO projects(project_id,name,objective,status,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                (project["project_id"], project["name"].strip(), project["objective"].strip(), status, timestamp, timestamp),
            )


def add_record(workspace: str | Path, record: dict[str, Any]) -> None:
    _validate_id(record.get("record_id"), "record_id")
    for key in ("title", "content"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError(f"{key} is required")
    record_type = record.get("record_type", "note")
    confidence = record.get("confidence", "unknown")
    if not isinstance(record_type, str) or record_type not in RECORD_TYPES:
        raise ValueError("invalid record_type")
    if not isinstance(confidence, str) or confidence not in CONFIDENCE_LEVELS:
        raise ValueError("invalid confidence")
    tags = record.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(item, str) for item in tags):
        raise ValueError("tags must be a list of strings")
    project_id = record.get("project_id")
    if project_id is not None and (not isinstance(project_id, str) or not project_id.strip()):
        raise ValueError("project_id must be a non-empty string or null")
    source_ref = record.get("source_ref", "")
    if not isinstance(source_ref, str):
        raise ValueError("source_ref must be a string")
    timestamp = utc_now()
    with closing(_connect(database_path(workspace))) as connection:
        with connection:
            connection.execute(
                """INSERT INTO records
                (record_id,project_id,record_type,title,content,source_ref,confidence,tags_json,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (record["record_id"], project_id, record_type, record["title"].strip(), record["content"].strip(),
                 source_ref, confidence, json.dumps(tags, ensure_ascii=False), timestamp, timestamp),
            )


def add_task(workspace: str | Path, task: dict[str, Any]) -> None:
    _validate_id(task.get("task_id"), "task_id")
    if not isinstance(task.get("title"), str) or not task["title"].strip():
        raise ValueError("title is required")
    status = task.get("status", "planned")
    priority = task.get("priority", "medium")
    if not isinstance(status, str) or status not in TASK_STATUSES:
        raise ValueError("invalid task status")
    if not isinstance(priority, str) or priority not in TASK_PRIORITIES:
        raise ValueError("invalid task priority")
    project_id = task.get("project_id")
    if project_id is not None and (not isinstance(project_id, str) or not project_id.strip()):
        raise ValueError("project_id must be a non-empty string or null")
    description = task.get("description", "")
    due_date = task.get("due_date", "")
    if not isinstance(description, str) or not isinstance(due_date, str):
        raise ValueError("description and due_date must be strings")
    timestamp = utc_now()
    with closing(_connect(database_path(workspace))) as connection:
        with connection:
            connection.execute(
                """INSERT INTO tasks
                (task_id,project_id,title,description,status,priority,due_date,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (task["task_id"], project_id, task["title"].strip(), description, status, priority, due_date, timestamp, timestamp),
            )


def search_memory(workspace: str | Path, query: str, limit: int = 20) -> list[dict[str, Any]]:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    pattern = f"%{query.strip()}%"
    hits: list[dict[str, Any]] = []
    with closing(_connect(database_path(workspace))) as connection:
        for row in connection.execute(
            """SELECT 'record' AS entity, record_id AS item_id, project_id, title, content AS excerpt, record_type AS category
            FROM records WHERE archived=0 AND (title LIKE ? OR content LIKE ? OR tags_json LIKE ?)
            ORDER BY updated_at DESC LIMIT ?""", (pattern, pattern, pattern, limit)
        ):
            hits.append(dict(row))
        remaining = max(0, limit - len(hits))
        if remaining:
            for row in connection.execute(
                """SELECT 'project' AS entity, project_id AS item_id, project_id, name AS title, objective AS excerpt, status AS category
                FROM projects WHERE name LIKE ? OR objective LIKE ? ORDER BY updated_at DESC LIMIT ?""",
                (pattern, pattern, remaining),
            ):
                hits.append(dict(row))
        remaining = max(0, limit - len(hits))
        if remaining:
            for row in connection.execute(
                """SELECT 'task' AS entity, task_id AS item_id, project_id, title, description AS excerpt, status AS category
                FROM tasks WHERE title LIKE ? OR description LIKE ? ORDER BY updated_at DESC LIMIT ?""",
                (pattern, pattern, remaining),
            ):
                hits.append(dict(row))
    return hits[:limit]


def validate_memory(workspace: str | Path) -> list[str]:
    path = database_path(workspace)
    if not path.exists():
        return [f"database not found: {path}"]
    errors: list[str] = []
    with closing(_connect(path)) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            errors.append(f"integrity_check: {integrity}")
        for row in connection.execute("PRAGMA foreign_key_check"):
            errors.append(f"foreign_key_check: {tuple(row)}")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version != SCHEMA_VERSION:
            errors.append(f"unsupported schema version: {version}")
        for row in connection.execute("SELECT record_id,tags_json FROM records"):
            try:
                tags = json.loads(row["tags_json"])
                if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
                    errors.append(f"record {row['record_id']}: invalid tags_json")
            except json.JSONDecodeError:
                errors.append(f"record {row['record_id']}: malformed tags_json")
    return errors



def backup_memory(workspace: str | Path, destination: str | Path) -> Path:
    source_path = database_path(workspace).resolve()
    target = Path(destination).resolve()
    if source_path == target:
        raise ValueError("backup destination must differ from the active database")
    if target.exists():
        raise FileExistsError(f"backup already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(_connect(source_path)) as source, closing(sqlite3.connect(target)) as backup:
        source.backup(backup)
        integrity = backup.execute("PRAGMA integrity_check").fetchone()[0]
        version = backup.execute("PRAGMA user_version").fetchone()[0]
        if integrity != "ok" or version != SCHEMA_VERSION:
            target.unlink(missing_ok=True)
            raise ValueError("created backup failed integrity or schema validation")
    return target


def restore_memory(workspace: str | Path, source: str | Path, overwrite: bool = False) -> Path:
    backup_path = Path(source).resolve()
    if not backup_path.is_file():
        raise FileNotFoundError(f"backup file does not exist: {backup_path}")
    root = Path(workspace)
    root.mkdir(parents=True, exist_ok=True)
    target = database_path(root).resolve()
    if backup_path == target:
        raise ValueError("restore source must differ from the active database")
    if target.exists() and not overwrite:
        raise FileExistsError("active database already exists; pass --overwrite to replace it")
    temporary = target.with_name(target.name + ".restore.tmp")
    if temporary.exists():
        raise FileExistsError(f"temporary restore file already exists: {temporary}")
    try:
        with closing(sqlite3.connect(backup_path)) as backup:
            integrity = backup.execute("PRAGMA integrity_check").fetchone()[0]
            version = backup.execute("PRAGMA user_version").fetchone()[0]
            foreign_errors = backup.execute("PRAGMA foreign_key_check").fetchall()
            if integrity != "ok" or version != SCHEMA_VERSION or foreign_errors:
                raise ValueError("backup failed integrity, schema, or foreign-key validation")
            with closing(sqlite3.connect(temporary)) as restored:
                backup.backup(restored)
                restored_integrity = restored.execute("PRAGMA integrity_check").fetchone()[0]
                if restored_integrity != "ok":
                    raise ValueError("restored database failed integrity_check")
        temporary.replace(target)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return target


def build_report(workspace: str | Path) -> str:
    with closing(_connect(database_path(workspace))) as connection:
        project_count = connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        record_count = connection.execute("SELECT COUNT(*) FROM records WHERE archived=0").fetchone()[0]
        task_rows = connection.execute("SELECT status, COUNT(*) AS n FROM tasks GROUP BY status ORDER BY status").fetchall()
        project_rows = connection.execute("SELECT project_id,name,status FROM projects ORDER BY updated_at DESC").fetchall()
        recent_records = connection.execute(
            "SELECT record_id,project_id,record_type,title,confidence FROM records WHERE archived=0 ORDER BY updated_at DESC LIMIT 10"
        ).fetchall()
    lines = ["# ASTRA Central Memory Report", "", f"Generated (UTC): {utc_now()}", "", "## Summary", "",
             f"- Projects: {project_count}", f"- Active records: {record_count}", "",
             "## Task status", ""]
    lines += [f"- {row['status']}: {row['n']}" for row in task_rows] or ["_No tasks registered._"]
    lines += ["", "## Projects", ""]
    lines += [f"- **{row['project_id']} — {row['name']}** ({row['status']})" for row in project_rows] or ["_No projects registered._"]
    lines += ["", "## Recent memory records", ""]
    lines += [f"- **{row['record_id']} — {row['title']}** ({row['record_type']}; confidence: {row['confidence']}; project: {row['project_id'] or 'unlinked'})" for row in recent_records] or ["_No records registered._"]
    lines += ["", "> This report summarizes explicitly stored local records. It does not infer, verify, or automatically collect memories from ChatGPT conversations.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ASTRA SQLite central memory")
    parser.add_argument("--workspace", default="./astra_workspace/memory")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    for command in ("add-project", "add-record", "add-task"):
        item = sub.add_parser(command)
        item.add_argument("--input", required=True)
    search = sub.add_parser("search")
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=20)
    sub.add_parser("validate")
    backup = sub.add_parser("backup")
    backup.add_argument("--output", required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("--input", required=True)
    restore.add_argument("--overwrite", action="store_true", help="explicitly replace the current database")
    report = sub.add_parser("report")
    report.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            print(f"Initialized: {init_memory(args.workspace)}")
        elif args.command in {"add-project", "add-record", "add-task"}:
            value = json.loads(Path(args.input).read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                raise ValueError("input JSON must be an object")
            action = {"add-project": add_project, "add-record": add_record, "add-task": add_task}[args.command]
            action(args.workspace, value)
            print("Memory record added.")
        elif args.command == "search":
            hits = search_memory(args.workspace, args.query, args.limit)
            print(json.dumps(hits, ensure_ascii=False, indent=2))
        elif args.command == "validate":
            errors = validate_memory(args.workspace)
            if errors:
                print("\n".join(errors), file=sys.stderr)
                return 1
            print("Memory database is valid.")
        elif args.command == "backup":
            print(f"Backup created: {backup_memory(args.workspace, args.output)}")
        elif args.command == "restore":
            print(f"Database restored: {restore_memory(args.workspace, args.input, args.overwrite)}")
        elif args.command == "report":
            value = build_report(args.workspace)
            if args.output:
                target = Path(args.output)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value, encoding="utf-8")
                print(f"Report written: {target}")
            else:
                print(value)
        return 0
    except (OSError, ValueError, sqlite3.Error, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
