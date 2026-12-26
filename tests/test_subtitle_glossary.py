import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT))
import subtitle_glossary as glossary  # noqa: E402


class GlossaryAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.srt"
        self.translated = self.root / "translated.srt"
        self.glossary = self.root / "glossary.json"
        self.source.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nDragon arrives.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nThe dragon waits.\n",
            encoding="utf-8",
        )
        self.translated.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nاژدها می‌رسد.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nاژدها منتظر می‌ماند.\n",
            encoding="utf-8",
        )
        self.glossary.write_text(json.dumps({
            "schema": "subtitlecraft.glossary.v1",
            "target_language": "Persian",
            "entries": [{"source": "dragon", "target": "اژدها", "whole_word": True}],
        }, ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_matching_glossary_and_timing_pass(self):
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        self.assertTrue(report["summary"]["passed"])
        self.assertEqual(report["term_occurrences_checked"], 2)

    def test_missing_required_term_is_reported(self):
        self.translated.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nموجودی می‌رسد.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nاژدها منتظر می‌ماند.\n",
            encoding="utf-8",
        )
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        self.assertEqual(report["summary"]["warnings"], 1)
        self.assertEqual(report["issues"][0]["code"], "GLOSSARY_MISMATCH")

    def test_timing_change_and_count_mismatch_are_errors(self):
        self.translated.write_text(
            "1\n00:00:01,200 --> 00:00:02,000\nاژدها می‌رسد.\n",
            encoding="utf-8",
        )
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        codes = {item["code"] for item in report["issues"]}
        self.assertIn("CUE_COUNT_MISMATCH", codes)
        self.assertIn("TIMING_CHANGED", codes)

    def test_whole_word_avoids_partial_matches(self):
        self.translated.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nاژدها می‌رسد.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nاژدها منتظر می‌ماند.\n",
            encoding="utf-8",
        )
        self.source.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nDragonborn arrives.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nThe dragon waits.\n",
            encoding="utf-8",
        )
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        self.assertEqual(report["term_occurrences_checked"], 1)

    def test_invalid_glossary_rejected(self):
        self.glossary.write_text('{"schema":"wrong","entries":[]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "schema"):
            glossary.audit(self.source, self.translated, self.glossary, "Persian")

    def test_target_language_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            glossary.load_glossary(self.glossary, "German")


if __name__ == "__main__":
    unittest.main()
