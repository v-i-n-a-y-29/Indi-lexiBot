import base64
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import download_indiankanoon_pdfs as downloader


class PdfDownloaderTests(unittest.TestCase):
    def test_default_data_directory_is_repository_root(self):
        expected = Path(__file__).resolve().parents[1] / "data"
        self.assertEqual(downloader.DEFAULT_DATA_DIR, expected)

    def test_decode_pdf_response_accepts_pdf(self):
        content = b"%PDF-1.7\nexample"
        response = {
            "Content-Type": "application/pdf",
            "doc": base64.b64encode(content).decode("ascii"),
        }
        self.assertEqual(downloader.decode_pdf_response(response), content)

    def test_decode_pdf_response_rejects_non_pdf(self):
        response = {
            "Content-Type": "text/html",
            "doc": base64.b64encode(b"<html></html>").decode("ascii"),
        }
        self.assertIsNone(downloader.decode_pdf_response(response))

    def test_make_pdf_filename_is_windows_safe(self):
        item = {"title": "A/B: C?", "publishdate": "2025-01-02"}
        name = downloader.make_pdf_filename("123", item)
        self.assertEqual(name, "IK_123_A_B_C_on_2025-01-02.pdf")

    def test_pdf_query_is_limited_to_judgments(self):
        query = downloader.build_judgment_query("traffic", None, None)
        self.assertIn("doctypes:judgments", query)
        self.assertNotIn("laws", query)

        consumer_query = downloader.build_judgment_query("consumer", None, None)
        self.assertIn("doctypes:judgments,consumer", consumer_query)

    def test_scan_existing_pdfs_counts_identical_content_once_globally(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for folder in downloader.DOMAIN_FOLDERS.values():
                (root / folder).mkdir()
            content = b"%PDF-1.7\nsame"
            (root / "Consumer" / "one.pdf").write_bytes(content)
            (root / "Traffic" / "two.PDF").write_bytes(content)
            (root / "Harrassment" / "three.pdf").write_bytes(b"%PDF-1.7\nother")

            counts, hashes = downloader.scan_existing_pdfs(root)

            self.assertEqual(sum(counts.values()), 2)
            self.assertEqual(len(hashes), 2)


if __name__ == "__main__":
    unittest.main()
