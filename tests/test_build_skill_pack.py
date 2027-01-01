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
        self.assertIn("MODEL_COMPATIBILITY.md", report["files"])
        self.assertIn("LIMITS.md", report["files"])
        self.assertIn("skills/anime-subtitle/SKILL.md", report["files"])
        primary = (pack.ROOT / "skills/anime-subtitle/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Current implementation boundary", primary)
        self.assertIn("Truthful results", primary)
        self.assertIn("Obtain explicit consent", primary)
        self.assertIn("All 54 approved capabilities remain partial", primary)
        self.assertIn("zero-incremental-cost", primary)
        self.assertIn("Use only these routes", primary)
        self.assertNotIn("quote_tool", primary)
        self.assertNotIn("ElevenLabs", primary)
        self.assertIn("scripts/media_pipeline.py", report["script_sizes"])
        self.assertIn("scripts/media_analysis.py", report["script_sizes"])
        self.assertIn("scripts/media_event_detect.py", report["script_sizes"])
        self.assertIn("scripts/media_visual_review.py", report["script_sizes"])
        self.assertIn("scripts/media_diarize.py", report["script_sizes"])
        self.assertIn("scripts/media_emotion_detect.py", report["script_sizes"])
        self.assertIn("scripts/media_emotion_detect.py", report["script_sizes"])
        self.assertIn("scripts/media_source_separate.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_collision.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_style.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_glossary_store.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_character_store.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_preferences.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_engine_compare.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_delivery.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_project.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_job_report.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_batch.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_reprocess.py", report["script_sizes"])
        self.assertIn("scripts/media_enhance.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_edit.py", report["script_sizes"])
        self.assertIn("scripts/transcript_to_subtitle.py", report["script_sizes"])
        self.assertIn("scripts/subtitle_speaker_map.py", report["script_sizes"])
        self.assertEqual(len(report["script_sizes"]), 26)
        self.assertTrue(all(size < pack.MAX_SCRIPT_BYTES for size in report["script_sizes"].values()))
        self.assertTrue(all(value >= pack.MIN_SCRIPT_HEADROOM_BYTES
                            for value in report["script_headroom_bytes"].values()))
        self.assertGreaterEqual(
            report["script_headroom_bytes"]["scripts/media_pipeline.py"],
            pack.MEDIA_PIPELINE_HEADROOM_BYTES,
        )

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
                self.assertIn("MODEL_COMPATIBILITY.md", names)
                self.assertIn("LIMITS.md", names)
                self.assertIn("scripts/subtitle_qc.py", names)
                self.assertIn("scripts/agensi_runtime_probe.py", names)
                self.assertIn("scripts/media_pipeline.py", names)
                self.assertIn("scripts/media_analysis.py", names)
                self.assertIn("scripts/media_event_detect.py", names)
                self.assertIn("scripts/media_visual_review.py", names)
                self.assertIn("scripts/subtitle_collision.py", names)
                self.assertIn("scripts/subtitle_style.py", names)
                self.assertIn("scripts/subtitle_glossary_store.py", names)
                self.assertIn("scripts/subtitle_character_store.py", names)
                self.assertIn("scripts/subtitle_preferences.py", names)
                self.assertIn("scripts/subtitle_engine_compare.py", names)
                manifest = archive.read("MANIFEST.sha256").decode("utf-8")
                for path in ("scripts/subtitle_delivery.py", "scripts/subtitle_project.py",
                             "scripts/subtitle_job_report.py", "scripts/subtitle_batch.py",
                             "scripts/subtitle_reprocess.py", "scripts/media_enhance.py",
                             "scripts/subtitle_edit.py", "scripts/transcript_to_subtitle.py"):
                    self.assertIn(path, names)
                    self.assertIn(path, manifest)
                self.assertIn("scripts/media_pipeline.py", manifest)
                self.assertIn("scripts/media_event_detect.py", manifest)
                self.assertIn("scripts/media_visual_review.py", manifest)
                self.assertEqual(pack.verify_manifest(archive), len(names) - 1)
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



    def test_selected_files_reject_symlinked_source_components(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text("readme", encoding="utf-8")
            (root / "skills" / "demo").mkdir(parents=True)
            (root / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\ndescription: test\n---\n", encoding="utf-8")
            (root / "scripts").mkdir()
            for relative in pack.SCRIPT_PATHS:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if relative == "scripts/subtitle_localize.py":
                    continue
                target.write_text("# test\n", encoding="utf-8")
            linked = root / "scripts" / "subtitle_localize.py"
            linked.symlink_to(root / "scripts" / "subtitle_qc.py")
            with self.assertRaisesRegex(ValueError, "symbolic links"):
                pack.selected_files(root)

    def test_manifest_verifier_detects_tampered_zip_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "tampered.zip"
            with zipfile.ZipFile(output, "w") as archive:
                archive.writestr("payload.txt", "tampered")
                archive.writestr("MANIFEST.sha256", "0" * 64 + "  payload.txt\n")
            with zipfile.ZipFile(output) as archive:
                with self.assertRaisesRegex(ValueError, "SHA-256 verification failed"):
                    pack.verify_manifest(archive)

    def test_manifest_verifier_accepts_matching_hashes(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "valid.zip"
            payload = b"valid content"
            digest = hashlib.sha256(payload).hexdigest()
            with zipfile.ZipFile(output, "w") as archive:
                archive.writestr("payload.txt", payload)
                archive.writestr("MANIFEST.sha256", f"{digest}  payload.txt\n")
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(pack.verify_manifest(archive), 1)



    def test_safe_archive_name_accepts_portable_names_and_rejects_forbidden_names(self):
        for name in ("README.md", "skills/anime-subtitle/SKILL.md",
                     "references/Français 01.md", "folder_name/file-name.py"):
            with self.subTest(name=name):
                self.assertTrue(pack._safe_archive_name(name))
        for name in ("-bad.txt", "folder/-bad.txt", "bad;name.txt",
                     'bad"name.txt', "bad'name.txt", "bad|name.txt",
                     "bad<name>.txt", "bad?name.txt", "bad*name.txt",
                     "bad$name.txt", "bad$(name).txt", "bad${name}.txt",
                     "hidden\u200b.txt", "decomposed-e\u0301.txt", "bad\nname.txt",
                     "x" * 256 + ".txt", "é" * 128 + ".txt"):
            with self.subTest(name=name):
                self.assertFalse(pack._safe_archive_name(name))

    def test_build_rejects_symlink_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target, link = root / "target.zip", root / "link.zip"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic links unavailable")
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                pack.build_archive(link)
            self.assertFalse(target.exists())



    def test_manifest_verifier_rejects_nonportable_paths_and_symlinks(self):
        import hashlib
        unsafe = (
            r"..\evil.txt", r"C:\evil.txt", "/absolute.txt", "a//b.txt",
            "a/../b.txt", "a:stream.txt", "-leading-dash.txt", "bad;name.txt",
            'bad"name.txt', "bad'name.txt", "bad|name.txt", "bad<name>.txt",
            "bad?name.txt", "bad*name.txt", "bad$name.txt", "bad$(name).txt",
            "bad${name}.txt", "invisible\u200b.txt", "decomposed-e\u0301.txt",
            "control\nname.txt", "a" + "x" * 255, "é" * 128 + ".txt",
        )
        for index, name in enumerate(unsafe):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                output = Path(temp) / "unsafe.zip"
                payload = b"content"
                digest = hashlib.sha256(payload).hexdigest()
                with zipfile.ZipFile(output, "w") as archive:
                    archive.writestr(name, payload)
                    archive.writestr("MANIFEST.sha256", f"{digest}  {name}\n")
                with zipfile.ZipFile(output) as archive:
                    with self.assertRaisesRegex(ValueError, "Unsafe or duplicate manifest path"):
                        pack.verify_manifest(archive)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "symlink.zip"
            payload = b"target"
            digest = hashlib.sha256(payload).hexdigest()
            info = zipfile.ZipInfo("linked.txt")
            info.external_attr = (0o120777 << 16)
            with zipfile.ZipFile(output, "w") as archive:
                archive.writestr(info, payload)
                archive.writestr("MANIFEST.sha256", f"{digest}  linked.txt\n")
            with zipfile.ZipFile(output) as archive:
                with self.assertRaisesRegex(ValueError, "ZIP symlinks are forbidden"):
                    pack.verify_manifest(archive)

    def test_every_script_runs_alone_from_a_temporary_file(self):
        checks = pack.validate_standalone_scripts()
        self.assertEqual(set(checks), set(pack.SCRIPT_PATHS))
        self.assertTrue(all(item["exit_code"] == 0 for item in checks.values()))

    def test_root_readme_local_links_resolve_inside_package(self):
        import re
        report = pack.validate_sources()
        names = set(report["files"])
        readme = (pack.ROOT / "README.md").read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", readme):
            if "://" in target or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            if path:
                self.assertIn(path, names, f"README link target missing from package: {path}")


if __name__ == "__main__":
    unittest.main()
