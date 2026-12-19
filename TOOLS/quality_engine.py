#!/usr/bin/env python3
"""ASTRA Quality Gate: deterministic audit of workflow execution records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_ENGINES = {"research", "reasoning", "engineering", "memory"}
ALLOWED_STATUSES = {"success", "failed", "skipped"}


def _finding(code: str, severity: str, message: str, step_id: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"code": code, "severity": severity, "message": message}
    if step_id is not None:
        item["step_id"] = step_id
    return item


def audit_execution(report: Any, required_engines: list[str] | None = None) -> dict[str, Any]:
    """Audit the structure and execution integrity of an ASTRA workflow report.

    This is a deterministic process audit. It does not judge scientific truth,
    code correctness, or the real-world validity of user-supplied inputs.
    """
    if not isinstance(report, dict):
        raise ValueError("workflow report must be a JSON object")
    steps = report.get("steps")
    summary = report.get("summary")
    if not isinstance(steps, list):
        raise ValueError("workflow report must contain a steps list")
    if not isinstance(summary, dict):
        raise ValueError("workflow report must contain a summary object")
    if required_engines is None:
        required_engines = []
    if not isinstance(required_engines, list) or not all(isinstance(x, str) for x in required_engines):
        raise ValueError("required_engines must be a list of strings")
    unknown_required = sorted(set(required_engines) - ALLOWED_ENGINES)
    if unknown_required:
        raise ValueError("unknown required engines: " + ", ".join(unknown_required))

    findings: list[dict[str, Any]] = []
    step_ids: set[str] = set()
    seen_engines: set[str] = set()
    actual_counts = {"total": len(steps), "success": 0, "failed": 0, "skipped": 0}

    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            findings.append(_finding("STEP_NOT_OBJECT", "critical", f"Step at index {index} is not an object."))
            continue
        step_id = step.get("step_id")
        if not isinstance(step_id, str) or not step_id.strip():
            findings.append(_finding("STEP_ID_MISSING", "high", f"Step at index {index} has no valid identifier."))
            step_id = None
        elif step_id in step_ids:
            findings.append(_finding("STEP_ID_DUPLICATE", "critical", f"Duplicate step identifier: {step_id}.", step_id))
        else:
            step_ids.add(step_id)

        engine = step.get("engine")
        operation = step.get("operation")
        if not isinstance(engine, str) or engine not in ALLOWED_ENGINES:
            findings.append(_finding("ENGINE_UNKNOWN", "high", f"Step uses an unknown engine: {engine!r}.", step_id))
        else:
            seen_engines.add(engine)
        if not isinstance(operation, str) or not operation.strip():
            findings.append(_finding("OPERATION_MISSING", "medium", "Step has no operation name.", step_id))

        status = step.get("status")
        if not isinstance(status, str) or status not in ALLOWED_STATUSES:
            findings.append(_finding("STEP_STATUS_INVALID", "critical", f"Step has invalid status: {status!r}.", step_id))
            continue
        actual_counts[status] += 1

        duration = step.get("duration_seconds")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration < 0:
            findings.append(_finding("DURATION_INVALID", "medium", "Step has missing or invalid duration metadata.", step_id))
        if not isinstance(step.get("started_at"), str) or not isinstance(step.get("finished_at"), str):
            findings.append(_finding("TIMESTAMP_MISSING", "medium", "Step start or finish timestamp is missing.", step_id))

        if status == "failed":
            findings.append(_finding("STEP_FAILED", "high", step.get("error", "Step failed without an error message."), step_id))
        elif status == "skipped":
            findings.append(_finding("STEP_SKIPPED", "medium", step.get("reason", "Step was skipped."), step_id))
        elif status == "success":
            result = step.get("result")
            if not isinstance(result, dict):
                findings.append(_finding("SUCCESS_WITHOUT_RESULT", "high", "Successful step has no structured result.", step_id))
            if engine == "reasoning" and operation == "analyze":
                if not isinstance(result, dict) or result.get("human_review_required") is not True:
                    findings.append(_finding("HUMAN_REVIEW_FLAG_MISSING", "critical", "Reasoning analysis must explicitly require human review.", step_id))

    declared = {key: summary.get(key) for key in ("total", "success", "failed", "skipped")}
    for key, actual in actual_counts.items():
        value = declared.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value != actual:
            findings.append(_finding("SUMMARY_MISMATCH", "critical", f"Summary field '{key}' does not match the actual step records."))

    for engine in required_engines:
        if engine not in seen_engines:
            findings.append(_finding("REQUIRED_ENGINE_MISSING", "high", f"Required engine '{engine}' did not run."))

    workflow_status = report.get("status")
    if not isinstance(workflow_status, str) or workflow_status not in {"success", "failed"}:
        findings.append(_finding("WORKFLOW_STATUS_INVALID", "critical", "Workflow report has an invalid overall status."))
    elif workflow_status == "failed" and actual_counts["failed"] == 0:
        prior_gate = report.get("quality")
        if not (isinstance(prior_gate, dict) and prior_gate.get("status") == "FAIL"):
            findings.append(_finding("WORKFLOW_STATUS_INCONSISTENT", "critical", "Workflow is marked failed but no step or quality-gate failure is recorded."))
    elif workflow_status == "success" and actual_counts["failed"] > 0:
        findings.append(_finding("FALSE_SUCCESS_STATUS", "critical", "Workflow is marked successful despite failed steps."))

    severities = {item["severity"] for item in findings}
    if severities.intersection({"critical", "high"}):
        status = "FAIL"
    elif findings:
        status = "WARN"
    else:
        status = "PASS"

    return {
        "audit_id": report.get("workflow_id", "ASTRA-WORKFLOW-AUDIT"),
        "status": status,
        "scope": "workflow execution integrity and required-engine coverage",
        "required_engines": list(required_engines),
        "observed_engines": sorted(seen_engines),
        "counts": {
            **actual_counts,
            "findings": len(findings),
            "critical": sum(x["severity"] == "critical" for x in findings),
            "high": sum(x["severity"] == "high" for x in findings),
            "medium": sum(x["severity"] == "medium" for x in findings),
            "low": sum(x["severity"] == "low" for x in findings),
        },
        "findings": findings,
        "limitations": [
            "This gate audits recorded execution structure and status only.",
            "It does not prove scientific claims, source credibility, code correctness, or real-world suitability.",
            "A PASS means the configured process checks passed, not that the work is substantively correct.",
        ],
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        f"# ASTRA Quality Gate: {result['audit_id']}",
        "",
        f"**Gate status:** {result['status']}",
        "",
        f"**Scope:** {result['scope']}",
        "",
        "## Summary",
        "",
        f"- Steps: {result['counts']['total']}",
        f"- Successful: {result['counts']['success']}",
        f"- Failed: {result['counts']['failed']}",
        f"- Skipped: {result['counts']['skipped']}",
        f"- Findings: {result['counts']['findings']}",
        f"- Critical / High / Medium / Low: {result['counts']['critical']} / {result['counts']['high']} / {result['counts']['medium']} / {result['counts']['low']}",
        "",
        "## Engine coverage",
        "",
        "- Required: " + (", ".join(result["required_engines"]) or "None specified"),
        "- Observed: " + (", ".join(result["observed_engines"]) or "None"),
        "",
        "## Findings",
        "",
    ]
    if result["findings"]:
        for item in result["findings"]:
            location = f" — step {item['step_id']}" if item.get("step_id") else ""
            lines.append(f"- **{item['severity'].upper()} · {item['code']}**{location}: {item['message']}")
    else:
        lines.append("_No process-integrity findings._")
    lines += ["", "## Limitations", ""]
    lines.extend(f"- {item}" for item in result["limitations"])
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit an ASTRA workflow execution report")
    parser.add_argument("--input", required=True, help="workflow execution JSON report")
    parser.add_argument("--output", help="optional Markdown report path")
    parser.add_argument("--json-output", help="optional machine-readable result path")
    parser.add_argument("--require-engine", action="append", default=[], choices=sorted(ALLOWED_ENGINES))
    args = parser.parse_args(argv)
    try:
        report = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = audit_execution(report, args.require_engine)
        markdown = render_markdown(result)
        if args.output:
            target = Path(args.output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(markdown, encoding="utf-8")
            print(f"Quality report written: {target}")
        else:
            print(markdown)
        if args.json_output:
            target = Path(args.json_output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"JSON audit written: {target}")
        return {"PASS": 0, "WARN": 0, "FAIL": 1}[result["status"]]
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
