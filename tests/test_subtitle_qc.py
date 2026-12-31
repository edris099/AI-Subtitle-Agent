import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "subtitle_qc.py"
sys.path.insert(0, str(SCRIPT.parent))
import subtitle_qc as qc  # noqa: E402
import subtitle_localize as loc  # noqa: E402
import subtitle_glossary as glossary  # noqa: E402
import subtitle_style as style  # noqa: E402
import subtitle_collision as collision  # noqa: E402


class TimestampTests(unittest.TestCase):
    def test_parse_timestamp_fraction_padding(self):
        self.assertEqual(qc.timestamp_seconds("00:00:01,2"), 1.2)
        self.assertEqual(qc.timestamp_seconds("00:00:01.025"), 1.025)

    def test_invalid_timestamp_components(self):
        with self.assertRaises(ValueError):
            qc.timestamp_seconds("00:61:01,000")
        with self.assertRaises(ValueError):
            qc.timestamp_seconds("00:00:00,1234")

    def test_format_timestamp(self):
        self.assertEqual(qc.format_timestamp(3661.007, "."), "01:01:01.007")

    def test_vtt_short_timestamp(self):
        self.assertEqual(qc.timestamp_seconds("12:34.500"), 754.5)


class ParserTests(unittest.TestCase):
    def test_srt_multiline_and_bom(self):
        source = "\ufeff1\n00:00:01,000 --> 00:00:02,500\nHello\nworld\n\n2\n00:00:03,000 --> 00:00:04,000\nBye"
        doc = qc.parse_srt(source)
        self.assertEqual(len(doc.cues), 2)
        self.assertEqual(doc.cues[0].text, "Hello\nworld")
        self.assertEqual(doc.cues[1].start, 3.0)

    def test_vtt_identifier_settings_header_and_note_preserved(self):
        source = "WEBVTT\nKind: captions\nLanguage: en\n\nNOTE source note\nkeep this\n\nintro\n00:00:01.000 --> 00:00:02.500 align:start\nHello"
        doc = qc.parse_vtt(source)
        self.assertEqual(doc.header, ["Kind: captions", "Language: en"])
        self.assertEqual(doc.cues[0].identifier, "intro")
        self.assertEqual(doc.cues[0].settings, "align:start")
        rendered, _ = qc.serialize(doc, "vtt")
        self.assertIn("NOTE source note\nkeep this", rendered)
        self.assertIn("intro\n00:00:01.000 --> 00:00:02.500 align:start", rendered)

    def test_malformed_cue_rejected(self):
        with self.assertRaises(ValueError):
            qc.parse_srt("1\n00:00:02,000 --> 00:00:01,000\nBad")
        with self.assertRaises(ValueError):
            qc.parse_vtt("not a vtt file")

    def test_empty_cue_is_reported(self):
        doc = qc.parse_srt("1\n00:00:00,000 --> 00:00:01,000")
        report = qc.audit(doc)
        self.assertEqual(report["summary"]["errors"], 1)
        self.assertEqual(report["issues"][0]["code"], "EMPTY_TEXT")


    def test_invalid_webvtt_signature_is_rejected_by_all_parsers(self):
        invalid = "WEBVTTgarbage\n\n00:00:00.000 --> 00:00:01.000\nText"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid-header.vtt"
            path.write_text(invalid, encoding="utf-8")
            parsers = (
                ("quality", lambda: qc.parse_vtt(invalid)),
                ("style", lambda: style.parse_vtt(invalid)),
                ("collision", lambda: collision.parse_vtt(invalid)),
                ("localization", lambda: loc.parse(path)),
                ("glossary", lambda: glossary.parse_subtitles(path)),
            )
            for name, parse in parsers:
                with self.subTest(parser=name):
                    with self.assertRaisesRegex(ValueError, "WebVTT file must begin"):
                        parse()


class AuditTests(unittest.TestCase):
    def test_layout_speed_overlap_and_order_checks(self):
        doc = qc.parse_srt(
            "1\n00:00:03,000 --> 00:00:05,000\n" + ("A" * 45) +
            "\n\n4\n00:00:04,000 --> 00:00:06,000\n" + ("B" * 50)
        )
        report = qc.audit(doc, max_cpl=42, max_lines=2, max_cps=20)
        codes = {item["code"] for item in report["issues"]}
        self.assertIn("LINE_TOO_LONG", codes)
        self.assertIn("READING_SPEED", codes)
        self.assertIn("OVERLAP", codes)
        self.assertIn("SEQUENCE_NUMBER", codes)

    def test_non_finite_layout_thresholds_are_rejected(self):
        doc = qc.parse_srt("1\\n00:00:00,000 --> 00:00:02,000\\nA valid cue")
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "max_cps"):
                qc.audit(doc, max_cps=value)

    def test_vtt_to_srt_reports_metadata_loss(self):
        doc = qc.parse_vtt("WEBVTT\n\ncue-a\n00:00:00.000 --> 00:00:01.000 line:10%\nText")
        _, warnings = qc.serialize(doc, "srt")
        self.assertTrue(any("cannot be represented" in warning for warning in warnings))



class DirectionTests(unittest.TestCase):
    def test_persian_text_is_reported_as_rtl_without_mutation(self):
        source = "سلام دنیا"
        profile = qc.direction_profile(source)
        self.assertEqual(profile["base_direction"], "rtl")
        self.assertEqual(profile["content_direction"], "rtl")
        self.assertGreater(profile["rtl_characters"], 0)

    def test_mixed_persian_latin_and_digits_is_reported_as_mixed(self):
        profile = qc.direction_profile("سلام John ۱۲۳")
        self.assertEqual(profile["base_direction"], "rtl")
        self.assertEqual(profile["content_direction"], "mixed")
        self.assertGreater(profile["ltr_characters"], 0)
        self.assertEqual(profile["numeric_characters"], 3)

    def test_direction_summary_and_unicode_round_trip(self):
        source = "1\n00:00:00,000 --> 00:00:02,000\nسلام John ۱۲۳"
        doc = qc.parse_srt(source)
        report = qc.audit(doc)
        self.assertEqual(report["direction_summary"]["rtl_base_cues"], 1)
        self.assertEqual(report["direction_summary"]["mixed_content_cues"], 1)
        rendered, _ = qc.serialize(doc, "srt")
        self.assertIn("سلام John ۱۲۳", rendered)
        self.assertEqual(doc.cues[0].text, "سلام John ۱۲۳")

    def test_numeric_only_text_has_no_strong_direction(self):
        profile = qc.direction_profile("۱۲۳ 45")
        self.assertEqual(profile["base_direction"], "neutral")
        self.assertEqual(profile["content_direction"], "neutral")


class FileSafetyTests(unittest.TestCase):
    def test_no_overwrite_by_default_and_no_in_place_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in.srt"
            source.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                qc.write_output(source, source, "changed")
            target = Path(tmp) / "out.srt"
            target.write_text("existing", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                qc.write_output(source, target, "changed")
            qc.write_output(source, target, "changed", force=True)
            self.assertEqual(target.read_text(encoding="utf-8"), "changed")
            self.assertIn("Hi", source.read_text(encoding="utf-8"))

    def test_shift_cli_creates_new_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in.srt"
            source.write_text("1\n00:00:01,000 --> 00:00:02,000\nHi\n", encoding="utf-8")
            output = Path(tmp) / "shifted.srt"
            code = qc.main(["shift", str(source), "--offset", "2", "--out", str(output)])
            self.assertEqual(code, 0)
            self.assertIn("00:00:03,000 --> 00:00:04,000", output.read_text(encoding="utf-8"))



    def test_vtt_cue_ids_with_reserved_prefixes_are_not_metadata(self):
        source = ("WEBVTT\n\nNOTEBOOK\n00:00:00.000 --> 00:00:01.000\nOne\n\n"
                  "STYLEGUIDE\n00:00:01.000 --> 00:00:02.000\nTwo\n\n"
                  "REGION_NAME\n00:00:02.000 --> 00:00:03.000\nThree\n\nNOTE\n00:00:03.000 --> 00:00:04.000\nFour\n\nSTYLE\n00:00:04.000 --> 00:00:05.000\nFive\n\nREGION\n00:00:05.000 --> 00:00:06.000\nSix")
        doc = qc.parse_vtt(source)
        self.assertEqual([cue.identifier for cue in doc.cues],
                         ["NOTEBOOK", "STYLEGUIDE", "REGION_NAME", "NOTE", "STYLE", "REGION"])
        rendered, _ = qc.serialize(doc, "vtt")
        self.assertIn("NOTEBOOK\n00:00:00.000", rendered)

    def test_srt_parser_enforces_cue_count_limit(self):
        old = qc.MAX_CUES
        qc.MAX_CUES = 1
        try:
            with self.assertRaisesRegex(ValueError, "cue safety limit"):
                qc.parse_srt("1\n00:00:00,000 --> 00:00:01,000\nOne\n\n"
                             "2\n00:00:01,000 --> 00:00:02,000\nTwo")
        finally:
            qc.MAX_CUES = old


if __name__ == "__main__":
    unittest.main()
