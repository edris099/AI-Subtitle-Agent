#!/usr/bin/env python3
"""Offline music-stem separation using an explicitly selected local Demucs model repository."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"
DEFAULT_MAX_DURATION = 30 * 60


class SeparationError(ValueError):
    pass


def selected_file(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError("Media input must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Media input is unavailable.") from exc
    if not path.is_file():
        raise SeparationError("Media input must be a regular file.")
    return path


def selected_repo(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError("Model repository must not be a symbolic link.")
    try:
        root = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Local Demucs model repository is unavailable.") from exc
    if not root.is_dir():
        raise SeparationError("Model repository must be a directory.")
    for item in root.rglob("*"):
        if item.is_symlink():
            raise SeparationError("Model repository must not contain symbolic links.")
        try:
            item.resolve(strict=True).relative_to(root)
        except (OSError, RuntimeError, ValueError) as exc:
            raise SeparationError("Model files must remain inside the selected repository.") from exc
    return root


def validate_model(name: str, repo: Path) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        raise SeparationError("Invalid local model name.")
    single = repo / f"{name}.th"
    bag = repo / f"{name}.yaml"
    if single.is_file() and not single.is_symlink():
        return "single"
    if not bag.is_file() or bag.is_symlink():
        raise SeparationError("Selected model is not present in the local Demucs repository.")
    try:
        yaml = importlib.import_module("yaml")
        data = yaml.safe_load(bag.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SeparationError("Could not read the local Demucs model manifest.") from exc
    models = data.get("models") if isinstance(data, dict) else None
    available = {p.stem.split("-", 1)[0] for p in repo.glob("*.th") if p.is_file()}
    if not isinstance(models, list) or not models or any(
            not isinstance(x, str) or x not in available for x in models):
        raise SeparationError("Local Demucs model manifest references missing checkpoints.")
    return "bag"


def new_output(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise SeparationError("Refusing to overwrite an existing output directory.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Output parent must already exist.") from exc
    if not parent.is_dir() or not raw.name:
        raise SeparationError("Invalid output directory.")
    return parent / raw.name


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def probe_media(path: Path, ffprobe: str, timeout: float) -> float:
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file",
            "-format_whitelist", MEDIA_FORMATS, "-show_entries",
            "format=duration:stream=codec_type", "-of", "json", str(path)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, shell=False,
                                timeout=timeout or None)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SeparationError("FFprobe could not inspect the selected media.") from exc
    if result.returncode or len(result.stdout) > 64 * 1024:
        raise SeparationError("FFprobe failed or returned excessive metadata.")
    try:
        data = json.loads(result.stdout.decode("utf-8"))
        duration = float(data["format"]["duration"])
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        raise SeparationError("Media duration metadata is invalid.") from exc
    if not any(s.get("codec_type") == "audio" for s in data.get("streams", [])):
        raise SeparationError("Selected media has no audio stream.")
    if not math.isfinite(duration) or duration <= 0:
        raise SeparationError("Media duration must be finite and positive.")
    return duration


def extract_audio(source: Path, output: Path, ffmpeg: str,
                  duration: float, timeout: float) -> None:
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS,
            "-i", str(source), "-t", str(duration), "-vn", "-sn", "-dn",
            "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le",
            "-f", "wav", "-n", str(output)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, shell=False,
                                timeout=timeout or None)
    except subprocess.TimeoutExpired as exc:
        raise SeparationError("Audio preparation timed out.") from exc
    except OSError as exc:
        raise SeparationError("FFmpeg could not be started.") from exc
    if result.returncode or not output.is_file() or output.stat().st_size <= 44:
        raise SeparationError("Could not prepare the selected audio segment.")


def run_demucs(audio: Path, repo: Path, model: str, output: Path,
                device: str, shifts: int, overlap: float, timeout: float) -> None:
    command = [sys.executable, "-m", "demucs.separate",
               "--repo", str(repo), "--name", model, "--out", str(output),
               "--device", device, "--shifts", str(shifts),
               "--overlap", str(overlap), "--jobs", "1", str(audio)]
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                shell=False, timeout=timeout or None, env=env)
    except subprocess.TimeoutExpired as exc:
        raise SeparationError("Local Demucs separation timed out.") from exc
    except OSError as exc:
        raise SeparationError("Local Demucs could not be started.") from exc
    if result.returncode:
        raise SeparationError("Local Demucs failed; no remote model fallback was attempted.")


def analyze(args: argparse.Namespace) -> dict:
    for value, name in ((args.max_duration, "duration"), (args.timeout, "timeout")):
        if not math.isfinite(value) or value < 0:
            raise SeparationError(f"Invalid {name} limit.")
    if args.shifts < 0 or not math.isfinite(args.overlap) or not 0 < args.overlap < 1:
        raise SeparationError("Shifts must be non-negative and overlap must be within (0, 1).")
    source = selected_file(args.input)
    repo = selected_repo(args.repo)
    kind = validate_model(args.model, repo)
    output = new_output(args.out)
    ffprobe, ffmpeg = shutil.which(args.ffprobe or "ffprobe"), shutil.which(args.ffmpeg or "ffmpeg")
    if not ffprobe or not ffmpeg:
        raise SeparationError("FFmpeg and FFprobe must already be available; installation is disabled.")
    duration = probe_media(source, ffprobe, args.timeout)
    processed = min(duration, args.max_duration) if args.max_duration else duration
    try:
        output.mkdir(parents=False, exist_ok=False)
        with tempfile.TemporaryDirectory(prefix="subtitlecraft-separate-") as td:
            wav = Path(td) / "audio-44k-stereo.wav"
            extract_audio(source, wav, ffmpeg, processed, args.timeout)
            run_demucs(wav, repo, args.model, output, args.device,
                       args.shifts, args.overlap, args.timeout)
        model_output = output / args.model
        files = sorted(p for p in model_output.rglob("*.wav") if p.is_file() and not p.is_symlink()) if model_output.is_dir() else []
        if not files:
            raise SeparationError("Demucs returned no WAV stems.")
        if any(p.is_symlink() for p in model_output.rglob("*")):
            raise SeparationError("Demucs output contains symbolic links.")
        stems = sorted({p.stem for p in files})
        report = {
            "schema": "subtitlecraft.music-stem-separation.v1",
            "status": "success",
            "input": {"filename": source.name, "sha256": digest(source),
                      "duration_seconds": round(duration, 3)},
            "model": {"name": args.model, "kind": kind, "repository": repo.name},
            "processed_duration_seconds": round(processed, 3),
            "stems": stems,
            "outputs": [str(p.relative_to(output)) for p in files],
            "output_count": len(files),
            "network_transfer": False,
            "model_download": False,
            "limitations": [
                "This is general music stem separation (for example vocals, drums, bass and other), not anime dialogue/music/effect separation.",
                "The vocals stem may contain singing and spoken voices; it does not isolate dialogue from songs or sound effects.",
                "Only the explicitly selected local Demucs repository and model are used; no download, install or remote fallback occurs.",
                "Audio quality, artifacts and suitability for subtitle transcription require human review.",
                "Model/checkpoint licensing and intended use must be checked by the user.",
            ],
        }
        report_path = output / "separation-report.json"
        with report_path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        return report
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Local music-stem separation from an existing Demucs model repository.")
    p.add_argument("input")
    p.add_argument("--repo", required=True, help="Existing local Demucs repository containing .th or .yaml files.")
    p.add_argument("--model", required=True, help="Exact local model name present in --repo.")
    p.add_argument("--out", required=True, help="New output directory; it must not already exist.")
    p.add_argument("--device", choices=("cpu", "cuda", "mps"), default="cpu")
    p.add_argument("--shifts", type=int, default=1)
    p.add_argument("--overlap", type=float, default=0.25)
    p.add_argument("--max-duration", type=float, default=DEFAULT_MAX_DURATION,
                   help="Seconds; 0 processes the full media file.")
    p.add_argument("--timeout", type=float, default=3600, help="External command timeout; 0 disables.")
    p.add_argument("--ffmpeg")
    p.add_argument("--ffprobe")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        report = analyze(args)
        print(json.dumps({"status": "success", "output_dir": Path(args.out).name,
                          "stems": report["stems"], "files": report["output_count"]},
                         ensure_ascii=False))
        return 0
    except (SeparationError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
