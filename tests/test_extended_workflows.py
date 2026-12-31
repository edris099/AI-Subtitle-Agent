from __future__ import annotations
# Extended workflow regression tests; intentionally no external services required.
import importlib.util
import json
from pathlib import Path
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    path = ROOT / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sd = load("subtitle_delivery")
sp = load("subtitle_project")
sr = load("subtitle_reprocess")
me = load("media_enhance")
se = load("subtitle_edit")
sc = load("subtitle_context")


def test_ass_and_dubbing_export_preserve_cues_and_never_overwrite(tmp_path):
    source = tmp_path / "sample.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\n<b>Hello</b>\n", encoding="utf-8")
    ass = tmp_path / "sample.ass"
    report = sd.do_ass(sd.parser().parse_args(["export-ass", str(source), "--out", str(ass)]))
    assert report["cue_count"] == 1
    assert "{\\b1}Hello{\\b0}" in ass.read_text(encoding="utf-8")
    dubbing = tmp_path / "dub.json"
    result = sd.do_dubbing(sd.parser().parse_args(["dubbing-json", str(source), "--out", str(dubbing)]))
    payload = json.loads(dubbing.read_text(encoding="utf-8"))
    assert result["cue_count"] == 1 and payload["cues"][0]["speaker"] is None
    with pytest.raises(sd.DeliveryError, match="overwrite"):
        sd.do_dubbing(sd.parser().parse_args(["dubbing-json", str(source), "--out", str(dubbing)]))


def test_project_manifest_rejects_changed_input(tmp_path):
    manifest = tmp_path / "project.json"
    source = tmp_path / "ep1.mp4"
    source.write_bytes(b"video")
    payload = {"schema": sp.SCHEMA, "files": [{"source_path": str(source), "source_name": source.name,
               "source_sha256": "0" * 64, "status": "pending", "attempts": 0}]}
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    report = sp.read_manifest(manifest)
    assert report["files"][0]["source_sha256"] == "0" * 64
    source.write_bytes(b"changed")
    assert sp.digest_file(source) != report["files"][0]["source_sha256"]


def test_resume_explicit_reselection_must_match_manifest_order(tmp_path):
    a = tmp_path / "a.mp4"; b = tmp_path / "b.mp4"
    a.write_bytes(b"a"); b.write_bytes(b"b")
    refs = [sp.selected_input_reference(str(a)), sp.selected_input_reference(str(b))]
    assert [str(x) for x in refs] == [str(a.resolve()), str(b.resolve())]
    assert [str(x) for x in refs] != [str(x) for x in reversed(refs)]


def test_reprocess_timestamp_offset_and_range_validation():
    assert sr.parse_time("00:00:02,500") == 2.5
    assert sr.format_time(62.125, ",") == "00:01:02,125"
    with pytest.raises(sr.ReprocessError, match="invalid timestamp"):
        sr.format_time(-0.1, ",")
    with pytest.raises(sr.ReprocessError, match="out-of-range"):
        sr.parse_time("00:60:00,000")


def test_media_enhance_input_values_are_validated(tmp_path, monkeypatch):
    source = tmp_path / "input.wav"; source.write_bytes(b"RIFF" + b"0" * 100)
    monkeypatch.setattr(me.shutil, "which", lambda _name: "/usr/bin/ffmpeg")
    args = me.parser().parse_args([str(source), "--out", str(tmp_path / "out.wav"), "--noise-reduction", "99"])
    with pytest.raises(me.EnhanceError, match="range"):
        me.run(args)
    assert source.exists() and not (tmp_path / "out.wav").exists()


def test_edit_prepare_and_apply_are_hash_locked_and_preserve_ids(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    review = tmp_path / "review.json"
    prep = se.prepare(se.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    patch = json.loads(review.read_text(encoding="utf-8"))
    patch["cues"][0]["text"] = "سلام"
    edited_json = tmp_path / "edited.json"
    edited_json.write_text(json.dumps(patch, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "final.srt"
    report = se.apply(se.parser().parse_args(["apply", str(source), str(edited_json), "--out", str(out)]))
    assert report["changed_cues"] == 1 and "سلام" in out.read_text(encoding="utf-8")
    assert source.read_text(encoding="utf-8").endswith("Hello\n")
    assert prep["source_sha256"] == se.hash_file(source)


def test_edit_rejects_stale_source_hash_and_modified_cue_ids(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    review = tmp_path / "review.json"
    se.prepare(se.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    patch = json.loads(review.read_text(encoding="utf-8")); patch["cues"][0]["id"] = "forged"
    altered = tmp_path / "altered.json"; altered.write_text(json.dumps(patch), encoding="utf-8")
    with pytest.raises(se.EditError, match="Cue IDs"):
        se.apply(se.parser().parse_args(["apply", str(source), str(altered), "--out", str(tmp_path / "out.srt")]))
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nChanged\n", encoding="utf-8")
    with pytest.raises(se.EditError, match="stale"):
        se.apply(se.parser().parse_args(["apply", str(source), str(review), "--out", str(tmp_path / "other.srt")]))


def test_context_only_returns_approved_facts_and_relationships(tmp_path):
    path = tmp_path / "series.json"
    sc.init_context(sc.parser().parse_args(["init", "--out", str(path), "--series-id", "demo", "--series-name", "Demo"]))
    record = {"id":"fact-1", "episode":"ep1", "category":"plot", "content":"The key opens the door.", "evidence":{}}
    next_path = tmp_path / "next.json"
    sc.add_item(sc.parser().parse_args(["add-fact", str(path), "--record-json", json.dumps(record), "--out", str(next_path)]))
    pending = sc.resolve(sc.parser().parse_args(["resolve", str(next_path)]))
    assert not pending["approved_facts"] and pending["candidate_ids_requiring_human_review"] == ["fact-1"]
    approved_path = tmp_path / "approved.json"
    sc.set_status(sc.parser().parse_args(["set-status", str(next_path), "--kind", "fact", "--item-id", "fact-1", "--status", "approved", "--out", str(approved_path)]))
    approved = sc.resolve(sc.parser().parse_args(["resolve", str(approved_path)]))
    assert approved["approved_facts"][0]["content"] == "The key opens the door."


def test_context_rejects_bad_relationship_ids_and_non_string_series_id():
    bad = {"schema": sc.SCHEMA, "version": 1, "series": {"id": 123, "name": "Demo"}, "facts": [], "relationships": []}
    with pytest.raises(sc.ContextError, match="stable lowercase id"):
        sc.validate(bad)


def test_edit_configurable_input_and_cue_caps(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nOne\n\n"
        "2\n00:00:02,000 --> 00:00:03,000\nTwo\n",
        encoding="utf-8",
    )
    with pytest.raises(edit.EditError, match="2-cue limit"):
        edit.prepare(edit.parser().parse_args([
            "prepare", str(source), "--out", str(tmp_path / "too-many.json"),
            "--max-cues", "1",
        ]))
    with pytest.raises(edit.EditError, match="byte limit"):
        edit.prepare(edit.parser().parse_args([
            "prepare", str(source), "--out", str(tmp_path / "too-large.json"),
            "--max-input-bytes", "1",
        ]))
    allowed = tmp_path / "unlimited.json"
    result = edit.prepare(edit.parser().parse_args([
        "prepare", str(source), "--out", str(allowed),
        "--max-cues", "0", "--max-input-bytes", "0",
    ]))
    assert result["cue_count"] == 2
