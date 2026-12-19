"""Validate the ASTRA ChatGPT Project reference pack manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


DEFAULT_MANIFEST = Path("CHATGPT_PROJECT/reference-pack.json")


def validate_manifest(manifest_path: Path) -> list[str]:
    """Return validation errors; an empty list means the pack is structurally valid."""
    errors: list[str] = []
    manifest_path = manifest_path.resolve()
    try:
        data: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    except OSError as exc:
        return [f"Cannot read manifest: {exc}"]
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["Manifest root must be a JSON object."]

    for field in ("schema_version", "pack_version", "astra_version", "title"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            errors.append(f"Missing or invalid required field: {field}")

    required = data.get("required_files")
    order = data.get("canonical_order")
    if not isinstance(required, list) or not required:
        return errors + ["required_files must be a non-empty array."]
    if not isinstance(order, list) or not all(isinstance(x, str) for x in order):
        return errors + ["canonical_order must be an array of paths."]

    root = manifest_path.parent.parent
    version_file = root / "VERSION"
    if version_file.is_file() and data.get("astra_version") != version_file.read_text(encoding="utf-8").strip():
        errors.append("astra_version does not match the repository VERSION file.")

    seen: set[str] = set()
    required_paths: list[str] = []
    authority_by_path: dict[str, int] = {}
    for index, item in enumerate(required):
        if not isinstance(item, dict):
            errors.append(f"required_files[{index}] must be an object.")
            continue
        rel = item.get("path")
        if not isinstance(rel, str) or not rel.strip():
            errors.append(f"required_files[{index}] has no valid path.")
            continue
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts or "\\" in rel:
            errors.append(f"Unsafe relative path: {rel}")
            continue
        normalized = path.as_posix()
        if normalized in seen:
            errors.append(f"Duplicate required file: {normalized}")
        seen.add(normalized)
        required_paths.append(normalized)
        target = (root / path).resolve()
        try:
            target.relative_to(root.resolve())
        except ValueError:
            errors.append(f"Path escapes repository root: {normalized}")
            continue
        if not target.is_file():
            errors.append(f"Required file is missing: {normalized}")
        else:
            try:
                if not target.read_text(encoding="utf-8").strip():
                    errors.append(f"Required file is empty: {normalized}")
            except UnicodeDecodeError:
                errors.append(f"Required file is not valid UTF-8: {normalized}")

        if not isinstance(item.get("role"), str) or not item["role"].strip():
            errors.append(f"Missing role for required file: {normalized}")
        authority = item.get("authority")
        if not isinstance(authority, int) or isinstance(authority, bool):
            errors.append(f"Missing integer authority for required file: {normalized}")
        else:
            authority_by_path[normalized] = authority
        if not isinstance(item.get("update_when"), str) or not item["update_when"].strip():
            errors.append(f"Missing update_when guidance for required file: {normalized}")

    if len(order) != len(set(order)):
        errors.append("canonical_order contains duplicate paths.")
    if set(order) != set(required_paths):
        errors.append("canonical_order must contain each required file exactly once.")
    authorities = list(authority_by_path.values())
    if len(authority_by_path) == len(required_paths):
        if sorted(authorities) != list(range(1, len(required_paths) + 1)):
            errors.append("File authority values must be unique consecutive integers starting at 1.")
        expected_order = [path for path, _ in sorted(authority_by_path.items(), key=lambda pair: pair[1])]
        if order != expected_order:
            errors.append("canonical_order must follow ascending authority values.")

    policy = data.get("update_policy")
    if not isinstance(policy, dict):
        errors.append("update_policy must be a JSON object.")
    else:
        for key in (
            "verify_repository_version_before_upload",
            "replace_project_files_after_merge_only",
            "do_not_claim_automatic_project_sync",
            "do_not_claim_python_or_sqlite_execution_from_file_upload",
        ):
            if policy.get(key) is not True:
                errors.append(f"update_policy.{key} must be true.")

    compatibility = data.get("compatibility")
    if not isinstance(compatibility, dict):
        errors.append("compatibility must be a JSON object.")
    elif compatibility.get("project_file_upload_is_context_only") is not True:
        errors.append("Project-file context boundary must be explicit.")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args(argv)
    errors = validate_manifest(args.manifest)
    if errors:
        print("ASTRA PROJECT PACK: FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print("ASTRA PROJECT PACK: PASS")
    print(f"Manifest: {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
