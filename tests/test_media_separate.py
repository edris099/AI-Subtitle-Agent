import importlib.util
import io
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


class FakeProcess:
    def __init__(self, returncode=0, stdout=b"ok", stderr=b""):
        self.returncode = returncode
        self.stdout = io.BytesIO(stdout)
        self.stderr = io.BytesIO(stderr)
        self.killed = False

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


def fake_demucs(command, **kwargs):
    command = list(command)
    output = Path(command[command.index("--out") + 1])
    track = output / "htdemucs" / "episode"
    track.mkdir(parents=True, exist_ok=True)
    for name in ("vocals.wav", "drums.wav", "bass.wav", "other.wav"):
        (track / name).write_bytes(b"RIFF")
    return FakeProcess()


def test_run_uses_explicit_local_repo_and_forces_offline_mode(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    seen = {}

    def run(command, **kwargs):
        seen["command"] = command
        seen["env"] = kwargs["env"]
        seen["shell"] = kwargs["shell"]
        seen["stdout_pipe"] = kwargs["stdout"]
        seen["stderr_pipe"] = kwargs["stderr"]
        return fake_demucs(command, **kwargs)

    monkeypatch.setattr(module.subprocess, "Popen", run)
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
    assert seen["stdout_pipe"] == module.subprocess.PIPE
    assert seen["stderr_pipe"] == module.subprocess.PIPE
    assert "--device" not in seen["command"]
    assert result["options"]["timeout_seconds"] == module.DEFAULT_TIMEOUT
    assert result["diagnostic_bytes_seen"] == 2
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

    monkeypatch.setattr(module.subprocess, "Popen", run)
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
    process = FakeProcess(returncode=None)
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **k: process)
    moments = iter([0.0, 2.0])
    monkeypatch.setattr(module.time, "monotonic", lambda: next(moments))
    result = module.separate(args_for(audio, repo, output, "--timeout", "1"))
    saved = json.loads((output / "separation-report.json").read_text(encoding="utf-8"))
    assert result == saved
    assert result["status"] == "failed"
    assert "timeout" in result["error"].lower()
    assert process.killed is True
    assert "stem_files" not in result


def test_nonzero_demucs_exit_is_reported_without_success(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **k: FakeProcess(returncode=7))
    result = module.separate(args_for(audio, repo, output))
    assert result["status"] == "failed"
    assert "status 7" in result["error"]
    assert result["network_transfer"] is False


def test_missing_output_stems_are_not_reported_as_success(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **k: FakeProcess(returncode=0))
    with pytest.raises(module.SeparationError, match="without producing"):
        module.separate(args_for(audio, repo, output))


def test_checksum_suffixed_demucs_weights_match_the_signature(tmp_path):
    repo = tmp_path / "checksummed-models"
    repo.mkdir()
    (repo / "955717e8-deadbeef.th").write_bytes(b"trusted model")
    assert module.selected_model_repo(str(repo), "955717e8") == repo.resolve()


def test_duplicate_checksummed_model_signatures_are_rejected(tmp_path):
    repo = tmp_path / "duplicate-models"
    repo.mkdir()
    (repo / "955717e8-deadbeef.th").write_bytes(b"model one")
    (repo / "955717e8-cafebabe.th").write_bytes(b"model two")
    with pytest.raises(module.SeparationError, match="duplicate weights"):
        module.selected_model_repo(str(repo), "955717e8")


def test_local_yaml_bag_can_resolve_checksummed_component_weights(tmp_path):
    repo = tmp_path / "bag-models"
    repo.mkdir()
    (repo / "htdemucs.yaml").write_text("models:\n  - 955717e8\n", encoding="utf-8")
    (repo / "955717e8-deadbeef.th").write_bytes(b"trusted model")
    assert module.selected_model_repo(str(repo), "htdemucs") == repo.resolve()


def test_diagnostic_output_cap_terminates_and_reports_child(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    process = FakeProcess(returncode=None, stdout=b"x" * 100)
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **k: process)
    result = module.separate(args_for(audio, repo, output, "--max-diagnostic-bytes", "10"))
    assert result["status"] == "failed"
    assert "output cap" in result["error"]
    assert result["diagnostic_bytes_seen"] == 100
    assert process.killed is True
    assert result["network_transfer"] is False



def test_stem_output_cap_terminates_child_and_reports_partial_bytes(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"
    process = FakeProcess(returncode=None)

    def popen(command, **kwargs):
        destination = Path(command[command.index("--out") + 1])
        (destination / "partial.wav").write_bytes(b"x" * 20)
        return process

    monkeypatch.setattr(module.subprocess, "Popen", popen)
    result = module.separate(args_for(audio, repo, output, "--max-output-bytes", "10"))
    assert result["status"] == "failed"
    assert "stem files" in result["error"]
    assert result["output_bytes_seen"] == 20
    assert process.killed is True
    assert result["model_download"] is False


def test_zero_output_cap_disables_the_local_disk_limit(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    output = tmp_path / "stems"

    def popen(command, **kwargs):
        destination = Path(command[command.index("--out") + 1])
        (destination / "large.wav").write_bytes(b"x" * 20)
        return FakeProcess(returncode=0)

    monkeypatch.setattr(module.subprocess, "Popen", popen)
    result = module.separate(args_for(audio, repo, output, "--max-output-bytes", "0"))
    assert result["status"] == "success"
    assert result["output_bytes_seen"] == 20
    assert result["stem_files"] == ["large.wav"]



def test_rejects_empty_or_non_hex_demucs_checksum_suffix(tmp_path):
    for filename in ("model-.th", "model-nothex.th", "model-" + "a" * 65 + ".th"):
        repo = tmp_path / filename.replace(".", "-")
        repo.mkdir()
        (repo / filename).write_bytes(b"model")
        with pytest.raises(module.SeparationError, match="checksum"):
            module.selected_model_repo(str(repo), "model")


def test_rejects_oversized_yaml_bag_before_demucs_launch(tmp_path, monkeypatch):
    audio, repo = setup_inputs(tmp_path)
    (repo / "htdemucs.yaml").write_bytes(b"x" * (module.MAX_BAG_BYTES + 1))
    with pytest.raises(module.SeparationError, match="256 KiB"):
        module.selected_model_repo(str(repo), "htdemucs")
    monkeypatch.setattr(module.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("Demucs must not launch"))
    with pytest.raises(module.SeparationError, match="256 KiB"):
        module.separate(args_for(audio, repo, tmp_path / "output"))


def test_model_repository_entry_count_is_bounded(tmp_path):
    repo = tmp_path / "crowded-models"
    repo.mkdir()
    for i in range(module.MAX_REPO_ENTRIES + 1):
        (repo / f"entry-{i}.txt").write_text("x", encoding="utf-8")
    with pytest.raises(module.SeparationError, match="too many entries"):
        module.selected_model_repo(str(repo), "htdemucs")
