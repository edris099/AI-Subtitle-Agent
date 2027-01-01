import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT))
import subtitle_character_store as store  # noqa: E402


class CharacterStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "characters.json"
        store.init_database(self.source, "demo-series", "Demo Series", "ja", "fa")
        self.base = store.read_database(self.source)

    def tearDown(self):
        self.temp.cleanup()

    def record(self, **overrides):
        value = {
            "id": "character-naruto",
            "names": {
                "ja": {"canonical": "ナルト", "aliases": ["うずまきナルト", "Naruto"]},
                "fa": {"canonical": "ناروتو", "aliases": ["ناروتو اوزوماکی"]},
            },
            "kind": "person",
            "description": "A manually reviewed fictional character profile.",
            "notes": "Verify spelling against the selected series glossary.",
            "status": "candidate",
        }
        value.update(overrides)
        return value

    def add(self, output=None, record=None):
        output = output or self.root / "next.json"
        return store.add_character(
            self.source, output, json.dumps(record or self.record(), ensure_ascii=False)
        )

    def test_init_creates_portable_character_database(self):
        report = store.validate_payload(self.base)
        self.assertEqual(report["series_id"], "demo-series")
        self.assertEqual(report["character_count"], 0)

    def test_add_starts_as_candidate_and_preserves_input(self):
        output = self.root / "candidate.json"
        report = self.add(output)
        self.assertEqual(report["status"], "character-added")
        self.assertEqual(report["status_counts"]["candidate"], 1)
        self.assertEqual(store.read_database(self.source)["characters"], [])
        self.assertEqual(store.read_database(output)["characters"][0]["status"], "candidate")

    def test_new_character_cannot_be_approved_directly(self):
        with self.assertRaisesRegex(ValueError, "must start as candidates"):
            self.add(record=self.record(status="approved"))
        self.assertFalse((self.root / "next.json").exists())

    def test_human_approval_enables_exact_name_and_alias_resolution(self):
        candidate = self.root / "candidate.json"
        store.add_character(self.source, candidate, json.dumps(self.record(), ensure_ascii=False))
        approved = self.root / "approved.json"
        store.set_status(candidate, approved, "character-naruto", "approved")
        by_name = store.resolve_name(approved, "ja", "ナルト")
        by_alias = store.resolve_name(approved, "fa", "ناروتو اوزوماکی")
        self.assertEqual(by_name["status"], "resolved")
        self.assertEqual(by_alias["character_id"], "character-naruto")
        self.assertEqual(by_alias["match_type"], "alias")

    def test_candidate_match_requires_review_and_rejected_match_is_ignored(self):
        candidate = self.root / "candidate.json"
        store.add_character(self.source, candidate, json.dumps(self.record(), ensure_ascii=False))
        result = store.resolve_name(candidate, "ja", "Naruto")
        self.assertEqual(result["status"], "review_required")
        rejected = self.root / "rejected.json"
        store.set_status(candidate, rejected, "character-naruto", "rejected")
        self.assertEqual(store.resolve_name(rejected, "ja", "Naruto")["status"], "not_found")

    def test_candidate_name_collision_blocks_automatic_approved_resolution(self):
        candidate = self.root / "candidate.json"
        store.add_character(self.source, candidate, json.dumps(self.record(), ensure_ascii=False))
        approved = self.root / "approved.json"
        store.set_status(candidate, approved, "character-naruto", "approved")
        conflicting = self.record(
            id="character-sasuke",
            names={
                "ja": {"canonical": "サスケ", "aliases": ["Naruto"]},
                "fa": {"canonical": "ساسکه", "aliases": []},
            },
        )
        with_existing_candidate = self.root / "ambiguous.json"
        store.add_character(approved, with_existing_candidate,
                            json.dumps(conflicting, ensure_ascii=False))
        result = store.resolve_name(with_existing_candidate, "ja", "Naruto")
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(result["approved_match_ids"], ["character-naruto"])
        self.assertEqual(result["candidate_ids"], ["character-sasuke"])

    def test_approving_conflicting_alias_is_rejected(self):
        records = [
            self.record(),
            self.record(id="character-sasuke", names={
                "ja": {"canonical": "サスケ", "aliases": ["Naruto"]},
                "fa": {"canonical": "ساسکه", "aliases": []},
            }),
        ]
        candidate = self.root / "two-candidates.json"
        payload = {**self.base, "characters": records}
        store.write_new(candidate, payload, self.source)
        first = self.root / "one-approved.json"
        store.set_status(candidate, first, "character-naruto", "approved")
        with self.assertRaisesRegex(ValueError, "Ambiguous approved character name"):
            store.set_status(first, self.root / "both-approved.json", "character-sasuke", "approved")

    def test_update_changes_profile_without_changing_review_state_or_id(self):
        candidate = self.root / "candidate.json"
        store.add_character(self.source, candidate, json.dumps(self.record(), ensure_ascii=False))
        updated = self.root / "updated.json"
        record = self.record(description="Updated human-reviewed profile.")
        report = store.update_character(candidate, updated, "character-naruto",
                                        json.dumps(record, ensure_ascii=False))
        self.assertEqual(report["status"], "character-updated")
        saved = store.read_database(updated)["characters"][0]
        self.assertEqual(saved["status"], "candidate")
        self.assertEqual(saved["description"], "Updated human-reviewed profile.")
        with self.assertRaisesRegex(ValueError, "same character id"):
            store.update_character(candidate, self.root / "bad.json", "character-naruto",
                                   json.dumps(self.record(id="other"), ensure_ascii=False))

    def test_update_cannot_change_review_state(self):
        candidate = self.root / "candidate.json"
        store.add_character(self.source, candidate, json.dumps(self.record(), ensure_ascii=False))
        with self.assertRaisesRegex(ValueError, "Use set-status"):
            store.update_character(candidate, self.root / "bad.json", "character-naruto",
                                   json.dumps(self.record(status="approved"), ensure_ascii=False))

    def test_duplicate_ids_and_invalid_status_are_rejected(self):
        payload = {**self.base, "characters": [self.record(), self.record()]}
        with self.assertRaisesRegex(ValueError, "Duplicate character id"):
            store.validate_payload(payload)
        payload["characters"][1]["id"] = "character-sasuke"
        payload["characters"][1]["status"] = "pending"
        with self.assertRaisesRegex(ValueError, "unsupported review status"):
            store.validate_payload(payload)

    def test_source_language_and_locale_are_required(self):
        with self.assertRaisesRegex(ValueError, "source language"):
            store.validate_payload({**self.base, "characters": [
                self.record(names={"fa": {"canonical": "ناروتو", "aliases": []}})
            ]})
        with self.assertRaisesRegex(ValueError, "language tag"):
            store.validate_payload({**self.base, "characters": [
                self.record(names={"ja": {"canonical": "ナルト", "aliases": []}, "Japanese": {"canonical": "Naruto", "aliases": []}})
            ]})

    def test_alias_and_profile_limits_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "at most 20"):
            store.validate_payload({**self.base, "characters": [
                self.record(names={"ja": {"canonical": "ナルト", "aliases": [str(i) for i in range(21)]}})
            ]})
        with self.assertRaisesRegex(ValueError, "description"):
            store.validate_payload({**self.base, "characters": [
                self.record(description="x" * 1501)
            ]})

    def test_existing_output_source_overwrite_and_symlinks_are_refused(self):
        with self.assertRaisesRegex(ValueError, "different from the source"):
            store.write_new(self.source, self.base, self.source)
        existing = self.root / "existing.json"
        existing.write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            store.write_new(existing, self.base)
        input_link, output_link = self.root / "input-link.json", self.root / "output-link.json"
        try:
            input_link.symlink_to(self.source)
            output_link.symlink_to(self.root / "other.json")
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            store.read_database(input_link)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            store.write_new(output_link, self.base)

    def test_resolve_uses_unicode_nfkc_and_never_fuzzy_matches(self):
        candidate = self.root / "candidate.json"
        store.add_character(self.source, candidate, json.dumps(self.record(), ensure_ascii=False))
        approved = self.root / "approved.json"
        store.set_status(candidate, approved, "character-naruto", "approved")
        self.assertEqual(store.resolve_name(approved, "ja", "Narut")["status"], "not_found")
        self.assertEqual(store.resolve_name(approved, "ja", "Ｎａｒｕｔｏ")["status"], "resolved")



    def test_missing_legacy_status_is_consistently_treated_as_candidate(self):
        record = self.record()
        record.pop("status")
        legacy = self.root / "legacy.json"
        store.write_new(legacy, {**self.base, "characters": [record]})
        resolved = store.resolve_name(legacy, "ja", "Naruto")
        self.assertEqual(resolved["status"], "review_required")
        updated = self.root / "legacy-updated.json"
        store.update_character(legacy, updated, "character-naruto",
                               json.dumps({**record, "description": "Updated without status."}, ensure_ascii=False))
        self.assertEqual(store.read_database(updated)["characters"][0]["status"], "candidate")

    def test_writer_refuses_serialized_database_over_reader_limit(self):
        previous = store.MAX_BYTES
        store.MAX_BYTES = 1
        try:
            with self.assertRaisesRegex(ValueError, "configured file-size limit"):
                store.write_new(self.root / "oversized.json", self.base)
        finally:
            store.MAX_BYTES = previous


    def test_character_store_rejects_duplicate_json_keys(self):
        duplicate_source = self.root / "duplicate-source.json"
        duplicate_source.write_text(
            '{"schema":"subtitlecraft.character-database.v1","schema":"other"}',
            encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            store.read_database(duplicate_source)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            store.add_character(self.source, self.root / "duplicate-record.json",
                                '{"id":"character-a","id":"character-b"}')


    def test_character_update_rejects_duplicate_json_keys(self):
        added = self.root / "added.json"
        store.add_character(self.source, added, json.dumps(self.record()))
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            store.update_character(
                added, self.root / "updated.json", "character-naruto",
                '{"id":"character-naruto","id":"other"}',
            )


    def test_character_and_alias_limits_can_be_disabled_from_cli(self):
        payload = json.loads(json.dumps(self.base))
        payload["characters"] = [
            self.record(id=f"character-{i:03d}")
            for i in range(301)
        ]
        source = self.root / "large-characters.json"
        source.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "at most 300"):
            store.validate_payload(payload)
        self.assertEqual(store.main(["validate", str(source), "--max-characters", "0"]), 0)
        self.assertEqual(store.main(["--no-safety-limits", "validate", str(source)]), 0)

        aliases = json.loads(json.dumps(self.base))
        record = self.record()
        record["names"]["ja"]["aliases"] = [f"alias-{i}" for i in range(21)]
        aliases["characters"] = [record]
        alias_source = self.root / "many-character-aliases.json"
        alias_source.write_text(json.dumps(aliases, ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "at most 20"):
            store.validate_payload(aliases)
        self.assertEqual(store.main(["validate", str(alias_source), "--max-aliases", "0"]), 0)

if __name__ == "__main__":
    unittest.main()
