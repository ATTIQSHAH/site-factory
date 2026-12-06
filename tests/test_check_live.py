import unittest

from check_live import select_verification_rows


class ApprovedDeploymentVerificationTests(unittest.TestCase):
    def test_approved_only_excludes_failed_and_unreviewed_leads(self):
        rows = [
            {"Name": "Passed Site", "site_path": "/passed/", "review_status": "passed"},
            {"Name": "Failed Site", "site_path": "/failed/", "review_status": "failed"},
            {"Name": "Unreviewed Site", "site_path": "/unreviewed/", "review_status": ""},
            {"Name": "No Path", "review_status": "passed"},
        ]
        selected = select_verification_rows(rows, approved_only=True)
        self.assertEqual([row["Name"] for row in selected], ["Passed Site"])

    def test_default_mode_preserves_all_rows(self):
        rows = [
            {"Name": "Passed Site", "review_status": "passed"},
            {"Name": "Failed Site", "review_status": "failed"},
        ]
        self.assertEqual(select_verification_rows(rows), rows)


if __name__ == "__main__":
    unittest.main()
