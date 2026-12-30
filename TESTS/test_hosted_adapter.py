import concurrent.futures
import json
import socket
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from HOSTED_ADAPTER.server import AdapterConfig, _create_request_directory, make_server


TOKEN = "T" * 48


class HostedAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp.name) / "persistent-workspace"
        self.server = make_server("127.0.0.1", 0, AdapterConfig(TOKEN, self.workspace))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def request(self, route, payload=None, token=TOKEN, content_type="application/json"):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": content_type}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        req = Request(self.base_url + route, data=data, headers=headers, method="GET" if payload is None else "POST")
        try:
            with urlopen(req, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def sample_manifest(self):
        return {
            "workflow_id": "HOSTED-TEST",
            "title": "Hosted adapter integration",
            "workspace": "runtime",
            "required_engines": ["memory"],
            "steps": [
                {"id": "memory-init", "engine": "memory", "operation": "init"},
                {"id": "memory-project", "engine": "memory", "operation": "add-project", "input": "project.json"},
                {"id": "memory-report", "engine": "memory", "operation": "report", "output": "reports/memory.md"},
            ],
        }

    def test_health_is_public_and_does_not_expose_configuration(self):
        status, body = self.request("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertNotIn("workspace", body)
        self.assertNotIn("token", body)

    def test_workflow_endpoints_require_bearer_authentication(self):
        status, body = self.request("/v1/workflows/validate", {"manifest": self.sample_manifest()}, token=None)
        self.assertEqual(status, 401)
        self.assertIn("authentication", body["error"])

    def test_validate_accepts_allow_listed_manifest(self):
        status, body = self.request("/v1/workflows/validate", {"manifest": self.sample_manifest()})
        self.assertEqual(status, 200)
        self.assertTrue(body["valid"])
        self.assertEqual(body["step_count"], 3)

    def test_short_api_token_is_rejected(self):
        with self.assertRaises(ValueError):
            AdapterConfig("too-short", self.workspace)

    def test_request_timeout_rejects_nonfinite_and_out_of_range_values(self):
        for timeout in (float("nan"), float("inf"), float("-inf"), 0, -1, 3600.01):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    AdapterConfig(TOKEN, self.workspace, request_timeout_seconds=timeout)

    def test_request_timeout_accepts_documented_upper_bound(self):
        config = AdapterConfig(TOKEN, self.workspace, request_timeout_seconds=3600)
        self.assertEqual(config.request_timeout_seconds, 3600)

    def test_resource_limits_reject_non_integer_or_invalid_values(self):
        invalid_settings = (
            ("max_request_bytes", 1024.5),
            ("max_request_bytes", float("nan")),
            ("max_request_bytes", True),
            ("max_request_bytes", 1023),
            ("max_connections", 1.5),
            ("max_connections", True),
            ("max_connections", 0),
            ("rate_limit_requests", 1.5),
            ("rate_limit_requests", True),
            ("rate_limit_requests", 0),
            ("rate_limit_window_seconds", 1.5),
            ("rate_limit_window_seconds", True),
            ("rate_limit_window_seconds", 0),
        )
        for name, value in invalid_settings:
            with self.subTest(setting=name, value=value):
                with self.assertRaises(ValueError):
                    AdapterConfig(TOKEN, self.workspace, **{name: value})

    def test_resource_limits_accept_positive_integer_boundaries(self):
        config = AdapterConfig(
            TOKEN,
            self.workspace,
            max_request_bytes=1024,
            max_connections=1,
            rate_limit_requests=1,
            rate_limit_window_seconds=1,
        )
        self.assertEqual(config.max_request_bytes, 1024)
        self.assertEqual(config.max_connections, 1)
        self.assertEqual(config.rate_limit_requests, 1)
        self.assertEqual(config.rate_limit_window_seconds, 1)

    def test_request_rejects_nonstandard_json_numeric_constants(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                status, body = self.request(
                    "/v1/workflows/validate",
                    {"manifest": value},
                )
                self.assertEqual(status, 400)
                self.assertEqual(
                    body["error"],
                    "request body must be valid UTF-8 JSON",
                )

    def test_short_additional_api_token_is_rejected(self):
        with self.assertRaises(ValueError):
            AdapterConfig(TOKEN, self.workspace, additional_tokens=("too-short",))

    def test_too_many_additional_api_tokens_are_rejected(self):
        tokens = tuple(f"{index:02d}" + "N" * 46 for index in range(9))
        with self.assertRaises(ValueError):
            AdapterConfig(TOKEN, self.workspace, additional_tokens=tokens)

    def test_multiple_bearer_tokens_support_controlled_rotation(self):
        replacement_token = "N" * 48
        rotation_server = make_server(
            "127.0.0.1",
            0,
            AdapterConfig(TOKEN, self.workspace.parent / "rotation-workspace",
                          additional_tokens=(replacement_token,)),
        )
        rotation_thread = threading.Thread(target=rotation_server.serve_forever, daemon=True)
        rotation_thread.start()
        base = f"http://127.0.0.1:{rotation_server.server_address[1]}"
        try:
            for accepted_token in (TOKEN, replacement_token):
                req = Request(
                    base + "/v1/workflows/validate",
                    data=json.dumps({"manifest": self.sample_manifest()}).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {accepted_token}",
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                with urlopen(req, timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(json.loads(response.read().decode("utf-8"))["valid"])

            rejected = Request(
                base + "/v1/workflows/validate",
                data=json.dumps({"manifest": self.sample_manifest()}).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {'X' * 48}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with self.assertRaises(HTTPError) as context:
                urlopen(rejected, timeout=3)
            self.assertEqual(context.exception.code, 401)
        finally:
            rotation_server.shutdown()
            rotation_server.server_close()
            rotation_thread.join(timeout=2)

    def test_empty_input_path_is_rejected(self):
        manifest = self.sample_manifest()
        manifest["steps"][1]["input"] = "."
        status, body = self.request(
            "/v1/workflows/run",
            {"manifest": manifest, "files": {".": {"project_id": "X"}}},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "invalid workflow manifest")

    def test_hidden_workspace_paths_are_rejected(self):
        manifest = self.sample_manifest()
        manifest["workspace"] = ".private"
        status, body = self.request("/v1/workflows/validate", {"manifest": manifest})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "invalid workflow manifest")

    def mcp_request(
        self, method, params=None, *, name=None, token=TOKEN,
        header_method=None, header_name=None, protocol_version="2026-07-28", origin=None,
    ):
        body_params = dict(params or {})
        body_params["_meta"] = {
            "io.modelcontextprotocol/protocolVersion": protocol_version,
            "io.modelcontextprotocol/clientInfo": {"name": "ASTRA-test-client", "version": "1.0"},
            "io.modelcontextprotocol/clientCapabilities": {},
        }
        payload = {"jsonrpc": "2.0", "id": 7, "method": method, "params": body_params}
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": protocol_version,
            "Mcp-Method": header_method or method,
        }
        body_name = name
        if method == "tools/call":
            body_name = body_params.get("name")
        if body_name is not None:
            headers["Mcp-Name"] = header_name if header_name is not None else body_name
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if origin is not None:
            headers["Origin"] = origin
        req = Request(
            self.base_url + "/mcp",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(req, timeout=15) as response:
                raw = response.read().decode("utf-8")
                return response.status, json.loads(raw) if raw else {}
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, json.loads(raw) if raw else {}

    def test_mcp_server_discover_advertises_supported_version_and_capabilities(self):
        status, body = self.mcp_request("server/discover")
        self.assertEqual(status, 200)
        result = body["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["supportedVersions"], ["2026-07-28"])
        self.assertEqual(result["capabilities"], {"tools": {"listChanged": False}})
        self.assertEqual(
            result["_meta"]["io.modelcontextprotocol/serverInfo"],
            {"name": "ASTRA Hosted Adapter", "version": "1.2.1"},
        )
        self.assertIn("astra_validate_workflow", result["instructions"])

    def test_mcp_tool_results_include_server_identity_metadata(self):
        status, body = self.mcp_request("tools/list")
        self.assertEqual(status, 200)
        self.assertEqual(
            body["result"]["_meta"]["io.modelcontextprotocol/serverInfo"],
            {"name": "ASTRA Hosted Adapter", "version": "1.2.1"},
        )

    def test_mcp_tools_list_exposes_only_three_documented_tools(self):
        status, body = self.mcp_request("tools/list")
        self.assertEqual(status, 200)
        result = body["result"]
        names = {tool["name"] for tool in result["tools"]}
        self.assertEqual(names, {"astra_health", "astra_validate_workflow", "astra_run_workflow"})
        run_tool = next(tool for tool in result["tools"] if tool["name"] == "astra_run_workflow")
        self.assertFalse(run_tool["annotations"]["readOnlyHint"])
        self.assertTrue(run_tool["annotations"]["destructiveHint"])

    def test_mcp_health_tool_returns_protocol_and_service_versions(self):
        status, body = self.mcp_request(
            "tools/call",
            {"name": "astra_health", "arguments": {}},
        )
        self.assertEqual(status, 200)
        result = body["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["status"], "ok")
        self.assertEqual(result["structuredContent"]["mcp_protocol"], "2026-07-28")
        self.assertEqual(result["structuredContent"]["version"], "1.2.1")

    def test_mcp_validate_tool_reports_valid_manifest(self):
        status, body = self.mcp_request(
            "tools/call",
            {"name": "astra_validate_workflow", "arguments": {"manifest": self.sample_manifest()}},
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["result"]["structuredContent"]["valid"])

    def test_mcp_run_tool_executes_workflow_and_persists_memory(self):
        payload = {
            "name": "astra_run_workflow",
            "arguments": {
                "manifest": self.sample_manifest(),
                "files": {
                    "project.json": {
                        "project_id": "MCP-PROJECT",
                        "name": "MCP integration test",
                        "objective": "Verify MCP workflow execution",
                        "status": "active",
                    }
                },
            },
        }
        status, body = self.mcp_request("tools/call", payload)
        self.assertEqual(status, 200)
        result = body["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["status"], "success")
        self.assertIn("MCP integration test", result["structuredContent"]["artifacts"]["memory-report.output"]["content"])
        self.assertEqual(list((self.workspace / ".astra-requests").iterdir()), [])

    def test_mcp_rejects_missing_authentication(self):
        status, body = self.mcp_request("tools/list", token=None)
        self.assertEqual(status, 401)
        self.assertIn("authentication", body["error"])

    def test_mcp_rejects_header_body_mismatch(self):
        status, body = self.mcp_request("tools/list", header_method="tools/call")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], -32020)

    def test_mcp_rejects_unsupported_protocol_version(self):
        status, body = self.mcp_request(
            "tools/list",
            protocol_version="2025-11-25",
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], -32022)
        self.assertEqual(body["error"]["data"]["supported"], ["2026-07-28"])

    def test_mcp_rejects_untrusted_origin(self):
        status, body = self.mcp_request("tools/list", origin="https://attacker.example")
        self.assertEqual(status, 403)
        self.assertIn("Origin", body["error"])

    def test_mcp_rejects_malformed_origin(self):
        status, body = self.mcp_request("tools/list", origin="http://[invalid")
        self.assertEqual(status, 403)
        self.assertIn("Origin", body["error"])

    def test_mcp_rejects_unsupported_accept_header(self):
        # A plain JSON-only client does not meet the Streamable HTTP Accept contract.
        payload = {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/list",
            "params": {
                "_meta": {
                    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                    "io.modelcontextprotocol/clientCapabilities": {},
                }
            },
        }
        req = Request(
            self.base_url + "/mcp",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {TOKEN}",
                "MCP-Protocol-Version": "2026-07-28",
                "Mcp-Method": "tools/list",
            },
            method="POST",
        )
        try:
            urlopen(req, timeout=3)
            self.fail("Expected HTTPError")
        except HTTPError as exc:
            self.assertEqual(exc.code, 406)

    def test_validate_rejects_shell_or_unknown_operations(self):
        manifest = {
            "workflow_id": "BAD", "title": "Unsafe operation",
            "steps": [{"id": "x", "engine": "system", "operation": "exec", "command": "echo unsafe"}],
        }
        status, body = self.request("/v1/workflows/validate", {"manifest": manifest})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "invalid workflow manifest")

    def test_run_persists_memory_and_returns_text_artifact(self):
        payload = {
            "manifest": self.sample_manifest(),
            "files": {
                "project.json": {
                    "project_id": "HOST-PROJECT",
                    "name": "Hosted adapter test",
                    "objective": "Verify persistent central memory",
                    "status": "active",
                }
            },
        }
        status, body = self.request("/v1/workflows/run", payload)
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["quality_status"], "PASS")
        self.assertIn("memory-report.output", body["artifacts"])
        self.assertIn("Hosted adapter test", body["artifacts"]["memory-report.output"]["content"])
        self.assertTrue((self.workspace / "runtime" / "memory").is_dir())
        request_root = self.workspace / ".astra-requests"
        self.assertEqual(list(request_root.iterdir()), [])

    def test_run_rejects_unprovided_input_files(self):
        payload = {"manifest": self.sample_manifest(), "files": {}}
        status, body = self.request("/v1/workflows/run", payload)
        self.assertEqual(status, 400)
        self.assertIn("missing_files", body)

    def test_manifest_path_traversal_is_rejected(self):
        manifest = self.sample_manifest()
        manifest["steps"][1]["input"] = "../outside.json"
        payload = {"manifest": manifest, "files": {"../outside.json": {"x": 1}}}
        status, body = self.request("/v1/workflows/run", payload)
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "invalid workflow manifest")

    def test_uploaded_hidden_paths_are_rejected(self):
        payload = {
            "manifest": self.sample_manifest(),
            "files": {".secret/project.json": {"project_id": "X"}},
        }
        status, body = self.request("/v1/workflows/run", payload)
        self.assertEqual(status, 400)
        self.assertIn("safe relative paths", body["error"])

    def test_wrong_content_type_is_rejected(self):
        status, body = self.request(
            "/v1/workflows/validate",
            {"manifest": self.sample_manifest()},
            content_type="text/plain",
        )
        self.assertEqual(status, 415)
        self.assertIn("content type", body["error"])


    def raw_request(self, route, raw_body, *, headers=None, token=TOKEN):
        request_headers = {"Content-Type": "application/json"}
        if token is not None:
            request_headers["Authorization"] = f"Bearer {token}"
        if headers:
            request_headers.update(headers)
        req = Request(
            self.base_url + route,
            data=raw_body,
            headers=request_headers,
            method="POST",
        )
        try:
            with urlopen(req, timeout=3) as response:
                raw = response.read().decode("utf-8")
                return response.status, json.loads(raw) if raw else {}
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, json.loads(raw) if raw else {}

    def test_http_rejects_malformed_json_body(self):
        status, body = self.raw_request("/v1/workflows/validate", b'{"manifest":')
        self.assertEqual(status, 400)
        self.assertIn("valid UTF-8 JSON", body["error"])

    def test_http_rejects_duplicate_identical_content_length_headers(self):
        client = socket.create_connection(("127.0.0.1", self.server.server_address[1]), timeout=2)
        client.settimeout(2)
        try:
            client.sendall(
                b"POST /v1/workflows/validate HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Authorization: Bearer " + TOKEN.encode("ascii") + b"\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 1\r\n"
                b"Content-Length: 1\r\n"
                b"Connection: close\r\n\r\n"
                b"{}"
            )
            response = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
            self.assertIn(b"400 Bad Request", response)
            self.assertIn(b"exactly one content length header is required", response)
        finally:
            client.close()

    def test_http_rejects_conflicting_content_length_headers(self):
        client = socket.create_connection(("127.0.0.1", self.server.server_address[1]), timeout=2)
        client.settimeout(2)
        try:
            client.sendall(
                b"POST /v1/workflows/validate HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Authorization: Bearer " + TOKEN.encode("ascii") + b"\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 1\r\n"
                b"Content-Length: 2\r\n"
                b"Connection: close\r\n\r\n"
                b"{}"
            )
            response = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
            self.assertIn(b"400 Bad Request", response)
            self.assertIn(b"exactly one content length header is required", response)
        finally:
            client.close()

    def test_http_rejects_excessively_long_content_length_without_integer_parse_error(self):
        client = socket.create_connection(("127.0.0.1", self.server.server_address[1]), timeout=2)
        client.settimeout(2)
        try:
            client.sendall(
                b"POST /v1/workflows/validate HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Authorization: Bearer " + TOKEN.encode("ascii") + b"\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: " + (b"9" * 5000) + b"\r\n"
                b"Connection: close\r\n\r\n"
            )
            response = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
            self.assertIn(b"413 Request Entity Too Large", response)
            self.assertIn(b"request body exceeds the configured size limit", response)
        finally:
            client.close()

    def test_http_rejects_non_ascii_content_length_digits(self):
        client = socket.create_connection(("127.0.0.1", self.server.server_address[1]), timeout=2)
        client.settimeout(2)
        try:
            client.sendall(
                b"POST /v1/workflows/validate HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Authorization: Bearer " + TOKEN.encode("ascii") + b"\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: \xb2\r\n"
                b"Connection: close\r\n\r\n"
            )
            response = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
            self.assertIn(b"411 Length Required", response)
            self.assertIn(b"content length is required", response)
        finally:
            client.close()

    def test_http_rejects_non_object_json_root(self):
        status, body = self.raw_request("/v1/workflows/validate", b'["not", "an", "object"]')
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "request body must be a JSON object")

    def test_http_rejects_request_body_over_configured_limit(self):
        limited_workspace = self.workspace.parent / "limited-workspace"
        limited_server = make_server(
            "127.0.0.1",
            0,
            AdapterConfig(TOKEN, limited_workspace, max_request_bytes=1024),
        )
        limited_thread = threading.Thread(target=limited_server.serve_forever, daemon=True)
        limited_thread.start()
        try:
            req = Request(
                f"http://127.0.0.1:{limited_server.server_address[1]}/v1/workflows/validate",
                data=b" " * 1025,
                headers={
                    "Authorization": f"Bearer {TOKEN}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urlopen(req, timeout=3) as response:
                    self.fail(f"Expected HTTP 413, got {response.status}")
            except HTTPError as exc:
                self.assertEqual(exc.code, 413)
                body = json.loads(exc.read().decode("utf-8"))
                self.assertIn("size limit", body["error"])
        finally:
            limited_server.shutdown()
            limited_server.server_close()
            limited_thread.join(timeout=2)

    def test_health_response_has_safe_cache_and_content_headers(self):
        with urlopen(self.base_url + "/health", timeout=3) as response:
            self.assertEqual(response.headers.get("Cache-Control"), "no-store")
            self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertIn("application/json", response.headers.get("Content-Type", ""))


    def test_request_staging_rejects_symlinked_request_root(self):
        workspace = self.workspace.parent / "symlink-workspace"
        outside = self.workspace.parent / "outside-staging"
        workspace.mkdir()
        outside.mkdir()
        (workspace / ".astra-requests").symlink_to(outside, target_is_directory=True)

        with self.assertRaisesRegex(ValueError, "must not be a symlink"):
            _create_request_directory(workspace, "attacker-controlled-request")

        self.assertEqual(list(outside.iterdir()), [])

    def test_http_symlink_rejection_does_not_clean_external_request_path(self):
        outside = self.workspace.parent / "outside-staging"
        outside.mkdir()
        request_id = "known-request-id"
        external_request = outside / request_id
        external_request.mkdir()
        sentinel = external_request / "keep.txt"
        sentinel.write_text("must remain", encoding="utf-8")
        (self.workspace / ".astra-requests").symlink_to(outside, target_is_directory=True)

        payload = {
            "manifest": self.sample_manifest(),
            "files": {"project.json": {"project_id": "SYMLINK-TEST"}},
        }
        with patch(
            "HOSTED_ADAPTER.server.uuid.uuid4",
            return_value=SimpleNamespace(hex=request_id),
        ):
            status, _ = self.request("/v1/workflows/run", payload)

        self.assertEqual(status, 500)
        self.assertTrue(sentinel.is_file())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "must remain")

    def test_rate_limit_returns_429_after_configured_budget(self):
        limited = make_server(
            "127.0.0.1", 0,
            AdapterConfig(TOKEN, self.workspace.parent / "rate-workspace",
                          rate_limit_requests=2, rate_limit_window_seconds=60),
        )
        thread = threading.Thread(target=limited.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{limited.server_address[1]}"
        try:
            for expected in (200, 200, 429):
                try:
                    with urlopen(base + "/health", timeout=2) as response:
                        self.assertEqual(response.status, expected)
                except HTTPError as exc:
                    self.assertEqual(exc.code, expected)
                    self.assertEqual(exc.headers.get("Retry-After"), "60")
        finally:
            limited.shutdown()
            limited.server_close()
            thread.join(timeout=2)

    def test_slow_request_body_times_out(self):
        timed = make_server(
            "127.0.0.1", 0,
            AdapterConfig(TOKEN, self.workspace.parent / "timeout-workspace",
                          request_timeout_seconds=0.25),
        )
        thread = threading.Thread(target=timed.serve_forever, daemon=True)
        thread.start()
        client = socket.create_connection(("127.0.0.1", timed.server_address[1]), timeout=2)
        client.settimeout(2)
        try:
            client.sendall(
                b"POST /v1/workflows/validate HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Authorization: Bearer " + TOKEN.encode("ascii") + b"\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 100\r\nConnection: close\r\n\r\n"
                b"{"
            )
            response = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
            self.assertIn(b"408 Request Timeout", response)
            self.assertIn(b"request body read timed out", response)
        finally:
            client.close()
            timed.shutdown()
            timed.server_close()
            thread.join(timeout=2)

    def test_connection_limit_rejects_excess_connections(self):
        limited = make_server(
            "127.0.0.1", 0,
            AdapterConfig(TOKEN, self.workspace.parent / "connection-workspace",
                          max_connections=1, request_timeout_seconds=1),
        )
        thread = threading.Thread(target=limited.serve_forever, daemon=True)
        thread.start()
        first = socket.create_connection(("127.0.0.1", limited.server_address[1]), timeout=2)
        second = None
        try:
            time.sleep(0.05)
            second = socket.create_connection(("127.0.0.1", limited.server_address[1]), timeout=2)
            response = second.recv(1024)
            self.assertIn(b"503 Service Unavailable", response)
        finally:
            first.close()
            if second is not None:
                second.close()
            limited.shutdown()
            limited.server_close()
            thread.join(timeout=2)

    def test_server_recovers_after_request_body_timeout(self):
        timed = make_server(
            "127.0.0.1", 0,
            AdapterConfig(TOKEN, self.workspace.parent / "timeout-recovery-workspace",
                          request_timeout_seconds=0.25),
        )
        thread = threading.Thread(target=timed.serve_forever, daemon=True)
        thread.start()
        client = socket.create_connection(("127.0.0.1", timed.server_address[1]), timeout=2)
        client.settimeout(2)
        base = f"http://127.0.0.1:{timed.server_address[1]}"
        try:
            client.sendall(
                b"POST /v1/workflows/validate HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Authorization: Bearer " + TOKEN.encode("ascii") + b"\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 100\r\nConnection: close\r\n\r\n"
                b"{"
            )
            response = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                response += chunk
            self.assertIn(b"408 Request Timeout", response)
        finally:
            client.close()
        try:
            with urlopen(base + "/health", timeout=2) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["status"], "ok")
        finally:
            timed.shutdown()
            timed.server_close()
            thread.join(timeout=2)

    def test_server_recovers_after_workflow_execution_exception(self):
        from unittest.mock import patch
        import HOSTED_ADAPTER.server as hosted_server

        payload = {
            "manifest": self.sample_manifest(),
            "files": {"project.json": {
                "project_id": "RECOVERY-PROJECT",
                "name": "Recovery test",
                "objective": "Verify cleanup after an execution exception",
                "status": "active",
            }},
        }
        with patch.object(hosted_server, "run_workflow", side_effect=RuntimeError("simulated failure")):
            status, body = self.request("/v1/workflows/run", payload)
        self.assertEqual(status, 500)
        self.assertEqual(body["error"], "internal workflow execution error")
        request_root = self.workspace / ".astra-requests"
        self.assertTrue(request_root.exists())
        self.assertEqual(list(request_root.iterdir()), [])

        status, body = self.request("/v1/workflows/run", payload)
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "success")
        self.assertEqual(list(request_root.iterdir()), [])

    def test_concurrent_health_burst_leaves_server_responsive(self):
        from concurrent.futures import ThreadPoolExecutor
        from urllib.error import HTTPError

        stressed = make_server(
            "127.0.0.1", 0,
            AdapterConfig(
                TOKEN,
                self.workspace.parent / "load-workspace",
                max_connections=8,
                request_timeout_seconds=2,
                rate_limit_requests=1000,
                rate_limit_window_seconds=60,
            ),
        )
        thread = threading.Thread(target=stressed.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{stressed.server_address[1]}"

        def hit_health(_):
            try:
                with urlopen(base + "/health", timeout=4) as response:
                    return response.status
            except HTTPError as exc:
                return exc.code

        try:
            with ThreadPoolExecutor(max_workers=32) as pool:
                statuses = list(pool.map(hit_health, range(64)))
            self.assertEqual(len(statuses), 64)
            self.assertTrue(all(status in {200, 503} for status in statuses), statuses)
            self.assertIn(200, statuses)
            with urlopen(base + "/health", timeout=2) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["status"], "ok")
        finally:
            stressed.shutdown()
            stressed.server_close()
            thread.join(timeout=2)


    def test_bounded_concurrent_health_load_completes_without_unexpected_errors(self):
        load_server = make_server(
            "127.0.0.1",
            0,
            AdapterConfig(
                TOKEN,
                self.workspace.parent / "load-workspace",
                max_connections=8,
                request_timeout_seconds=3,
                rate_limit_requests=256,
                rate_limit_window_seconds=60,
            ),
        )
        load_thread = threading.Thread(target=load_server.serve_forever, daemon=True)
        load_thread.start()
        base = f"http://127.0.0.1:{load_server.server_address[1]}"
        worker_count = 32
        request_count = 96
        start_barrier = threading.Barrier(worker_count)

        def fetch_health(_):
            start_barrier.wait(timeout=5)
            started = time.perf_counter()
            try:
                with urlopen(base + "/health", timeout=5) as response:
                    status = response.status
                    body = json.loads(response.read().decode("utf-8"))
            except HTTPError as exc:
                status = exc.code
                body = {}
            elapsed = time.perf_counter() - started
            return status, body, elapsed

        try:
            started = time.perf_counter()
            with concurrent.futures.ThreadPoolExecutor(max_workers=worker_count) as pool:
                results = list(pool.map(fetch_health, range(request_count)))
            total_elapsed = time.perf_counter() - started

            statuses = [status for status, _, _ in results]
            self.assertEqual(len(results), request_count)
            self.assertTrue(set(statuses) <= {200, 503}, statuses)
            self.assertGreaterEqual(statuses.count(200), 8)
            for status, body, _ in results:
                if status == 200:
                    self.assertEqual(body.get("status"), "ok")
            latencies = sorted(elapsed for _, _, elapsed in results)
            p95 = latencies[int(0.95 * (len(latencies) - 1))]
            print(
                "Hosted adapter bounded-load smoke: "
                f"requests={request_count}, workers={worker_count}, "
                f"success={statuses.count(200)}, rejected_503={statuses.count(503)}, "
                f"p95_seconds={p95:.4f}, total_seconds={total_elapsed:.4f}"
            )
        finally:
            load_server.shutdown()
            load_server.server_close()
            load_thread.join(timeout=2)



if __name__ == "__main__":
    unittest.main()
