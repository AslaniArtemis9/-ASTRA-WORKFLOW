import contextlib
import io
import json
import unittest
import urllib.error

from TOOLS.research_doi_crossref import _NoRedirectHandler, lookup_doi, main


DOI = "10.1000/xyz123"


def json_bytes(message):
    return json.dumps({"message": message}).encode("utf-8")


class FakeResponse:
    def __init__(self, body, status=200, content_type="application/json"):
        self.body = body
        self.status = status
        self.headers = {"Content-Type": content_type}
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.closed = True
        return False

    def getcode(self):
        return self.status

    def read(self, size=-1):
        if size < 0:
            return self.body
        return self.body[:size]


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


def agency_response(agency_id="crossref"):
    return FakeResponse(json_bytes({
        "DOI": DOI,
        "agency": {"id": agency_id, "label": agency_id.title()},
    }))


def works_response(doi=DOI):
    return FakeResponse(json_bytes({
        "DOI": doi,
        "title": ["A sample scholarly work"],
        "author": [{"given": "Ada", "family": "Lovelace"}],
        "publisher": "Example Academic Press",
        "type": "journal-article",
        "container-title": ["Journal of Example Research"],
        "URL": "https://doi.org/" + doi,
        "is-referenced-by-count": 12,
        "update-to": [{"DOI": "10.1000/update-example", "type": "correction"}],
    }))


class ResearchCrossrefTests(unittest.TestCase):
    def test_successful_crossref_lookup_returns_bounded_metadata(self):
        opener = FakeOpener([agency_response(), works_response()])
        report = lookup_doi(DOI, opener=opener)

        self.assertEqual(report["status"], "crossref_record_found")
        self.assertEqual(report["metadata_api_provider"], "Crossref REST API")
        self.assertNotIn("registry", report)
        self.assertEqual(report["network_requests"], 2)
        self.assertEqual(report["agency"]["id"], "crossref")
        self.assertEqual(report["metadata"]["title"], ["A sample scholarly work"])
        self.assertEqual(report["metadata"]["publisher"], "Example Academic Press")
        self.assertIn("update-to", report["metadata"])
        self.assertFalse(report["scientific_validity_checked"])
        self.assertFalse(report["source_quality_checked"])
        self.assertEqual(len(opener.requests), 2)

        for request, timeout in opener.requests:
            self.assertEqual(request.full_url.split("/")[2], "api.crossref.org")
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(timeout, 8.0)
            self.assertIn("ASTRA-WORKFLOW", request.get_header("User-agent"))

        self.assertTrue(opener.requests[0][0].full_url.endswith("/agency"))
        self.assertTrue(opener.requests[1][0].full_url.endswith("/works/" + DOI))

    def test_doi_org_url_is_accepted(self):
        opener = FakeOpener([agency_response(), works_response()])
        report = lookup_doi("https://doi.org/" + DOI, opener=opener)
        self.assertEqual(report["status"], "crossref_record_found")

    def test_non_crossref_registration_is_reported_without_failing_doi(self):
        opener = FakeOpener([agency_response("datacite")])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "registered_with_other_agency")
        self.assertEqual(report["agency"]["id"], "datacite")
        self.assertEqual(report["metadata_api_provider"], "Crossref REST API")
        self.assertEqual(report["network_requests"], 1)
        self.assertEqual(len(opener.requests), 1)

    def test_agency_404_does_not_claim_doi_is_nonexistent(self):
        error = urllib.error.HTTPError(
            "https://api.crossref.org/works/" + DOI + "/agency",
            404, "Not Found", {}, None
        )
        opener = FakeOpener([error])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "agency_not_resolved_by_crossref")
        self.assertIn("does not prove", report["notes"][0])

    def test_crossref_agency_but_missing_work_record_is_distinct(self):
        error = urllib.error.HTTPError(
            "https://api.crossref.org/works/" + DOI,
            404, "Not Found", {}, None
        )
        opener = FakeOpener([agency_response(), error])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "crossref_agency_record_not_found")
        self.assertEqual(report["network_requests"], 2)

    def test_rate_limit_and_redirect_are_not_followed(self):
        rate_error = urllib.error.HTTPError(
            "https://api.crossref.org/works/" + DOI + "/agency",
            429, "Too Many Requests", {}, None
        )
        report = lookup_doi(DOI, opener=FakeOpener([rate_error]))
        self.assertEqual(report["status"], "agency_lookup_rate_limited")

        redirect_error = urllib.error.HTTPError(
            "https://api.crossref.org/works/" + DOI + "/agency",
            302, "Found", {"Location": "http://127.0.0.1/private"}, None
        )
        report = lookup_doi(DOI, opener=FakeOpener([redirect_error]))
        self.assertEqual(report["status"], "agency_lookup_redirect_rejected")

    def test_timeout_and_network_errors_are_reported(self):
        opener = FakeOpener([TimeoutError("timed out")])
        self.assertEqual(
            lookup_doi(DOI, opener=opener)["status"],
            "agency_lookup_timeout",
        )

        opener = FakeOpener([urllib.error.URLError("offline")])
        self.assertEqual(
            lookup_doi(DOI, opener=opener)["status"],
            "agency_lookup_network_error",
        )

    def test_invalid_doi_never_makes_a_network_request(self):
        opener = FakeOpener([])
        report = lookup_doi("not a DOI", opener=opener)
        self.assertEqual(report["status"], "invalid_identifier")
        self.assertEqual(report["network_requests"], 0)
        self.assertEqual(opener.requests, [])

    def test_ordinary_url_is_not_sent_to_crossref(self):
        opener = FakeOpener([])
        report = lookup_doi("https://example.org/article", opener=opener)
        self.assertEqual(report["status"], "invalid_identifier")
        self.assertEqual(opener.requests, [])

    def test_invalid_content_type_is_rejected(self):
        opener = FakeOpener([
            FakeResponse(b'{"message": {}}', content_type="text/html")
        ])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "agency_lookup_invalid_content_type")

    def test_invalid_json_and_response_size_are_rejected(self):
        opener = FakeOpener([FakeResponse(b"not-json")])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "agency_lookup_invalid_json")

        opener = FakeOpener([FakeResponse(b"x" * 1025)])
        report = lookup_doi(DOI, opener=opener, max_bytes=1024)
        self.assertEqual(report["status"], "agency_lookup_response_too_large")

    def test_mismatched_returned_doi_is_rejected(self):
        opener = FakeOpener([
            agency_response(),
            works_response("10.1000/not-the-requested-doi"),
        ])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "doi_record_mismatch")

    def test_redirect_handler_refuses_redirect_target(self):
        handler = _NoRedirectHandler()
        self.assertIsNone(
            handler.redirect_request(
                None,
                None,
                302,
                "Found",
                {"Location": "http://127.0.0.1/private"},
                "http://127.0.0.1/private",
            )
        )

    def test_invalid_agency_and_work_response_shapes_are_rejected(self):
        opener = FakeOpener([FakeResponse(json_bytes({"unexpected": {}}))])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "invalid_agency_response")

        opener = FakeOpener([
            agency_response(),
            FakeResponse(json_bytes({"unexpected": "payload"})),
        ])
        report = lookup_doi(DOI, opener=opener)
        self.assertEqual(report["status"], "works_lookup_invalid_response_shape")

    def test_cli_invalid_identifier_is_offline_and_emits_json(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["--doi", "not-a-valid-doi"])
        self.assertEqual(code, 2)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["status"], "invalid_identifier")
        self.assertEqual(payload["network_requests"], 0)

    def test_request_limits_are_validated(self):
        for timeout in (0, 0.1, 31, True):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    lookup_doi(DOI, timeout=timeout, opener=FakeOpener([]))
        for max_bytes in (0, 100, 5 * 1024 * 1024 + 1, True):
            with self.subTest(max_bytes=max_bytes):
                with self.assertRaises(ValueError):
                    lookup_doi(DOI, max_bytes=max_bytes, opener=FakeOpener([]))


if __name__ == "__main__":
    unittest.main()
