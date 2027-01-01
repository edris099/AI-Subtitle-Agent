import csv
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys
import types
import wave

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_event_detect.py"
spec = importlib.util.spec_from_file_location("media_event_detect", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FakeInterpreter:
    def __init__(self, model_path):
        self.input = None
    def get_input_details(self):
        return [{"index": 0, "shape": [15360], "shape_signature": [-1],
                 "dtype": __import__("numpy").float32, "quantization": (0.0, 0)}]
    def get_output_details(self):
        return [{"index": 0, "shape": [1, 3], "dtype": __import__("numpy").float32,
                 "quantization": (0.0, 0)}]
    def resize_tensor_input(self, index, shape, strict=False):
        return None
    def allocate_tensors(self):
        return None
    def set_tensor(self, index, value):
        self.input = value
    def invoke(self):
        return None
    def get_tensor(self, index):
        return __import__("numpy").array([[0.9, 0.1, 0.2]], dtype="float32")


def write_wav(path, seconds=2):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0\0" * (16000 * seconds))


def test_load_model_matches_score_output_to_local_label_count(tmp_path, monkeypatch):
    model = tmp_path / "yamnet.tflite"
    model.write_bytes(b"local model")
    fake_module = types.SimpleNamespace(Interpreter=FakeInterpreter)
    monkeypatch.setitem(sys.modules, "tflite_runtime.interpreter", fake_module)
    interpreter, runtime, input_detail, output_detail, samples = module.load_model(model, 3, 15360)
    assert runtime == "tflite_runtime"
    assert samples == 15360
    assert output_detail["index"] == 0


def test_analyze_uses_only_selected_local_files_and_writes_report(tmp_path, monkeypatch):
    source = tmp_path / "episode.mp4"
    source.write_bytes(b"selected media")
    model = tmp_path / "yamnet.tflite"
    model.write_bytes(b"local model")
    labels = tmp_path / "labels.csv"
    labels.write_text("index,display_name\n0,Music\n1,Speech\n2,Singing\n", encoding="utf-8")
    # Inject a ready interpreter via a deterministic loader override.
    monkeypatch.setattr(module, "load_model", lambda model, count, samples: (
        FakeInterpreter(str(model)), "mock", {"index": 0, "shape": [15360], "shape_signature": [-1],
        "dtype": __import__("numpy").float32, "quantization": (0.0, 0)},
        {"index": 0, "shape": [1, count], "dtype": __import__("numpy").float32, "quantization": (0.0, 0)}, 15360
    ))
    monkeypatch.setattr(module.shutil, "which", lambda value: "/usr/bin/ffmpeg")
    extracted = {}
    def fake_extract(source_path, output, ffmpeg, timeout, max_duration=0):
        extracted["max_duration"] = max_duration
        write_wav(output, seconds=2)
    monkeypatch.setattr(module, "extract_audio", fake_extract)
    out = tmp_path / "events.json"
    args = module.parser().parse_args([
        str(source), "--model", str(model), "--labels", str(labels), "--out", str(out),
        "--max-windows", "0", "--max-duration", "1"
    ])
    result = module.analyze(args)
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert result["audio"]["windows_analyzed"] >= 2
    assert saved["event_segments"][0]["label"] == "Music"
    assert saved["input"]["filename"] == "episode.mp4"
    assert saved["network_transfer"] is False
    assert extracted["max_duration"] == 1


def test_class_map_requires_unique_display_names(tmp_path):
    labels = tmp_path / "labels.csv"
    labels.write_text("index,display_name\n0,Music\n1,Music\n", encoding="utf-8")
    with pytest.raises(module.EventError, match="unique"):
        module.class_names(labels)


def test_selected_local_model_and_report_paths_reject_symlinks_and_overwrite(tmp_path):
    model = tmp_path / "model.tflite"
    model.write_bytes(b"m")
    link = tmp_path / "model-link.tflite"
    try:
        link.symlink_to(model)
    except OSError:
        pytest.skip("Symlink creation is unavailable.")
    with pytest.raises(module.EventError, match="symbolic link"):
        module.selected_file(str(link), "TFLite model")
    report = tmp_path / "existing.json"
    report.write_text("keep", encoding="utf-8")
    with pytest.raises(module.EventError, match="overwrite"):
        module.new_output(str(report))
    assert report.read_text() == "keep"


def test_ffmpeg_audio_extract_uses_file_protocol_and_demuxer_allowlist(tmp_path, monkeypatch):
    source, output = tmp_path / "media.mp4", tmp_path / "audio.wav"
    source.write_bytes(b"selected")
    seen = {}
    def fake_run(command, **kwargs):
        seen["command"] = command
        output.write_bytes(b"wav")
        return types.SimpleNamespace(returncode=0)
    monkeypatch.setattr(module.subprocess, "run", fake_run)
    module.extract_audio(source, output, "ffmpeg", 5, 12)
    command = seen["command"]
    assert command[command.index("-protocol_whitelist") + 1] == "file"
    assert command[command.index("-format_whitelist") + 1] == module.MEDIA_FORMATS
    assert command[command.index("-t") + 1] == "12"


def test_event_model_files_are_explicit_and_class_map_is_not_silently_downloaded(tmp_path):
    model = tmp_path / "selected.tflite"
    labels = tmp_path / "selected.csv"
    model.write_bytes(b"model")
    labels.write_text("index,display_name\n0,Music\n", encoding="utf-8")
    assert module.selected_file(str(model), "model") == model.resolve()
    assert module.class_names(labels) == ["Music"]



def test_yamnet_fixed_and_dynamic_windows_use_official_480ms_hop():
    assert module.hop_samples(15360) == 7680
    assert module.hop_samples(15600) == 7680
    assert module.hop_samples(4000) == 4000
