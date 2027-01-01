import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "media_separate.py"
spec = importlib.util.spec_from_file_location("media_separate", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FakeAudio:
    def __init__(self, value):
        self.value = value
    def __add__(self, other):
        return FakeAudio(self.value + other.value)


def install_fake_demucs(monkeypatch, repo, calls):
    api = types.ModuleType("demucs.api")
    api.list_models = lambda path: (calls.update(list_repo=path) or {
        "single": {"htdemucs": object()}, "bag": {}
    })
    class Separator:
        samplerate = 44100
        def __init__(self, **kwargs):
            calls["separator"] = kwargs
        def separate_audio_file(self, source):
            calls["source"] = source
            return None, {"vocals": FakeAudio(1), "drums": FakeAudio(2),
                          "bass": FakeAudio(3), "other": FakeAudio(4)}
    api.Separator = Separator
    def save_audio(audio, path, **kwargs):
        calls.setdefault("saved", []).append((Path(path).name, audio.value, kwargs))
        Path(path).write_bytes(str(audio.value).encode("ascii"))
    api.save_audio = save_audio
    demucs = types.ModuleType("demucs")
    demucs.__path__ = []
    monkeypatch.setitem(sys.modules, "demucs", demucs)
    monkeypatch.setitem(sys.modules, "demucs.api", api)
    torch = types.ModuleType("torch")
    torch.cuda = types.SimpleNamespace(is_available=lambda: False)
    monkeypatch.setitem(sys.modules, "torch", torch)


def make_paths(tmp_path):
    source = tmp_path / "episode.wav"
    source.write_bytes(b"local audio")
    repo = tmp_path / "models"
    repo.mkdir()
    (repo / "model.th").write_bytes(b"local trusted model")
    return source, repo


def test_vocals_mode_uses_only_explicit_local_model_repo_and_writes_new_stems(tmp_path, monkeypatch):
    source, repo = make_paths(tmp_path)
    out = tmp_path / "separated"
    calls = {}
    install_fake_demucs(monkeypatch, repo, calls)
    args = module.parser().parse_args([
        str(source), "--model-repo", str(repo), "--out-dir", str(out),
        "--mode", "vocals"
    ])
    result = module.convert(args)
    assert calls["list_repo"] == repo.resolve()
    assert calls["separator"]["repo"] == repo.resolve()
    assert calls["source"] == source.resolve()
    assert {item[0] for item in calls["saved"]} == {"vocals.wav", "accompaniment.wav"}
    assert result["network_transfer"] is False
    assert result["model_download"] is False
    assert json.loads((out / "separation-report.json").read_text())["model"] == "htdemucs"


def test_missing_model_fails_without_calling_separator_or_downloading(tmp_path, monkeypatch):
    source, repo = make_paths(tmp_path)
    out = tmp_path / "separated"
    calls = {}
    install_fake_demucs(monkeypatch, repo, calls)
    api = sys.modules["demucs.api"]
    api.list_models = lambda path: {"single": {}, "bag": {}}
    with pytest.raises(module.SeparationError, match="no download"):
        module.convert(module.parser().parse_args([
            str(source), "--model-repo", str(repo), "--out-dir", str(out)
        ]))
    assert "separator" not in calls
    assert not out.exists()


def test_existing_output_directory_and_symlinked_input_are_rejected(tmp_path):
    source, repo = make_paths(tmp_path)
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(module.SeparationError, match="overwrite"):
        module.output_directory(str(existing))
    link = tmp_path / "alias.wav"
    try:
        link.symlink_to(source)
    except OSError:
        pytest.skip("Symlink creation is not available on this platform.")
    with pytest.raises(module.SeparationError, match="symbolic link"):
        module.file_path(str(link), "Audio input")


@pytest.mark.parametrize("kwargs", [
    {"jobs": -1}, {"shifts": -1}, {"overlap": float("nan")},
    {"overlap": 1.0}, {"segment": 0}, {"device": "mps"},
])
def test_invalid_resource_options_are_rejected(tmp_path, kwargs):
    values = {"model": "htdemucs", "mode": "vocals", "jobs": 0, "shifts": 1,
              "overlap": 0.25, "segment": None, "device": "auto"}
    values.update(kwargs)
    args = types.SimpleNamespace(**values)
    with pytest.raises(module.SeparationError):
        module.parse_options(args)
