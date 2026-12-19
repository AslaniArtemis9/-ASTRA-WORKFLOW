#!/usr/bin/env python3
"""ASTRA Workflow Orchestrator: run allow-listed engine operations from JSON manifests."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from TOOLS import engineering_cli as engineering
    from TOOLS import memory_cli as memory
    from TOOLS import quality_engine as quality
    from TOOLS import reasoning_engine as reasoning
    from TOOLS import research_cli as research
except ModuleNotFoundError:
    import engineering_cli as engineering
    import memory_cli as memory
    import quality_engine as quality
    import reasoning_engine as reasoning
    import research_cli as research

OPERATIONS = {
    "research": {"init", "add-source", "add-claim", "validate", "report"},
    "reasoning": {"validate", "analyze"},
    "engineering": {"init", "add-project", "add-issue", "add-change", "validate", "report"},
    "memory": {"init", "add-project", "add-record", "add-task", "search", "validate", "report"},
}
REQUIRED_INPUT = {
    ("research", "add-source"), ("research", "add-claim"),
    ("reasoning", "validate"), ("reasoning", "analyze"),
    ("engineering", "add-project"), ("engineering", "add-issue"), ("engineering", "add-change"),
    ("memory", "add-project"), ("memory", "add-record"), ("memory", "add-task"),
}
REQUIRED_OUTPUT = {("research", "report"), ("engineering", "report"), ("memory", "report")}
REQUIRED_QUERY = {("memory", "search")}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_relative(base: Path, value: str, *, must_exist: bool) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("path must be a non-empty relative string")
    candidate = Path(value)
    if candidate.is_absolute():
        raise ValueError("absolute paths are not allowed in workflow manifests")
    resolved_base = base.resolve()
    resolved = (resolved_base / candidate).resolve()
    if resolved != resolved_base and resolved_base not in resolved.parents:
        raise ValueError(f"path escapes its permitted directory: {value}")
    if must_exist and not resolved.is_file():
        raise ValueError(f"input file does not exist: {value}")
    return resolved


def load_manifest(path: str | Path) -> tuple[dict[str, Any], Path]:
    manifest_path = Path(path).resolve()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = validate_manifest(data)
    if errors:
        raise ValueError("Invalid workflow manifest:\n- " + "\n- ".join(errors))
    return data, manifest_path.parent


def validate_manifest(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest must be a JSON object"]
    for key in ("workflow_id", "title"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"missing/invalid {key}")
    if "workflow_id" in data and (not isinstance(data["workflow_id"], str) or len(data["workflow_id"]) > 64):
        errors.append("workflow_id must be a string of at most 64 characters")
    workspace = data.get("workspace", "./astra_workspace")
    if not isinstance(workspace, str) or not workspace.strip():
        errors.append("workspace must be a non-empty relative path")
    elif Path(workspace).is_absolute() or ".." in Path(workspace).parts:
        errors.append("workspace must be a relative path without '..'")
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("steps must be a non-empty list")
        return errors
    seen: set[str] = set()
    for index, step in enumerate(steps):
        prefix = f"steps[{index}]"
        if not isinstance(step, dict):
            errors.append(f"{prefix} must be an object")
            continue
        for key in ("id", "engine", "operation"):
            if not isinstance(step.get(key), str) or not step[key].strip():
                errors.append(f"{prefix}.{key} is required")
        sid = step.get("id")
        if isinstance(sid, str):
            if sid in seen:
                errors.append(f"{prefix}: duplicate step id {sid}")
            seen.add(sid)
        engine_name, operation = step.get("engine"), step.get("operation")
        if not isinstance(engine_name, str) or engine_name not in OPERATIONS:
            errors.append(f"{prefix}: unknown engine {engine_name}")
        elif not isinstance(operation, str) or operation not in OPERATIONS[engine_name]:
            errors.append(f"{prefix}: unsupported operation {engine_name}.{operation}")
        if isinstance(engine_name, str) and isinstance(operation, str):
            if (engine_name, operation) in REQUIRED_INPUT and not (isinstance(step.get("input"), str) and step["input"].strip()):
                errors.append(f"{prefix}: {engine_name}.{operation} requires input")
            if (engine_name, operation) in REQUIRED_OUTPUT and not (isinstance(step.get("output"), str) and step["output"].strip()):
                errors.append(f"{prefix}: {engine_name}.{operation} requires output")
            if (engine_name, operation) in REQUIRED_QUERY and not (isinstance(step.get("query"), str) and step["query"].strip()):
                errors.append(f"{prefix}: {engine_name}.{operation} requires query")
        if engine_name == "reasoning" and operation == "analyze":
            if step.get("output") is not None and not isinstance(step.get("output"), str):
                errors.append(f"{prefix}.output must be a relative path string")
            if step.get("json_output") is not None and not isinstance(step.get("json_output"), str):
                errors.append(f"{prefix}.json_output must be a relative path string")
            if not step.get("output") and not step.get("json_output"):
                errors.append(f"{prefix}: reasoning.analyze needs output or json_output")
        if "query" in step and (not isinstance(step["query"], str) or not step["query"].strip()):
            errors.append(f"{prefix}.query must be a non-empty string")
        for path_key in ("input", "output", "json_output"):
            path_value = step.get(path_key)
            if path_value is not None and (not isinstance(path_value, str) or not path_value.strip()):
                errors.append(f"{prefix}.{path_key} must be a non-empty relative path string")
            elif isinstance(path_value, str) and (Path(path_value).is_absolute() or ".." in Path(path_value).parts):
                errors.append(f"{prefix}.{path_key} must be relative and cannot contain '..'")
    if not isinstance(data.get("stop_on_error", True), bool):
        errors.append("stop_on_error must be boolean")
    required_engines = data.get("required_engines", [])
    if not isinstance(required_engines, list) or not all(isinstance(item, str) for item in required_engines):
        errors.append("required_engines must be a list of strings")
    elif len(required_engines) != len(set(required_engines)):
        errors.append("required_engines must not contain duplicates")
    elif set(required_engines) - set(OPERATIONS):
        errors.append("required_engines contains an unknown engine")
    return errors


def _read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("input file must contain one JSON object")
    return value


def _validate_research(workspace: Path) -> list[str]:
    _, source_path, claim_path = research.paths(workspace)
    sources, claims = research.load(source_path, []), research.load(claim_path, [])
    if not isinstance(sources, list) or not isinstance(claims, list):
        return ["sources.json and claims.json must contain JSON lists"]
    errors: list[str] = []
    source_ids: set[str] = set()
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            errors.append(f"source[{index}]: must be an object")
            continue
        errors.extend(f"source[{index}]: {item}" for item in research.validate_source(source))
        source_id = source.get("source_id")
        if isinstance(source_id, str) and source_id.strip():
            if source_id in source_ids:
                errors.append(f"source[{index}]: duplicate source_id {source_id}")
            source_ids.add(source_id)
    claim_ids: set[str] = set()
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict):
            errors.append(f"claim[{index}]: must be an object")
            continue
        for key in ("claim_id", "statement", "confidence"):
            if not isinstance(claim.get(key), str) or not claim[key].strip():
                errors.append(f"claim[{index}]: missing/invalid {key}")
        confidence = claim.get("confidence")
        if not isinstance(confidence, str) or confidence not in {"high", "medium", "low", "unknown"}:
            errors.append(f"claim[{index}]: invalid confidence")
        cid = claim.get("claim_id")
        if isinstance(cid, str):
            if cid in claim_ids:
                errors.append(f"claim[{index}]: duplicate claim_id {cid}")
            claim_ids.add(cid)
        supporting = claim.get("supporting_sources", [])
        contradicting = claim.get("contradicting_sources", [])
        if not isinstance(supporting, list) or not isinstance(contradicting, list):
            errors.append(f"claim[{index}]: source references must be lists")
            continue
        refs = supporting + contradicting
        for ref in refs:
            if not isinstance(ref, str) or ref not in source_ids:
                errors.append(f"claim[{index}]: unknown source {ref}")
    return errors


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text.rstrip() + "\n", encoding="utf-8")
    temporary.replace(path)


def _execute_step(step: dict[str, Any], base: Path, workspace_root: Path) -> dict[str, Any]:
    engine_name, operation = step["engine"], step["operation"]
    engine_workspace = workspace_root / engine_name
    input_path = _safe_relative(base, step["input"], must_exist=True) if step.get("input") else None

    if engine_name == "research":
        if operation == "init":
            root, sp, cp = research.paths(engine_workspace)
            root.mkdir(parents=True, exist_ok=True)
            if not sp.exists():
                research.save(sp, [])
            if not cp.exists():
                research.save(cp, [])
            return {"workspace": str(engine_workspace)}
        if operation == "add-source":
            research.add_source(engine_workspace, _read_object(input_path))
            return {"record": "source"}
        if operation == "add-claim":
            research.add_claim(engine_workspace, _read_object(input_path))
            return {"record": "claim"}
        if operation == "validate":
            errors = _validate_research(engine_workspace)
            if errors:
                raise ValueError("; ".join(errors))
            _, sp, cp = research.paths(engine_workspace)
            return {"sources": len(research.load(sp, [])), "claims": len(research.load(cp, []))}
        if operation == "report":
            target = _safe_relative(workspace_root, step["output"], must_exist=False)
            _write_text(target, research.build_report(engine_workspace))
            return {"report": str(target)}

    if engine_name == "reasoning":
        case = reasoning.load_json(input_path)
        errors = reasoning.validate_case(case)
        if errors:
            raise ValueError("; ".join(errors))
        if operation == "validate":
            return {"case_id": case.get("case_id"), "valid": True}
        result = reasoning.analyze_case(case, tie_tolerance=step.get("tie_tolerance", 0.05))
        artifacts: dict[str, str] = {}
        if step.get("output"):
            target = _safe_relative(workspace_root, step["output"], must_exist=False)
            _write_text(target, reasoning.render_markdown(result))
            artifacts["markdown_report"] = str(target)
        if step.get("json_output"):
            target = _safe_relative(workspace_root, step["json_output"], must_exist=False)
            reasoning.write_json(target, result)
            artifacts["json_result"] = str(target)
        return {"case_id": result["case_id"], "winner_ids": result["winner_ids"], "sensitivity": result["sensitivity"]["stability"], "artifacts": artifacts, "human_review_required": True}

    if engine_name == "engineering":
        if operation == "init":
            engineering.init_workspace(engine_workspace)
            return {"workspace": str(engine_workspace)}
        if operation == "add-project":
            engineering.add_project(engine_workspace, _read_object(input_path))
            return {"record": "project"}
        if operation == "add-issue":
            engineering.add_issue(engine_workspace, _read_object(input_path))
            return {"record": "issue"}
        if operation == "add-change":
            engineering.add_change(engine_workspace, _read_object(input_path))
            return {"record": "change"}
        if operation == "validate":
            errors = engineering.validate_workspace(engine_workspace)
            if errors:
                raise ValueError("; ".join(errors))
            return {"valid": True}
        if operation == "report":
            target = _safe_relative(workspace_root, step["output"], must_exist=False)
            _write_text(target, engineering.build_report(engine_workspace))
            return {"report": str(target)}

    if engine_name == "memory":
        memory_workspace = workspace_root / "memory"
        if operation == "init":
            target = memory.init_memory(memory_workspace)
            return {"database": str(target)}
        if operation == "add-project":
            memory.add_project(memory_workspace, _read_object(input_path))
            return {"record": "project"}
        if operation == "add-record":
            memory.add_record(memory_workspace, _read_object(input_path))
            return {"record": "memory"}
        if operation == "add-task":
            memory.add_task(memory_workspace, _read_object(input_path))
            return {"record": "task"}
        if operation == "search":
            hits = memory.search_memory(memory_workspace, step["query"], step.get("limit", 20))
            return {"query": step["query"], "count": len(hits), "hits": hits}
        if operation == "validate":
            errors = memory.validate_memory(memory_workspace)
            if errors:
                raise ValueError("; ".join(errors))
            return {"valid": True}
        if operation == "report":
            target = _safe_relative(workspace_root, step["output"], must_exist=False)
            _write_text(target, memory.build_report(memory_workspace))
            return {"report": str(target)}
    raise ValueError(f"unsupported operation: {engine_name}.{operation}")


def run_workflow(manifest: dict[str, Any], base: Path) -> dict[str, Any]:
    errors = validate_manifest(manifest)
    if errors:
        raise ValueError("Invalid workflow manifest:\n- " + "\n- ".join(errors))
    workspace_root = _safe_relative(base, manifest.get("workspace", "./astra_workspace"), must_exist=False)
    workspace_root.mkdir(parents=True, exist_ok=True)
    started = utc_now()
    results: list[dict[str, Any]] = []
    failed = False
    for step in manifest["steps"]:
        record = {"step_id": step["id"], "engine": step["engine"], "operation": step["operation"], "status": "running", "started_at": utc_now()}
        tick = time.perf_counter()
        try:
            if failed and manifest.get("stop_on_error", True):
                record["status"] = "skipped"
                record["reason"] = "previous step failed and stop_on_error is enabled"
            else:
                record["result"] = _execute_step(step, base, workspace_root)
                record["status"] = "success"
        except Exception as exc:  # each step is isolated and its failure is explicitly recorded
            record["status"] = "failed"
            record["error_type"] = type(exc).__name__
            record["error"] = str(exc)
            failed = True
        record["duration_seconds"] = round(time.perf_counter() - tick, 6)
        record["finished_at"] = utc_now()
        results.append(record)
    success_count = sum(x["status"] == "success" for x in results)
    failure_count = sum(x["status"] == "failed" for x in results)
    skipped_count = sum(x["status"] == "skipped" for x in results)
    report = {
        "workflow_id": manifest["workflow_id"],
        "title": manifest["title"],
        "status": "failed" if failure_count else "success",
        "started_at": started,
        "finished_at": utc_now(),
        "summary": {"total": len(results), "success": success_count, "failed": failure_count, "skipped": skipped_count},
        "steps": results,
        "safety_note": "Only allow-listed ASTRA engine operations are callable; no arbitrary shell commands are executed.",
    }
    quality_result = quality.audit_execution(report, manifest.get("required_engines", []))
    report["quality"] = quality_result
    if quality_result["status"] == "FAIL":
        report["status"] = "failed"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ASTRA allow-listed workflow orchestrator")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "run"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--manifest", required=True)
        if name == "run":
            cmd.add_argument("--report", help="optional JSON execution report path, relative to the manifest")
    args = parser.parse_args(argv)
    try:
        manifest, base = load_manifest(args.manifest)
        if args.command == "validate":
            print(f"Valid workflow: {manifest['workflow_id']} ({len(manifest['steps'])} steps)")
            return 0
        result = run_workflow(manifest, base)
        serialized = json.dumps(result, ensure_ascii=False, indent=2)
        if args.report:
            target = _safe_relative(base, args.report, must_exist=False)
            _write_text(target, serialized)
            print(f"Workflow status: {result['status']}; report: {target}")
        else:
            print(serialized)
        return 0 if result["status"] == "success" else 1
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
