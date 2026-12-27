import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT))
import subtitle_localize as loc  # noqa: E402


class LocalizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "episode.srt"
        self.source.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nHello\n\n"
            "2\n00:00:02,500 --> 00:00:04,000\nHow are you?\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_prepare_stable_ids_batches_and_context(self):
        output = self.root / "batches.json"
        data = loc.prepare(self.source, output, batch_size=1, context=1, target="Persian")
        self.assertEqual(data["cue_count"], 2)
        self.assertEqual(len(data["batches"]), 2)
        self.assertEqual(data["batches"][0]["cues"][0]["id"], "cue-000001")
        self.assertEqual(data["batches"][1]["cues"][0]["context_before"], ["Hello"])
        self.assertEqual(data["source_sha256"], loc.hashlib.sha256(self.source.read_bytes()).hexdigest())

    def test_apply_translations_preserves_timecodes_and_cue_order(self):
        batches = loc.prepare(self.source, self.root / "batches.json", 40, 1, "Persian")
        payload = {
            "schema": "subtitlecraft.translations.v1",
            "source_sha256": batches["source_sha256"],
            "target_language": "Persian",
            "translations": [
                {"id": "cue-000002", "text": "حالت چطوره؟"},
                {"id": "cue-000001", "text": "سلام"},
            ],
        }
        translation_file = self.root / "translated.json"
        translation_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        output = self.root / "episode.fa.srt"
        result = loc.apply(self.source, translation_file, output, False)
        content = output.read_text(encoding="utf-8")
        self.assertEqual(result["translated_cues"], 2)
        self.assertIn("00:00:01,000 --> 00:00:02,000\nسلام", content)
        self.assertIn("00:00:02,500 --> 00:00:04,000\nحالت چطوره؟", content)
        self.assertIn("Hello", self.source.read_text(encoding="utf-8"))

    def test_missing_duplicate_extra_and_stale_translation_rejected(self):
        batches = loc.prepare(self.source, self.root / "batches.json", 40, 0, "French")
        base = {"schema": "subtitlecraft.translations.v1", "source_sha256": batches["source_sha256"],
                "translations": [{"id": "cue-000001", "text": "Bonjour"}]}
        p = self.root / "partial.json"
        p.write_text(json.dumps(base), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Missing"):
            loc.apply(self.source, p, self.root / "partial.srt", False)
        base["translations"] = [{"id": "cue-000001", "text": "Bonjour"},
                                {"id": "cue-000001", "text": "Salut"}]
        p.write_text(json.dumps(base), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            loc.apply(self.source, p, self.root / "duplicate.srt", False)
        base["translations"] = [{"id": "cue-000001", "text": "Bonjour"},
                                {"id": "cue-000002", "text": "Comment allez-vous?"},
                                {"id": "cue-000003", "text": "Extra"}]
        p.write_text(json.dumps(base), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            loc.apply(self.source, p, self.root / "extra.srt", False)
        base["translations"] = [{"id": "cue-000001", "text": "Bonjour"},
                                {"id": "cue-000002", "text": "Comment allez-vous?"}]
        base["source_sha256"] = "0" * 64
        p.write_text(json.dumps(base), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            loc.apply(self.source, p, self.root / "stale.srt", False)

    def test_webvtt_ids_settings_and_notes_are_preserved(self):
        self.source = self.root / "clip.vtt"
        self.source.write_text(
            "WEBVTT\nLanguage: en\n\nSTYLE\n::cue { color: #FFFFFF; }\n\n"
            "REGION\nid:bottom\nwidth:100%\nlines:3\n\nNOTE keep this note\n\n"
            "cue-a\n00:01.000 --> 00:02.000 align:start\n<i>Hello</i>",
            encoding="utf-8",
        )
        data = loc.prepare(self.source, self.root / "batches.json", 40, 0, "Spanish")
        translation_file = self.root / "translated.json"
        translation_file.write_text(json.dumps({
            "schema": "subtitlecraft.translations.v1", "source_sha256": data["source_sha256"],
            "target_language": "Spanish", "translations": [{"id": "cue-000001", "text": "<i>Hola</i>"}],
        }), encoding="utf-8")
        output = self.root / "clip.es.vtt"
        loc.apply(self.source, translation_file, output, False)
        rendered = output.read_text(encoding="utf-8")
        self.assertIn("Language: en", rendered)
        self.assertIn("STYLE\n::cue { color: #FFFFFF; }", rendered)
        self.assertIn("REGION\nid:bottom\nwidth:100%\nlines:3", rendered)
        self.assertIn("NOTE keep this note", rendered)
        self.assertIn("cue-a\n00:00:01.000 --> 00:00:02.000 align:start\n<i>Hola</i>", rendered)

    def test_source_with_empty_cue_is_rejected(self):
        self.source.write_text("1\n00:00:00,000 --> 00:00:01,000\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "empty cue"):
            loc.prepare(self.source, self.root / "batches.json", 40, 1, "Persian")

    def test_cli_prepare_and_apply_round_trip(self):
        batch_file = self.root / "cli-batches.json"
        self.assertEqual(loc.main(["prepare", str(self.source), "--out", str(batch_file), "--target-language", "French"]), 0)
        batch_data = json.loads(batch_file.read_text(encoding="utf-8"))
        translation_file = self.root / "cli-translations.json"
        translation_file.write_text(json.dumps({
            "schema": "subtitlecraft.translations.v1",
            "source_sha256": batch_data["source_sha256"],
            "target_language": "French",
            "translations": [
                {"id": "cue-000001", "text": "Bonjour"},
                {"id": "cue-000002", "text": "Comment allez-vous ?"},
            ],
        }), encoding="utf-8")
        output = self.root / "cli-output.srt"
        self.assertEqual(loc.main(["apply", str(self.source), str(translation_file), "--out", str(output)]), 0)
        self.assertIn("Bonjour", output.read_text(encoding="utf-8"))

    def test_apply_requires_markup_and_placeholders_to_be_preserved(self):
        batches = loc.prepare(self.source, self.root / "batches.json", 40, 0, "Spanish")
        source_with_tokens = self.root / "tokens.srt"
        source_with_tokens.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\n<v Alice>Hello {name}\\N[LOUD] %s</v>\n",
            encoding="utf-8",
        )
        data = loc.prepare(source_with_tokens, self.root / "tokens-batches.json", 40, 0, "Spanish")
        translations = self.root / "tokens-translations.json"
        payload = {
            "schema": "subtitlecraft.translations.v1",
            "source_sha256": data["source_sha256"],
            "translations": [{"id": "cue-000001", "text": "<v Alice>Hola {name}\\N[LOUD] %s</v>"}],
        }
        translations.write_text(json.dumps(payload), encoding="utf-8")
        loc.apply(source_with_tokens, translations, self.root / "tokens-ok.srt", False)
        payload["translations"][0]["text"] = "<v Alice>Hola {nombre}\\N[LOUD] %s</v>"
        translations.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Protected markup"):
            loc.apply(source_with_tokens, translations, self.root / "tokens-bad.srt", False)
        payload["translations"][0]["text"] = "<v Alice>Hola {name}\\N[X] %s</v>"
        payload["source_sha256"] = loc.hashlib.sha256(source_with_tokens.read_bytes()).hexdigest()
        translations.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Protected markup"):
            loc.apply(source_with_tokens, translations, self.root / "tokens-short-placeholder.srt", False)



    def test_vtt_ids_with_reserved_prefixes_are_parsed_as_cues(self):
        source = self.root / "reserved.vtt"
        source.write_text(
            "WEBVTT\n\nNOTEBOOK\n00:00:00.000 --> 00:00:01.000\nOne\n\n"
            "STYLEGUIDE\n00:00:01.000 --> 00:00:02.000\nTwo\n\n"
            "REGION_NAME\n00:00:02.000 --> 00:00:03.000\nThree\n\nNOTE\n00:00:03.000 --> 00:00:04.000\nFour\n\n"
            "STYLE\n00:00:04.000 --> 00:00:05.000\nFive\n\n"
            "REGION\n00:00:05.000 --> 00:00:06.000\nSix",
            encoding="utf-8",
        )
        doc, _ = loc.parse(source)
        self.assertEqual([cue.identifier for cue in doc.cues],
                         ["NOTEBOOK", "STYLEGUIDE", "REGION_NAME", "NOTE", "STYLE", "REGION"])
        self.assertIn("STYLEGUIDE", loc.serialize(doc))

    def test_parser_enforces_cue_count_and_rejects_symlink_input(self):
        source = self.root / "many.srt"
        source.write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nOne\n\n"
            "2\n00:00:01,000 --> 00:00:02,000\nTwo",
            encoding="utf-8",
        )
        old = loc.MAX_CUES
        loc.MAX_CUES = 1
        try:
            with self.assertRaisesRegex(ValueError, "cue safety limit"):
                loc.parse(source)
        finally:
            loc.MAX_CUES = old
        link = self.root / "linked.srt"
        try:
            link.symlink_to(source)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            loc.parse(link)


    def test_compare_versions_reports_literal_differences(self):
        def write(name, data):
            path = self.root / name
            path.write_text(data, encoding="utf-8")
            return path
        source = write("source.srt", "1\n00:00:01,000 --> 00:00:02,000\nHello\n\n2\n00:00:02,500 --> 00:00:04,000\nHow are you?\n")
        version_a = write("a.srt", "1\n00:00:01,000 --> 00:00:02,000\nBonjour\n\n2\n00:00:02,500 --> 00:00:04,000\nComment ça va?\n")
        version_b = write("b.srt", "1\n00:00:01,000 --> 00:00:02,000\nSalut\n\n2\n00:00:02,500 --> 00:00:04,000\nComment ça va?\n")
        report = loc.compare_versions(source, version_a, version_b, "natural", "literal")
        self.assertEqual(report["summary"]["changed"], 1)
        self.assertEqual(report["summary"]["identical"], 1)
        self.assertEqual(report["differences"][0]["cue"], 1)
        self.assertEqual(report["differences"][0]["source"], "Hello")

    def test_compare_versions_counts_missing_extra_and_timing(self):
        def write(name, data):
            path = self.root / name
            path.write_text(data, encoding="utf-8")
            return path
        source = write("base.srt", "1\n00:00:01,000 --> 00:00:02,000\nOne\n\n2\n00:00:02,500 --> 00:00:04,000\nTwo\n")
        a = write("short.srt", "1\n00:00:01,200 --> 00:00:02,200\nUn\n")
        b = write("long.srt", "1\n00:00:01,000 --> 00:00:02,000\nUno\n\n2\n00:00:02,500 --> 00:00:04,000\nDos\n\n3\n00:00:04,500 --> 00:00:05,000\nExtra\n")
        report = loc.compare_versions(source, a, b, time_tolerance=0.05)
        counts = report["summary"]
        self.assertEqual(counts["missing_a"], 1)
        self.assertEqual(counts["extra_b"], 1)
        self.assertEqual(counts["retimed_a"], 1)
        self.assertEqual([x["cue"] for x in report["differences"]], [1, 2, 3])

    def test_compare_versions_supports_webvtt_and_mixed_formats(self):
        source, a, b = self.root / "source.vtt", self.root / "a.vtt", self.root / "b.srt"
        source.write_text("WEBVTT\nLanguage: en\n\nNOTE source note\n\n00:01.000 --> 00:02.000\nHello\n", encoding="utf-8")
        a.write_text("WEBVTT\n\n00:01.000 --> 00:02.000\nHola\n", encoding="utf-8")
        b.write_text("1\n00:00:01,000 --> 00:00:02,000\nSalut\n", encoding="utf-8")
        report = loc.compare_versions(source, a, b)
        self.assertEqual(report["source"]["file"], "source.vtt")
        self.assertEqual(report["version_b"]["format"], "srt")
        self.assertTrue(report["differences"][0]["changed"])

    def test_compare_cli_writes_report_and_refuses_input_overwrite(self):
        paths = [self.root / name for name in ("src.srt","a.srt","b.srt")]
        for path, text in zip(paths, ("Source","A","B")):
            path.write_text("1\n00:00:01,000 --> 00:00:02,000\n" + text + "\n", encoding="utf-8")
        report = self.root / "report.json"
        args = ["compare", *(str(x) for x in paths), "--out", str(report)]
        self.assertEqual(loc.main(args), 0)
        self.assertEqual(json.loads(report.read_text())["summary"]["changed"], 1)
        self.assertEqual(loc.main(["compare", *(str(x) for x in paths), "--out", str(paths[0])]), 2)

    def test_compare_versions_rejects_duplicate_paths_and_invalid_tolerance(self):
        with self.assertRaisesRegex(ValueError, "different files"):
            loc.compare_versions(self.source, self.source, self.root / "missing.srt")
        others = [self.root / name for name in ("a.srt","b.srt")]
        for path in others: path.write_text(self.source.read_text(), encoding="utf-8")
        for value in (float("nan"), -0.1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                loc.compare_versions(self.source, *others, time_tolerance=value)


    def test_apply_rejects_duplicate_json_object_keys(self):
        batches = loc.prepare(self.source, self.root / "batches.json", 40, 0, "French")
        raw = ('{"schema":"subtitlecraft.translations.v1",'
               '"schema":"subtitlecraft.translations.v1",'
               f'"source_sha256":"{batches["source_sha256"]}","translations":[]}}')
        translations = self.root / "duplicate.json"
        translations.write_text(raw, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            loc.apply(self.source, translations, self.root / "duplicate.srt", False)

if __name__ == "__main__":
    unittest.main()
