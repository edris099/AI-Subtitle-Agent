from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from scripts import (
    media_analysis as analysis,
    subtitle_collision as collision,
    subtitle_engine_compare as engine_compare,
    subtitle_glossary as glossary,
    subtitle_qc as qc,
    subtitle_style as style,
)


SRT = (
    "1\n00:00:01,000 --> 00:00:02,000\nFirst line.\n\n"
    "2\n00:00:03,000 --> 00:00:04,000\nSecond line.\n"
)


def write(path: Path, value: str) -> Path:
    path.write_text(value, encoding="utf-8")
    return path


def test_qc_no_safety_limits_disables_only_local_parse_caps(tmp_path, monkeypatch):
    source = write(tmp_path / "two-cues.srt", SRT)
    monkeypatch.setattr(qc, "MAX_INPUT_BYTES", 1)
    monkeypatch.setattr(qc, "MAX_CUES", 1)
    assert qc.main(["--no-safety-limits", "audit", str(source)]) == 0
    assert qc.MAX_INPUT_BYTES == 1
    assert qc.MAX_CUES == 1


def test_collision_no_safety_limits_disables_input_and_active_cue_caps(tmp_path, monkeypatch):
    source = write(tmp_path / "two-cues.srt", SRT)
    monkeypatch.setattr(collision, "MAX_INPUT_BYTES", 1)
    monkeypatch.setattr(collision, "MAX_CUES", 1)
    monkeypatch.setattr(collision, "MAX_ACTIVE_CUES", 1)
    assert collision.main(["--no-safety-limits", "audit", str(source)]) == 0
    assert collision.MAX_INPUT_BYTES == 1
    assert collision.MAX_CUES == 1
    assert collision.MAX_ACTIVE_CUES == 1


def test_glossary_no_safety_limits_disables_input_and_cue_caps(tmp_path, monkeypatch):
    source = write(tmp_path / "source.srt", SRT)
    translated = write(tmp_path / "translated.srt", SRT)
    glossary_file = tmp_path / "glossary.json"
    glossary_file.write_text(json.dumps({
        "schema": "subtitlecraft.glossary.v1",
        "target_language": "English",
        "entries": [{"source": "First", "target": "First", "whole_word": True}],
    }), encoding="utf-8")
    monkeypatch.setattr(glossary, "MAX_INPUT_BYTES", 1)
    monkeypatch.setattr(glossary, "MAX_CUES", 1)
    assert glossary.main([
        "--no-safety-limits", str(source), str(translated),
        "--glossary", str(glossary_file), "--target-language", "English",
    ]) == 0
    assert glossary.MAX_INPUT_BYTES == 1
    assert glossary.MAX_CUES == 1


def test_style_no_safety_limits_disables_input_and_cue_caps(tmp_path, monkeypatch):
    vtt = write(
        tmp_path / "two-cues.vtt",
        "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nFirst.\n\n"
        "00:00:03.000 --> 00:00:04.000\nSecond.\n",
    )
    monkeypatch.setattr(style, "MAX_INPUT_BYTES", 1)
    monkeypatch.setattr(style, "MAX_CUES", 1)
    assert style.main(["--no-safety-limits", "inspect", str(vtt)]) == 0
    assert style.MAX_INPUT_BYTES == 1
    assert style.MAX_CUES == 1


def test_engine_compare_no_safety_limits_disables_all_local_caps(tmp_path, monkeypatch):
    first = write(tmp_path / "first.srt", SRT)
    second = write(tmp_path / "second.srt", SRT.replace("First line.", "Different."))
    output = tmp_path / "comparison.json"
    for name in (
        "MAX_INPUT_BYTES", "MAX_METADATA_BYTES", "MAX_CUES",
        "MAX_PAIR_CHECKS", "MAX_DETAILS", "MAX_REPORT_BYTES",
    ):
        monkeypatch.setattr(engine_compare, name, 1)
    assert engine_compare.main([
        "--no-safety-limits", str(first), str(second), "--out", str(output),
    ]) == 0
    assert output.is_file()
    assert engine_compare.MAX_INPUT_BYTES == 1
    assert engine_compare.MAX_METADATA_BYTES == 1
    assert engine_compare.MAX_CUES == 1
    assert engine_compare.MAX_PAIR_CHECKS == 1
    assert engine_compare.MAX_DETAILS == 1
    assert engine_compare.MAX_REPORT_BYTES == 1


def test_engine_compare_input_uses_runtime_global_limit(tmp_path, monkeypatch):
    source = tmp_path / "large-input.srt"
    size = engine_compare.MAX_INPUT_BYTES + 1
    with source.open("wb") as handle:
        handle.truncate(size)

    with pytest.raises(ValueError, match="configured size limit"):
        engine_compare.input_file(source)

    monkeypatch.setattr(engine_compare, "MAX_INPUT_BYTES", 0)
    selected, raw = engine_compare.input_file(source)
    assert selected == source
    assert len(raw) == size


def test_media_analysis_no_safety_limit_disables_explicit_command_cap(monkeypatch):
    monkeypatch.setattr(analysis, "MAX_OUTPUT_BYTES", 0)
    command = [
        sys.executable,
        "-c",
        "import sys; sys.stdout.write('x' * 25001); sys.stderr.write('y' * 25001)",
    ]
    result = analysis.run_command(command, timeout=10, output_limit=20_000)
    assert len(result.stdout) == 25_001
    assert len(result.stderr) == 25_001


def test_glossary_entry_alias_and_term_caps_can_be_disabled(tmp_path):
    source = write(tmp_path / "source.srt", "1\n00:00:01,000 --> 00:00:02,000\nTerm0000\n")
    translated = write(tmp_path / "translated.srt", "1\n00:00:01,000 --> 00:00:02,000\nTerm0000\n")
    entries = []
    for index in range(501):
        item = {
            "source": f"Term{index:04}",
            "target": f"Term{index:04}",
            "whole_word": True,
            "required": False,
        }
        if index == 0:
            item["aliases"] = [f"Alias{n:02}" for n in range(21)]
            item["target_aliases"] = [f"Alias{n:02}" for n in range(21)]
            item["source"] = "Term0000" + (" extended" * 20)
            item["target"] = item["source"]
        entries.append(item)
    glossary_file = tmp_path / "large-glossary.json"
    glossary_file.write_text(json.dumps({
        "schema": "subtitlecraft.glossary.v1",
        "target_language": "English",
        "entries": entries,
    }), encoding="utf-8")
    assert glossary.main([
        str(source), str(translated), "--glossary", str(glossary_file),
        "--target-language", "English",
    ]) == 2
    assert glossary.main([
        "--no-safety-limits", str(source), str(translated),
        "--glossary", str(glossary_file), "--target-language", "English",
    ]) == 0
    assert glossary.MAX_ENTRIES == 500
    assert glossary.MAX_ALIASES == 20
    assert glossary.MAX_TERM_CHARS == 200
