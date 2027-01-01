import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "subtitle_speaker_map.py"
spec = importlib.util.spec_from_file_location("subtitle_speaker_map", PATH)
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)


def character_database(path, status="approved"):
    payload = {
        "schema": sm.CHARACTER_SCHEMA,
        "version": 1,
        "series": {"id": "demo-series", "name": "Demo", "source_language": "ja", "target_language": "fa"},
        "characters": [{
            "id": "character-a", "status": status,
            "names": {"ja": {"canonical": "A", "aliases": []},
                      "fa": {"canonical": "الف", "aliases": []}},
        }],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def make_map(path):
    sm.init_map(type("Args", (), {
        "out": str(path), "recording_id": "episode-01", "series_name": "Demo",
        "source_language": "ja", "target_language": "fa",
        "max_file_bytes": sm.MAX_FILE_BYTES,
    })())
    return path


def add_args(source, output, characters, mapping_id="voice-one", speaker_id="speaker-1"):
    return type("Args", (), {
        "input": str(source), "out": str(output), "mapping_id": mapping_id,
        "speaker_id": speaker_id, "character_id": "character-a",
        "characters": str(characters), "evidence": ["cue:12@00:01:20.400", "frame:00:01:20.500"],
        "provider": "FishAudio", "confidence": 0.72,
        "notes": "Voice timbre and scene evidence; requires human confirmation.",
        "max_file_bytes": sm.MAX_FILE_BYTES,
    })()


def test_add_mapping_starts_as_candidate_and_resolve_excludes_it(tmp_path, capsys):
    source = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json")
    sm.add_mapping(add_args(source, tmp_path / "candidate.json", chars))
    capsys.readouterr()
    candidate = json.loads((tmp_path / "candidate.json").read_text(encoding="utf-8"))
    assert candidate["revision"] == 2
    assert candidate["mappings"][0]["status"] == "candidate"
    sm.resolve_mapping(type("Args", (), {
        "input": str(tmp_path / "candidate.json"), "speaker_id": "speaker-1",
        "characters": str(chars), "max_file_bytes": sm.MAX_FILE_BYTES,
    })())
    result = json.loads(capsys.readouterr().out)
    assert result["mapping"] is None


def test_approval_requires_current_approved_character_and_resolves(tmp_path, capsys):
    source = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json")
    candidate = tmp_path / "candidate.json"
    sm.add_mapping(add_args(source, candidate, chars))
    review = type("Args", (), {
        "input": str(candidate), "out": str(tmp_path / "approved.json"),
        "mapping_id": "voice-one", "status": "approved",
        "characters": str(chars), "max_file_bytes": sm.MAX_FILE_BYTES,
    })()
    sm.review_mapping(review)
    capsys.readouterr()
    approved = tmp_path / "approved.json"
    sm.resolve_mapping(type("Args", (), {
        "input": str(approved), "speaker_id": "speaker-1",
        "characters": str(chars), "max_file_bytes": sm.MAX_FILE_BYTES,
    })())
    result = json.loads(capsys.readouterr().out)
    assert result["mapping"]["character_id"] == "character-a"
    assert result["mapping"]["status"] == "approved"


def test_add_rejects_unapproved_character(tmp_path):
    source = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json", "candidate")
    with pytest.raises(sm.MapError, match="approved character"):
        sm.add_mapping(add_args(source, tmp_path / "candidate.json", chars))


def test_one_approved_mapping_per_speaker_and_recording(tmp_path):
    source = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json")
    first = tmp_path / "first.json"
    sm.add_mapping(add_args(source, first, chars))
    approved = tmp_path / "approved.json"
    sm.review_mapping(type("Args", (), {
        "input": str(first), "out": str(approved), "mapping_id": "voice-one",
        "status": "approved", "characters": str(chars), "max_file_bytes": sm.MAX_FILE_BYTES,
    })())
    with pytest.raises(sm.MapError, match="already has an approved"):
        sm.add_mapping(add_args(approved, tmp_path / "second.json", chars,
                                mapping_id="voice-two", speaker_id="speaker-1"))


def test_mapping_rejects_absolute_paths_in_evidence(tmp_path):
    source = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json")
    args = add_args(source, tmp_path / "candidate.json", chars)
    args.evidence = [str(tmp_path / "private-media.mp4")]
    with pytest.raises(sm.MapError, match="not local file paths"):
        sm.add_mapping(args)


def test_mapping_store_rejects_duplicate_json_keys(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text('{"schema":"subtitlecraft.speaker-map.v1","schema":"other"}', encoding="utf-8")
    with pytest.raises(sm.MapError, match="Duplicate JSON key"):
        sm.read_payload(str(path))


def test_mapping_file_limit_can_be_disabled(tmp_path):
    path = make_map(tmp_path / "map.json")
    with pytest.raises(sm.MapError, match="configured"):
        sm.read_payload(str(path), 1)
    assert sm.read_payload(str(path), 0)["recording_id"] == "episode-01"


def test_speaker_map_uses_private_posix_permissions(tmp_path):
    import os
    if os.name != "posix":
        pytest.skip("POSIX mode assertion")
    output = make_map(tmp_path / "private.json")
    assert output.stat().st_mode & 0o077 == 0


def test_speaker_map_approval_requires_character_database(tmp_path):
    source = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json")
    candidate = tmp_path / "candidate.json"
    sm.add_mapping(add_args(source, candidate, chars))
    args = type("Args", (), {"input": str(candidate), "out": str(tmp_path / "approved.json"),
        "mapping_id": "voice-one", "status": "approved", "characters": None,
        "max_file_bytes": sm.MAX_FILE_BYTES})()
    with pytest.raises(sm.MapError, match="requires the current A24"):
        sm.review_mapping(args)


def test_speaker_character_database_limits_are_configurable(tmp_path):
    path = make_map(tmp_path / "map.json")
    chars = character_database(tmp_path / "characters.json")
    payload = json.loads(chars.read_text(encoding="utf-8"))
    payload["characters"].append({
        "id": "character-b", "status": "approved",
        "names": {"ja": {"canonical": "B", "aliases": []},
                  "fa": {"canonical": "ب", "aliases": []}},
    })
    chars.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(sm.MapError, match="configured"):
        sm.approved_character_ids(str(chars), max_file_bytes=1, max_characters=0)
    with pytest.raises(sm.MapError, match="character list"):
        sm.approved_character_ids(str(chars), max_file_bytes=0, max_characters=1)
    assert sm.approved_character_ids(str(chars), max_file_bytes=0, max_characters=0) == {
        "character-a", "character-b"
    }
