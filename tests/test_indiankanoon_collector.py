import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "collect_indiankanoon.py"
SPEC = importlib.util.spec_from_file_location("collect_indiankanoon", SCRIPT_PATH)
assert SPEC and SPEC.loader
collector = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = collector
SPEC.loader.exec_module(collector)


class CollectorTests(unittest.TestCase):
    def test_default_output_directory_is_repository_root(self):
        expected = Path(__file__).resolve().parents[1] / "data" / "indiankanoon"
        self.assertEqual(collector.DEFAULT_OUTPUT_DIR, expected)

    def test_html_to_text_preserves_paragraphs_and_ignores_scripts(self):
        source = "<h1>Title</h1><p>Hello&nbsp;world.</p><script>bad()</script><p>Next</p>"
        self.assertEqual(collector.html_to_text(source), "Title\n\nHello world.\n\nNext")

    def test_build_query_adds_dates_and_document_types(self):
        query = collector.build_query("consumer", "01-01-2025", "31-12-2025")
        self.assertIn("doctypes:judgments,consumer,laws", query)
        self.assertIn("fromdate:01-01-2025", query)
        self.assertIn("todate:31-12-2025", query)

    def test_rebuild_corpus_omits_content_aliases(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            document_dir = output / "documents"
            document_dir.mkdir()
            record = {
                "external_id": "1",
                "domains": ["consumer"],
                "text": "A legal document",
            }
            (document_dir / "1.json").write_text(json.dumps(record), encoding="utf-8")
            manifest = {
                "documents": {
                    "1": {"file": "documents/1.json", "domains": ["consumer", "traffic"]},
                    "2": {"duplicate_of": "1", "domains": ["traffic"]},
                }
            }

            count = collector.rebuild_corpus(output, manifest)

            self.assertEqual(count, 1)
            corpus = (output / collector.CORPUS_NAME).read_text(encoding="utf-8")
            saved = json.loads(corpus)
            self.assertEqual(saved["domains"], ["consumer", "traffic"])

    def test_add_domain_is_idempotent(self):
        entry = {"domains": ["consumer"]}
        self.assertTrue(collector.add_domain(entry, "traffic"))
        self.assertFalse(collector.add_domain(entry, "traffic"))


if __name__ == "__main__":
    unittest.main()
