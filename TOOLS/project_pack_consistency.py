#!/usr/bin/env python3
"""Deterministic cross-document checks for the ASTRA Project reference pack."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def check_pack(root: Path) -> dict:
    manifest_path = root / "CHATGPT_PROJECT" / "PROJECT_REFERENCE_MANIFEST.json"
    findings: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return {"status": "FAIL", "findings": [f"Cannot read manifest: {exc}"]}

    astra_version = str(manifest.get("astra_version", ""))
    pack_version = str(manifest.get("pack_version", ""))
    files = manifest.get("files", [])
    by_path = {}
    for item in files:
        path = item.get("path")
        if isinstance(path, str):
            by_path[path] = item

    for rel, item in by_path.items():
        target = root / rel
        if not target.is_file():
            if item.get("required", False):
                findings.append(f"Required file missing: {rel}")
            continue
        try:
            content = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            findings.append(f"Cannot read {rel} as UTF-8: {exc}")
            continue
        if not content.strip():
            findings.append(f"Empty reference file: {rel}")

    instructions = root / "ASTRA_PROJECT_INSTRUCTIONS_FA.md"
    if instructions.is_file():
        text = instructions.read_text(encoding="utf-8")
        for rel in by_path:
            # The instruction file cannot meaningfully reference itself.
            if Path(rel) == Path("ASTRA_PROJECT_INSTRUCTIONS_FA.md"):
                continue
            name = Path(rel).name
            if name not in text:
                findings.append(f"Project instructions do not reference manifest file: {name}")

    version_checks = [
        ("CHATGPT_PROJECT/ASTRA_PROJECT_HANDBOOK_FA.md", astra_version, "software version"),
        ("CHATGPT_PROJECT/ASTRA_PROJECT_HANDBOOK_FA.md", pack_version, "reference-pack version"),
        ("CHATGPT_PROJECT/ASTRA_CAPABILITY_REGISTER_FA.md", astra_version, "software version"),
        ("CHATGPT_PROJECT/ASTRA_REFERENCE_GOVERNANCE_FA.md", astra_version, "software version"),
        ("CHATGPT_PROJECT/ASTRA_CAPABILITY_REGISTER_FA.md", pack_version, "reference-pack version"),
        ("CHATGPT_PROJECT/ASTRA_REFERENCE_GOVERNANCE_FA.md", pack_version, "reference-pack version"),
    ]
    for rel, version, label in version_checks:
        path = root / rel
        if path.is_file() and version and version not in path.read_text(encoding="utf-8"):
            findings.append(f"{rel} does not declare manifest {label} {version}")

    return {"status": "PASS" if not findings else "FAIL", "findings": findings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = check_pack(args.root.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
