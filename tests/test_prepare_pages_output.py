import csv
import tempfile
import unittest
from pathlib import Path

from prepare_pages_output import prepare_pages_output


class PreparePagesOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.sites = self.root / "sites"
        self.results = self.root / "results" / "websites_tab.csv"
        self.output = self.root / "pages-output"
        self.sites.mkdir()
        self.results.parent.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def write_site(self, slug, content):
        folder = self.sites / slug
        folder.mkdir(parents=True)
        (folder / "index.html").write_text(content, encoding="utf-8")
        (folder / "img").mkdir()
        (folder / "img" / "photo.jpg").write_bytes(b"test-image")

    def write_results(self, rows):
        fields = ["Name", "Website", "site_path", "review_status"]
        with self.results.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def test_only_passed_sites_are_copied(self):
        self.write_site("passed-cafe", "<h1>Approved</h1>")
        self.write_site("failed-cafe", "<h1>Do not publish</h1>")
        self.write_results([
            {"Name": "Passed Cafe", "Website": "https://passed.example", "site_path": "/passed-cafe/", "review_status": "passed"},
            {"Name": "Failed Cafe", "Website": "https://failed.example", "site_path": "/failed-cafe/", "review_status": "failed"},
            {"Name": "Pending Cafe", "Website": "https://pending.example", "site_path": "/pending-cafe/", "review_status": ""},
        ])

        copied = prepare_pages_output(self.results, self.sites, self.output)

        self.assertEqual(copied, [("passed-cafe", "Passed Cafe")])
        self.assertTrue((self.output / "passed-cafe" / "index.html").is_file())
        self.assertTrue((self.output / "passed-cafe" / "img" / "photo.jpg").is_file())
        self.assertFalse((self.output / "failed-cafe").exists())
        self.assertFalse((self.output / "pending-cafe").exists())
        self.assertIn("noindex,nofollow", (self.output / "index.html").read_text(encoding="utf-8"))

    def test_rebuild_removes_stale_unapproved_folders(self):
        self.write_site("approved-cafe", "<h1>Approved</h1>")
        self.write_results([
            {"Name": "Approved Cafe", "Website": "https://approved.example", "site_path": "/approved-cafe/", "review_status": "passed"},
        ])
        self.output.mkdir()
        (self.output / "stale-unapproved").mkdir()

        prepare_pages_output(self.results, self.sites, self.output)

        self.assertTrue((self.output / "approved-cafe" / "index.html").is_file())
        self.assertFalse((self.output / "stale-unapproved").exists())

    def test_no_approved_rows_stops_publish(self):
        self.write_site("failed-cafe", "<h1>Failed</h1>")
        self.write_results([
            {"Name": "Failed Cafe", "Website": "https://failed.example", "site_path": "/failed-cafe/", "review_status": "failed"},
        ])

        with self.assertRaisesRegex(RuntimeError, "No websites have passed"):
            prepare_pages_output(self.results, self.sites, self.output)

    def test_unsafe_path_is_rejected(self):
        self.write_results([
            {"Name": "Escape", "Website": "https://escape.example", "site_path": "../outside", "review_status": "passed"},
        ])

        with self.assertRaisesRegex(ValueError, "Unsafe approved site path"):
            prepare_pages_output(self.results, self.sites, self.output)


if __name__ == "__main__":
    unittest.main()
