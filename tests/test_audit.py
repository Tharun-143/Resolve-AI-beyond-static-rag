import csv
import io
import json
import unittest
import zipfile
from pathlib import Path

from resolve_ai.audit import audit_fcc_schema, inspect_cpsc_zip
from resolve_ai.cli import FCC_SAMPLE
from resolve_ai.official import SourceError, require_official_https


class OfficialSourceTests(unittest.TestCase):
    def test_only_https_official_hosts(self):
        require_official_https("https://opendata.fcc.gov/resource/3xyp-aqkj.json")
        for url in ["http://opendata.fcc.gov/x", "https://example.com/x", "https://opendata.fcc.gov.evil.test/x"]:
            with self.assertRaises(SourceError):
                require_official_https(url)

    def test_fcc_query_excludes_phone_and_location(self):
        self.assertIn("%24select=", FCC_SAMPLE)
        for name in ["caller_id_number", "zip", "location_1", "advertiser_business_phone_number"]:
            self.assertNotIn(name, FCC_SAMPLE)

    def test_fcc_issue_field_is_not_misclassified_as_narrative(self):
        columns = [
            {"name": "Ticket ID", "fieldName": "id", "dataTypeName": "number"},
            {"name": "Issue", "fieldName": "issue", "dataTypeName": "text"},
        ]
        result = audit_fcc_schema(columns, [{"id": "1", "issue": "Billing"}])
        self.assertEqual(result["narrative_gate"], "PROVISIONAL_FAIL_NO_PUBLIC_NARRATIVE_FIELD")
        self.assertEqual(result["sample_unexpected_fields"], [])

    def test_zip_member_traversal_rejected(self):
        path = Path.cwd() / "tests" / "bad_test.zip"
        try:
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("../escape.csv", "a,b\n1,2\n")
            with self.assertRaises(ValueError):
                inspect_cpsc_zip(path)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
