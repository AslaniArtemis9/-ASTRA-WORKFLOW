import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from HOSTED_ADAPTER.server import AdapterConfig, make_server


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


if __name__ == "__main__":
    unittest.main()
