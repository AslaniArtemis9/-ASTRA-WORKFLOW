"""Validate the ASTRA Project reference pack manifest and required files."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any


SUPPORTED_SCHEMA = "1.0"
VERSION_PATTERN = re.compile(r"^(0|[1-9]\\d*)\\.(0|[1-9]\\d*)\\.(0|[1-9]\\d*)(?:-[0-9A-Za-z.-]+)?$")


def _version_ok(value: Any) -> bool:
    return isinstance(value, str) and bool(VERSION_PATTERN.fullmatch(value))


def validate_pack(manifest_path: Path) -> dict[str, Any]:
    checks: list[dict[str, str]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        add("manifest", "FAIL", f"Cannot read valid UTF-8 JSON manifest: {exc}")
        return {"status": "FAIL", "checks": checks}

    if not isinstance(manifest, dict):
        add("manifest-root", "FAIL", "Manifest root must be a JSON object.")
        return {"status": "FAIL", "checks": checks}

    schema = manifest.get("schema_version")
    if schema == SUPPORTED_SCHEMA:
        add("schema-version", "PASS", f"Supported schema {schema}.")
    else:
        add("schema-version", "FAIL", f"Expected schema {SUPPORTED_SCHEMA}; got {schema!r}.")

    for field in ("pack_version", "astra_version"):
        if _version_ok(manifest.get(field)):
            add(field.replace("_", "-"), "PASS", f"Valid version {manifest[field]}.")
        else:
            add(field.replace("_", "-"), "FAIL", f"Invalid or missing version: {manifest.get(field)!r}.")

    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        add("file-list", "FAIL", "Manifest files must be a non-empty array.")
        return {"status": "FAIL", "checks": checks}

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    root = manifest_path.resolve().parent.parent
    file_failures = 0

    for index, entry in enumerate(entries):
        label = f"file-entry-{index + 1}"
        if not isinstance(entry, dict):
            add(label, "FAIL", "Entry must be an object.")
            file_failures += 1
            continue

        file_id = entry.get("id")
        rel = entry.get("path")
        role = entry.get("role")
        required = entry.get("required")

        valid_entry = True
        if not isinstance(file_id, str) or not file_id.strip() or file_id in seen_ids:
            add(label + "-id", "FAIL", "File id is missing, blank, or duplicated.")
            valid_entry = False
        else:
            seen_ids.add(file_id)

        if not isinstance(rel, str) or not rel.strip():
            add(label + "-path", "FAIL", "File path is missing or blank.")
            valid_entry = False
        else:
            posix = PurePosixPath(rel)
            if posix.is_absolute() or ".." in posix.parts or "\\\\" in rel or ":" in rel:
                add(label + "-path", "FAIL", f"Unsafe relative path: {rel!r}.")
                valid_entry = False
            elif rel in seen_paths:
                add(label + "-path", "FAIL", f"Duplicate path: {rel}.")
                valid_entry = False
            else:
                seen_paths.add(rel)

        if not isinstance(role, str) or not role.strip():
            add(label + "-role", "FAIL", "A non-empty role description is required.")
            valid_entry = False
        if not isinstance(required, bool):
            add(label + "-required", "FAIL", "The required field must be boolean.")
            valid_entry = False

        if valid_entry and isinstance(rel, str):
            target = (root / Path(*PurePosixPath(rel).parts)).resolve()
            try:
                target.relative_to(root)
                content = target.read_text(encoding="utf-8")
                if not content.strip():
                    raise ValueError("file is empty")
                add(label, "PASS", f"{rel}: present, non-empty, valid UTF-8.")
            except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
                add(label, "FAIL", f"{rel}: {exc}")
                file_failures += 1
        else:
            file_failures += 1

    failed = any(item["status"] == "FAIL" for item in checks)
    return {
        "status": "FAIL" if failed else "PASS",
        "summary": {
            "checks": len(checks),
            "failures": sum(item["status"] == "FAIL" for item in checks),
            "files": len(entries),
            "file_failures": file_failures,
        },
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    default_manifest = Path(__file__).resolve().parents[1] / "CHATGPT_PROJECT" / "PROJECT_REFERENCE_MANIFEST.json"
    parser.add_argument("--manifest", type=Path, default=default_manifest)
    args = parser.parse_args(argv)

    result = validate_pack(args.manifest)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
