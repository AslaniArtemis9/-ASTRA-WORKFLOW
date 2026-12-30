#!/usr/bin/env python3
"""Authenticated HTTP adapter for ASTRA's allow-listed workflow engine.

The adapter is single-tenant by design. It does not expose a general shell,
Python execution, filesystem browser, or arbitrary engine-operation interface.
"""
from __future__ import annotations

import hmac
import json
import logging
import math
import os
import shutil
import threading
import time
import uuid
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

try:
    from TOOLS.workflow_engine import _safe_relative, run_workflow, validate_manifest
except ModuleNotFoundError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from TOOLS.workflow_engine import _safe_relative, run_workflow, validate_manifest


SERVICE_VERSION = "1.2.1"
MCP_PROTOCOL_VERSION = "2026-07-28"
MAX_WORKFLOW_STEPS = 40
MAX_INPUT_FILES = 24
MAX_INPUT_FILE_BYTES = 256 * 1024
MAX_ARTIFACT_BYTES = 256 * 1024
MAX_TOTAL_ARTIFACT_BYTES = 512 * 1024
REQUEST_DIRECTORY = ".astra-requests"
LOGGER = logging.getLogger("astra.hosted_adapter")


def _reject_nonstandard_json_constant(value: str) -> None:
    """Reject JavaScript-style constants that are not valid JSON values."""
    raise ValueError(f"non-standard JSON constant is not permitted: {value}")


@dataclass(frozen=True)
class AdapterConfig:
    token: str
    workspace_root: Path
    max_request_bytes: int = 1024 * 1024
    allowed_origins: frozenset[str] = frozenset()
    max_connections: int = 32
    request_timeout_seconds: float = 10.0
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60
    additional_tokens: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.token, str) or len(self.token) < 32:
            raise ValueError("ASTRA API token must contain at least 32 characters")
        if not isinstance(self.additional_tokens, tuple):
            raise ValueError("additional API tokens must be provided as a tuple")
        if len(self.additional_tokens) > 8:
            raise ValueError("at most 8 additional ASTRA API tokens may be configured")
        if any(not isinstance(item, str) or len(item) < 32 for item in self.additional_tokens):
            raise ValueError("each additional ASTRA API token must contain at least 32 characters")
        if self.token in self.additional_tokens or len(set(self.additional_tokens)) != len(self.additional_tokens):
            raise ValueError("configured ASTRA API tokens must be unique")
        integer_settings = (
            ("max_request_bytes", self.max_request_bytes, 1024),
            ("max_connections", self.max_connections, 1),
            ("rate_limit_requests", self.rate_limit_requests, 1),
            ("rate_limit_window_seconds", self.rate_limit_window_seconds, 1),
        )
        for name, value, minimum in integer_settings:
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                raise ValueError(f"{name} must be an integer greater than or equal to {minimum}")
        if (
            isinstance(self.request_timeout_seconds, bool)
            or not isinstance(self.request_timeout_seconds, (int, float))
            or not math.isfinite(self.request_timeout_seconds)
            or not 0 < self.request_timeout_seconds <= 3600
        ):
            raise ValueError("request_timeout_seconds must be finite and between 0 and 3600 seconds")
        if self.rate_limit_requests < 1 or self.rate_limit_window_seconds < 1:
            raise ValueError("rate limit values must be positive")
        object.__setattr__(self, "workspace_root", Path(self.workspace_root).expanduser().resolve())


def _plain_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        return False
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in {"..", "."} for part in path.parts):
        return False
    if REQUEST_DIRECTORY in path.parts or any(part.startswith(".") for part in path.parts):
        return False
    return True


def _validate_manifest_for_api(manifest: Any) -> list[str]:
    errors = validate_manifest(manifest)
    if errors:
        return errors
    if len(manifest["steps"]) > MAX_WORKFLOW_STEPS:
        errors.append(f"workflow exceeds the {MAX_WORKFLOW_STEPS}-step API limit")
        return errors
    workspace = manifest.get("workspace", "./astra_workspace")
    if not _plain_relative_path(workspace) and workspace not in {".", "./"}:
        errors.append("workspace must be a plain relative path")
    for index, step in enumerate(manifest["steps"]):
        for key in ("input", "output", "json_output"):
            value = step.get(key)
            if value is not None and not _plain_relative_path(value):
                errors.append(f"steps[{index}].{key} must be a safe relative path")
    return errors


def _safe_upload_key(key: Any) -> bool:
    if not _plain_relative_path(key) or len(key) > 160:
        return False
    path = PurePosixPath(key)
    return all(not part.startswith(".") for part in path.parts)


def _scrub_paths(value: Any, workspace_root: Path) -> Any:
    root = str(workspace_root)
    if isinstance(value, str):
        return value.replace(root, "$ASTRA_WORKSPACE")
    if isinstance(value, list):
        return [_scrub_paths(item, workspace_root) for item in value]
    if isinstance(value, dict):
        return {key: _scrub_paths(item, workspace_root) for key, item in value.items()}
    return value


def _collect_artifacts(
    manifest: dict[str, Any],
    workspace_root: Path,
) -> tuple[dict[str, dict[str, str]], list[str]]:
    workspace = _safe_relative(
        workspace_root,
        manifest.get("workspace", "./astra_workspace"),
        must_exist=False,
    )
    artifacts: dict[str, dict[str, str]] = {}
    warnings: list[str] = []
    total_bytes = 0

    for step in manifest["steps"]:
        for field in ("output", "json_output"):
            relative_name = step.get(field)
            if not isinstance(relative_name, str):
                continue
            try:
                target = _safe_relative(workspace, relative_name, must_exist=True)
                if not target.is_file():
                    continue
                size = target.stat().st_size
                artifact_key = f"{step['id']}.{field}"
                if size > MAX_ARTIFACT_BYTES:
                    warnings.append(f"{artifact_key}: artifact exceeds the per-file response limit")
                    continue
                if total_bytes + size > MAX_TOTAL_ARTIFACT_BYTES:
                    warnings.append(f"{artifact_key}: total artifact response limit reached")
                    continue
                content = target.read_text(encoding="utf-8")
                artifacts[artifact_key] = {"path": relative_name, "content": content}
                total_bytes += size
            except (OSError, UnicodeError, ValueError):
                warnings.append(f"{step['id']}.{field}: artifact could not be collected")
    return artifacts, warnings



def _mcp_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "astra_health",
            "title": "ASTRA service health",
            "description": "Check the ASTRA execution service version and availability. Does not expose workspace paths or secrets.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
        },
        {
            "name": "astra_validate_workflow",
            "title": "Validate ASTRA workflow",
            "description": "Validate a workflow manifest against ASTRA's allow-listed engines and safe path rules without executing it.",
            "inputSchema": {
                "type": "object",
                "properties": {"manifest": {"type": "object", "description": "ASTRA workflow manifest"}},
                "required": ["manifest"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
        },
        {
            "name": "astra_run_workflow",
            "title": "Run ASTRA workflow",
            "description": "Execute a validated allow-listed ASTRA workflow. This can write to the configured private workspace and should only be called when the user explicitly requested execution.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "manifest": {"type": "object", "description": "ASTRA workflow manifest"},
                    "files": {
                        "type": "object",
                        "description": "Map of relative input paths to JSON objects. Keys must exactly match manifest step input references.",
                        "additionalProperties": {"type": "object"},
                    },
                },
                "required": ["manifest"],
                "additionalProperties": False,
            },
            "annotations": {
                "readOnlyHint": False,
                "destructiveHint": True,
                "idempotentHint": False,
                "openWorldHint": False,
            },
        },
    ]


def _mcp_error(request_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    result: dict[str, Any] = {
        "jsonrpc": "2.0",
        "error": error,
        "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "ASTRA Hosted Adapter", "version": SERVICE_VERSION}},
    }
    if request_id is not None:
        result["id"] = request_id
    return result


def _mcp_result(request_id: Any, value: Any, is_error: bool = False) -> dict[str, Any]:
    rendered = json.dumps(value, ensure_ascii=False, indent=2)
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": {
            "resultType": "complete",
            "content": [{"type": "text", "text": rendered}],
            "structuredContent": value,
            "isError": is_error,
            "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "ASTRA Hosted Adapter", "version": SERVICE_VERSION}},
        },
    }


def _origin_allowed(origin: str | None, allowed_origins: frozenset[str]) -> bool:
    if origin is None:
        return True
    if origin in allowed_origins:
        return True
    try:
        parsed = urlsplit(origin)
        hostname = parsed.hostname
    except ValueError:
        # Malformed Origin values (for example, an unterminated IPv6 literal)
        # must be rejected as an untrusted origin, not escape the request handler.
        return False
    return (
        parsed.scheme == "http"
        and hostname in {"localhost", "127.0.0.1", "::1"}
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
    )


def _create_request_directory(workspace_root: Path, request_id: str) -> Path:
    """Create a private staging directory without following a request-root symlink."""
    workspace = workspace_root.resolve()
    request_root = workspace / REQUEST_DIRECTORY
    try:
        request_root.mkdir(mode=0o700, exist_ok=True)
    except OSError as exc:
        raise ValueError("request staging directory is unavailable") from exc
    if request_root.is_symlink():
        raise ValueError("request staging directory must not be a symlink")
    resolved_root = request_root.resolve(strict=True)
    if resolved_root.parent != workspace:
        raise ValueError("request staging directory must remain inside the workspace")

    request_dir = request_root / request_id
    request_dir.mkdir(mode=0o700, exist_ok=False)
    resolved_dir = request_dir.resolve(strict=True)
    if resolved_dir.parent != resolved_root or request_root.resolve(strict=True) != resolved_root:
        shutil.rmtree(request_dir, ignore_errors=True)
        raise ValueError("request staging directory changed during creation")
    return request_dir


def _execute_workflow_payload(
    manifest: Any,
    files: Any,
    config: AdapterConfig,
    run_lock: threading.Lock,
) -> dict[str, Any]:
    errors = _validate_manifest_for_api(manifest)
    if errors:
        raise ValueError("invalid workflow manifest: " + "; ".join(errors))
    if not isinstance(files, dict) or len(files) > MAX_INPUT_FILES:
        raise ValueError(f"files must be an object with at most {MAX_INPUT_FILES} entries")
    if any(not _safe_upload_key(key) for key in files):
        raise ValueError("uploaded file names must be safe relative paths")
    if any(not isinstance(value, dict) for value in files.values()):
        raise ValueError("each uploaded input file must contain one JSON object")

    referenced = {
        step["input"] for step in manifest["steps"]
        if isinstance(step.get("input"), str)
    }
    if referenced != set(files):
        raise ValueError(
            "uploaded files must match manifest input references exactly; "
            f"missing={sorted(referenced - set(files))}; unused={sorted(set(files) - referenced)}"
        )

    encoded_files: dict[str, bytes] = {}
    total_input_bytes = 0
    for key, value in files.items():
        try:
            encoded = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError(f"input file is not valid JSON data: {key}") from exc
        if len(encoded) > MAX_INPUT_FILE_BYTES:
            raise ValueError(f"input file exceeds size limit: {key}")
        total_input_bytes += len(encoded)
        encoded_files[key] = encoded
    if total_input_bytes > config.max_request_bytes:
        raise ValueError("uploaded input files exceed the aggregate size limit")

    if not run_lock.acquire(blocking=False):
        raise RuntimeError("another workflow is already running in this workspace")

    request_id = uuid.uuid4().hex
    request_dir: Path | None = None
    try:
        request_dir = _create_request_directory(config.workspace_root, request_id)
        run_manifest = json.loads(json.dumps(manifest))
        for key, encoded in encoded_files.items():
            destination = request_dir.joinpath(*PurePosixPath(key).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            resolved = destination.resolve()
            if request_dir.resolve() not in resolved.parents:
                raise ValueError("uploaded file path escapes the request directory")
            destination.write_bytes(encoded)
        for step in run_manifest["steps"]:
            if isinstance(step.get("input"), str):
                key = PurePosixPath(step["input"])
                step["input"] = (PurePosixPath(REQUEST_DIRECTORY, request_id) / key).as_posix()

        report = run_workflow(run_manifest, config.workspace_root)
        report = _scrub_paths(report, config.workspace_root)
        artifacts, artifact_warnings = _collect_artifacts(run_manifest, config.workspace_root)
        artifacts = _scrub_paths(artifacts, config.workspace_root)
        shutil.rmtree(request_dir, ignore_errors=True)
        return {
            "request_id": request_id,
            "status": report["status"],
            "quality_status": report.get("quality", {}).get("status"),
            "report": report,
            "artifacts": artifacts,
            "artifact_warnings": artifact_warnings,
        }
    finally:
        if request_dir is not None:
            shutil.rmtree(request_dir, ignore_errors=True)
        run_lock.release()

class _BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Threaded server with a hard cap on active client connections."""

    daemon_threads = True
    block_on_close = False

    def __init__(self, address, handler, *, max_connections: int, request_timeout_seconds: float):
        self._connection_slots = threading.BoundedSemaphore(max_connections)
        self._request_timeout_seconds = request_timeout_seconds
        super().__init__(address, handler)

    def get_request(self):
        request, client_address = super().get_request()
        request.settimeout(self._request_timeout_seconds)
        return request, client_address

    def process_request(self, request, client_address):
        if not self._connection_slots.acquire(blocking=False):
            try:
                request.sendall(
                    b"HTTP/1.1 503 Service Unavailable\r\n"
                    b"Connection: close\r\nContent-Length: 0\r\n\r\n"
                )
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._connection_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._connection_slots.release()


def make_server(host: str, port: int, config: AdapterConfig) -> ThreadingHTTPServer:
    """Create a resource-bounded adapter server; tests may bind it to localhost."""
    config.workspace_root.mkdir(parents=True, exist_ok=True)
    run_lock = threading.Lock()
    rate_lock = threading.Lock()
    rate_buckets: dict[str, tuple[float, int]] = {}

    class ASTRARequestHandler(BaseHTTPRequestHandler):
        server_version = "ASTRA"
        sys_version = ""

        def _rate_limited(self) -> bool:
            now = time.monotonic()
            client_ip = str(self.client_address[0])
            with rate_lock:
                bucket = rate_buckets.get(client_ip)
                if bucket is None or now - bucket[0] >= config.rate_limit_window_seconds:
                    if len(rate_buckets) >= 1024:
                        expired = [key for key, value in rate_buckets.items()
                                   if now - value[0] >= config.rate_limit_window_seconds]
                        for key in expired:
                            rate_buckets.pop(key, None)
                        if len(rate_buckets) >= 1024 and client_ip not in rate_buckets:
                            return True
                    rate_buckets[client_ip] = (now, 1)
                    return False
                started, count = bucket
                if count >= config.rate_limit_requests:
                    return True
                rate_buckets[client_ip] = (started, count + 1)
                return False

        def _reject_if_rate_limited(self) -> bool:
            if not self._rate_limited():
                return False
            self.close_connection = True
            self._send_json(429, {"error": "request rate limit exceeded"})
            return True

        def log_message(self, format_string: str, *args: Any) -> None:
            # Request headers and bodies are deliberately never logged.
            LOGGER.info("HTTP %s", format_string % args)

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if status == 429:
                self.send_header("Retry-After", str(config.rate_limit_window_seconds))
            self.end_headers()
            self.wfile.write(raw)

        def _authorized(self) -> bool:
            supplied = self.headers.get("Authorization", "").encode("utf-8")
            matched = False
            # Compare every configured token so the matching token's position does
            # not introduce a short-circuit timing difference.
            for token_value in (config.token, *config.additional_tokens):
                expected = ("Bearer " + token_value).encode("utf-8")
                matched = hmac.compare_digest(supplied, expected) | matched
            return matched

        def _read_json(self) -> dict[str, Any] | None:
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                self._send_json(415, {"error": "content type must be application/json"})
                return None
            if self.headers.get("Transfer-Encoding"):
                self._send_json(400, {"error": "transfer-encoded request bodies are not supported"})
                return None
            content_lengths = self.headers.get_all("Content-Length", [])
            if len(content_lengths) > 1:
                self._send_json(400, {"error": "exactly one content length header is required"})
                return None
            raw_length = content_lengths[0] if content_lengths else None
            if raw_length is None or not raw_length or any(char < "0" or char > "9" for char in raw_length):
                self._send_json(411, {"error": "content length is required"})
                return None
            normalized_length = raw_length.lstrip("0") or "0"
            max_length = str(config.max_request_bytes)
            if (
                len(normalized_length) > len(max_length)
                or (len(normalized_length) == len(max_length) and normalized_length > max_length)
            ):
                self._send_json(413, {"error": "request body exceeds the configured size limit"})
                return None
            length = int(normalized_length)
            try:
                raw = self.rfile.read(length)
                if len(raw) != length:
                    self._send_json(400, {"error": "incomplete request body"})
                    return None
                payload = json.loads(raw.decode("utf-8"), parse_constant=_reject_nonstandard_json_constant)
            except TimeoutError:
                self.close_connection = True
                self._send_json(408, {"error": "request body read timed out"})
                return None
            except (UnicodeDecodeError, ValueError):
                self._send_json(400, {"error": "request body must be valid UTF-8 JSON"})
                return None
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "request body must be a JSON object"})
                return None
            return payload

        def do_GET(self) -> None:
            if self._reject_if_rate_limited():
                return
            route = urlsplit(self.path).path
            if route == "/mcp":
                self._send_json(405, {"error": "MCP Streamable HTTP supports POST on /mcp"})
                return
            if route == "/health":
                self._send_json(200, {
                    "status": "ok",
                    "service": "astra-hosted-adapter",
                    "version": SERVICE_VERSION,
                })
                return
            self._send_json(404, {"error": "route not found"})

        def _handle_mcp(self, payload: dict[str, Any]) -> None:
            accept = self.headers.get("Accept", "")
            accepted = {item.split(";", 1)[0].strip().lower() for item in accept.split(",")}
            if not {"application/json", "text/event-stream"}.issubset(accepted):
                self._send_json(406, {"error": "Accept must include application/json and text/event-stream"})
                return

            origin = self.headers.get("Origin")
            if not _origin_allowed(origin, config.allowed_origins):
                self._send_json(403, {"error": "Origin is not allowed"})
                return

            request_id = payload.get("id")
            method = payload.get("method")
            params = payload.get("params", {})
            if payload.get("jsonrpc") != "2.0" or not isinstance(method, str) or not isinstance(params, dict):
                self._send_json(400, _mcp_error(request_id, -32600, "Invalid JSON-RPC request"))
                return
            if request_id is None:
                # The selected Streamable HTTP core revision has no general client-to-server notifications.
                self._send_json(400, _mcp_error(None, -32600, "Client notifications are not supported on this transport"))
                return
            if isinstance(request_id, bool) or not isinstance(request_id, (str, int, float)):
                self._send_json(400, _mcp_error(None, -32600, "Invalid JSON-RPC request id"))
                return

            meta = params.get("_meta")
            if not isinstance(meta, dict):
                self._send_json(400, _mcp_error(request_id, -32600, "Request metadata is required"))
                return
            protocol_version = meta.get("io.modelcontextprotocol/protocolVersion")
            body_method = method
            body_name = params.get("name") if method == "tools/call" else None
            header_version = self.headers.get("MCP-Protocol-Version")
            header_method = self.headers.get("Mcp-Method")
            header_name = self.headers.get("Mcp-Name")

            if header_version != protocol_version or header_method != body_method:
                self._send_json(400, _mcp_error(request_id, -32020, "Header mismatch"))
                return
            if method == "tools/call" and header_name != body_name:
                self._send_json(400, _mcp_error(request_id, -32020, "Mcp-Name header does not match request body"))
                return
            if protocol_version != MCP_PROTOCOL_VERSION:
                self._send_json(400, _mcp_error(
                    request_id,
                    -32022,
                    "Unsupported protocol version",
                    {"supported": [MCP_PROTOCOL_VERSION], "requested": protocol_version},
                ))
                return
            if not isinstance(meta.get("io.modelcontextprotocol/clientCapabilities"), dict):
                self._send_json(400, _mcp_error(request_id, -32600, "clientCapabilities metadata is required"))
                return

            if method == "server/discover":
                self._send_json(200, {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "resultType": "complete",
                        "supportedVersions": [MCP_PROTOCOL_VERSION],
                        "capabilities": {"tools": {"listChanged": False}},
                        "instructions": "ASTRA exposes read-only health and workflow validation tools, plus an explicitly modifying workflow execution tool. Use astra_validate_workflow before astra_run_workflow; run workflows only when the user explicitly requested execution.",
                        "ttlMs": 0,
                        "cacheScope": "private",
                        "_meta": {
                            "io.modelcontextprotocol/serverInfo": {
                                "name": "ASTRA Hosted Adapter",
                                "version": SERVICE_VERSION,
                            }
                        },
                    },
                })
                return
            if method == "ping":
                self._send_json(200, {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "resultType": "complete",
                        "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "ASTRA Hosted Adapter", "version": SERVICE_VERSION}},
                    },
                })
                return
            if method == "tools/list":
                self._send_json(200, {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "resultType": "complete",
                        "tools": _mcp_tool_definitions(),
                        "ttlMs": 0,
                        "cacheScope": "private",
                        "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "ASTRA Hosted Adapter", "version": SERVICE_VERSION}},
                    },
                })
                return
            if method != "tools/call":
                self._send_json(404, _mcp_error(request_id, -32601, f"Method not found: {method}"))
                return

            name = params.get("name")
            arguments = params.get("arguments", {})
            if not isinstance(name, str) or not isinstance(arguments, dict):
                self._send_json(400, _mcp_error(request_id, -32602, "Tool name and object arguments are required"))
                return

            try:
                if name == "astra_health":
                    if arguments:
                        raise ValueError("astra_health does not accept arguments")
                    value = {
                        "status": "ok",
                        "service": "astra-hosted-adapter",
                        "version": SERVICE_VERSION,
                        "mcp_protocol": MCP_PROTOCOL_VERSION,
                    }
                    self._send_json(200, _mcp_result(request_id, value))
                    return
                if name == "astra_validate_workflow":
                    if set(arguments) != {"manifest"}:
                        raise ValueError("astra_validate_workflow requires exactly one manifest argument")
                    manifest = arguments["manifest"]
                    errors = _validate_manifest_for_api(manifest)
                    value = {
                        "valid": not errors,
                        "workflow_id": manifest.get("workflow_id") if isinstance(manifest, dict) else None,
                        "step_count": len(manifest.get("steps", [])) if isinstance(manifest, dict) else 0,
                        "errors": errors,
                    }
                    self._send_json(200, _mcp_result(request_id, value, is_error=bool(errors)))
                    return
                if name == "astra_run_workflow":
                    if not set(arguments).issubset({"manifest", "files"}) or "manifest" not in arguments:
                        raise ValueError("astra_run_workflow requires manifest and optional files")
                    value = _execute_workflow_payload(
                        arguments["manifest"],
                        arguments.get("files", {}),
                        config,
                        run_lock,
                    )
                    is_error = value["status"] != "success"
                    self._send_json(200, _mcp_result(request_id, value, is_error=is_error))
                    return
                self._send_json(200, _mcp_result(
                    request_id, {"error": f"Unknown ASTRA tool: {name}"}, is_error=True
                ))
            except RuntimeError as exc:
                value = {"error": str(exc)}
                self._send_json(200, _mcp_result(request_id, value, is_error=True))
            except ValueError as exc:
                value = {"error": str(exc)}
                self._send_json(200, _mcp_result(request_id, value, is_error=True))
            except Exception as exc:
                LOGGER.error("MCP tool %s failed: %s", name, type(exc).__name__)
                self._send_json(200, _mcp_result(
                    request_id, {"error": "internal ASTRA tool execution error"}, is_error=True
                ))

        def do_POST(self) -> None:
            if self._reject_if_rate_limited():
                return
            route = urlsplit(self.path).path
            if route == "/mcp":
                if not self._authorized():
                    self._send_json(401, {"error": "valid bearer authentication is required"})
                    return
                payload = self._read_json()
                if payload is not None:
                    self._handle_mcp(payload)
                return
            if route not in {"/v1/workflows/validate", "/v1/workflows/run"}:
                self._send_json(404, {"error": "route not found"})
                return
            if not self._authorized():
                self._send_json(401, {"error": "valid bearer authentication is required"})
                return
            payload = self._read_json()
            if payload is None:
                return

            manifest = payload.get("manifest")
            errors = _validate_manifest_for_api(manifest)
            if errors:
                self._send_json(400, {"error": "invalid workflow manifest", "details": errors})
                return
            if route.endswith("/validate"):
                self._send_json(200, {
                    "valid": True,
                    "workflow_id": manifest["workflow_id"],
                    "step_count": len(manifest["steps"]),
                    "allowed_engines": ["research", "reasoning", "engineering", "memory"],
                })
                return

            files = payload.get("files", {})
            if not isinstance(files, dict) or len(files) > MAX_INPUT_FILES:
                self._send_json(400, {"error": f"files must be an object with at most {MAX_INPUT_FILES} entries"})
                return
            if any(not _safe_upload_key(key) for key in files):
                self._send_json(400, {"error": "uploaded file names must be safe relative paths"})
                return
            if any(not isinstance(value, dict) for value in files.values()):
                self._send_json(400, {"error": "each uploaded input file must contain one JSON object"})
                return

            referenced = {
                step["input"] for step in manifest["steps"]
                if isinstance(step.get("input"), str)
            }
            if referenced != set(files):
                self._send_json(400, {
                    "error": "uploaded files must match the manifest input references exactly",
                    "missing_files": sorted(referenced - set(files)),
                    "unused_files": sorted(set(files) - referenced),
                })
                return

            encoded_files: dict[str, bytes] = {}
            total_input_bytes = 0
            try:
                for key, value in files.items():
                    encoded = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                    if len(encoded) > MAX_INPUT_FILE_BYTES:
                        raise ValueError(f"input file exceeds size limit: {key}")
                    total_input_bytes += len(encoded)
                    encoded_files[key] = encoded
                if total_input_bytes > config.max_request_bytes:
                    raise ValueError("uploaded input files exceed the aggregate size limit")
            except (TypeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
                return

            if not run_lock.acquire(blocking=False):
                self._send_json(409, {"error": "another workflow is already running in this workspace"})
                return

            request_id = uuid.uuid4().hex
            request_dir: Path | None = None
            try:
                request_dir = _create_request_directory(config.workspace_root, request_id)
                run_manifest = json.loads(json.dumps(manifest))
                for key, encoded in encoded_files.items():
                    destination = request_dir.joinpath(*PurePosixPath(key).parts)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    resolved = destination.resolve()
                    if request_dir.resolve() not in resolved.parents:
                        raise ValueError("uploaded file path escapes the request directory")
                    destination.write_bytes(encoded)
                for step in run_manifest["steps"]:
                    if isinstance(step.get("input"), str):
                        key = PurePosixPath(step["input"])
                        step["input"] = (PurePosixPath(REQUEST_DIRECTORY, request_id) / key).as_posix()

                report = run_workflow(run_manifest, config.workspace_root)
                report = _scrub_paths(report, config.workspace_root)
                artifacts, artifact_warnings = _collect_artifacts(run_manifest, config.workspace_root)
                artifacts = _scrub_paths(artifacts, config.workspace_root)
                # Delete uploaded request data before the response is observable by the client.
                shutil.rmtree(request_dir, ignore_errors=True)
                self._send_json(200, {
                    "request_id": request_id,
                    "status": report["status"],
                    "quality_status": report.get("quality", {}).get("status"),
                    "report": report,
                    "artifacts": artifacts,
                    "artifact_warnings": artifact_warnings,
                })
            except Exception as exc:
                LOGGER.error("workflow request %s failed before a report was returned: %s", request_id, type(exc).__name__)
                # Complete staging cleanup before the client can observe the error response.
                if request_dir is not None:
                    shutil.rmtree(request_dir, ignore_errors=True)
                    request_dir = None
                self._send_json(500, {
                    "error": "internal workflow execution error",
                    "request_id": request_id,
                })
            finally:
                if request_dir is not None:
                    shutil.rmtree(request_dir, ignore_errors=True)
                run_lock.release()

    return _BoundedThreadingHTTPServer(
        (host, port),
        ASTRARequestHandler,
        max_connections=config.max_connections,
        request_timeout_seconds=config.request_timeout_seconds,
    )


def main() -> int:
    logging.basicConfig(level=os.environ.get("ASTRA_LOG_LEVEL", "INFO"))
    token = os.environ.get("ASTRA_API_TOKEN", "")
    extra_tokens = tuple(
        item.strip()
        for item in os.environ.get("ASTRA_API_TOKENS", "").split(",")
        if item.strip()
    )
    configured_tokens = tuple(dict.fromkeys(item for item in (token, *extra_tokens) if item))
    try:
        config = AdapterConfig(
            token=configured_tokens[0] if configured_tokens else "",
            workspace_root=Path(os.environ.get(
                "ASTRA_HOSTED_WORKSPACE",
                str(Path.home() / ".astra" / "workspace"),
            )),
            additional_tokens=configured_tokens[1:],
            max_request_bytes=int(os.environ.get("ASTRA_MAX_REQUEST_BYTES", str(1024 * 1024))),
            allowed_origins=frozenset(item.strip() for item in os.environ.get("ASTRA_ALLOWED_ORIGINS", "").split(",") if item.strip()),
            max_connections=int(os.environ.get("ASTRA_MAX_CONNECTIONS", "32")),
            request_timeout_seconds=float(os.environ.get("ASTRA_REQUEST_TIMEOUT_SECONDS", "10")),
            rate_limit_requests=int(os.environ.get("ASTRA_RATE_LIMIT_REQUESTS", "120")),
            rate_limit_window_seconds=int(os.environ.get("ASTRA_RATE_LIMIT_WINDOW_SECONDS", "60")),
        )
        host = os.environ.get("ASTRA_HOST_BIND", "127.0.0.1")
        port = int(os.environ.get("ASTRA_HOST_PORT", "8787"))
        if host not in {"127.0.0.1", "::1", "localhost"} and os.environ.get("ASTRA_ALLOW_PUBLIC_BIND") != "1":
            raise ValueError("non-loopback binding requires ASTRA_ALLOW_PUBLIC_BIND=1 and a TLS reverse proxy")
        server = make_server(host, port, config)
    except (ValueError, OSError) as exc:
        LOGGER.error("adapter configuration error: %s", exc)
        return 2

    LOGGER.info("ASTRA adapter listening on %s:%s; workspace=%s", host, port, config.workspace_root)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("ASTRA adapter shutting down")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
