import tempfile
import unittest
import zipfile
from pathlib import Path

from resolve_ai.incident import find_incident


class IncidentTests(unittest.TestCase):
    def test_public_narrative_and_contact_not_returned(self):
        path = Path.cwd() / "tests" / "incident_fixture.zip"
        try:
            content = ('Disclaimer: sample\nReport No.,Publication Date,Product Category,Product Type,Product Description,Brand,Model Name or Number,Incident Description\n'
                       'ABCDE-12345,1/1/2025,Electronics,Telephone,Phone contact me at 555-123-4567,Brand,ABC1,Private story user@example.com\n')
            with zipfile.ZipFile(path, "w") as zf:
                zf.writestr("IncidentReports.csv", content)
            result = find_incident(path, "ABCDE-12345")
            self.assertIsNotNone(result)
            self.assertNotIn("Private story", str(result))
            self.assertNotIn("555-123-4567", str(result))
            self.assertIn("[PHONE]", result["product_description_excerpt"])
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
