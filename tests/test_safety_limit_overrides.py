import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import subtitle_batch as batch
import subtitle_character_store as characters
import subtitle_collision as collision
import subtitle_engine_compare as compare
import subtitle_glossary as glossary
import subtitle_glossary_store as glossary_store
import subtitle_localize as localize
import subtitle_preferences as preferences
import subtitle_qc as qc
import subtitle_style as style


SRT = ("1\n00:00:01,000 --> 00:00:02,000\nHello\n\n"
       "2\n00:00:02,500 --> 00:00:03,500\nWorld\n")
VTT = ("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello\n\n"
       "00:00:02.500 --> 00:00:03.500\nWorld\n")


def quiet_main(function, args):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(args)


def test_localize_qc_collision_and_glossary_disable_caps(tmp_path, monkeypatch):
    source = tmp_path / "source.srt"
    translated = tmp_path / "translated.srt"
    source.write_text(SRT, encoding="utf-8")
    translated.write_text(SRT, encoding="utf-8")
    glossary_file = tmp_path / "glossary.json"
    glossary_file.write_text(json.dumps({
        "schema": "subtitlecraft.glossary.v1", "target_language": "Persian", "entries": []
    }), encoding="utf-8")

    monkeypatch.setattr(localize, 'MAX_INPUT_BYTES', 1)
    monkeypatch.setattr(localize, 'MAX_CUES', 1)
    assert quiet_main(localize.main, ["--no-safety-limits", "prepare", str(source),
                                      "--out", str(tmp_path / "batches.json")]) == 0

    monkeypatch.setattr(qc, 'MAX_INPUT_BYTES', 1)
    monkeypatch.setattr(qc, 'MAX_CUES', 1)
    assert quiet_main(qc.main, ["--no-safety-limits", "audit", str(source)]) == 0

    overlap = tmp_path / "overlap.srt"
    overlap.write_text("1\n00:00:01,000 --> 00:00:03,000\nOne\n\n"
                       "2\n00:00:02,000 --> 00:00:04,000\nTwo\n", encoding="utf-8")
    monkeypatch.setattr(collision, 'MAX_INPUT_BYTES', 1)
    monkeypatch.setattr(collision, 'MAX_CUES', 1)
    monkeypatch.setattr(collision, 'MAX_ACTIVE_CUES', 1)
    assert quiet_main(collision.main, ["--no-safety-limits", "audit", str(overlap)]) == 1

    monkeypatch.setattr(glossary, 'MAX_INPUT_BYTES', 1)
    monkeypatch.setattr(glossary, 'MAX_CUES', 1)
    assert quiet_main(glossary.main, ["--no-safety-limits", str(source), str(translated),
                                      "--glossary", str(glossary_file)]) == 0


def test_style_and_engine_compare_disable_caps(tmp_path, monkeypatch):
    vtt = tmp_path / "source.vtt"
    vtt.write_text(VTT, encoding="utf-8")
    monkeypatch.setattr(style, 'MAX_INPUT_BYTES', 1)
    monkeypatch.setattr(style, 'MAX_CUES', 1)
    assert quiet_main(style.main, ["--no-safety-limits", "inspect", str(vtt)]) == 0

    a, b, report = tmp_path / "a.srt", tmp_path / "b.srt", tmp_path / "comparison.json"
    a.write_text(SRT, encoding="utf-8")
    b.write_text(SRT, encoding="utf-8")
    monkeypatch.setattr(compare, 'MAX_INPUT_BYTES', 1)
    monkeypatch.setattr(compare, 'MAX_METADATA_BYTES', 1)
    monkeypatch.setattr(compare, 'MAX_CUES', 1)
    monkeypatch.setattr(compare, 'MAX_PAIR_CHECKS', 1)
    monkeypatch.setattr(compare, 'MAX_DETAILS', 1)
    monkeypatch.setattr(compare, 'MAX_REPORT_BYTES', 1)
    assert quiet_main(compare.main, ["--no-safety-limits", str(a), str(b), "--out", str(report)]) == 0
    assert json.loads(report.read_text(encoding="utf-8"))["safety_limits_disabled"] is True


def test_glossary_character_and_preference_stores_disable_caps(tmp_path, monkeypatch):
    glossary_path = tmp_path / "glossary.json"
    glossary_store.init_glossary(glossary_path, "demo-series", "Demo", "ja", "fa")
    monkeypatch.setattr(glossary_store, 'MAX_BYTES', 1)
    monkeypatch.setattr(glossary_store, 'MAX_ENTRIES', 1)
    monkeypatch.setattr(glossary_store, 'MAX_ALIASES', 1)
    assert quiet_main(glossary_store.main, ["--no-safety-limits", "validate", str(glossary_path)]) == 0

    character_path = tmp_path / "characters.json"
    characters.init_database(character_path, "demo-series", "Demo", "ja", "fa")
    monkeypatch.setattr(characters, 'MAX_BYTES', 1)
    monkeypatch.setattr(characters, 'MAX_CHARACTERS', 1)
    monkeypatch.setattr(characters, 'MAX_ALIASES', 1)
    monkeypatch.setattr(characters, 'MAX_LANGUAGES', 1)
    assert quiet_main(characters.main, ["--no-safety-limits", "validate", str(character_path)]) == 0

    profile = tmp_path / "preferences.json"
    preferences.write_new(profile, preferences.initial_profile())
    monkeypatch.setattr(preferences, 'MAX_BYTES', 1)
    monkeypatch.setattr(preferences, 'MAX_PROJECTS', 1)
    assert quiet_main(preferences.main, ["--no-safety-limits", "validate", str(profile)]) == 0


def test_batch_no_safety_limits_disables_manifest_file_and_diagnostic_caps(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, 'MAX_MANIFEST_BYTES', 1)
    monkeypatch.setattr(batch, 'MAX_FILES', 1)
    monkeypatch.setattr(batch, 'MAX_DIAGNOSTIC_BYTES', 1)

    def fake_run(args):
        assert batch.MAX_MANIFEST_BYTES == 0
        assert batch.MAX_FILES == 0
        assert batch.MAX_DIAGNOSTIC_BYTES == 0
        assert args.no_safety_limits is True
        return {"status": "success"}

    monkeypatch.setattr(batch, "run_batch", fake_run)
    args = ["--no-safety-limits", "batch", "--input", str(tmp_path / "input.srt"),
            "--manifest", str(tmp_path / "manifest.json"), "--pipeline-script", str(tmp_path / "pipeline.py"),
            "--model-dir", str(tmp_path / "model"), "--output-dir", str(tmp_path / "output")]
    assert quiet_main(batch.main, args) == 0


def test_no_safety_limits_does_not_disable_path_and_overwrite_guards(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text(SRT, encoding="utf-8")
    existing = tmp_path / "existing.srt"
    existing.write_text("keep", encoding="utf-8")
    assert quiet_main(qc.main, ["--no-safety-limits", "convert", str(source),
                                "--to", "srt", "--out", str(existing)]) == 2
    assert existing.read_text(encoding="utf-8") == "keep"
    symlink = tmp_path / "source-link.srt"
    symlink.symlink_to(source)
    assert quiet_main(qc.main, ["--no-safety-limits", "audit", str(symlink)]) == 2
