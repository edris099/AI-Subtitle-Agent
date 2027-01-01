import hashlib
import importlib.util
import json
import subprocess
import sys
import types
import wave
from pathlib import Path

import numpy as np
import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_source_separate.py"
spec = importlib.util.spec_from_file_location("media_source_separate", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FakeSession:
    calls = []

    def __init__(self, model, *, family, device, checkpoint_path, checkpoint_sha256):
        self.calls.append({
            "model": model, "family": family, "device": device,
            "checkpoint_path": Path(checkpoint_path), "sha256": checkpoint_sha256,
        })
        self.checkpoint_path = Path(checkpoint_path)

    def load(self):
        digest = hashlib.sha256(self.checkpoint_path.read_bytes()).hexdigest()
        if digest != self.calls[-1]["sha256"]:
            raise ValueError("checkpoint checksum mismatch")
        return self

    def infer(self, audio, *, sample_rate):
        assert sample_rate == 48000
        assert audio.dtype == np.float32
        return {
            "speech": audio * 0.5,
            "music": audio * 0.25,
            "effects": audio * 0.1,
        }

    def close(self):
        return None


def prepare_case(tmp_path, monkeypatch, duration=1.0, channels=2):
    source = tmp_path / "episode.mp4"
    source.write_bytes(b"selected media")
    checkpoint = tmp_path / module.CHECKPOINT_NAME
    checkpoint.write_bytes(b"official test checkpoint")
    monkeypatch.setattr(module, "CHECKPOINT_BYTES", checkpoint.stat().st_size)
    monkeypatch.setattr(module, "CHECKPOINT_SHA256",
                        hashlib.sha256(checkpoint.read_bytes()).hexdigest())
    monkeypatch.setattr(module.shutil, "which",
                        lambda name: "ffmpeg" if name == "ffmpeg" else "ffprobe")
    monkeypatch.setitem(sys.modules, "bandit_infer",
                        types.SimpleNamespace(BanditSession=FakeSession))
    monkeypatch.setattr(module, "verify_runtime_provenance", lambda: None)
    FakeSession.calls.clear()

    def fake_command(args, timeout, output_limit=1_000_000):
        if args[0] == "ffprobe":
            payload = {"format": {"duration": str(duration)},
                       "streams": [{"channels": channels}]}
            return subprocess.CompletedProcess(args, 0, json.dumps(payload), "")
        target = Path(args[-1])
        requested = float(args[args.index("-t") + 1])
        count = max(1, int(48000 * min(duration, requested)))
        with wave.open(str(target), "wb") as output:
            output.setnchannels(channels)
            output.setsampwidth(2)
            output.setframerate(48000)
            output.writeframes(b"\x00\x10" * count * channels)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(module, "run_command", fake_command)
    return source, checkpoint


def test_separate_uses_exact_direct_checkpoint_and_returns_three_float_wavs(tmp_path, monkeypatch):
    source, checkpoint = prepare_case(tmp_path, monkeypatch)
    output = tmp_path / "separated"
    args = module.parser().parse_args([
        str(source), "--checkpoint", str(checkpoint), "--out-dir", str(output),
        "--device", "cpu",
    ])
    result = module.separate(args)

    assert result["status"] == "success"
    assert result["network_transfer"] is False
    assert result["model_download"] is False
    assert result["package_installation"] is False
    assert result["checkpoint_sha256_verified"] is True
    assert result["checkpoint_sha256_verified"] is True
    assert set(result["outputs"]) == {"speech", "music", "effects"}
    assert FakeSession.calls == [{
        "model": "v2-multi", "family": "v2", "device": "cpu",
        "checkpoint_path": checkpoint, "sha256": module.CHECKPOINT_SHA256,
    }]
    for stem in ("speech", "music", "effects"):
        data = (output / f"{stem}.wav").read_bytes()
        assert data[:4] == b"RIFF"
        assert int.from_bytes(data[20:22], "little") == 3  # IEEE float PCM
        assert int.from_bytes(data[22:24], "little") == 2
        assert int.from_bytes(data[24:28], "little") == 48000
    assert json.loads((output / "separation-report.json").read_text())["model_weights_license"] == "CC BY-SA 4.0"
    report = json.loads((output / "separation-report.json").read_text())
    assert "Watcharasupat" in report["model_attribution"]
    assert report["model_weight_record"].endswith("12701995")
    report = json.loads((output / "separation-report.json").read_text())
    assert "Watcharasupat" in report["model_attribution"]
    assert report["model_weight_record"].endswith("12701995")


def test_duration_cap_reports_partial_and_zero_timeout_is_unbounded(tmp_path, monkeypatch):
    source, checkpoint = prepare_case(tmp_path, monkeypatch, duration=2.0)
    output = tmp_path / "partial"
    args = module.parser().parse_args([
        str(source), "--checkpoint", str(checkpoint), "--out-dir", str(output),
        "--max-duration", "0.5", "--timeout", "0",
    ])
    result = module.separate(args)
    assert result["status"] == "partial"
    assert result["truncated"] is True
    assert result["processed_duration_seconds"] == 0.5


def test_wrong_checkpoint_hash_is_rejected_by_direct_loader(tmp_path, monkeypatch):
    source = tmp_path / "episode.mp4"
    source.write_bytes(b"selected media")
    checkpoint = tmp_path / module.CHECKPOINT_NAME
    checkpoint.write_bytes(b"wrong bytes")
    monkeypatch.setattr(module, "CHECKPOINT_BYTES", checkpoint.stat().st_size)
    monkeypatch.setattr(module, "CHECKPOINT_SHA256", "0" * 64)
    monkeypatch.setattr(module.shutil, "which", lambda name: name)
    monkeypatch.setattr(module, "probe_audio", lambda *a: (1.0, 2))
    monkeypatch.setattr(module, "extract_audio", lambda *a: None)
    monkeypatch.setattr(module, "read_audio", lambda *a: np.zeros((2, 48000), dtype=np.float32))

    class RejectingSession:
        def __init__(self, model, *, family, device, checkpoint_path, checkpoint_sha256):
            assert Path(checkpoint_path) == checkpoint
            assert checkpoint_sha256 == "0" * 64
        def load(self):
            raise ValueError("checkpoint checksum mismatch")
        def infer(self, *args, **kwargs):
            pytest.fail("inference must not run after a checksum failure")
        def close(self):
            return None

    monkeypatch.setitem(sys.modules, "bandit_infer",
                        types.SimpleNamespace(BanditSession=RejectingSession))
    args = module.parser().parse_args([
        str(source), "--checkpoint", str(checkpoint), "--out-dir", str(tmp_path / "out")
    ])
    with pytest.raises(module.SeparationError, match="rejected"):
        module.separate(args)
    assert not (tmp_path / "out").exists()


def test_checkpoint_must_be_explicitly_selected_and_exactly_named(tmp_path):
    path = tmp_path / "renamed.ckpt"
    path.write_bytes(b"weights")
    with pytest.raises(module.SeparationError, match="official"):
        module.verify_checkpoint(path)


def test_no_overwrite_of_existing_output_or_source(tmp_path, monkeypatch):
    source, checkpoint = prepare_case(tmp_path, monkeypatch)
    existing = tmp_path / "existing"
    existing.mkdir()
    args = module.parser().parse_args([
        str(source), "--checkpoint", str(checkpoint), "--out-dir", str(existing)
    ])
    with pytest.raises(module.SeparationError, match="already exists"):
        module.separate(args)
    assert source.read_bytes() == b"selected media"


def test_zero_timeout_removes_only_child_process_timeout(monkeypatch):
    captured = {}

    def fake(args, **kwargs):
        captured.update(kwargs)
        kwargs["stdout"].write(b"ok")
        return subprocess.CompletedProcess(args, 0, None, None)

    monkeypatch.setattr(module.subprocess, "run", fake)
    result = module.run_command(["ffprobe", "-version"], 0)
    assert result.stdout == "ok"
    assert captured["timeout"] is None
    assert captured["shell"] is False
    assert captured["stdin"] == subprocess.DEVNULL


def test_non_finite_resource_limits_are_rejected(tmp_path, monkeypatch):
    source, checkpoint = prepare_case(tmp_path, monkeypatch)
    args = module.parser().parse_args([
        str(source), "--checkpoint", str(checkpoint), "--out-dir", str(tmp_path / "out"),
        "--max-duration", "nan",
    ])
    with pytest.raises(module.SeparationError, match="finite"):
        module.separate(args)

def test_runtime_requires_exact_reviewed_vcs_source(monkeypatch):
    class Distribution:
        version = module.BANDIT_INFER_VERSION
        def read_text(self, name):
            assert name == "direct_url.json"
            return json.dumps({
                "url": module.BANDIT_INFER_REPOSITORY,
                "vcs_info": {"vcs": "git", "commit_id": module.BANDIT_INFER_COMMIT},
            })
    monkeypatch.setattr(module.metadata, "distribution", lambda name: Distribution())
    module.verify_runtime_provenance()


def test_runtime_rejects_same_version_from_unpinned_or_different_source(monkeypatch):
    class Distribution:
        version = module.BANDIT_INFER_VERSION
        def read_text(self, name):
            return json.dumps({
                "url": module.BANDIT_INFER_REPOSITORY,
                "vcs_info": {"vcs": "git", "commit_id": "0" * 40},
            })
    monkeypatch.setattr(module.metadata, "distribution", lambda name: Distribution())
    with pytest.raises(module.SeparationError, match="not the reviewed release"):
        module.verify_runtime_provenance()


def test_runtime_rejects_missing_provenance(monkeypatch):
    class Distribution:
        version = module.BANDIT_INFER_VERSION
        def read_text(self, name):
            return None
    monkeypatch.setattr(module.metadata, "distribution", lambda name: Distribution())
    with pytest.raises(module.SeparationError, match="not the reviewed release"):
        module.verify_runtime_provenance()
