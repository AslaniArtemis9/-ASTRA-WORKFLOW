#!/usr/bin/env python3
"""Deterministic cross-document checks for the ASTRA Project reference pack."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SEMVER_RE = re.compile(r"\d+\.\d+\.\d+\Z")
HEADER_PATTERNS = {
    "CHATGPT_PROJECT/ASTRA_PROJECT_HANDBOOK_FA.md": {
        "software": re.compile(
            r"^\*\*مبنای نرم‌افزاری:\*\*[ \t]+ASTRA WORKFLOW[ \t]+(\d+\.\d+\.\d+)[ \t]*$",
            re.MULTILINE,
        ),
        "reference-pack": re.compile(
            r"^\*\*نسخهٔ بسته:\*\*[ \t]+(\d+\.\d+\.\d+)[ \t]*$",
            re.MULTILINE,
        ),
    },
    "CHATGPT_PROJECT/ASTRA_CAPABILITY_REGISTER_FA.md": {
        "software": re.compile(
            r"^\*\*نسخهٔ رسمی ثبت‌شده در فایل VERSION:\*\*[ \t]+(\d+\.\d+\.\d+)[ \t]*$",
            re.MULTILINE,
        ),
        "reference-pack": re.compile(
            r"^\*\*نسخهٔ بستهٔ مرجع:\*\*[ \t]+(\d+\.\d+\.\d+)[ \t]*$",
            re.MULTILINE,
        ),
    },
    "CHATGPT_PROJECT/ASTRA_REFERENCE_GOVERNANCE_FA.md": {
        "software": re.compile(
            r"^\*\*مبنای نرم‌افزاری:\*\*[ \t]+ASTRA WORKFLOW[ \t]+(\d+\.\d+\.\d+)[ \t]*$",
            re.MULTILINE,
        ),
        "reference-pack": re.compile(
            r"^\*\*نسخهٔ بسته:\*\*[ \t]+(\d+\.\d+\.\d+)[ \t]*$",
            re.MULTILINE,
        ),
    },
}


def _check_declaration(
    content: str,
    rel: str,
    label: str,
    expected: str,
    pattern: re.Pattern[str],
    findings: list[str],
) -> None:
    matches = pattern.findall(content)
    if len(matches) != 1:
        findings.append(
            f"{rel} must contain exactly one explicit {label} version declaration"
        )
        return
    actual = matches[0]
    if actual != expected:
        findings.append(
            f"{rel} declares {label} {actual}; manifest requires {expected}"
        )


def check_pack(root: Path) -> dict:
    root = root.resolve()
    manifest_path = root / "CHATGPT_PROJECT" / "PROJECT_REFERENCE_MANIFEST.json"
    findings: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return {"status": "FAIL", "findings": [f"Cannot read manifest: {exc}"]}
    if not isinstance(manifest, dict):
        return {"status": "FAIL", "findings": ["Manifest must be a JSON object"]}

    astra_version = manifest.get("astra_version")
    pack_version = manifest.get("pack_version")
    for label, value in (("astra_version", astra_version), ("pack_version", pack_version)):
        if not isinstance(value, str) or not SEMVER_RE.fullmatch(value):
            findings.append(f"Manifest {label} must be a semantic version string")

    version_file = root / "VERSION"
    try:
        installed_version = version_file.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as exc:
        installed_version = ""
        findings.append(f"Cannot read root VERSION file: {exc}")
    if not installed_version:
        findings.append("Root VERSION file is empty")
    elif not SEMVER_RE.fullmatch(installed_version):
        findings.append("Root VERSION must contain exactly one semantic version")
    elif isinstance(astra_version, str) and installed_version != astra_version:
        findings.append(
            f"Manifest astra_version {astra_version} does not match root VERSION {installed_version}"
        )

    files = manifest.get("files", [])
    if not isinstance(files, list):
        findings.append("Manifest files must be a list")
        files = []
    by_path = {}
    for index, item in enumerate(files):
        if not isinstance(item, dict):
            findings.append(f"Manifest files[{index}] must be an object")
            continue
        rel = item.get("path")
        if isinstance(rel, str):
            if rel in by_path:
                findings.append(f"Duplicate manifest file path: {rel}")
            by_path[rel] = item

    contents: dict[str, str] = {}
    for rel, item in by_path.items():
        relative = Path(rel)
        if relative.is_absolute() or ".." in relative.parts:
            findings.append(f"Unsafe manifest file path: {rel}")
            continue
        target = (root / relative).resolve()
        if target != root and root not in target.parents:
            findings.append(f"Manifest file path escapes repository root: {rel}")
            continue
        if not target.is_file():
            if item.get("required", False):
                findings.append(f"Required file missing: {rel}")
            continue
        try:
            content = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            findings.append(f"Cannot read {rel} as UTF-8: {exc}")
            continue
        contents[rel] = content
        if not content.strip():
            findings.append(f"Empty reference file: {rel}")

    instructions = root / "ASTRA_PROJECT_INSTRUCTIONS_FA.md"
    if instructions.is_file():
        try:
            instruction_text = instructions.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            findings.append(f"Cannot read ASTRA_PROJECT_INSTRUCTIONS_FA.md as UTF-8: {exc}")
        else:
            for rel in by_path:
                if Path(rel) == Path("ASTRA_PROJECT_INSTRUCTIONS_FA.md"):
                    continue
                name = Path(rel).name
                if name not in instruction_text:
                    findings.append(
                        f"Project instructions do not reference manifest file: {name}"
                    )

    expected_versions = {
        "software": astra_version if isinstance(astra_version, str) else "",
        "reference-pack": pack_version if isinstance(pack_version, str) else "",
    }
    for rel, labels in HEADER_PATTERNS.items():
        content = contents.get(rel)
        if content is None:
            continue
        for label, pattern in labels.items():
            expected = expected_versions[label]
            if not expected:
                continue
            _check_declaration(content, rel, label, expected, pattern, findings)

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
