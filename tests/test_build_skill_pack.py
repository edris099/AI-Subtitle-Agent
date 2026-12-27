import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TOOLS = Path(__file__).parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import build_skill_pack as pack  # noqa: E402


class PackageBuilderTests(unittest.TestCase):
    def test_all_skill_frontmatter_has_required_fields(self):
        report = pack.validate_sources()
        self.assertEqual(report["skill_count"], 6)
        self.assertIn("skills/anime-subtitle/SKILL.md", report["files"])
        primary = (pack.ROOT / "skills/anime-subtitle/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Current implementation boundary", primary)
        self.assertIn("implemented locally, not Agensi-verified", primary)
        self.assertIn("Do not upload media", primary)
        self.assertIn("scripts/media_pipeline.py", report["script_sizes"])
        self.assertIn("scripts/media_analysis.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_collision.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_style.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_glossary_store.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_character_store.py", report["script_sizes"])
        self.assertEqual(len(report["script_sizes"]), 10)
        self.assertTrue(all(size < pack.MAX_SCRIPT_BYTES for size in report["script_sizes"].values()))

    def test_frontmatter_rejects_missing_description(self):
        with self.assertRaisesRegex(ValueError, "description"):
            pack.parse_frontmatter("---\nname: Example\n---\nBody", "SKILL.md")

    def test_frontmatter_rejects_missing_delimiter(self):
        with self.assertRaisesRegex(ValueError, "closing"):
            pack.parse_frontmatter("---\nname: Example\ndescription: Desc\nBody", "SKILL.md")

    def test_archive_has_only_selected_files_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "skill.zip"
            report = pack.build_archive(output)
            self.assertEqual(report["skill_count"], 6)
            self.assertEqual(report["zip_integrity"], "passed")
            with zipfile.ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())
                names = set(archive.namelist())
                self.assertIn("MANIFEST.sha256", names)
                self.assertIn("scripts/subtitle_qc.py", names)
                self.assertIn("scripts/agensi_runtime_probe.py", names)
                self.assertIn("scripts/media_pipeline.py", names)
                self.assertIn("scripts/media_analysis.py", names)
                self.assertIn("scripts/subtitle_collision.py", names)
                self.assertIn("scripts/subtitle_style.py", names)
                self.assertIn("scripts/subtitle_glossary_store.py", names)
                self.assertIn("scripts/subtitle_character_store.py", names)
                self.assertIn("skills/agensi-runtime-probe/SKILL.md", names)
                self.assertIn("skills/anime-subtitle/SKILL.md", names)
                self.assertIn("skills/subtitle-localization/SKILL.md", names)
                self.assertNotIn("tests/test_subtitle_qc.py", names)
                self.assertNotIn("SECURITY.md", names)

    def test_build_replaces_existing_archive_atomically(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "skill.zip"
            output.write_bytes(b"old data")
            report = pack.build_archive(output)
            self.assertGreater(report["archive_bytes"], 0)
            with zipfile.ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())


if __name__ == "__main__":
    unittest.main()
