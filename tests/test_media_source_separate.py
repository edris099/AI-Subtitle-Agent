import importlib.util
import json
import os
from pathlib import Path
import subprocess

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_source_separate.py"
spec = importlib.util.spec_from_file_location("media_source_separate", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def setup_inputs(tmp_path):
    audio = tmp_path / "episode.mp4"
    audio.write_bytes(b"media")
    repo = tmp_path / "demucs-local"
    repo.mkdir()
    (repo / "htdemucs.th").write_bytes(b"model")
    return audio, repo


def test_validate_model_requires_selected_local_checkpoint(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(module.SeparationError, match="not present"):
        module.validate_model("htdemucs", repo)
    (repo / "htdemucs.th").write_bytes(b"model")
    assert module.validate_model("htdemucs", repo) == "single"
    with pytest.raises(module.SeparationError, match="Invalid local model"):
        module.validate_model("../remote", repo)


def test_selected_repo_rejects_symlinked_assets(tmp_path):
    audio, repo = setup_inputs(tmp_path)
    outside = tmp_path / "outside.th"
    outside.write_bytes(b"model")
    link = repo / "linked.th"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.SeparationError, match="symbolic links"):
        module.selected_repo(str(repo))


def test_analysis_uses_selected_local_repo_and_reports_music_stems(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(module, "probe_media", lambda *a: 60.0)
    def fake_extract(source, wav, ffmpeg, duration, timeout):
        assert duration == 60.0
        wav.write_bytes(b"RIFF" + b"\x00" * 64)
    monkeypatch.setattr(module, "extract_audio", fake_extract)
    captured = {}
    def fake_run(wav, local_repo, model, output, device, shifts, overlap, timeout):
        captured.update(repo=local_repo, model=model, device=device, shifts=shifts, overlap=overlap)
        track = output / model / "episode"
        track.mkdir(parents=True)
        for stem in ("vocals", "drums", "bass", "other"):
            (track / f"{stem}.wav").write_bytes(b"stem")
    monkeypatch.setattr(module, "run_demucs", fake_run)
    output = tmp_path / "separated"
    args = module.parser().parse_args([
        str(audio), "--repo", str(repo), "--model", "htdemucs",
        "--out", str(output), "--max-duration", "0"
    ])
    report = module.analyze(args)
    saved = json.loads((output / "separation-report.json").read_text(encoding="utf-8"))
    assert report == saved
    assert captured == {"repo": repo.resolve(), "model": "htdemucs",
                        "device": "cpu", "shifts": 1, "overlap": 0.25}
    assert report["stems"] == ["bass", "drums", "other", "vocals"]
    assert report["output_count"] == 4
    assert report["network_transfer"] is False
    assert report["model_download"] is False
    assert "not anime dialogue/music/effect separation" in report["limitations"][0]


def test_duration_limit_extracts_only_selected_prefix(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(module, "probe_media", lambda *a: 120.0)
    observed = {}
    def fake_extract(source, wav, ffmpeg, duration, timeout):
        observed["duration"] = duration
        wav.write_bytes(b"RIFF" + b"\x00" * 64)
    monkeypatch.setattr(module, "extract_audio", fake_extract)
    def fake_run(wav, local_repo, model, output, device, shifts, overlap, timeout):
        path = output / model / "track"
        path.mkdir(parents=True)
        (path / "vocals.wav").write_bytes(b"stem")
    monkeypatch.setattr(module, "run_demucs", fake_run)
    out = tmp_path / "limited"
    args = module.parser().parse_args([
        str(audio), "--repo", str(repo), "--model", "htdemucs",
        "--out", str(out), "--max-duration", "15"
    ])
    report = module.analyze(args)
    assert observed["duration"] == 15
    assert report["processed_duration_seconds"] == 15


def test_run_demucs_uses_only_local_repository_and_never_downloads(monkeypatch, tmp_path):
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    repo = tmp_path / "repo"
    repo.mkdir()
    out = tmp_path / "out"
    captured = {}
    def fake(command, **kwargs):
        captured["command"] = command
        captured["env"] = kwargs["env"]
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(module.subprocess, "run", fake)
    module.run_demucs(audio, repo, "htdemucs", out, "cpu", 1, 0.25, 0)
    command = captured["command"]
    assert "--repo" in command and str(repo) in command
    assert "--name" in command and command[command.index("--name") + 1] == "htdemucs"
    assert captured["env"]["HF_HUB_OFFLINE"] == "1"
    assert captured["env"]["TRANSFORMERS_OFFLINE"] == "1"


def test_existing_output_is_never_overwritten(tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    with pytest.raises(module.SeparationError, match="overwrite"):
        module.new_output(str(output))
