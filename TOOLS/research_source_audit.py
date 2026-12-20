#!/usr/bin/env python3
"""Offline structural validation for ASTRA research DOI/URL identifiers.

No network requests are made. Syntax validity does not prove that a DOI
resolves, a URL is reachable, or a source is scientifically credible.
"""
import argparse
import ipaddress
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

DOI_PATTERN = re.compile(r"10\.\d{4,9}/[^\s<>\"{}|\\^\x60]+", re.IGNORECASE)
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
DOI_HOSTS = {"doi.org", "www.doi.org"}
FORBIDDEN_HOSTS = {"localhost"}
FORBIDDEN_SUFFIXES = (".localhost", ".local", ".internal", ".test")


def _result(raw, kind, status, normalized=None, checks=None, notes=None):
    return {
        "raw_identifier": raw,
        "identifier_kind": kind,
        "syntax_status": status,
        "normalized_identifier": normalized,
        "checks": checks or {},
        "notes": notes or [],
        "verification_scope": "offline_syntax_only",
        "network_checked": False,
    }


def _valid_doi(value):
    return bool(DOI_PATTERN.fullmatch(value))


def _doi_from_value(value):
    candidate = value.strip()
    if candidate.lower().startswith("doi:"):
        return "doi", candidate[4:].strip()

    if candidate.lower().startswith(("http://", "https://")):
        try:
            parsed = urlsplit(candidate)
            host = (parsed.hostname or "").lower()
            if host in DOI_HOSTS:
                if parsed.username is not None or parsed.password is not None:
                    return "doi_url_invalid", None
                if parsed.port is not None or parsed.query or parsed.fragment:
                    return "doi_url_invalid", None
                return "doi", unquote(parsed.path.lstrip("/"))
        except ValueError:
            return None, None

    if candidate.lower().startswith("10.") and "/" in candidate:
        return "doi", candidate
    return None, None


def _normalize_url(value):
    checks = {
        "scheme_allowed": False,
        "host_present": False,
        "credentials_absent": False,
        "host_syntax_valid": False,
        "port_valid": False,
    }
    notes = []
    if any(ord(ch) < 32 for ch in value) or any(ch.isspace() for ch in value):
        notes.append("URL contains whitespace or control characters.")
        return None, checks, notes

    try:
        parsed = urlsplit(value)
        scheme = parsed.scheme.lower()
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        notes.append("URL syntax or port is malformed.")
        return None, checks, notes

    checks["scheme_allowed"] = scheme in {"http", "https"}
    checks["host_present"] = bool(host)
    checks["credentials_absent"] = parsed.username is None and parsed.password is None
    checks["port_valid"] = True

    if not checks["scheme_allowed"]:
        notes.append("Only HTTP and HTTPS URLs are accepted.")
    if not host:
        notes.append("URL must contain a hostname.")
        return None, checks, notes
    if not checks["credentials_absent"]:
        notes.append("URLs containing embedded credentials are rejected.")

    host_lower = host.rstrip(".").lower()
    if host_lower in FORBIDDEN_HOSTS or host_lower.endswith(FORBIDDEN_SUFFIXES):
        notes.append("Local or reserved internal hostnames are rejected.")
        return None, checks, notes

    try:
        ip = ipaddress.ip_address(host_lower)
        if not ip.is_global:
            notes.append("Non-public IP addresses are rejected.")
            return None, checks, notes
        ascii_host = ip.compressed
        is_ipv6 = ip.version == 6
    except ValueError:
        try:
            ascii_host = host_lower.encode("idna").decode("ascii")
        except UnicodeError:
            notes.append("Hostname cannot be normalized using IDNA.")
            return None, checks, notes
        labels = ascii_host.split(".")
        if len(labels) < 2 or all(label.isdigit() for label in labels) or any(
            not label or len(label) > 63 or not DOMAIN_LABEL.fullmatch(label)
            for label in labels
        ):
            notes.append("Hostname is not a valid fully qualified domain name.")
            return None, checks, notes
        is_ipv6 = False

    checks["host_syntax_valid"] = True
    if not (checks["scheme_allowed"] and checks["credentials_absent"]):
        return None, checks, notes

    netloc_host = f"[{ascii_host}]" if is_ipv6 else ascii_host
    if port is not None and not (scheme == "http" and port == 80) and not (
        scheme == "https" and port == 443
    ):
        netloc_host = f"{netloc_host}:{port}"

    normalized = urlunsplit((
        scheme,
        netloc_host,
        parsed.path or "/",
        parsed.query,
        parsed.fragment,
    ))
    return normalized, checks, notes


def inspect_identifier(value):
    """Inspect one DOI/URL string without contacting the target."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return _result(value, "missing", "missing", notes=["No DOI or URL supplied."])
    if not isinstance(value, str):
        return _result(value, "invalid", "invalid", notes=["Identifier must be a string."])

    kind, doi = _doi_from_value(value)
    if kind == "doi_url_invalid":
        return _result(
            value, "doi_url", "invalid",
            checks={"doi_resolver_host": False, "doi_format_valid": False},
            notes=["DOI resolver URL must not include credentials, a port, query, or fragment."],
        )
    if kind == "doi":
        valid = _valid_doi(doi or "")
        checks = {"doi_format_valid": valid}
        if not valid:
            return _result(
                value, "doi", "invalid", checks=checks,
                notes=["DOI must use a 10.<4-9 digit prefix>/<non-empty suffix> form."],
            )
        canonical = "https://doi.org/" + quote(doi, safe="/-._;()")
        return _result(value, "doi", "valid", canonical, checks)

    normalized, checks, notes = _normalize_url(value)
    if normalized is None:
        return _result(value, "url", "invalid", checks=checks, notes=notes)
    return _result(value, "url", "valid", normalized, checks)


def audit_sources(workspace):
    source_path = Path(workspace) / "sources.json"
    if not source_path.exists():
        sources = []
    else:
        sources = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(sources, list):
        raise ValueError("sources.json must contain a JSON array")

    results = []
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            item = _result(None, "invalid", "invalid", notes=["Source record must be a JSON object."])
            item["source_id"] = f"row-{index + 1}"
        else:
            item = inspect_identifier(source.get("url_or_doi"))
            item["source_id"] = source.get("source_id", f"row-{index + 1}")
        results.append(item)

    counts = {"total": len(results), "valid": 0, "invalid": 0, "missing": 0}
    for item in results:
        counts[item["syntax_status"]] += 1

    return {
        "report_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "verification_scope": "offline_identifier_syntax_only",
        "network_requests": 0,
        "summary": counts,
        "results": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Audit DOI/URL syntax in ASTRA research records; performs no network requests."
    )
    parser.add_argument("--workspace", default="./astra_workspace")
    parser.add_argument("--output", help="Optional JSON report path.")
    parser.add_argument(
        "--strict", action="store_true",
        help="Return a failing exit code for missing identifiers as well as invalid ones.",
    )
    args = parser.parse_args(argv)

    try:
        report = audit_sources(args.workspace)
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered + "\n", encoding="utf-8")
        else:
            print(rendered)

        failed = report["summary"]["invalid"] > 0
        if args.strict:
            failed = failed or report["summary"]["missing"] > 0
        return 1 if failed else 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("error:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
