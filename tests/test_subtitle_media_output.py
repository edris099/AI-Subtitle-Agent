import csv
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import subtitle_media_output as media  # noqa: E402


class SubtitleMediaOutputTests(unittest.TestCase):
    def test_srt_cues_export_to_ass_with_readable_time_and_basic_markup(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "episode.srt"
            source.write_text(
                "1\n00:00:01,250 --> 00:00:03,500\n<i>Hello</i>, world!\n\n"
                "2\n00:00:04,000 --> 00:00:05,000\nSecond line\n",
                encoding="utf-8",
            )
            cues = media.read_cues(source)
            rendered = media.render_ass(cues)
        self.assertIn("Dialogue: 0,0:00:01.25,0:00:03.50", rendered)
        self.assertIn(r"{\i1}Hello{\i0}, world!", rendered)
        self.assertIn("Dialogue: 0,0:00:04.00,0:00:05.00", rendered)

    def test_vtt_parser_skips_metadata_and_preserves_multiline_cues(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "captions.vtt"
            source.write_text(
                "WEBVTT\n\nNOTE generated file\nignore this\n\n"
                "cue-1\n00:01.000 --> 00:03.250 align:start\nFirst\nSecond\n\n"
                "00:04.000 --> 00:05.000\nLast cue\n",
                encoding="utf-8",
            )
            cues = media.read_cues(source)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0], (1.0, 3.25, "First\nSecond"))
        self.assertEqual(cues[1][2], "Last cue")

    def test_ass_escapes_literal_override_braces_and_converts_breaks(self):
        self.assertEqual(
            media.ass_text("literal {tag} <br>next &amp; <b>bold</b>"),
            r"literal \{tag\} \Nnext & {\b1}bold{\b0}",
        )

    def test_ass_rejects_style_field_injection_and_invalid_parameters(self):
        with self.assertRaisesRegex(media.ExportError, "Font name"):
            media.render_ass([(0, 1, "x")], font_name="Arial,Injected")
        for kwargs in ({"font_size": 0}, {"alignment": 10}, {"margin_v": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(media.ExportError):
                media.render_ass([(0, 1, "x")], **kwargs)

    def test_dubbing_csv_preserves_commas_and_line_breaks(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "dubbing.csv"
            count = media.export_dubbing_csv(
                [(1.0, 3.0, "Hello, world\nsecond line")], output
            )
            with output.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual(count, 1)
        self.assertEqual(rows[0]["dialogue"], "Hello, world\nsecond line")
        self.assertEqual(rows[0]["duration_seconds"], "2.000")

    def test_output_path_rejects_existing_and_input_aliases(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "in.srt"
            source.write_text("text", encoding="utf-8")
            with self.assertRaisesRegex(media.ExportError, "already exists"):
                media.output_file(str(source), (source,))
            with self.assertRaisesRegex(media.ExportError, "already exists"):
                media.output_file(str(source.parent / "." / "in.srt"), (source,))

    def test_filter_path_escapes_ffmpeg_filter_delimiters(self):
        path = Path("/tmp/a:b,c[d]'e.srt")
        result = media.filter_path(path)
        self.assertEqual(result, r"subtitles=filename='/tmp/a\:b\,c\[d\]\'e.srt'")

    def test_mux_uses_stream_copy_and_container_appropriate_subtitle_codec(self):
        video = Path("/tmp/input.mp4")
        subtitle = Path("/tmp/input.srt")
        with patch.object(media, "run_ffmpeg_output") as run:
            result = media.mux(video, subtitle, Path("/tmp/out.mp4"), "ffmpeg", 60)
        args = run.call_args.args[0]
        self.assertIn("mov_text", args)
        self.assertIn("copy", args)
        self.assertEqual(result["status"] if "status" in result else result["operation"], "mux")
        with patch.object(media, "run_ffmpeg_output") as run:
            media.mux(video, subtitle, Path("/tmp/out.mkv"), "ffmpeg", 60)
        self.assertEqual(run.call_args.args[0][run.call_args.args[0].index("-c:s") + 1], "copy")

    def test_burn_maps_audio_and_uses_new_output_with_selected_encoder(self):
        with patch.object(media, "run_ffmpeg_output") as run:
            result = media.burn(Path("/tmp/in.mp4"), Path("/tmp/sub.srt"),
                                Path("/tmp/out.mp4"), "ffmpeg", 30, "libx264", 20)
        args = run.call_args.args[0]
        self.assertIn("-vf", args)
        self.assertIn("0:a?", args)
        self.assertIn("libx264", args)
        self.assertIn("20", args)
        self.assertEqual(result["operation"], "burn")

    def test_ffmpeg_output_is_published_atomically_and_temp_is_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "final.mkv"
            def fake(args, timeout):
                Path(args[-1]).write_bytes(b"complete media")
                return {"returncode": 0}
            with patch.object(media, "run_ffmpeg", side_effect=fake):
                media.run_ffmpeg_output(["ffmpeg", "-n", str(output)], 30, output)
            self.assertEqual(output.read_bytes(), b"complete media")
            self.assertEqual(list(Path(temp).glob(".subtitlecraft-*")), [])

    def test_ffmpeg_failure_does_not_leave_partial_final_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "failed.mp4"
            def fail(args, timeout):
                Path(args[-1]).write_bytes(b"partial")
                raise media.ExportError("FFmpeg failed")
            with patch.object(media, "run_ffmpeg", side_effect=fail):
                with self.assertRaisesRegex(media.ExportError, "FFmpeg failed"):
                    media.run_ffmpeg_output(["ffmpeg", "-n", str(output)], 30, output)
            self.assertFalse(output.exists())
            self.assertEqual(list(Path(temp).glob(".subtitlecraft-*")), [])

    def test_cli_requires_exact_output_for_export_commands(self):
        with self.assertRaises(SystemExit):
            media.parser().parse_args(["ass", "in.srt"])
        args = media.parser().parse_args(["mux", "in.mp4", "sub.srt", "--out", "out.mkv"])
        self.assertEqual(args.command, "mux")


if __name__ == "__main__":
    unittest.main()
