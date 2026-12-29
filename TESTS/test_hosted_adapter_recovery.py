"""Hosted Adapter recovery smoke tests using isolated temporary workspaces."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from HOSTED_ADAPTER.server import AdapterConfig, make_server
from TOOLS.memory_cli import search_memory, validate_memory


TOKEN = "R" * 48


class HostedAdapterRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp.name) / "workspace"
        self._start_server()

    def _start_server(self):
        self.server = make_server(
            "127.0.0.1", 0, AdapterConfig(TOKEN, self.workspace)
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def _stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive(), "adapter server thread did not stop")

    def tearDown(self):
        self._stop_server()
        self.temp.cleanup()

    def manifest(self):
        return {
            "workflow_id": "RECOVERY-TEST",
            "title": "Hosted adapter recovery",
            "workspace": "runtime",
            "required_engines": ["memory"],
            "steps": [
                {"id": "memory-init", "engine": "memory", "operation": "init"},
                {
                    "id": "memory-project",
                    "engine": "memory",
                    "operation": "add-project",
                    "input": "project.json",
                },
                {
                    "id": "memory-report",
                    "engine": "memory",
                    "operation": "report",
                    "output": "reports/memory.md",
                },
            ],
        }

    def request(self, manifest, project):
        payload = {"manifest": manifest, "files": {"project.json": project}}
        req = Request(
            self.base_url + "/v1/workflows/run",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(req, timeout=10) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
            return exc.code, json.loads(raw) if raw else {}

    def valid_project(self, project_id, name):
        return {
            "project_id": project_id,
            "name": name,
            "objective": "Verify persistence and failure recovery",
            "status": "active",
        }

    def test_failed_workflow_cleans_request_data_and_releases_run_lock(self):
        status, failed = self.request(
            self.manifest(),
            {"project_id": "BROKEN-01", "name": "", "objective": "Invalid project"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(failed["status"], "failed")
        request_root = self.workspace / ".astra-requests"
        self.assertTrue(request_root.exists())
        self.assertEqual(list(request_root.iterdir()), [])

        status, recovered = self.request(
            self.manifest(),
            self.valid_project("RECOVERED-01", "Recovered after failed workflow"),
        )
        self.assertEqual(status, 200)
        self.assertEqual(recovered["status"], "success")
        self.assertEqual(list(request_root.iterdir()), [])

    def test_memory_records_survive_adapter_restart(self):
        status, result = self.request(
            self.manifest(),
            self.valid_project("PERSIST-01", "Persistent after restart"),
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["status"], "success")

        self._stop_server()
        self._start_server()

        memory_workspace = self.workspace / "runtime" / "memory"
        self.assertEqual(validate_memory(memory_workspace), [])
        hits = search_memory(memory_workspace, "Persistent after restart")
        self.assertTrue(any(hit["item_id"] == "PERSIST-01" for hit in hits))


if __name__ == "__main__":
    unittest.main()
