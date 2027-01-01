import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import subtitle_preferences as prefs  # noqa: E402


class PreferenceProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.profile = self.root / "preferences.json"
        prefs.write_new(self.profile, prefs.initial_profile())

    def tearDown(self):
        self.temp.cleanup()

    def test_defaults_and_project_overrides_resolve_with_project_precedence(self):
        one = prefs.set_preference(self.profile, self.root / "defaults.json", "tone", "formal")
        two = prefs.set_preference(self.root / one["output"], self.root / "project.json", "tone", "casual", "episode-01")
        data = prefs.load_profile(self.root / two["output"])
        self.assertEqual(prefs.resolve_profile(data, "episode-01")["tone"], "casual")
        self.assertEqual(prefs.resolve_profile(data)["tone"], "formal")
        self.assertEqual(prefs.resolve_profile(data)["max_cpl"], 42)
        self.assertEqual(data["revision"], 3)

    def test_language_style_and_numeric_preferences_validate(self):
        one = prefs.set_preference(self.profile, self.root / "one.json", "target_language", "Persian")
        two = prefs.set_preference(self.root / one["output"], self.root / "two.json", "style_profile", "compact")
        three = prefs.set_preference(self.root / two["output"], self.root / "three.json", "max_cps", 17.5)
        values = prefs.resolve_profile(prefs.load_profile(self.root / three["output"]))
        self.assertEqual(values["target_language"], "Persian")
        self.assertEqual(values["style_profile"], "compact")
        self.assertEqual(values["max_cps"], 17.5)

    def test_invalid_values_and_unknown_keys_are_rejected(self):
        for key, value in (("tone", "angry"), ("tone", []), ("max_cpl", True),
                           ("max_lines", 4), ("max_cps", float("nan")), ("max_cps", "17"), ("unknown", "x")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                prefs.set_preference(self.profile, self.root / "bad.json", key, value)

    def test_project_ids_are_validated(self):
        with self.assertRaisesRegex(ValueError, "Project ID"):
            prefs.set_preference(self.profile, self.root / "bad.json", "tone", "casual", "../episode")

    def test_reset_project_and_reset_all_are_versioned(self):
        one = prefs.set_preference(self.profile, self.root / "one.json", "tone", "casual", "ep-1")
        two = prefs.set_preference(self.root / one["output"], self.root / "two.json", "tone", "formal", "ep-2")
        three = prefs.reset_profile(self.root / two["output"], self.root / "three.json", "ep-1")
        data = prefs.load_profile(self.root / three["output"])
        self.assertNotIn("ep-1", data["projects"])
        self.assertIn("ep-2", data["projects"])
        self.assertEqual(data["revision"], 4)
        four = prefs.reset_profile(self.root / three["output"], self.root / "four.json")
        reset = prefs.load_profile(self.root / four["output"])
        self.assertEqual(reset["defaults"], prefs.initial_profile()["defaults"])
        self.assertEqual(reset["projects"], {})
        self.assertEqual(reset["revision"], 5)

    def test_no_overwrite_input_alias_or_symlink(self):
        with self.assertRaisesRegex(ValueError, "different file"):
            prefs.set_preference(self.profile, self.profile, "tone", "formal")
        with self.assertRaises(FileExistsError):
            prefs.write_new(self.profile, prefs.initial_profile())
        link = self.root / "linked.json"
        try:
            link.symlink_to(self.profile)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            prefs.load_profile(link)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            prefs.write_new(link, prefs.initial_profile())

    def test_cli_init_set_resolve_validate_and_reset(self):
        first = self.root / "cli.json"
        self.assertEqual(prefs.main(["init", "--out", str(first)]), 0)
        second = self.root / "cli-next.json"
        self.assertEqual(prefs.main(["set", str(first), "--key", "tone", "--value-json", '"casual"', "--out", str(second)]), 0)
        self.assertEqual(prefs.main(["validate", str(second)]), 0)
        self.assertEqual(prefs.main(["resolve", str(second)]), 0)
        third = self.root / "cli-reset.json"
        self.assertEqual(prefs.main(["reset", str(second), "--out", str(third)]), 0)
        reset = prefs.load_profile(third)
        self.assertEqual(reset["defaults"], prefs.initial_profile()["defaults"])
        self.assertEqual(reset["projects"], {})
        self.assertEqual(reset["revision"], 3)

    def test_profile_loader_rejects_duplicate_json_keys(self):
        duplicate = self.root / "duplicate.json"
        duplicate.write_text('{"schema":"subtitlecraft.preferences.v1","schema":"other"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            prefs.load_profile(duplicate)

    def test_profile_validation_rejects_malformed_schema_and_project_overflow(self):
        broken = self.root / "broken.json"
        broken.write_text(json.dumps({"schema": prefs.SCHEMA, "version": 1, "revision": 1, "defaults": {}, "projects": {}}))
        with self.assertRaisesRegex(ValueError, "unknown keys or omit"):
            prefs.load_profile(broken)
        oversized = prefs.initial_profile()
        oversized["projects"] = {f"project-{i}": {"tone": "formal"} for i in range(501)}
        with self.assertRaisesRegex(ValueError, "500 entries"):
            prefs.validate_profile(oversized)


    def test_cli_set_rejects_duplicate_value_json_keys(self):
        output = self.root / "duplicate-cli.json"
        result = prefs.main([
            "set", str(self.profile), "--key", "tone",
            "--value-json", '{"tone":"formal","tone":"casual"}',
            "--out", str(output),
        ])
        self.assertEqual(result, 2)
        self.assertFalse(output.exists())


    def test_project_count_and_file_size_limits_can_be_disabled_from_cli(self):
        data = prefs.initial_profile()
        data["projects"] = {f"project-{i}": {"tone": "formal"} for i in range(501)}
        large = self.root / "many-projects.json"
        large.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(prefs.main(["validate", str(large), "--max-projects", "0"]), 0)
        self.assertEqual(prefs.main(["--no-safety-limits", "validate", str(large)]), 0)

        self.assertEqual(prefs.main(["validate", str(self.profile), "--max-file-bytes", "0"]), 0)
        self.assertEqual(prefs.main(["validate", str(self.profile), "--max-file-bytes", "1"]), 2)

if __name__ == "__main__":
    unittest.main()
