import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "subtitle_collision.py"
sys.path.insert(0, str(SCRIPT.parent))
import subtitle_collision as collision  # noqa: E402


def make_srt(*pairs):
    blocks = []
    for index, (start, end, text) in enumerate(pairs, 1):
        blocks.extend((str(index), f"{collision.format_time(start, ',')} --> {collision.format_time(end, ',')}",
                       text, ""))
    return "\n".join(blocks)


class CollisionRepairTests(unittest.TestCase):
    def test_audit_reports_conflicts_without_mutating_or_creating_repaired_subtitle(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "episode.srt"
            original = make_srt((0, 3000, "First"), (2500, 4000, "Second")) + "\n"
            source.write_text(original, encoding="utf-8")
            report_path = Path(temp) / "audit.json"
            code = collision.main(["audit", str(source), "--report", str(report_path)])
            self.assertEqual(code, 1)
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            self.assertFalse((Path(temp) / "episode.resolved.srt").exists())
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "conflicts_found")
            self.assertEqual(report["conflict_cue_count"], 1)

    def test_audit_returns_zero_for_clean_timeline(self):
        doc = collision.parse_srt(make_srt((0, 1000, "First"), (1080, 2000, "Second")))
        report = collision.audit_collisions(doc)
        self.assertEqual(report["status"], "clean")
        self.assertEqual(report["conflict_cue_count"], 0)

    def test_trims_previous_end_and_preserves_later_cue(self):
        doc = collision.parse_srt(make_srt((0, 3000, "First"), (2500, 4000, "Second")))
        repaired, report = collision.resolve_collisions(doc)
        self.assertEqual(repaired.cues[0].end_ms, 2420)
        self.assertEqual(repaired.cues[1].start_ms, 2500)
        self.assertEqual(report["status"], "resolved")
        self.assertEqual(report["changed_cue_count"], 1)
        self.assertEqual(doc.cues[0].end_ms, 3000)

    def test_default_policy_leaves_conflict_when_minimum_duration_would_be_broken(self):
        doc = collision.parse_srt(make_srt((0, 1000, "Short"), (500, 2000, "Later")))
        repaired, report = collision.resolve_collisions(doc)
        self.assertEqual(repaired.cues[0].end_ms, 1000)
        self.assertEqual(repaired.cues[1].start_ms, 500)
        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["conflicts_after"], 1)

    def test_allow_shift_preserves_later_cue_duration_and_chronology(self):
        doc = collision.parse_srt(make_srt((0, 500, "Short"), (100, 1000, "Second"),
                                           (300, 900, "Third")))
        repaired, report = collision.resolve_collisions(doc, allow_shift=True)
        self.assertEqual(repaired.cues[1].start_ms, 580)
        self.assertEqual(repaired.cues[1].end_ms, 1480)
        self.assertEqual(repaired.cues[2].start_ms, 1560)
        self.assertEqual(repaired.cues[2].end_ms, 2160)
        self.assertEqual(report["status"], "resolved")

    def test_allow_shift_prefers_safe_trimming_before_moving_later_cues(self):
        doc = collision.parse_srt(make_srt((0, 3000, "First"), (2500, 4000, "Second")))
        repaired, report = collision.resolve_collisions(doc, allow_shift=True)
        self.assertEqual(repaired.cues[0].end_ms, 2420)
        self.assertEqual(repaired.cues[1].start_ms, 2500)
        self.assertFalse(any(item["action"] == "shift_later" for item in report["changes"]))
        self.assertEqual(report["status"], "resolved")

    def test_multiple_prior_cues_are_trimmed_safely(self):
        doc = collision.parse_srt(make_srt((0, 5000, "Long first"), (1000, 4000, "Long second"),
                                           (2000, 3000, "Third")))
        repaired, report = collision.resolve_collisions(doc)
        self.assertEqual(repaired.cues[0].end_ms, 920)
        self.assertEqual(repaired.cues[1].end_ms, 1920)
        self.assertEqual(repaired.cues[2].start_ms, 2000)
        self.assertEqual(report["status"], "resolved")

    def test_out_of_order_input_is_rejected_without_mutating_source(self):
        doc = collision.parse_srt(make_srt((2000, 3000, "Later first"), (1000, 4000, "Earlier second")))
        with self.assertRaisesRegex(ValueError, "chronological"):
            collision.resolve_collisions(doc, allow_shift=True)
        self.assertEqual(doc.cues[0].start_ms, 2000)
        self.assertEqual(doc.cues[1].start_ms, 1000)

    def test_invalid_gap_and_duration_are_rejected(self):
        doc = collision.parse_srt(make_srt((0, 1000, "One")))
        for gap, duration in ((-0.1, 0.8), (float("nan"), 0.8), (0.08, 0), (0.08, float("inf"))):
            with self.subTest(gap=gap, duration=duration):
                with self.assertRaises(ValueError):
                    collision.resolve_collisions(doc, gap, duration)

    def test_no_conflict_is_a_no_op(self):
        doc = collision.parse_srt(make_srt((0, 1000, "One"), (1080, 2000, "Two")))
        repaired, report = collision.resolve_collisions(doc)
        self.assertEqual(repaired.cues[0].end_ms, 1000)
        self.assertEqual(repaired.cues[1].start_ms, 1080)
        self.assertEqual(report["status"], "resolved")
        self.assertEqual(report["changed_cue_count"], 0)

    def test_vtt_notes_ids_settings_and_cue_text_survive_repair(self):
        source = ("WEBVTT\nKind: captions\n\nSTYLE\n::cue { color: #FFFFFF; }\n\n"
                  "REGION\nid:bottom\nwidth:100%\nlines:3\n\n"
                  "NOTE preserved note\nextra note text\n\n"
                  "first\n00:00:00.000 --> 00:00:03.000 align:start\n<i>Hello</i>\n\n"
                  "second\n00:00:02.500 --> 00:00:04.000 line:10%\n<b>World</b>")
        doc = collision.parse_vtt(source)
        repaired, report = collision.resolve_collisions(doc)
        rendered = collision.serialize(repaired)
        self.assertIn("STYLE\n::cue { color: #FFFFFF; }", rendered)
        self.assertIn("REGION\nid:bottom\nwidth:100%\nlines:3", rendered)
        self.assertIn("NOTE preserved note\nextra note text", rendered)
        self.assertIn("first\n00:00:00.000 --> 00:00:02.420 align:start\n<i>Hello</i>", rendered)
        self.assertIn("second\n00:00:02.500 --> 00:00:04.000 line:10%\n<b>World</b>", rendered)
        self.assertEqual(report["status"], "resolved")
        self.assertEqual(doc.cues[0].end_ms, 3000)

    def test_cli_writes_new_subtitle_and_report_without_overwriting_input(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "episode.srt"
            original = make_srt((0, 3000, "First"), (2500, 4000, "Second")) + "\n"
            source.write_text(original, encoding="utf-8")
            output = Path(temp) / "episode-fixed.srt"
            report_path = Path(temp) / "collision-report.json"
            code = collision.main(["resolve", str(source), "--out", str(output), "--report", str(report_path)])
            self.assertEqual(code, 0)
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            self.assertIn("00:00:02,420", output.read_text(encoding="utf-8"))
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "resolved")
            self.assertEqual(report["conflicts_after"], 0)

    def test_output_symlink_is_rejected_without_writing_through_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "outside.srt"
            link = root / "linked-output.srt"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic links are unavailable in this environment")
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                collision.write_new_output(link, "do not write")
            self.assertFalse(target.exists())

    def test_cli_returns_partial_when_safe_trim_is_impossible(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "episode.srt"
            source.write_text(make_srt((0, 1000, "Short"), (500, 2000, "Later")), encoding="utf-8")
            output = Path(temp) / "episode.resolved.srt"
            code = collision.main(["resolve", str(source), "--out", str(output)])
            self.assertEqual(code, 3)
            self.assertTrue(output.exists())

    def test_cli_refuses_existing_output_and_same_source_path(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "episode.srt"
            source.write_text(make_srt((0, 1000, "One")), encoding="utf-8")
            self.assertEqual(collision.main(["resolve", str(source), "--out", str(source)]), 2)
            output = Path(temp) / "existing.srt"
            output.write_text("existing", encoding="utf-8")
            self.assertEqual(collision.main(["resolve", str(source), "--out", str(output)]), 2)
            self.assertEqual(output.read_text(encoding="utf-8"), "existing")



    def test_reserved_prefix_identifiers_are_preserved_as_cues(self):
        source = ("WEBVTT\n\nNOTEBOOK\n00:00:00.000 --> 00:00:01.000\nOne\n\n"
                  "STYLEGUIDE\n00:00:01.000 --> 00:00:02.000\nTwo\n\n"
                  "REGION_NAME\n00:00:02.000 --> 00:00:03.000\nThree\n\nNOTE\n00:00:03.000 --> 00:00:04.000\nFour\n\nSTYLE\n00:00:04.000 --> 00:00:05.000\nFive\n\nREGION\n00:00:05.000 --> 00:00:06.000\nSix")
        doc = collision.parse_vtt(source)
        self.assertEqual([cue.identifier for cue in doc.cues],
                         ["NOTEBOOK", "STYLEGUIDE", "REGION_NAME", "NOTE", "STYLE", "REGION"])


if __name__ == "__main__":
    unittest.main()
