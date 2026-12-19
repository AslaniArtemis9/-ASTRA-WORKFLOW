#!/usr/bin/env python3
"""ASTRA Doctor: inspect runtime, imports, manifest, and initialized engine stores."""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_FILES = [
    "README.md", "VERSION", "TOOLS/research_cli.py", "TOOLS/reasoning_cli.py",
    "TOOLS/engineering_cli.py", "TOOLS/memory_cli.py", "TOOLS/workflow_cli.py",
    "TOOLS/quality_cli.py", "EXAMPLES/workflow.example.json",
    "HOSTED_ADAPTER/__init__.py", "HOSTED_ADAPTER/server.py", "HOSTED_ADAPTER/openapi.json",
]
REQUIRED_MODULES = [
    "TOOLS.research_cli", "TOOLS.reasoning_engine", "TOOLS.engineering_cli",
    "TOOLS.memory_cli", "TOOLS.workflow_engine", "TOOLS.quality_engine",
    "HOSTED_ADAPTER.server",
]


def run_doctor(repository_root: str | Path, workspace: str | Path) -> dict[str, Any]:
    root = Path(repository_root).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    data_root = Path(workspace).resolve()
    checks: list[dict[str, Any]] = []
    failures = 0
    warnings = 0

    def add(name: str, status: str, detail: str) -> None:
        nonlocal failures, warnings
        checks.append({"name": name, "status": status, "detail": detail})
        if status == "FAIL":
            failures += 1
        elif status == "WARN":
            warnings += 1

    if sys.version_info >= (3, 11):
        add("python-version", "PASS", sys.version.split()[0])
    else:
        add("python-version", "FAIL", f"Python 3.11+ required; found {sys.version.split()[0]}")

    missing = [path for path in REQUIRED_FILES if not (root / path).is_file()]
    if missing:
        add("repository-files", "FAIL", "Missing: " + ", ".join(missing))
    else:
        add("repository-files", "PASS", f"{len(REQUIRED_FILES)} required files found")

    import_errors = []
    for module in REQUIRED_MODULES:
        try:
            importlib.import_module(module)
        except Exception as exc:
            import_errors.append(f"{module}: {type(exc).__name__}: {exc}")
    if import_errors:
        add("module-imports", "FAIL", "; ".join(import_errors))
    else:
        add("module-imports", "PASS", f"{len(REQUIRED_MODULES)} engine modules imported")

    try:
        contract = json.loads((root / "HOSTED_ADAPTER/openapi.json").read_text(encoding="utf-8"))
        paths = contract.get("paths", {}) if isinstance(contract, dict) else {}
        required_paths = {"/health", "/v1/workflows/validate", "/v1/workflows/run", "/mcp"}
        missing_paths = sorted(required_paths - set(paths))
        if contract.get("openapi") != "3.1.0" or missing_paths:
            add("hosted-api-contract", "FAIL", "Invalid OpenAPI contract; missing paths: " + ", ".join(missing_paths))
        else:
            add("hosted-api-contract", "PASS", "OpenAPI 3.1 contract contains REST and MCP adapter routes")
    except Exception as exc:
        add("hosted-api-contract", "FAIL", f"{type(exc).__name__}: {exc}")

    try:
        from TOOLS.workflow_engine import validate_manifest
        manifest = json.loads((root / "EXAMPLES/workflow.example.json").read_text(encoding="utf-8"))
        errors = validate_manifest(manifest)
        if errors:
            add("workflow-manifest", "FAIL", "; ".join(errors))
        else:
            add("workflow-manifest", "PASS", f"{len(manifest['steps'])} steps; engines: {', '.join(manifest.get('required_engines', [])) or 'not specified'}")
    except Exception as exc:
        add("workflow-manifest", "FAIL", f"{type(exc).__name__}: {exc}")

    from TOOLS import engineering_cli, memory_cli, research_cli
    from TOOLS.workflow_engine import _validate_research

    stores = [
        ("research-store", data_root / "research", lambda: _validate_research(data_root / "research")),
        ("engineering-store", data_root / "engineering", lambda: engineering_cli.validate_workspace(data_root / "engineering")),
        ("memory-store", data_root / "memory", lambda: memory_cli.validate_memory(data_root / "memory")),
    ]
    for name, folder, validator in stores:
        expected = {
            "research-store": (folder / "sources.json").exists() and (folder / "claims.json").exists(),
            "engineering-store": all((folder / f"{stem}.json").exists() for stem in ("projects", "issues", "changes")),
            "memory-store": memory_cli.database_path(folder).exists(),
        }[name]
        if not expected:
            add(name, "WARN", "Not initialized in the selected workspace")
            continue
        try:
            errors = validator()
            if errors:
                add(name, "FAIL", "; ".join(errors))
            else:
                add(name, "PASS", "Store validation passed")
        except Exception as exc:
            add(name, "FAIL", f"{type(exc).__name__}: {exc}")

    status = "FAIL" if failures else ("WARN" if warnings else "PASS")
    return {
        "status": status,
        "repository_root": str(root),
        "workspace": str(data_root),
        "summary": {"checks": len(checks), "failures": failures, "warnings": warnings},
        "checks": checks,
        "limitations": [
            "Doctor checks local runtime and structural integrity only.",
            "It does not test external API connectivity, model capability, scientific truth, or ChatGPT project wiring.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diagnose the local ASTRA installation")
    parser.add_argument("--workspace", default="./astra_workspace")
    parser.add_argument("--json-output", help="optional JSON report path")
    args = parser.parse_args(argv)
    try:
        root = Path(__file__).resolve().parents[1]
        result = run_doctor(root, args.workspace)
        text = json.dumps(result, ensure_ascii=False, indent=2)
        print(text)
        if args.json_output:
            target = Path(args.json_output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text + "\n", encoding="utf-8")
        return 1 if result["status"] == "FAIL" else 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
