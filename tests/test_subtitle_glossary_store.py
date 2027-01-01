import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT))
import subtitle_glossary_store as store  # noqa: E402


class SeriesGlossaryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "series.json"
        store.init_glossary(self.source, "demo-series", "Demo Series", "Japanese", "Persian")
        self.base = store.read_glossary(self.source)

    def tearDown(self):
        self.temp.cleanup()

    def entry(self, **overrides):
        value = {
            "id": "character-naruto",
            "source": "Naruto",
            "aliases": ["Uzumaki"],
            "target": "ناروتو",
            "target_aliases": ["ناروتو اوزوماکی"],
            "category": "character",
            "status": "candidate",
            "case_sensitive": False,
            "whole_word": True,
            "required": True,
            "notes": "Character name; verify preferred Persian spelling.",
        }
        value.update(overrides)
        return value

    def test_init_creates_portable_empty_series_glossary(self):
        report = store.validate_payload(self.base)
        self.assertEqual(report["series_id"], "demo-series")
        self.assertEqual(report["entry_count"], 0)
        self.assertEqual(report["status_counts"]["candidate"], 0)

    def test_add_writes_new_copy_and_preserves_input(self):
        output = self.root / "series-v2.json"
        report = store.add_entry(self.source, output, json.dumps(self.entry(), ensure_ascii=False))
        self.assertEqual(report["status"], "entry-added")
        self.assertEqual(report["entry_id"], "character-naruto")
        self.assertEqual(store.read_glossary(self.source)["entries"], [])
        saved = store.read_glossary(output)
        self.assertEqual(saved["entries"][0]["aliases"], ["Uzumaki"])
        self.assertEqual(saved["entries"][0]["target_aliases"], ["ناروتو اوزوماکی"])

    def test_add_cannot_create_an_approved_entry_directly(self):
        with self.assertRaisesRegex(ValueError, "must start as candidates"):
            store.add_entry(self.source, self.root / "bad.json",
                            json.dumps(self.entry(status="approved"), ensure_ascii=False))
        self.assertFalse((self.root / "bad.json").exists())

    def test_set_status_requires_explicit_review_and_writes_new_copy(self):
        candidate = self.root / "candidate.json"
        store.add_entry(self.source, candidate, json.dumps(self.entry(), ensure_ascii=False))
        approved = self.root / "approved.json"
        report = store.set_status(candidate, approved, "character-naruto", "approved")
        self.assertEqual(report["new_entry_status"], "approved")
        self.assertEqual(store.read_glossary(candidate)["entries"][0]["status"], "candidate")
        self.assertEqual(store.read_glossary(approved)["entries"][0]["status"], "approved")

    def test_duplicate_source_alias_across_entries_is_rejected(self):
        payload = self.base
        payload["entries"] = [
            self.entry(),
            self.entry(id="character-sasuke", source="Sasuke", aliases=["Uzumaki"]),
        ]
        with self.assertRaisesRegex(ValueError, "Ambiguous source term"):
            store.validate_payload(payload)

    def test_duplicate_entry_id_and_bad_state_are_rejected(self):
        payload = self.base
        payload["entries"] = [self.entry(), self.entry(source="Different")]
        with self.assertRaisesRegex(ValueError, "Duplicate entry id"):
            store.validate_payload(payload)
        payload["entries"][1]["id"] = "character-sasuke"
        payload["entries"][1]["aliases"] = []
        payload["entries"][1]["status"] = "maybe"
        with self.assertRaisesRegex(ValueError, "unsupported status"):
            store.validate_payload(payload)

    def test_alias_limit_and_notes_limit_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "at most 20"):
            store.validate_payload({**self.base, "entries": [self.entry(aliases=[str(i) for i in range(21)])]})
        with self.assertRaisesRegex(ValueError, "notes"):
            store.validate_payload({**self.base, "entries": [self.entry(notes="x" * 1001)]})

    def test_existing_output_and_source_overwrite_are_refused(self):
        with self.assertRaisesRegex(ValueError, "different from the source"):
            store.write_new(self.source, self.base, self.source)
        existing = self.root / "existing.json"
        existing.write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            store.write_new(existing, self.base)

    def test_symlink_input_or_output_is_refused(self):
        input_link, output_link = self.root / "input-link.json", self.root / "output-link.json"
        try:
            input_link.symlink_to(self.source)
            output_link.symlink_to(self.root / "other.json")
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            store.read_glossary(input_link)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            store.write_new(output_link, self.base)



    def test_writer_refuses_serialized_glossary_over_reader_limit(self):
        previous = store.MAX_BYTES
        store.MAX_BYTES = 1
        try:
            with self.assertRaisesRegex(ValueError, "configured file-size limit"):
                store.write_new(self.root / "oversized.json", self.base)
        finally:
            store.MAX_BYTES = previous


    def test_glossary_store_rejects_duplicate_json_keys(self):
        duplicate_source = self.root / "duplicate-source.json"
        duplicate_source.write_text(
            '{"schema":"subtitlecraft.series-glossary.v1","schema":"other"}',
            encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            store.read_glossary(duplicate_source)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            store.add_entry(self.source, self.root / "duplicate-entry.json",
                            '{"id":"term-a","id":"term-b"}')


    def test_entry_and_alias_limits_can_be_disabled_from_cli(self):
        payload = dict(self.base)
        payload["entries"] = [
            self.entry(id=f"term-{i}", source=f"source-{i}", aliases=[],
                       target=f"target-{i}", target_aliases=[])
            for i in range(501)
        ]
        source = self.root / "large-glossary.json"
        source.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "at most 500"):
            store.validate_payload(payload)
        self.assertEqual(store.main(["validate", str(source), "--max-entries", "0"]), 0)
        self.assertEqual(store.main(["--no-safety-limits", "validate", str(source)]), 0)

        aliases = dict(self.base)
        aliases["entries"] = [self.entry(aliases=[f"alias-{i}" for i in range(21)])]
        alias_source = self.root / "many-aliases.json"
        alias_source.write_text(json.dumps(aliases), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "at most 20"):
            store.validate_payload(aliases)
        self.assertEqual(store.main(["validate", str(alias_source), "--max-aliases", "0"]), 0)

if __name__ == "__main__":
    unittest.main()
