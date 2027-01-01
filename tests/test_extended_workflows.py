from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import pytest


ROOT = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


batch = load("subtitle_batch")
reprocess = load("subtitle_reprocess")
enhance = load("media_enhance")
edit = load("subtitle_edit")
localize = load("subtitle_localize")


def batch_args(action, inputs, manifest, pipeline, model, output):
    argv = [action]
    for item in inputs:
        argv.extend(["--input", str(item)])
    argv.extend([
        "--manifest", str(manifest),
        "--pipeline-script", str(pipeline),
        "--model-dir", str(model),
        "--output-dir", str(output),
    ])
    return batch.parser().parse_args(argv)


def test_batch_checkpoints_success_and_resume_requires_exact_reselection(tmp_path, monkeypatch):
    source_a = tmp_path / "a.mp4"
    source_b = tmp_path / "b.mp4"
    source_a.write_bytes(b"selected episode A")
    source_b.write_bytes(b"selected episode B")
    pipeline = tmp_path / "media_pipeline.py"
    pipeline.write_text("# selected script\n", encoding="utf-8")
    model = tmp_path / "model"
    model.mkdir()
    output = tmp_path / "output"
    output.mkdir()
    manifest = tmp_path / "batch.json"
    calls = []

    def successful_run(command, timeout, max_diagnostic_bytes=2_000_000):
        calls.append((command, timeout))
        return 0, {"status": "success", "output": {"cue_count": 1}}, ""

    monkeypatch.setattr(batch, "run_pipeline", successful_run)
    args = batch_args("batch", [source_a, source_b], manifest, pipeline, model, output)
    result = batch.run_batch(args)
    assert result["status"] == "success"
    assert result["counts"]["success"] == 2
    assert len(calls) == 2
    payload = batch.read_manifest(manifest)
    assert payload["revision"] >= 4
    assert all(item["status"] == "success" for item in payload["files"])
    assert payload["files"][0]["source_sha256"] == hashlib.sha256(source_a.read_bytes()).hexdigest()

    wrong_order = batch_args("resume", [source_b, source_a], manifest, pipeline, model, output)
    with pytest.raises(batch.ProjectError, match="original order"):
        batch.run_batch(wrong_order)

    resumed = batch_args("resume", [source_a, source_b], manifest, pipeline, model, output)
    resumed_result = batch.run_batch(resumed)
    assert resumed_result["status"] == "success"
    assert resumed_result["processed_this_run"] == 0
    assert len(calls) == 2


def test_batch_resume_skips_changed_source_without_running_pipeline(tmp_path, monkeypatch):
    source = tmp_path / "episode.mp4"
    source.write_bytes(b"original")
    pipeline = tmp_path / "pipeline.py"
    pipeline.write_text("# test\n", encoding="utf-8")
    model = tmp_path / "model"
    model.mkdir()
    output = tmp_path / "output"
    output.mkdir()
    manifest = tmp_path / "batch.json"
    monkeypatch.setattr(batch, "run_pipeline", lambda *_: (0, {"status": "success"}, ""))
    batch.run_batch(batch_args("batch", [source], manifest, pipeline, model, output))
    source.write_bytes(b"changed")
    def unexpected(*_):
        raise AssertionError("Changed source must not be transcribed")
    monkeypatch.setattr(batch, "run_pipeline", unexpected)
    result = batch.run_batch(batch_args("resume", [source], manifest, pipeline, model, output))
    assert result["status"] == "failed"
    assert result["counts"]["stale_input"] == 1


def test_batch_can_disable_default_duration_and_chunk_caps_explicitly():
    args = batch.parser().parse_args([
        "batch", "--input", "episode.mp4", "--manifest", "manifest.json",
        "--pipeline-script", "pipeline.py", "--model-dir", "model",
        "--output-dir", "out", "--max-duration", "0", "--max-chunks", "0",
        "--device", "auto", "--cpu-threads", "0",
    ])
    assert args.max_duration == 0
    assert args.max_chunks == 0
    assert args.device == "auto"
    assert args.cpu_threads == 0


def test_reprocess_time_helpers_preserve_source_timeline():
    assert reprocess.parse_time("00:00:02.500") == 2.5
    assert reprocess.format_time(62.125, ",") == "00:01:02,125"
    with pytest.raises(reprocess.ReprocessError, match="invalid timestamp"):
        reprocess.format_time(-0.1, ",")
    with pytest.raises(reprocess.ReprocessError, match="out-of-range"):
        reprocess.parse_time("00:60:00,000")


def test_reprocess_rejects_invalid_ranges_and_negative_audio_stream(tmp_path):
    source = tmp_path / "input.mp4"
    source.write_bytes(b"selected media")
    pipeline = tmp_path / "pipeline.py"
    pipeline.write_text("# selected script\n", encoding="utf-8")
    model = tmp_path / "model"
    model.mkdir()
    output = tmp_path / "out"
    output.mkdir()
    parser = reprocess.parser()
    args = parser.parse_args([
        str(source), "--start", "15", "--end", "10",
        "--pipeline-script", str(pipeline), "--model-dir", str(model),
        "--output-dir", str(output),
    ])
    with pytest.raises(reprocess.ReprocessError, match="finite bounds"):
        reprocess.run(args)
    args.start, args.end, args.audio_stream = 1, 2, -1
    with pytest.raises(reprocess.ReprocessError, match="non-negative"):
        reprocess.run(args)


def test_media_enhance_validates_parameters_before_launch(tmp_path, monkeypatch):
    source = tmp_path / "input.wav"
    source.write_bytes(b"RIFF" + b"0" * 100)
    monkeypatch.setattr(enhance.shutil, "which", lambda _name: "/usr/bin/ffmpeg")
    args = enhance.parser().parse_args([
        str(source), "--out", str(tmp_path / "clean.wav"),
        "--noise-reduction", "99",
    ])
    with pytest.raises(enhance.EnhanceError, match="range"):
        enhance.run(args)
    assert source.exists()
    assert not (tmp_path / "clean.wav").exists()


def test_media_enhance_timeout_zero_disables_outer_timeout():
    args = enhance.parser().parse_args(["input.wav", "--out", "clean.wav", "--timeout", "0"])
    assert args.timeout == 0


def test_edit_prepare_apply_hash_lock_and_source_preservation(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    review = tmp_path / "review.json"
    prepared = edit.prepare(edit.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    patch = json.loads(review.read_text(encoding="utf-8"))
    patch["cues"][0]["text"] = "سلام"
    edited = tmp_path / "edited.json"
    edited.write_text(json.dumps(patch, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / "final.srt"
    report = edit.apply(edit.parser().parse_args([
        "apply", str(source), str(edited), "--out", str(output)
    ]))
    assert report["changed_cues"] == 1
    assert "سلام" in output.read_text(encoding="utf-8")
    assert source.read_text(encoding="utf-8").endswith("Hello\n")
    assert prepared["source_sha256"] == edit.hash_file(source)


def test_edit_rejects_modified_ids_and_stale_sources(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    review = tmp_path / "review.json"
    edit.prepare(edit.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    patch = json.loads(review.read_text(encoding="utf-8"))
    patch["cues"][0]["id"] = "tampered"
    edited = tmp_path / "tampered.json"
    edited.write_text(json.dumps(patch), encoding="utf-8")
    with pytest.raises(edit.EditError, match="Cue IDs"):
        edit.apply(edit.parser().parse_args([
            "apply", str(source), str(edited), "--out", str(tmp_path / "bad.srt")
        ]))
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nChanged\n", encoding="utf-8")
    with pytest.raises(edit.EditError, match="stale"):
        edit.apply(edit.parser().parse_args([
            "apply", str(source), str(review), "--out", str(tmp_path / "stale.srt")
        ]))


def test_edit_preserves_webvtt_header_metadata_and_identifiers(tmp_path):
    source = tmp_path / "source.vtt"
    source.write_text(
        "WEBVTT\n\nNOTE preserve this note\n\ncue-1\n00:00.500 --> 00:01.500 align:start\nHello\n",
        encoding="utf-8",
    )
    review = tmp_path / "review.json"
    edit.prepare(edit.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    output = tmp_path / "result.vtt"
    edit.apply(edit.parser().parse_args(["apply", str(source), str(review), "--out", str(output)]))
    rendered = output.read_text(encoding="utf-8")
    assert "NOTE preserve this note" in rendered
    assert "cue-1" in rendered
    assert "align:start" in rendered


def test_edit_accepts_webvtt_cue_ids_starting_with_reserved_words(tmp_path):
    source = tmp_path / "reserved-ids.vtt"
    source.write_text(
        "WEBVTT\n\nNOTEBOOK\n00:00.000 --> 00:01.000\nOne\n\n"
        "STYLEGUIDE\n00:01.000 --> 00:02.000\nTwo\n\n"
        "REGION_NAME\n00:02.000 --> 00:03.000\nThree\n",
        encoding="utf-8",
    )
    _, _, cues = edit.parse_document(source, 0, 0)
    assert [cue["text"] for cue in cues] == ["One", "Two", "Three"]


def test_edit_rejects_blank_lines_in_edited_cue_text(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    review = tmp_path / "review.json"
    edit.prepare(edit.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    patch = json.loads(review.read_text(encoding="utf-8"))
    patch["cues"][0]["text"] = "First line\n\nThird line"
    patch_file = tmp_path / "edited.json"
    patch_file.write_text(json.dumps(patch), encoding="utf-8")
    output = tmp_path / "bad.srt"
    with pytest.raises(edit.EditError, match="blank lines"):
        edit.apply(edit.parser().parse_args(["apply", str(source), str(patch_file), "--out", str(output)]))
    assert not output.exists()
    assert source.read_text(encoding="utf-8").endswith("Hello\n")


def test_edit_configurable_input_and_cue_caps(tmp_path):
    source = tmp_path / "source.srt"
    source.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nOne\n\n"
        "2\n00:00:02,000 --> 00:00:03,000\nTwo\n",
        encoding="utf-8",
    )
    with pytest.raises(edit.EditError, match="1-cue limit"):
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


def test_edit_does_not_mistake_srt_cue_ids_for_vtt_control_blocks(tmp_path):
    source = tmp_path / "notes.srt"
    source.write_text("NOTEBOOK\n00:00:01,000 --> 00:00:02,000\nKeep me\n", encoding="utf-8")
    review = tmp_path / "review.json"
    edit.prepare(edit.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    assert json.loads(review.read_text(encoding="utf-8"))["cues"][0]["text"] == "Keep me"


def test_edit_recognizes_vtt_reserved_blocks_only_as_separate_blocks(tmp_path):
    source = tmp_path / "notes.vtt"
    source.write_text(
        "WEBVTT\n\n"
        "NOTE preserve this\n\n"
        "NOTEBOOK\n00:00.500 --> 00:01.500\nThis is a cue\n",
        encoding="utf-8",
    )
    review = tmp_path / "review.json"
    edit.prepare(edit.parser().parse_args(["prepare", str(source), "--out", str(review)]))
    assert json.loads(review.read_text(encoding="utf-8"))["cues"][0]["text"] == "This is a cue"


def test_edit_rejects_non_vtt_note_metadata_and_preserves_original(tmp_path):
    source = tmp_path / "notes.srt"
    source.write_text("NOTE preserve this\n", encoding="utf-8")
    with pytest.raises(edit.EditError, match="no valid cue timing"):
        edit.parse_document(source, 0, 0)

def test_human_edit_patch_limit_can_be_disabled():
    args = edit.parser().parse_args([
        "apply", "input.srt", "patch.json", "--out", "output.srt",
        "--max-patch-bytes", "0",
    ])
    assert args.max_patch_bytes == 0


def test_batch_global_safety_limit_opt_out_is_recorded(monkeypatch):
    captured = {}
    def fake_run(args):
        captured["args"] = args
        return {"status": "success"}
    monkeypatch.setattr(batch, "run_batch", fake_run)
    argv = [
        "--no-safety-limits", "batch", "--input", "episode.srt",
        "--manifest", "manifest.json", "--pipeline-script", "pipeline.py",
        "--model-dir", "model", "--output-dir", "out",
    ]
    assert batch.main(argv) == 0
    args = captured["args"]
    assert args.max_manifest_bytes == 0
    assert args.max_files == 0
    assert args.max_diagnostic_bytes == 0
    assert batch.options_from(args, "pipeline-hash", Path("model"), Path("out"))["no_safety_limits"] is True


def test_batch_read_manifest_migrates_legacy_safety_mode(tmp_path):
    options = {"pipeline_sha256": "a" * 64, "format": "srt"}
    old_hash = hashlib.sha256(json.dumps(options, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    path = tmp_path / "legacy-manifest.json"
    path.write_text(json.dumps({
        "schema": batch.SCHEMA, "revision": 1, "options": options,
        "options_sha256": old_hash, "files": [],
    }), encoding="utf-8")
    migrated = batch.read_manifest(path)
    assert migrated["options"]["no_safety_limits"] is False
    expected = hashlib.sha256(
        json.dumps(migrated["options"], sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    assert migrated["options_sha256"] == expected


def test_batch_manifest_rejects_duplicate_json_keys(tmp_path):
    manifest = tmp_path / "duplicate.json"
    manifest.write_text(
        '{"schema":"subtitlecraft.batch.v1","schema":"other","files":[]}',
        encoding="utf-8",
    )
    with pytest.raises(batch.ProjectError, match="duplicate keys"):
        batch.read_manifest(manifest)


def test_batch_pipeline_rejects_duplicate_json_keys(monkeypatch):
    def fake(command, **kwargs):
        kwargs["stdout"].write(b'{"status":"success","status":"failed"}')
        return batch.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(batch.subprocess, "run", fake)
    code, report, _ = batch.run_pipeline(["python", "pipeline.py"], 1)
    assert code == 0
    assert report is None


def test_reprocess_pipeline_rejects_duplicate_json_keys(monkeypatch):
    def fake(command, **kwargs):
        kwargs["stdout"].write(b'{"status":"success","status":"failed"}')
        return reprocess.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(reprocess.subprocess, "run", fake)
    code, report, _ = reprocess.run_pipeline(["python", "pipeline.py"], 1)
    assert code == 0
    assert report is None


def test_batch_manifest_uses_private_posix_permissions(tmp_path):
    import os
    if os.name != "posix":
        pytest.skip("POSIX mode assertion")
    path = tmp_path / "manifest.json"
    batch.create_manifest(path, {"schema": batch.SCHEMA, "files": []})
    assert path.stat().st_mode & 0o077 == 0


def test_batch_manifest_caps_can_be_disabled(tmp_path):
    records = [{"source_path": f"/tmp/{i}.mp4", "source_name": f"{i}.mp4",
                "source_sha256": "0" * 64, "status": "pending", "attempts": 0}
               for i in range(2)]
    path = tmp_path / "manifest.json"
    options = {"no_safety_limits": False}
    options_hash = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()
    path.write_text(json.dumps({"schema": batch.SCHEMA, "files": records,
        "options": options, "options_sha256": options_hash}), encoding="utf-8")
    with pytest.raises(batch.ProjectError):
        batch.read_manifest(path, max_bytes=0, max_files=1)
    assert len(batch.read_manifest(path, max_bytes=0, max_files=0)["files"]) == 2


def test_localize_no_safety_limits_is_scoped_and_restored(tmp_path, monkeypatch):
    source = tmp_path / "source.srt"
    source.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nHello\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nWorld\n", encoding="utf-8")
    monkeypatch.setattr(localize, "MAX_INPUT_BYTES", 1)
    monkeypatch.setattr(localize, "MAX_CUES", 1)
    output = tmp_path / "batches.json"
    result = localize.main(["--no-safety-limits", "prepare", str(source), "--out", str(output)])
    assert result == 0
    assert output.exists()
    assert localize.MAX_INPUT_BYTES == 1
    assert localize.MAX_CUES == 1


def test_batch_pipeline_diagnostic_cap_zero_disables_limit(monkeypatch):
    def fake(command, **kwargs):
        kwargs["stdout"].write(b'{"status":"success"}')
        return batch.subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(batch.subprocess, "run", fake)
    with pytest.raises(batch.ProjectError, match="diagnostic limit"):
        batch.run_pipeline(["python", "pipeline.py"], 1, 1)
    code, report, _ = batch.run_pipeline(["python", "pipeline.py"], 1, 0)
    assert code == 0
    assert report == {"status": "success"}


def test_edited_subtitle_uses_private_posix_permissions(tmp_path):
    import os
    if os.name != "posix":
        pytest.skip("POSIX permissions are not available.")
    output = tmp_path / "private-edited.srt"
    edit.write_new(output, "subtitle text")
    assert output.stat().st_mode & 0o077 == 0
