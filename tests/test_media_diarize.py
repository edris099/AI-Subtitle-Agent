import importlib.util
import json
import os
import stat
from pathlib import Path
import sys
import types

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_diarize.py"
spec = importlib.util.spec_from_file_location("media_diarize", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Segment:
    def __init__(self, start, end):
        self.start = start
        self.end = end


class Annotation:
    def itertracks(self, yield_label=False):
        assert yield_label is True
        return iter([
            (Segment(0.0, 1.0), "track-a", "SPEAKER_08"),
            (Segment(0.5, 1.4), "track-b", "SPEAKER_02"),
            (Segment(2.0, 2.5), "track-c", "SPEAKER_08"),
        ])


class FakePipeline:
    seen = None

    @classmethod
    def from_pretrained(cls, path):
        cls.seen = (path, os.environ.get("HF_HUB_OFFLINE"),
                    os.environ.get("TRANSFORMERS_OFFLINE"),
                    os.environ.get("HF_HUB_DISABLE_TELEMETRY"),
                    os.environ.get("PYANNOTE_METRICS_ENABLED"))
        return cls()

    def __call__(self, audio):
        self.audio = audio
        return types.SimpleNamespace(speaker_diarization=Annotation())


def install_fake_pyannote(monkeypatch):
    parent = types.ModuleType("pyannote")
    child = types.ModuleType("pyannote.audio")
    child.Pipeline = FakePipeline
    parent.audio = child
    monkeypatch.setitem(sys.modules, "pyannote", parent)
    monkeypatch.setitem(sys.modules, "pyannote.audio", child)


def setup_inputs(tmp_path):
    audio = tmp_path / "episode.wav"
    audio.write_bytes(b"RIFF")
    model = tmp_path / "local-pipeline"
    model.mkdir()
    (model / "config.yaml").write_text("pipeline: local\n", encoding="utf-8")
    (model / "weights.bin").write_bytes(b"model")
    return audio, model


def test_local_pipeline_runs_offline_and_preserves_overlapping_speakers(tmp_path, monkeypatch):
    audio, model = setup_inputs(tmp_path)
    install_fake_pyannote(monkeypatch)
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
                "PYANNOTE_METRICS_ENABLED", "HF_HUB_DISABLE_IMPLICIT_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/ffprobe")
    monkeypatch.setattr(module, "probe_audio", lambda *a: 3.0)
    output = tmp_path / "diarization.json"
    args = module.parser().parse_args([
        str(audio), "--pipeline", str(model), "--out", str(output), "--max-duration", "0"
    ])
    report = module.analyze(args)
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert report == saved
    assert FakePipeline.seen == (str(model.resolve()), "1", "1", "1", "0")
    assert report["speaker_count"] == 2
    assert report["turn_count"] == 3
    assert report["turns"] == [
        {"start": 0.0, "end": 1.0, "speaker": "speaker_1"},
        {"start": 0.5, "end": 1.4, "speaker": "speaker_2"},
        {"start": 2.0, "end": 2.5, "speaker": "speaker_1"},
    ]
    assert report["network_transfer"] is False
    assert report["model_download"] is False
    assert all(os.environ.get(key) is None for key in (
        "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
        "PYANNOTE_METRICS_ENABLED", "HF_HUB_DISABLE_IMPLICIT_TOKEN",
    ))


def test_duration_cap_uses_a_temporary_local_wav(tmp_path, monkeypatch):
    audio, model = setup_inputs(tmp_path)
    install_fake_pyannote(monkeypatch)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/ffprobe")
    monkeypatch.setattr(module, "probe_audio", lambda *a: 10.0)
    seen = {}
    def extract(source, output, ffmpeg, duration, timeout):
        seen["duration"] = duration
        output.write_bytes(b"RIFF" + b"\x00" * 64)
    monkeypatch.setattr(module, "extract_audio", extract)
    calls = []
    def run(self, source):
        calls.append(Path(source))
        return types.SimpleNamespace(speaker_diarization=Annotation())
    monkeypatch.setattr(FakePipeline, "__call__", run)
    out = tmp_path / "limited.json"
    args = module.parser().parse_args([
        str(audio), "--pipeline", str(model), "--out", str(out), "--max-duration", "2.5"
    ])
    report = module.analyze(args)
    assert seen["duration"] == 2.5
    assert report["processed_duration_seconds"] == 2.5
    assert report["status"] == "partial"
    assert report["truncated"] is True
    assert calls and calls[0] != audio
    assert not calls[0].exists()


def test_model_directory_rejects_symlinked_assets(tmp_path):
    audio, model = setup_inputs(tmp_path)
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"weights")
    linked = model / "linked.bin"
    try:
        linked.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.DiarizeError, match="symbolic links"):
        module.selected_pipeline(str(model))


def test_pipeline_path_requires_local_config_and_rejects_root_symlink(tmp_path):
    model = tmp_path / "incomplete"
    model.mkdir()
    with pytest.raises(module.DiarizeError, match="config.yaml"):
        module.selected_pipeline(str(model))
    target = tmp_path / "real"
    target.mkdir()
    (target / "config.yaml").write_text("pipeline: local\n", encoding="utf-8")
    link = tmp_path / "model-link"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.DiarizeError, match="symbolic link"):
        module.selected_pipeline(str(link))


def test_invalid_speaker_timestamps_are_rejected():
    class BadAnnotation:
        def itertracks(self, yield_label=False):
            return iter([(Segment(1.0, 1.0), "track", "SPEAKER_00")])
    with pytest.raises(module.DiarizeError, match="invalid speaker timestamps"):
        module.collect_turns(types.SimpleNamespace(speaker_diarization=BadAnnotation()), 10)


def test_existing_report_is_never_overwritten(tmp_path):
    output = tmp_path / "exists.json"
    output.write_text("keep", encoding="utf-8")
    with pytest.raises(module.DiarizeError, match="overwrite"):
        module.new_output(str(output))
    assert output.read_text(encoding="utf-8") == "keep"

def test_diarization_report_is_owner_only_on_posix(tmp_path, monkeypatch):
    if os.name == "nt":
        pytest.skip("POSIX permission bits are not enforced on Windows.")
    audio, model = setup_inputs(tmp_path)
    install_fake_pyannote(monkeypatch)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/ffprobe")
    monkeypatch.setattr(module, "probe_audio", lambda *a: 3.0)
    output = tmp_path / "private-report.json"
    args = module.parser().parse_args([
        str(audio), "--pipeline", str(model), "--out", str(output), "--max-duration", "0"
    ])
    module.analyze(args)
    assert stat.S_IMODE(output.stat().st_mode) == 0o600
