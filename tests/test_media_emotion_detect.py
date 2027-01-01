import contextlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import wave

import numpy as np
import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_emotion_detect.py"
spec = importlib.util.spec_from_file_location("media_emotion_detect", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Probabilities:
    def __init__(self, values):
        self.values = values
    def __getitem__(self, index):
        return Probabilities(self.values[index])
    def detach(self):
        return self
    def cpu(self):
        return self
    def tolist(self):
        return self.values


class FakeFeatureExtractor:
    sampling_rate = 16000
    seen = None

    @classmethod
    def from_pretrained(cls, path, **kwargs):
        cls.seen = (path, kwargs)
        return cls()

    def __call__(self, samples, sampling_rate, return_tensors, padding):
        assert sampling_rate == 16000
        assert return_tensors == "pt" and padding is True
        return {"input_values": np.asarray(samples, dtype=np.float32)[None, :]}


class FakeModel:
    seen = None

    def __init__(self):
        self.config = types.SimpleNamespace(
            num_labels=4,
            id2label={0: "angry", 1: "happy", 2: "sad", 3: "neutral"},
        )

    @classmethod
    def from_pretrained(cls, path, **kwargs):
        cls.seen = (path, kwargs)
        return cls()

    def to(self, device):
        assert device == "cpu"
        return self

    def eval(self):
        return self

    def __call__(self, input_values):
        assert input_values.shape[0] == 1
        return types.SimpleNamespace(logits=np.asarray([[0.1, 0.9, 0.2, 0.5]], dtype=np.float32))


class FakeTorch:
    inference_mode = staticmethod(contextlib.nullcontext)

    @staticmethod
    def softmax(logits, dim=-1):
        values = np.asarray(logits, dtype=np.float64)
        exp = np.exp(values - np.max(values, axis=dim, keepdims=True))
        return Probabilities((exp / exp.sum(axis=dim, keepdims=True)).tolist())


def clear_hf_environment(monkeypatch):
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
                "HF_HUB_DISABLE_IMPLICIT_TOKEN", "HF_HOME", "HF_HUB_CACHE",
                "TRANSFORMERS_CACHE", "HF_ASSETS_CACHE"):
        monkeypatch.delenv(key, raising=False)


def install_fake_transformers(monkeypatch):
    transformers = types.ModuleType("transformers")
    transformers.AutoFeatureExtractor = FakeFeatureExtractor
    transformers.AutoModelForAudioClassification = FakeModel
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setitem(sys.modules, "torch", FakeTorch)


def setup_inputs(tmp_path):
    media = tmp_path / "episode.mp4"
    media.write_bytes(b"media")
    model = tmp_path / "emotion-model"
    model.mkdir()
    (model / "config.json").write_text("{}", encoding="utf-8")
    (model / "model.safetensors").write_bytes(b"weights")
    return media, model


def write_wav(path, seconds=2.2):
    samples = np.zeros(int(16000 * seconds), dtype="<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(samples.tobytes())


def test_local_model_requires_config_and_weight_files(tmp_path):
    model = tmp_path / "incomplete"
    model.mkdir()
    (model / "config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(module.EmotionError, match="config.json and existing model weights"):
        module.selected_model(str(model))
    (model / "model.safetensors").write_bytes(b"weights")
    assert module.selected_model(str(model)) == model.resolve()


def test_local_emotion_classifier_requires_multiple_known_labels(tmp_path, monkeypatch):
    clear_hf_environment(monkeypatch)
    media, model = setup_inputs(tmp_path)
    install_fake_transformers(monkeypatch)
    cache = tmp_path / "empty-cache"
    cache.mkdir()
    _, _, _, labels, categories, sample_rate = module.load_classifier(model, cache)
    assert sample_rate == 16000
    assert labels[1] == "happy"
    assert categories[1] == "happiness"
    assert FakeFeatureExtractor.seen[1]["local_files_only"] is True
    assert FakeModel.seen[1]["local_files_only"] is True
    assert FakeModel.seen[1]["trust_remote_code"] is False


def test_model_directory_rejects_symlinked_assets(tmp_path):
    media, model = setup_inputs(tmp_path)
    outside = tmp_path / "outside.safetensors"
    outside.write_bytes(b"weights")
    link = model / "linked.safetensors"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.EmotionError, match="symbolic links"):
        module.selected_model(str(model))


def test_classify_window_outputs_uncalibrated_emotion_candidates(tmp_path, monkeypatch):
    clear_hf_environment(monkeypatch)
    media, model = setup_inputs(tmp_path)
    install_fake_transformers(monkeypatch)
    cache = tmp_path / "empty-cache"
    cache.mkdir()
    extractor, classifier, torch, labels, categories, sample_rate = module.load_classifier(model, cache)
    candidates = module.classify_window(np.zeros(16000, dtype=np.float32),
        extractor, classifier, torch, sample_rate, labels, categories, 3)
    assert candidates[0]["category"] == "happiness"
    assert candidates[0]["label"] == "happy"
    assert candidates[0]["score"] > candidates[1]["score"]


def test_analyze_runs_offline_uses_temp_cache_and_writes_report(tmp_path, monkeypatch):
    clear_hf_environment(monkeypatch)
    media, model = setup_inputs(tmp_path)
    install_fake_transformers(monkeypatch)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(module, "probe_media", lambda *a: 2.2)
    def extract(source, output, ffmpeg, duration, sample_rate, timeout):
        write_wav(output, min(duration, 2.2))
    monkeypatch.setattr(module, "extract_audio", extract)
    output = tmp_path / "emotion.json"
    args = module.parser().parse_args([
        str(media), "--model", str(model), "--out", str(output),
        "--max-duration", "0", "--window-seconds", "1", "--hop-seconds", "1",
    ])
    report = module.analyze(args)
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert report == saved
    assert report["window_count"] == 3
    assert report["windows"][0]["candidates"][0]["category"] == "happiness"
    assert report["network_transfer"] is False
    assert report["model_download"] is False
    assert os.environ.get("HF_HUB_OFFLINE") is None
    assert os.environ.get("HF_HOME") is None


def test_existing_report_is_never_overwritten(tmp_path):
    report = tmp_path / "existing.json"
    report.write_text("keep", encoding="utf-8")
    with pytest.raises(module.EmotionError, match="overwrite"):
        module.new_output(str(report))
    assert report.read_text(encoding="utf-8") == "keep"
