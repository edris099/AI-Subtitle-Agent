import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_visual_review.py"
spec = importlib.util.spec_from_file_location("media_visual_review", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_subtitle_midpoints_keep_cue_ids_for_frame_evidence(tmp_path):
    source = tmp_path / "episode.srt"
    source.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nHello\n\n"
        "cue-2\n00:00:04,000 --> 00:00:06,000\nGoodbye\n",
        encoding="utf-8",
    )
    cues = module.parse_subtitle_midpoints(source)
    assert cues[0]["midpoint"] == 1.5
    assert cues[1]["cue_id"] == "cue-2"
    points = module.sample_points(10, start=0, end=10, interval=5, max_frames=1, cues=cues)
    assert points[0]["timestamp"] == 1.5
    assert points[0]["cue_ids"] == ["1"]


def test_sampling_cap_uniformly_selects_cue_midpoints(tmp_path):
    cues = [{"cue_index": i, "cue_id": str(i), "start": i, "end": i + 1,
             "midpoint": i + 0.5} for i in range(10)]
    points = module.sample_points(20, start=0, end=20, interval=5, max_frames=3, cues=cues)
    assert len(points) == 3
    assert points[0]["timestamp"] == 0.5
    assert points[-1]["timestamp"] == 9.5


def test_timestamp_selection_rejects_out_of_range_and_bad_interval():
    with pytest.raises(module.VisualError, match="outside"):
        module.sample_points(10, start=-1, end=5, interval=1, max_frames=0)
    with pytest.raises(module.VisualError, match="Bad frame interval"):
        module.sample_points(10, start=0, end=5, interval=0, max_frames=0)


def test_model_output_validation_accepts_only_generic_one_class_yolox_layout():
    import numpy as np
    raw = np.zeros((1, 8400, 6), dtype=np.float32)
    detections = module.decode_yolox(raw, 1.0, (640, 640, 3), 0.3, 0.45, np)
    assert detections == []
    with pytest.raises(module.VisualError, match="one generic"):
        module.decode_yolox(np.zeros((1, 8400, 7), dtype=np.float32), 1.0,
                            (640, 640, 3), 0.3, 0.45, np)


def test_existing_output_directory_and_symlinked_model_are_rejected(tmp_path):
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(module.VisualError, match="overwrite"):
        module.new_directory(str(existing))
    model = tmp_path / "model.onnx"
    model.write_bytes(b"model")
    link = tmp_path / "model-link.onnx"
    try:
        link.symlink_to(model)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.VisualError, match="symbolic link"):
        module.selected_file(str(link), "ONNX model")


def test_non_cue_sampling_cap_does_not_materialize_every_timestamp():
    points = module.sample_points(6 * 3600, start=0, end=6 * 3600,
                                  interval=0.001, max_frames=7)
    assert len(points) == 7
    assert points[0]["timestamp"] == 0
    assert points[-1]["timestamp"] == 6 * 3600


def test_ffprobe_uses_media_demuxer_allowlist(tmp_path, monkeypatch):
    source = tmp_path / "video.mp4"
    source.write_bytes(b"selected")
    seen = {}
    def fake_run(command, **kwargs):
        seen["command"] = command
        return type("Result", (), {"returncode": 0, "stdout": b"12.5"})()
    monkeypatch.setattr(module.subprocess, "run", fake_run)
    assert module.ffprobe_duration(source, "ffprobe", 5) == 12.5
    command = seen["command"]
    assert command[command.index("-protocol_whitelist") + 1] == "file"
    assert command[command.index("-format_whitelist") + 1] == module.MEDIA_FORMATS


def test_onnx_provider_selection_excludes_remote_execution_provider(tmp_path, monkeypatch):
    import sys
    import types
    model = tmp_path / "character.onnx"
    model.write_bytes(b"model")
    ort = types.SimpleNamespace(get_available_providers=lambda: ["AzureExecutionProvider", "CPUExecutionProvider"])
    monkeypatch.setitem(sys.modules, "onnxruntime", ort)
    monkeypatch.setitem(sys.modules, "cv2", types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "numpy", __import__("numpy"))
    with pytest.raises(module.VisualError, match="ONNX model load failed"):
        module.create_session(model, ["AzureExecutionProvider"])


def test_webvtt_optional_hour_timestamp_and_srt_forms(tmp_path):
    assert module.parse_timestamp("00:01.250") == 1.25
    assert module.parse_timestamp("01:02:03.004") == 3723.004
    source = tmp_path / "short.vtt"
    source.write_text("WEBVTT\n\ncue-a\n00:01.000 --> 00:02.500\nHello\n", encoding="utf-8")
    cues = module.parse_subtitle_midpoints(source)
    assert cues[0]["cue_id"] == "cue-a"
    assert cues[0]["midpoint"] == 1.75



def test_visual_review_subtitle_size_limit_is_checked_before_read(tmp_path, monkeypatch):
    source = tmp_path / "oversized.srt"
    with source.open("wb") as handle:
        handle.truncate(module.MAX_SUBTITLE_BYTES + 1)

    def forbidden_read(*args, **kwargs):
        pytest.fail("Oversized subtitle must be rejected before reading.")

    monkeypatch.setattr(Path, "read_text", forbidden_read)
    with pytest.raises(module.VisualError, match="size limit"):
        module.parse_subtitle_midpoints(source)
