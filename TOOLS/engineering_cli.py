#!/usr/bin/env python3
"""ASTRA Engineering Engine: lightweight project, issue, and change register."""
from __future__ import annotations
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATUSES = {"planned", "active", "blocked", "completed", "cancelled"}
SEVERITIES = {"low", "medium", "high", "critical"}
ISSUE_STATUSES = {"open", "in_progress", "resolved", "closed"}
CHANGE_TYPES = {"feature", "fix", "refactor", "docs", "test", "security", "other"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def workspace_paths(workspace: str | Path) -> tuple[Path, Path, Path, Path]:
    root = Path(workspace)
    return root, root / "projects.json", root / "issues.json", root / "changes.json"


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_save(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def valid_id(value: Any) -> bool:
    return isinstance(value, str) and bool(ID_RE.fullmatch(value))


def validate_project(project: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("project_id", "name", "objective", "status"):
        if not isinstance(project.get(key), str) or not project[key].strip():
            errors.append(f"missing/invalid {key}")
    if "project_id" in project and not valid_id(project["project_id"]):
        errors.append("project_id must be 2-64 safe characters")
    if project.get("status") not in STATUSES:
        errors.append("invalid status")
    if not isinstance(project.get("tags", []), list) or not all(isinstance(x, str) for x in project.get("tags", [])):
        errors.append("tags must be a list of strings")
    return errors


def validate_issue(issue: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("issue_id", "project_id", "title", "description", "severity", "status"):
        if not isinstance(issue.get(key), str) or not issue[key].strip():
            errors.append(f"missing/invalid {key}")
    if "issue_id" in issue and not valid_id(issue["issue_id"]):
        errors.append("issue_id must be 2-64 safe characters")
    if issue.get("severity") not in SEVERITIES:
        errors.append("invalid severity")
    if issue.get("status") not in ISSUE_STATUSES:
        errors.append("invalid issue status")
    if not isinstance(issue.get("reproduction_steps", []), list) or not all(isinstance(x, str) for x in issue.get("reproduction_steps", [])):
        errors.append("reproduction_steps must be a list of strings")
    return errors


def validate_change(change: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("change_id", "project_id", "title", "change_type", "summary"):
        if not isinstance(change.get(key), str) or not change[key].strip():
            errors.append(f"missing/invalid {key}")
    if "change_id" in change and not valid_id(change["change_id"]):
        errors.append("change_id must be 2-64 safe characters")
    if change.get("change_type") not in CHANGE_TYPES:
        errors.append("invalid change_type")
    return errors


def _read_store(workspace: str | Path) -> tuple[Path, list, list, list]:
    root, pp, ip, cp = workspace_paths(workspace)
    projects, issues, changes = load_json(pp, []), load_json(ip, []), load_json(cp, [])
    for name, value in (("projects", projects), ("issues", issues), ("changes", changes)):
        if not isinstance(value, list):
            raise ValueError(f"{name}.json must contain a JSON list")
    return root, projects, issues, changes


def init_workspace(workspace: str | Path) -> None:
    root, pp, ip, cp = workspace_paths(workspace)
    root.mkdir(parents=True, exist_ok=True)
    for path in (pp, ip, cp):
        if not path.exists():
            atomic_save(path, [])


def add_project(workspace: str | Path, project: dict[str, Any]) -> None:
    errors = validate_project(project)
    if errors:
        raise ValueError("; ".join(errors))
    _, projects, _, _ = _read_store(workspace)
    if any(x.get("project_id") == project["project_id"] for x in projects):
        raise ValueError("duplicate project_id")
    record = dict(project)
    record.setdefault("created_at", now())
    record.setdefault("updated_at", record["created_at"])
    record.setdefault("tags", [])
    _, pp, _, _ = workspace_paths(workspace)
    atomic_save(pp, projects + [record])


def add_issue(workspace: str | Path, issue: dict[str, Any]) -> None:
    errors = validate_issue(issue)
    if errors:
        raise ValueError("; ".join(errors))
    _, projects, issues, _ = _read_store(workspace)
    if not any(x.get("project_id") == issue["project_id"] for x in projects):
        raise ValueError("unknown project_id")
    if any(x.get("issue_id") == issue["issue_id"] for x in issues):
        raise ValueError("duplicate issue_id")
    record = dict(issue)
    record.setdefault("created_at", now())
    record.setdefault("updated_at", record["created_at"])
    record.setdefault("reproduction_steps", [])
    record.setdefault("resolution", "")
    _, _, ip, _ = workspace_paths(workspace)
    atomic_save(ip, issues + [record])


def add_change(workspace: str | Path, change: dict[str, Any]) -> None:
    errors = validate_change(change)
    if errors:
        raise ValueError("; ".join(errors))
    _, projects, _, changes = _read_store(workspace)
    if not any(x.get("project_id") == change["project_id"] for x in projects):
        raise ValueError("unknown project_id")
    if any(x.get("change_id") == change["change_id"] for x in changes):
        raise ValueError("duplicate change_id")
    record = dict(change)
    record.setdefault("created_at", now())
    record.setdefault("files", [])
    _, _, _, cp = workspace_paths(workspace)
    atomic_save(cp, changes + [record])


def validate_workspace(workspace: str | Path) -> list[str]:
    _, projects, issues, changes = _read_store(workspace)
    errors: list[str] = []
    project_ids: set[str] = set()
    issue_ids: set[str] = set()
    change_ids: set[str] = set()
    for i, item in enumerate(projects):
        if not isinstance(item, dict):
            errors.append(f"project[{i}]: record must be a JSON object")
            continue
        errors.extend(f"project[{i}]: {e}" for e in validate_project(item))
        pid = item.get("project_id")
        if isinstance(pid, str) and pid:
            if pid in project_ids:
                errors.append(f"project[{i}]: duplicate project_id {pid}")
            project_ids.add(pid)
    for i, item in enumerate(issues):
        if not isinstance(item, dict):
            errors.append(f"issue[{i}]: record must be a JSON object")
            continue
        errors.extend(f"issue[{i}]: {e}" for e in validate_issue(item))
        iid = item.get("issue_id")
        if isinstance(iid, str) and iid:
            if iid in issue_ids:
                errors.append(f"issue[{i}]: duplicate issue_id {iid}")
            issue_ids.add(iid)
        project_id = item.get("project_id")
        if not isinstance(project_id, str) or project_id not in project_ids:
            errors.append(f"issue[{i}]: unknown project_id {project_id}")
    for i, item in enumerate(changes):
        if not isinstance(item, dict):
            errors.append(f"change[{i}]: record must be a JSON object")
            continue
        errors.extend(f"change[{i}]: {e}" for e in validate_change(item))
        cid = item.get("change_id")
        if isinstance(cid, str) and cid:
            if cid in change_ids:
                errors.append(f"change[{i}]: duplicate change_id {cid}")
            change_ids.add(cid)
        project_id = item.get("project_id")
        if not isinstance(project_id, str) or project_id not in project_ids:
            errors.append(f"change[{i}]: unknown project_id {project_id}")
    return errors


def build_report(workspace: str | Path) -> str:
    _, projects, issues, changes = _read_store(workspace)
    lines = ["# ASTRA Engineering Report", "", f"Generated (UTC): {now()}", "", "## Summary", "",
             f"- Projects: {len(projects)}", f"- Issues: {len(issues)}", f"- Changes: {len(changes)}", "", "## Projects", ""]
    if not projects:
        lines.append("_No projects registered._")
    for p in projects:
        lines += [f"### {p['project_id']}: {p['name']}", "", f"- Status: {p['status']}", f"- Objective: {p['objective']}", f"- Owner: {p.get('owner', 'Not recorded')}", f"- Tags: {', '.join(p.get('tags', [])) or 'None'}", ""]
    lines += ["## Issues", ""]
    if not issues:
        lines.append("_No issues registered._")
    for x in issues:
        lines += [f"### {x['issue_id']}: {x['title']}", "", f"- Project: {x['project_id']}", f"- Severity: **{x['severity']}**", f"- Status: {x['status']}", f"- Description: {x['description']}", f"- Reproduction: {'; '.join(x.get('reproduction_steps', [])) or 'Not recorded'}", f"- Resolution: {x.get('resolution') or 'Not recorded'}", ""]
    lines += ["## Changes", ""]
    if not changes:
        lines.append("_No changes registered._")
    for c in changes:
        lines += [f"### {c['change_id']}: {c['title']}", "", f"- Project: {c['project_id']}", f"- Type: {c['change_type']}", f"- Summary: {c['summary']}", f"- Files: {', '.join(c.get('files', [])) or 'Not recorded'}", ""]
    lines += ["> This register records supplied project data. It does not independently verify code quality, deployment, or issue resolution."]
    return "\n".join(lines)


def read_input(path: str) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("input JSON must be an object")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ASTRA Engineering project and change register")
    parser.add_argument("--workspace", default="./astra_workspace")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="initialize the engineering workspace")
    for command in ("add-project", "add-issue", "add-change"):
        q = sub.add_parser(command)
        q.add_argument("--input", required=True)
    sub.add_parser("validate", help="validate records and project references")
    q = sub.add_parser("report", help="generate a Markdown engineering report")
    q.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            init_workspace(args.workspace)
            print(f"Initialized engineering workspace: {args.workspace}")
        elif args.command == "add-project":
            add_project(args.workspace, read_input(args.input)); print("Project added.")
        elif args.command == "add-issue":
            add_issue(args.workspace, read_input(args.input)); print("Issue added.")
        elif args.command == "add-change":
            add_change(args.workspace, read_input(args.input)); print("Change added.")
        elif args.command == "validate":
            errors = validate_workspace(args.workspace)
            if errors:
                print("Invalid engineering workspace:", file=sys.stderr)
                print("\n".join(f"- {e}" for e in errors), file=sys.stderr)
                return 1
            _, projects, issues, changes = _read_store(args.workspace)
            print(f"Valid: {len(projects)} projects, {len(issues)} issues, {len(changes)} changes.")
        elif args.command == "report":
            report = build_report(args.workspace)
            if args.output:
                target = Path(args.output); target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(report + "\n", encoding="utf-8")
                print(f"Engineering report written: {args.output}")
            else:
                print(report)
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
