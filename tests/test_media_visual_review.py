import importlib.util
import sys
import types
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


def test_webvtt_short_timestamps_are_accepted(tmp_path):
    source = tmp_path / "short.vtt"
    source.write_text(
        "WEBVTT\n\ncue-1\n00:01.500 --> 00:02.500\nHello\n",
        encoding="utf-8",
    )
    cues = module.parse_subtitle_midpoints(source)
    assert cues[0]["midpoint"] == 2.0
    assert cues[0]["cue_id"] == "cue-1"


def test_timestamp_selection_rejects_out_of_range_and_bad_interval():
    with pytest.raises(module.VisualError, match="outside"):
        module.sample_points(10, start=-1, end=5, interval=1, max_frames=0)
    with pytest.raises(module.VisualError, match="positive"):
        module.sample_points(10, start=0, end=5, interval=0, max_frames=0)


def test_model_output_validation_accepts_only_generic_one_class_yolox_layout():
    import numpy as np
    raw = np.zeros((1, 8400, 6), dtype=np.float32)
    detections = module.decode_yolox(raw, 1.0, (640, 640, 3), 0.3, 0.45, np)
    assert detections == []
    with pytest.raises(module.VisualError, match="one generic"):
        module.decode_yolox(np.zeros((1, 8400, 7), dtype=np.float32), 1.0,
                            (640, 640, 3), 0.3, 0.45, np)


@pytest.mark.parametrize("shape, valid", [
    ([1, 3, 640, 640], True),
    ([None, 3, 640, 640], True),
    ([1, 3, 320, 320], False),
    ([1, 640, 640, 3], False),
])
def test_session_requires_the_documented_yolox_input_shape(monkeypatch, shape, valid):
    class FakeSession:
        def get_inputs(self):
            return [types.SimpleNamespace(shape=shape, name="images")]

    fake_ort = types.SimpleNamespace(
        InferenceSession=lambda *args, **kwargs: FakeSession(),
        get_available_providers=lambda: ["CPUExecutionProvider"],
    )
    monkeypatch.setitem(sys.modules, "onnxruntime", fake_ort)
    monkeypatch.setitem(sys.modules, "cv2", types.SimpleNamespace())
    if valid:
        result = module.create_session(Path("selected-model.onnx"), None)
        assert result[1] == "images"
    else:
        with pytest.raises(module.VisualError, match="640x640"):
            module.create_session(Path("selected-model.onnx"), None)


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
