import json
import tempfile
import unittest
from pathlib import Path

from TOOLS.research_source_audit import audit_sources, inspect_identifier, main


class ResearchSourceAuditTests(unittest.TestCase):
    def test_bare_doi_is_normalized(self):
        item = inspect_identifier("10.1038/nature12373")
        self.assertEqual(item["syntax_status"], "valid")
        self.assertEqual(item["identifier_kind"], "doi")
        self.assertEqual(item["normalized_identifier"],
                         "https://doi.org/10.1038/nature12373")
        self.assertFalse(item["network_checked"])

    def test_doi_prefix_and_resolver_url(self):
        self.assertEqual(
            inspect_identifier("doi:10.1000/xyz123")["normalized_identifier"],
            "https://doi.org/10.1000/xyz123",
        )
        self.assertEqual(
            inspect_identifier("https://doi.org/10.1000/xyz123")["syntax_status"],
            "valid",
        )

    def test_invalid_doi_is_not_accepted(self):
        self.assertEqual(inspect_identifier("10.12/abc")["syntax_status"], "invalid")
        self.assertEqual(inspect_identifier("10.1234/")["syntax_status"], "invalid")

    def test_https_url_is_normalized(self):
        item = inspect_identifier("HTTPS://Example.ORG:443/paper")
        self.assertEqual(item["syntax_status"], "valid")
        self.assertEqual(item["normalized_identifier"], "https://example.org/paper")

    def test_rejects_unsafe_or_malformed_urls(self):
        values = (
            "javascript:alert(1)",
            "file:///etc/passwd",
            "http://localhost/admin",
            "http://127.0.0.1/private",
            "http://127.1/private",
            "https://user:secret@example.org/paper",
            "https://example.org:99999/paper",
            "https://not a host.example/paper",
        )
        for value in values:
            with self.subTest(value=value):
                self.assertEqual(inspect_identifier(value)["syntax_status"], "invalid")

    def test_missing_identifier_is_explicit(self):
        item = inspect_identifier(None)
        self.assertEqual(item["syntax_status"], "missing")
        self.assertEqual(item["identifier_kind"], "missing")

    def test_workspace_audit_reports_each_record_and_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sources.json").write_text(
                json.dumps([
                    {"source_id": "S-1", "url_or_doi": "10.1000/example"},
                    {"source_id": "S-2", "url_or_doi": "https://localhost/x"},
                    {"source_id": "S-3"},
                ]),
                encoding="utf-8",
            )
            report = audit_sources(root)
            self.assertEqual(report["summary"], {
                "total": 3, "valid": 1, "invalid": 1, "missing": 1
            })
            self.assertEqual(report["network_requests"], 0)
            self.assertEqual(
                [item["source_id"] for item in report["results"]],
                ["S-1", "S-2", "S-3"],
            )

    def test_non_array_sources_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "sources.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit_sources(tmp)

    def test_cli_exit_codes_and_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sources.json").write_text(
                json.dumps([{"source_id": "S-1", "url_or_doi": "bad identifier"}]),
                encoding="utf-8",
            )
            self.assertEqual(main(["--workspace", tmp]), 1)

            (root / "sources.json").write_text(
                json.dumps([{"source_id": "S-1", "url_or_doi": "10.1000/example"}]),
                encoding="utf-8",
            )
            output = root / "audit" / "report.json"
            self.assertEqual(
                main(["--workspace", tmp, "--output", str(output)]), 0
            )
            saved = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(saved["summary"]["valid"], 1)

    def test_strict_mode_fails_for_missing_identifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "sources.json").write_text(
                json.dumps([{"source_id": "S-1"}]), encoding="utf-8"
            )
            self.assertEqual(main(["--workspace", tmp, "--strict"]), 1)


if __name__ == "__main__":
    unittest.main()
