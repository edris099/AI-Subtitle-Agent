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


if __name__ == "__main__":
    unittest.main()
