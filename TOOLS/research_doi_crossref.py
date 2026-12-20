#!/usr/bin/env python3
"""Optional, bounded Crossref DOI metadata lookup for ASTRA research records.

Only the fixed HTTPS host api.crossref.org is contacted. Redirects are
rejected, requests are sequential, and response sizes/timeouts are bounded.
A registry record is bibliographic evidence, not scientific peer review.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

if __package__:
    from .research_source_audit import inspect_identifier
else:  # Direct script execution places TOOLS/ on sys.path.
    from research_source_audit import inspect_identifier

API_BASE = "https://api.crossref.org"
USER_AGENT = (
    "ASTRA-WORKFLOW/1.2.1 "
    "(https://github.com/AslaniArtemis9/-ASTRA-WORKFLOW)"
)
DEFAULT_TIMEOUT = 8.0
DEFAULT_MAX_BYTES = 1_048_576
MAX_TIMEOUT = 30.0
MAX_RESPONSE_BYTES = 5 * 1_048_576


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Do not follow redirects, even when the registry returns one."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_status_result(status_code: int) -> str:
    if 300 <= status_code < 400:
        return "redirect_rejected"
    if status_code == 404:
        return "not_found"
    if status_code == 429:
        return "rate_limited"
    if status_code == 403:
        return "access_denied"
    if status_code >= 500:
        return "registry_service_error"
    return "http_error"


def _request_json(
    path: str,
    opener,
    timeout: float,
    max_bytes: int,
) -> dict:
    """Request one fixed-host Crossref JSON endpoint with bounded resources."""
    if not path.startswith("/works/") or path.startswith("//"):
        return {"status": "invalid_internal_path"}

    request = urllib.request.Request(
        API_BASE + path,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )

    try:
        response = opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        try:
            exc.close()
        except Exception:
            pass
        return {
            "status": _http_status_result(status_code),
            "http_status": status_code,
        }
    except (socket.timeout, TimeoutError):
        return {"status": "timeout"}
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return {"status": "timeout"}
        return {"status": "network_error"}
    except OSError:
        return {"status": "network_error"}

    try:
        with response:
            status_code = response.getcode()
            if status_code != 200:
                return {
                    "status": _http_status_result(int(status_code)),
                    "http_status": int(status_code),
                }

            headers = getattr(response, "headers", None)
            content_type = (
                headers.get("Content-Type", "") if headers is not None else ""
            )
            media_type = content_type.split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                return {
                    "status": "invalid_content_type",
                    "http_status": int(status_code),
                }

            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                return {
                    "status": "response_too_large",
                    "http_status": int(status_code),
                }
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError):
                return {
                    "status": "invalid_json",
                    "http_status": int(status_code),
                }
            if not isinstance(payload, dict) or not isinstance(
                payload.get("message"), dict
            ):
                return {
                    "status": "invalid_response_shape",
                    "http_status": int(status_code),
                }
            return {
                "status": "ok",
                "http_status": int(status_code),
                "message": payload["message"],
            }
    except (socket.timeout, TimeoutError):
        return {"status": "timeout"}
    except OSError:
        return {"status": "network_error"}


def _bounded_sequence(value, limit: int = 30):
    if isinstance(value, list):
        return value[:limit]
    if value is None:
        return []
    return [value]


def _metadata_subset(message: dict) -> dict:
    """Return a bounded, relevant subset; do not fetch linked full text."""
    fields = (
        "DOI",
        "title",
        "author",
        "publisher",
        "type",
        "container-title",
        "published-print",
        "published-online",
        "issued",
        "created",
        "URL",
        "is-referenced-by-count",
        "member",
        "update-to",
    )
    selected = {}
    for field in fields:
        if field not in message:
            continue
        value = message[field]
        if field in {"title", "author", "container-title", "update-to"}:
            selected[field] = _bounded_sequence(value, 30)
        else:
            selected[field] = value
    return selected


def _report(identifier, status, **extra):
    return {
        "report_version": "1.0.0",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "identifier": identifier,
        "status": status,
        "metadata_api_provider": "Crossref REST API",
        "verification_scope": "crossref_registry_metadata_only",
        "scientific_validity_checked": False,
        "source_quality_checked": False,
        **extra,
    }


def lookup_doi(
    identifier: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    opener=None,
) -> dict:
    """Look up a DOI's registration agency and, if Crossref, its metadata.

    This function contacts only api.crossref.org and never follows redirects.
    An agency result other than Crossref is reported without treating the DOI
    as invalid; other registration-agency metadata is outside this tool.
    """
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not 0.5 <= timeout <= MAX_TIMEOUT
    ):
        raise ValueError(f"timeout must be between 0.5 and {MAX_TIMEOUT} seconds")
    if (
        isinstance(max_bytes, bool)
        or not isinstance(max_bytes, int)
        or not 1024 <= max_bytes <= MAX_RESPONSE_BYTES
    ):
        raise ValueError(
            f"max_bytes must be an integer from 1024 to {MAX_RESPONSE_BYTES}"
        )

    syntax = inspect_identifier(identifier)
    if syntax["identifier_kind"] != "doi" or syntax["syntax_status"] != "valid":
        return _report(
            identifier,
            "invalid_identifier",
            syntax_audit=syntax,
            network_requests=0,
        )

    normalized = syntax["normalized_identifier"]
    doi = unquote(urlsplit(normalized).path.lstrip("/"))
    encoded_doi = quote(doi, safe="/-._;()")
    client = opener if opener is not None else urllib.request.build_opener(
        _NoRedirectHandler()
    )

    agency_result = _request_json(
        f"/works/{encoded_doi}/agency",
        client,
        float(timeout),
        max_bytes,
    )
    if agency_result["status"] != "ok":
        result_status = (
            "agency_not_resolved_by_crossref"
            if agency_result["status"] == "not_found"
            else f"agency_lookup_{agency_result['status']}"
        )
        return _report(
            normalized,
            result_status,
            doi=doi,
            network_requests=1,
            agency_lookup=agency_result,
            notes=[
                "A Crossref agency lookup failure does not prove that the DOI is nonexistent."
            ],
        )

    agency_message = agency_result["message"]
    agency_record = agency_message.get("agency")
    if not isinstance(agency_record, dict):
        return _report(
            normalized,
            "invalid_agency_response",
            doi=doi,
            network_requests=1,
            agency_lookup={"http_status": agency_result["http_status"]},
        )

    agency_id = agency_record.get("id")
    agency_label = agency_record.get("label")
    if not isinstance(agency_id, str) or not agency_id.strip():
        return _report(
            normalized,
            "invalid_agency_response",
            doi=doi,
            network_requests=1,
            agency=agency_record,
        )

    if agency_id.strip().lower() != "crossref":
        return _report(
            normalized,
            "registered_with_other_agency",
            doi=doi,
            network_requests=1,
            agency={"id": agency_id, "label": agency_label},
            notes=[
                "The registration agency is not Crossref; metadata from that agency is not retrieved by this tool."
            ],
        )

    works_result = _request_json(
        f"/works/{encoded_doi}",
        client,
        float(timeout),
        max_bytes,
    )
    if works_result["status"] != "ok":
        result_status = (
            "crossref_agency_record_not_found"
            if works_result["status"] == "not_found"
            else f"works_lookup_{works_result['status']}"
        )
        return _report(
            normalized,
            result_status,
            doi=doi,
            network_requests=2,
            agency={"id": agency_id, "label": agency_label},
            works_lookup=works_result,
        )

    message = works_result["message"]
    returned_doi = message.get("DOI")
    if not isinstance(returned_doi, str) or not returned_doi.strip():
        return _report(
            normalized,
            "works_lookup_invalid_response_shape",
            doi=doi,
            network_requests=2,
            notes=["Crossref work response did not include a non-empty DOI field."],
        )
    if returned_doi.strip().lower() != doi.lower():
        return _report(
            normalized,
            "doi_record_mismatch",
            doi=doi,
            network_requests=2,
            returned_doi=returned_doi,
            notes=["The DOI in the Crossref response does not match the requested DOI."],
        )

    return _report(
        normalized,
        "crossref_record_found",
        doi=doi,
        network_requests=2,
        agency={"id": agency_id, "label": agency_label},
        metadata=_metadata_subset(message),
        notes=[
            "Crossref registration confirms a registry metadata record, not peer review, source authenticity, scientific quality, or claim correctness.",
            "Any update-to metadata requires separate human review; this result does not automatically classify retraction or correction status.",
        ],
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Optionally check DOI registration metadata through the Crossref REST API."
    )
    parser.add_argument("--doi", required=True, help="Bare DOI, doi: prefix, or doi.org URL.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--output", help="Optional JSON report path.")
    args = parser.parse_args(argv)

    try:
        report = lookup_doi(
            args.doi,
            timeout=args.timeout,
            max_bytes=args.max_bytes,
        )
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered + "\n", encoding="utf-8")
        else:
            print(rendered)

        if report["status"] in {"crossref_record_found", "registered_with_other_agency"}:
            return 0
        if report["status"] == "invalid_identifier":
            return 2
        return 1
    except (OSError, ValueError) as exc:
        print("error:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
