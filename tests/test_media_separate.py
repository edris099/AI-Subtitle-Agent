import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_separate.py"
spec = importlib.util.spec_from_file_location("media_separate", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def setup_inputs(tmp_path, model_name="htdemucs"):
    audio = tmp_path / "episode.wav"
    audio.write_bytes(b"RIFF")
    repo = tmp_path / "models"
    repo.mkdir()
    (repo / f"{model_name}.th").write_bytes(b"trusted selected local model")
    return audio, repo


def args_for(audio, repo, out, *extra):
    return module.parser().parse_args([
        str(audio), "--repo", str(repo), "--model", "htdemucs",
        "--out-dir", str(out), *extra,
    ])


def fake_demucs(command, **kwargs):
    command = list(command)
    output = Path(command[command.index("--out") + 1])
    track = output / "htdemucs" / "episode"
    track.mkdir(parents=True, exist_ok=True)
    for name in ("vocals.wav", "drums.wav", "bass.wav", "other.wav"):
        (track / name).write_bytes(b"RIFF")
    kwargs["stdout"].write(b"ok")
    return type("Result", (), {"returncode": 0})()


def test_run_uses_explicit_local_repo_and_forces_offline_mode(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    seen = {}

    def run(command, **kwargs):
        seen["command"] = command
        seen["env"] = kwargs["env"]
        seen["shell"] = kwargs["shell"]
        seen["timeout"] = kwargs["timeout"]
        return fake_demucs(command, **kwargs)

    monkeypatch.setattr(module.subprocess, "run", run)
    result = module.separate(args_for(audio, repo, output))
    saved = json.loads((output / "separation-report.json").read_text(encoding="utf-8"))
    assert result == saved
    assert result["status"] == "success"
    assert len(result["stem_files"]) == 4
    assert all(x.startswith("htdemucs/episode/") for x in result["stem_files"])
    assert seen["command"][seen["command"].index("--repo") + 1] == str(repo.resolve())
    assert seen["command"][-1] == str(audio.resolve())
    assert seen["env"]["HF_HUB_OFFLINE"] == "1"
    assert seen["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert seen["env"]["WANDB_MODE"] == "offline"
    assert seen["shell"] is False
    assert seen["timeout"] == module.DEFAULT_TIMEOUT
    assert result["network_transfer"] is False
    assert result["model_download"] is False
    assert result["source_modified"] is False


def test_vocals_mode_and_segment_option_are_passed_exactly(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    seen = {}

    def run(command, **kwargs):
        seen["command"] = command
        return fake_demucs(command, **kwargs)

    monkeypatch.setattr(module.subprocess, "run", run)
    result = module.separate(args_for(
        audio, repo, output, "--mode", "vocals-vs-rest", "--segment", "7",
        "--device", "cpu",
    ))
    command = seen["command"]
    assert command[command.index("--two-stems") + 1] == "vocals"
    assert command[command.index("--segment") + 1] == "7"
    assert command[command.index("--device") + 1] == "cpu"
    assert result["options"]["mode"] == "vocals-vs-rest"


def test_selected_audio_rejects_symlink_and_unsupported_video(tmp_path):
    audio, repo = setup_inputs(tmp_path)
    link = tmp_path / "episode-link.wav"
    try:
        link.symlink_to(audio)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.SeparationError, match="symbolic link"):
        module.selected_audio(str(link))
    video = tmp_path / "episode.mp4"
    video.write_bytes(b"video")
    with pytest.raises(module.SeparationError, match="audio-file extension"):
        module.selected_audio(str(video))


def test_selected_model_repo_rejects_symlinked_assets_and_missing_model(tmp_path):
    audio, repo = setup_inputs(tmp_path)
    with pytest.raises(module.SeparationError, match="not present"):
        module.selected_model_repo(str(repo), "unknown-model")
    outside = tmp_path / "outside.th"
    outside.write_bytes(b"model")
    link = repo / "linked.th"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation unavailable.")
    with pytest.raises(module.SeparationError, match="symbolic links"):
        module.selected_model_repo(str(repo), "htdemucs")


def test_existing_output_directory_is_never_overwritten(tmp_path):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(module.SeparationError, match="overwrite"):
        module.separate(args_for(audio, repo, output))
    assert (output / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_timeout_is_reported_without_claiming_stems(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"

    def run(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(module.subprocess, "run", run)
    result = module.separate(args_for(audio, repo, output, "--timeout", "1"))
    saved = json.loads((output / "separation-report.json").read_text(encoding="utf-8"))
    assert result == saved
    assert result["status"] == "failed"
    assert "timeout" in result["error"].lower()
    assert "stem_files" not in result


def test_nonzero_demucs_exit_is_reported_without_success(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    monkeypatch.setattr(module.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 7})())
    result = module.separate(args_for(audio, repo, output))
    assert result["status"] == "failed"
    assert "status 7" in result["error"]
    assert result["network_transfer"] is False


def test_missing_output_stems_are_not_reported_as_success(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    monkeypatch.setattr(module.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0})())
    with pytest.raises(module.SeparationError, match="without producing"):
        module.separate(args_for(audio, repo, output))
