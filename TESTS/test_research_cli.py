import tempfile, unittest
from TOOLS.research_cli import add_claim, add_source, metadata_score, build_report, validate_source

class ResearchTests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.ws=self.tmp.name
    def tearDown(self): self.tmp.cleanup()
    def source(self):
        return {"source_id":"S-1","title":"Example study","authors_or_institution":"Example Lab","publication_date":"2025","url_or_doi":"https://example.org","source_type":"primary","claims_supported":["C-1"],"methods":"Survey","limitations":"Small sample","verification_status":"metadata_checked"}
    def test_validation_and_metadata_score(self):
        s=self.source(); self.assertEqual(validate_source(s),[]); self.assertGreaterEqual(metadata_score(s),75)
    def test_duplicate_source(self):
        add_source(self.ws,self.source())
        with self.assertRaises(ValueError): add_source(self.ws,self.source())
    def test_claim_report(self):
        add_source(self.ws,self.source())
        add_claim(self.ws,{"claim_id":"C-1","statement":"Testable claim","confidence":"medium","supporting_sources":["S-1"]})
        r=build_report(self.ws); self.assertIn("Testable claim",r); self.assertIn("S-1",r)
    def test_bad_confidence(self):
        with self.assertRaises(ValueError): add_claim(self.ws,{"claim_id":"C-X","statement":"x","confidence":"certain"})
if __name__=="__main__": unittest.main()
