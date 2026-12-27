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


    def test_series_glossary_uses_only_approved_terms_and_aliases(self):
        self.source.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nUzumaki appears.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nSasuke waits.\n",
            encoding="utf-8",
        )
        self.translated.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nناروتو اوزوماکی می‌آید.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nساسکه منتظر است.\n",
            encoding="utf-8",
        )
        self.glossary.write_text(json.dumps({
            "schema": "subtitlecraft.series-glossary.v1",
            "version": 1,
            "series": {"id": "demo", "name": "Demo", "source_language": "Japanese", "target_language": "Persian"},
            "entries": [
                {"id": "naruto", "source": "Naruto", "aliases": ["Uzumaki"],
                 "target": "ناروتو", "target_aliases": ["ناروتو اوزوماکی"],
                 "status": "approved", "category": "character", "required": True, "whole_word": True},
                {"id": "sasuke", "source": "Sasuke", "target": "ساسکه",
                 "status": "candidate", "category": "character", "required": True, "whole_word": True},
            ],
        }, ensure_ascii=False), encoding="utf-8")
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        self.assertTrue(report["summary"]["passed"])
        self.assertEqual(report["glossary_entries"], 1)
        self.assertEqual(report["term_occurrences_checked"], 1)

    def test_series_glossary_reports_missing_approved_canonical_target(self):
        self.source.write_text("1\n00:00:01,000 --> 00:00:02,000\nUzumaki appears.\n", encoding="utf-8")
        self.translated.write_text("1\n00:00:01,000 --> 00:00:02,000\nناروتو می‌آید.\n", encoding="utf-8")
        self.glossary.write_text(json.dumps({
            "schema": "subtitlecraft.series-glossary.v1",
            "version": 1,
            "series": {"id": "demo", "name": "Demo", "source_language": "Japanese", "target_language": "Persian"},
            "entries": [{"id": "naruto", "source": "Naruto", "aliases": ["Uzumaki"],
                         "target": "ناروتو اوزوماکی", "status": "approved", "required": True,
                         "whole_word": True}],
        }, ensure_ascii=False), encoding="utf-8")
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        self.assertEqual(report["summary"]["warnings"], 1)
        self.assertEqual(report["issues"][0]["source_term"], "Uzumaki")
        self.assertEqual(report["issues"][0]["required_target"], "ناروتو اوزوماکی")

    def test_series_glossary_target_language_mismatch_is_rejected(self):
        self.glossary.write_text(json.dumps({
            "schema": "subtitlecraft.series-glossary.v1",
            "version": 1,
            "series": {"id": "demo", "name": "Demo", "source_language": "Japanese", "target_language": "Persian"},
            "entries": [],
        }), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not match"):
            glossary.load_glossary(self.glossary, "German")

    def test_target_language_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            glossary.load_glossary(self.glossary, "German")



    def test_whole_word_matching_supports_japanese_text_without_spaces(self):
        self.assertTrue(glossary._contains("彼はナルトが好き", "ナルト", False, True))
        self.assertFalse(glossary._contains("彼はサスケが好き", "ナルト", False, True))



    def test_vtt_cue_ids_starting_with_reserved_prefixes_are_parsed(self):
        path = self.root / "reserved.vtt"
        path.write_text(
            "WEBVTT\n\nNOTEBOOK\n00:00:00.000 --> 00:00:01.000\nOne\n\n"
            "STYLEGUIDE\n00:00:01.000 --> 00:00:02.000\nTwo\n\n"
            "REGION_NAME\n00:00:02.000 --> 00:00:03.000\nThree\n\n"
            "NOTE\n00:00:03.000 --> 00:00:04.000\nFour\n\n"
            "STYLE\n00:00:04.000 --> 00:00:05.000\nFive\n\n"
            "REGION\n00:00:05.000 --> 00:00:06.000\nSix",
            encoding="utf-8",
        )
        cues = glossary.parse_subtitles(path)
        self.assertEqual(len(cues), 6)
        self.assertEqual([cue.text for cue in cues], ["One", "Two", "Three", "Four", "Five", "Six"])

    def test_parser_rejects_symlink_and_excessive_cue_count(self):
        link = self.root / "linked.srt"
        try:
            link.symlink_to(self.source)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            glossary.parse_subtitles(link)
        old = glossary.MAX_CUES
        glossary.MAX_CUES = 1
        try:
            with self.assertRaisesRegex(ValueError, "cue safety limit"):
                glossary.parse_subtitles(self.source)
        finally:
            glossary.MAX_CUES = old


    def test_empty_translated_cue_is_an_error_without_glossary_matches(self):
        self.source.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nHello.\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nGoodbye.\n",
            encoding="utf-8",
        )
        self.translated.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\nخداحافظ.\n",
            encoding="utf-8",
        )
        report = glossary.audit(self.source, self.translated, self.glossary, "Persian")
        self.assertFalse(report["summary"]["passed"])
        self.assertEqual(report["summary"]["errors"], 1)
        self.assertEqual(report["issues"][0]["code"], "EMPTY_TRANSLATED_CUE")



    def test_vtt_note_blocks_allow_tab_after_reserved_keyword(self):
        path = self.root / "tab-note.vtt"
        path.write_text(
            "WEBVTT\n\nNOTE\tcomment\nThis is metadata, not a cue.\n\n"
            "00:00:00.000 --> 00:00:01.000\nHello\n",
            encoding="utf-8",
        )
        cues = glossary.parse_subtitles(path)
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0].text, "Hello")


    def test_glossary_loader_rejects_duplicate_json_keys(self):
        self.glossary.write_text(
            '{"schema":"subtitlecraft.glossary.v1","schema":"other",'
            '"target_language":"Persian","entries":[]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            glossary.load_glossary(self.glossary)

if __name__ == "__main__":
    unittest.main()
