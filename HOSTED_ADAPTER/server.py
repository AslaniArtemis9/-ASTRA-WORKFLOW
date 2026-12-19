#!/usr/bin/env python3
"""Authenticated HTTP adapter for ASTRA's allow-listed workflow engine.

The adapter is single-tenant by design. It does not expose a general shell,
Python execution, filesystem browser, or arbitrary engine-operation interface.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import shutil
import threading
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


SERVICE_VERSION = "1.1.0"
MAX_WORKFLOW_STEPS = 40
MAX_INPUT_FILES = 24
MAX_INPUT_FILE_BYTES = 256 * 1024
MAX_ARTIFACT_BYTES = 256 * 1024
MAX_TOTAL_ARTIFACT_BYTES = 512 * 1024
REQUEST_DIRECTORY = ".astra-requests"
LOGGER = logging.getLogger("astra.hosted_adapter")


@dataclass(frozen=True)
class AdapterConfig:
    token: str
    workspace_root: Path
    max_request_bytes: int = 1024 * 1024

    def __post_init__(self) -> None:
        if not isinstance(self.token, str) or len(self.token) < 32:
            raise ValueError("ASTRA API token must contain at least 32 characters")
        if self.max_request_bytes < 1024:
            raise ValueError("max_request_bytes must be at least 1024")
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


def make_server(host: str, port: int, config: AdapterConfig) -> ThreadingHTTPServer:
    """Create an adapter server; tests may bind it to an ephemeral localhost port."""
    config.workspace_root.mkdir(parents=True, exist_ok=True)
    run_lock = threading.Lock()

    class ASTRARequestHandler(BaseHTTPRequestHandler):
        server_version = "ASTRA"
        sys_version = ""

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
            self.end_headers()
            self.wfile.write(raw)

        def _authorized(self) -> bool:
            supplied = self.headers.get("Authorization", "")
            expected = "Bearer " + config.token
            return hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))

        def _read_json(self) -> dict[str, Any] | None:
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                self._send_json(415, {"error": "content type must be application/json"})
                return None
            if self.headers.get("Transfer-Encoding"):
                self._send_json(400, {"error": "transfer-encoded request bodies are not supported"})
                return None
            raw_length = self.headers.get("Content-Length")
            if raw_length is None or not raw_length.isdigit():
                self._send_json(411, {"error": "content length is required"})
                return None
            length = int(raw_length)
            if length > config.max_request_bytes:
                self._send_json(413, {"error": "request body exceeds the configured size limit"})
                return None
            try:
                raw = self.rfile.read(length)
                if len(raw) != length:
                    self._send_json(400, {"error": "incomplete request body"})
                    return None
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "request body must be valid UTF-8 JSON"})
                return None
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "request body must be a JSON object"})
                return None
            return payload

        def do_GET(self) -> None:
            route = urlsplit(self.path).path
            if route == "/health":
                self._send_json(200, {
                    "status": "ok",
                    "service": "astra-hosted-adapter",
                    "version": SERVICE_VERSION,
                })
                return
            self._send_json(404, {"error": "route not found"})

        def do_POST(self) -> None:
            route = urlsplit(self.path).path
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
            request_dir = config.workspace_root / REQUEST_DIRECTORY / request_id
            try:
                request_dir.mkdir(parents=True, exist_ok=False)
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
                self._send_json(500, {
                    "error": "internal workflow execution error",
                    "request_id": request_id,
                })
            finally:
                shutil.rmtree(request_dir, ignore_errors=True)
                run_lock.release()

    server = ThreadingHTTPServer((host, port), ASTRARequestHandler)
    server.daemon_threads = True
    return server


def main() -> int:
    logging.basicConfig(level=os.environ.get("ASTRA_LOG_LEVEL", "INFO"))
    token = os.environ.get("ASTRA_API_TOKEN", "")
    try:
        config = AdapterConfig(
            token=token,
            workspace_root=Path(os.environ.get(
                "ASTRA_HOSTED_WORKSPACE",
                str(Path.home() / ".astra" / "workspace"),
            )),
            max_request_bytes=int(os.environ.get("ASTRA_MAX_REQUEST_BYTES", str(1024 * 1024))),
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
