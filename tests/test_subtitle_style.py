import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "subtitle_style.py"
sys.path.insert(0, str(SCRIPT.parent))
import subtitle_style as style  # noqa: E402


class StyleProfileTests(unittest.TestCase):
    def setUp(self):
        self.vtt = (
            "WEBVTT\nLanguage: en\n\n"
            "STYLE\n::cue(.speaker) { color: cyan; }\n\n"
            "REGION\nid:bottom\nwidth:100%\nlines:3\n\n"
            "NOTE preserve this note\n\n"
            "speaker-one\n"
            "00:00:01.000 --> 00:00:03.000 align:start\n<v Alice><i>Hello</i></v>\n\n"
            "speaker-two\n"
            "00:00:03.000 --> 00:00:04.000 line:10%\n<b>World</b>"
        )

    def test_inspect_reports_styles_regions_settings_and_inline_markup(self):
        doc = style.parse_vtt(self.vtt)
        report = style.inspect_document(doc)
        self.assertEqual(report["style_block_count"], 1)
        self.assertEqual(report["region_block_count"], 1)
        self.assertEqual(report["note_block_count"], 1)
        self.assertEqual(report["cue_identifiers"], 2)
        self.assertEqual(report["cue_setting_counts"], {"align": 1, "line": 1})
        self.assertEqual(report["inline_markup_counts"], {
            "<b>": 1, "</b>": 1, "<i>": 1, "</i>": 1, "<v Alice>": 1, "</v>": 1
        })

    def test_apply_profile_adds_style_and_only_missing_cue_defaults(self):
        doc = style.parse_vtt(self.vtt)
        styled, report = style.apply_profile(doc, "standard")
        rendered = style.serialize(styled)
        self.assertIn("/* subtitlecraft-profile: standard */", rendered)
        self.assertIn("::cue(.speaker) { color: cyan; }", rendered)
        self.assertIn("REGION\nid:bottom\nwidth:100%\nlines:3", rendered)
        self.assertIn("NOTE preserve this note", rendered)
        self.assertIn("speaker-one\n00:00:01.000 --> 00:00:03.000 align:start line:85% position:50% size:90%\n<v Alice><i>Hello</i></v>",
                      rendered)
        self.assertIn("speaker-two\n00:00:03.000 --> 00:00:04.000 line:10% position:50% size:90% align:center\n<b>World</b>",
                      rendered)
        self.assertIn("<v Alice><i>Hello</i></v>", rendered)
        self.assertIn("<b>World</b>", rendered)
        self.assertEqual(report["custom_style_blocks_preserved"], 1)
        self.assertEqual(report["region_blocks_preserved"], 1)
        self.assertEqual(report["note_blocks_preserved"], 1)
        self.assertEqual(doc.cues[0].settings, "align:start")

    def test_applying_another_profile_replaces_managed_block_idempotently(self):
        first, _ = style.apply_profile(style.parse_vtt(self.vtt), "standard")
        second, report = style.apply_profile(first, "high-contrast")
        rendered = style.serialize(second)
        self.assertEqual(rendered.count("subtitlecraft-profile:"), 1)
        self.assertIn("/* subtitlecraft-profile: high-contrast */", rendered)
        self.assertNotIn("/* subtitlecraft-profile: standard */", rendered)
        self.assertEqual(report["managed_style_blocks_replaced"], 1)
        self.assertEqual(report["status"], "written")

    def test_repeated_application_does_not_duplicate_cue_defaults(self):
        first, _ = style.apply_profile(style.parse_vtt(self.vtt), "compact")
        second, _ = style.apply_profile(first, "compact")
        self.assertEqual(second.cues[0].settings.count("position:"), 1)
        self.assertEqual(second.cues[0].settings.count("line:"), 1)
        self.assertEqual(style.serialize(first).count("subtitlecraft-profile:"), 1)

    def test_region_cues_do_not_receive_conflicting_line_or_size_defaults(self):
        source = ("WEBVTT\n\nREGION\nid:bottom\nwidth:100%\nlines:3\n\n"
                  "regional\n00:00:01.000 --> 00:00:03.000 region:bottom\nText")
        doc = style.parse_vtt(source)
        styled, _ = style.apply_profile(doc, "standard")
        settings = styled.cues[0].settings.split()
        self.assertIn("region:bottom", settings)
        self.assertIn("position:50%", settings)
        self.assertIn("align:center", settings)
        self.assertNotIn("line:85%", settings)
        self.assertNotIn("size:90%", settings)

    def test_srt_inspection_reports_limitation_and_keeps_inline_markup(self):
        doc = style.parse_srt("1\n00:00:00,000 --> 00:00:02,000\n<i>سلام</i> <b>دنیا</b>")
        report = style.inspect_document(doc)
        self.assertEqual(report["format"], "srt")
        self.assertIn("SRT has no standard embedded global font, color, or position stylesheet; inline markup is preserved.",
                      report["limitations"])
        with self.assertRaisesRegex(ValueError, "require WebVTT"):
            style.apply_profile(doc, "standard")
        self.assertEqual(style.serialize(doc), "1\n00:00:00,000 --> 00:00:02,000\n<i>سلام</i> <b>دنیا</b>\n")

    def test_unknown_profile_and_bad_timing_are_rejected(self):
        doc = style.parse_vtt(self.vtt)
        with self.assertRaisesRegex(ValueError, "Unknown style profile"):
            style.apply_profile(doc, "user-css")
        with self.assertRaises(ValueError):
            style.parse_vtt("WEBVTT\n\n00:00:02.000 --> 00:00:01.000\nBad")

    def test_cli_inspect_and_apply_write_reports_without_overwriting_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.vtt"
            original = self.vtt + "\n"
            source.write_text(original, encoding="utf-8")
            inspection = root / "inspect.json"
            self.assertEqual(style.main(["inspect", str(source), "--report", str(inspection)]), 0)
            report = json.loads(inspection.read_text(encoding="utf-8"))
            self.assertEqual(report["style_block_count"], 1)
            output, audit = root / "styled.vtt", root / "styled.json"
            self.assertEqual(style.main(["apply", str(source), "--profile", "standard",
                                          "--out", str(output), "--report", str(audit)]), 0)
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            self.assertIn("subtitlecraft-profile: standard", output.read_text(encoding="utf-8"))
            self.assertTrue(audit.is_file())

    def test_cli_refuses_existing_or_symlink_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.vtt"
            source.write_text(self.vtt, encoding="utf-8")
            existing = root / "existing.vtt"
            existing.write_text("keep", encoding="utf-8")
            self.assertEqual(style.main(["apply", str(source), "--profile", "standard",
                                          "--out", str(existing)]), 2)
            self.assertEqual(existing.read_text(encoding="utf-8"), "keep")
            target, link = root / "target.vtt", root / "link.vtt"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic links unavailable")
            with self.assertRaisesRegex(ValueError, "symbolic links"):
                style._paths_safe(source, link, None)



    def test_cue_ids_beginning_with_reserved_words_are_preserved(self):
        source = ("WEBVTT\n\nNOTEBOOK\n00:00:00.000 --> 00:00:01.000\nOne\n\n"
                  "STYLEGUIDE\n00:00:01.000 --> 00:00:02.000\nTwo\n\n"
                  "REGION_NAME\n00:00:02.000 --> 00:00:03.000\nThree\n\nNOTE\n00:00:03.000 --> 00:00:04.000\nFour\n\nSTYLE\n00:00:04.000 --> 00:00:05.000\nFive\n\nREGION\n00:00:05.000 --> 00:00:06.000\nSix")
        doc = style.parse_vtt(source)
        self.assertEqual([cue.identifier for cue in doc.cues],
                         ["NOTEBOOK", "STYLEGUIDE", "REGION_NAME", "NOTE", "STYLE", "REGION"])


if __name__ == "__main__":
    unittest.main()
