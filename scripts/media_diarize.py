#!/usr/bin/env python3
"""Offline speaker diarization from an explicitly selected local pyannote pipeline."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"
DEFAULT_MAX_DURATION = 6 * 60 * 60


class DiarizeError(ValueError):
    pass


def selected_file(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise DiarizeError("Audio input must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DiarizeError("Audio input is unavailable.") from exc
    if not path.is_file():
        raise DiarizeError("Audio input must be a regular file.")
    return path


def selected_pipeline(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise DiarizeError("Model directory must not be a symbolic link.")
    try:
        root = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DiarizeError("Selected local model directory is unavailable.") from exc
    if not root.is_dir():
        raise DiarizeError("Selected model path must be a directory.")
    config = root / "config.yaml"
    if config.is_symlink() or not config.is_file():
        raise DiarizeError("Local pyannote pipeline must contain a regular config.yaml.")
    for item in root.rglob("*"):
        if item.is_symlink():
            raise DiarizeError("Model directory must not contain symbolic links.")
        try:
            item.resolve(strict=True).relative_to(root)
        except (OSError, RuntimeError, ValueError) as exc:
            raise DiarizeError("Model files must remain inside the selected directory.") from exc
    return root


def new_output(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise DiarizeError("Refusing to overwrite an existing report.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DiarizeError("Output parent must already exist.") from exc
    if not parent.is_dir() or not raw.name:
        raise DiarizeError("Invalid report output path.")
    return parent / raw.name


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def probe_audio(path: Path, ffprobe: str, timeout: float) -> float:
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file",
            "-format_whitelist", MEDIA_FORMATS, "-show_entries",
            "format=duration:stream=codec_type", "-of", "json", str(path)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, shell=False,
                                timeout=timeout or None)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DiarizeError("FFprobe could not inspect the selected audio.") from exc
    if result.returncode or len(result.stdout) > 64 * 1024:
        raise DiarizeError("FFprobe failed or returned excessive metadata.")
    try:
        data = json.loads(result.stdout.decode("utf-8"))
        duration = float(data["format"]["duration"])
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        raise DiarizeError("Audio duration metadata is invalid.") from exc
    if not any(s.get("codec_type") == "audio" for s in data.get("streams", [])):
        raise DiarizeError("Selected media has no audio stream.")
    if not math.isfinite(duration) or duration <= 0:
        raise DiarizeError("Audio duration must be finite and positive.")
    return duration


def extract_audio(source: Path, output: Path, ffmpeg: str,
                  duration: float, timeout: float) -> None:
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS,
            "-i", str(source), "-t", str(duration), "-vn", "-sn", "-dn",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            "-f", "wav", "-n", str(output)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, shell=False,
                                timeout=timeout or None)
    except subprocess.TimeoutExpired as exc:
        raise DiarizeError("Audio preparation timed out.") from exc
    except OSError as exc:
        raise DiarizeError("FFmpeg could not be started.") from exc
    if result.returncode or not output.is_file() or output.stat().st_size <= 44:
        raise DiarizeError("Could not prepare the selected audio segment.")


def load_pipeline(model_dir: Path, cache_dir: Path):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["PYANNOTE_METRICS_ENABLED"] = "0"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["HF_HOME"] = str(cache_dir)
    os.environ["HF_HUB_CACHE"] = str(cache_dir / "hub")
    os.environ["TRANSFORMERS_CACHE"] = str(cache_dir / "transformers")
    os.environ["HF_ASSETS_CACHE"] = str(cache_dir / "assets")
    try:
        module = importlib.import_module("pyannote.audio")
        pipeline = module.Pipeline.from_pretrained(str(model_dir))
    except Exception as exc:
        raise DiarizeError(
            "Could not load the selected local pyannote pipeline. "
            "Install no packages and download no models; verify the existing offline model."
        ) from exc
    if pipeline is None:
        raise DiarizeError("Selected local pyannote pipeline is incomplete.")
    return pipeline


def collect_turns(result, duration: float) -> list[dict]:
    annotation = getattr(result, "speaker_diarization", result)
    if not hasattr(annotation, "itertracks"):
        raise DiarizeError("Diarization model returned an unsupported annotation format.")
    raw = []
    for segment, _, speaker in annotation.itertracks(yield_label=True):
        start, end = float(segment.start), float(segment.end)
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise DiarizeError("Diarization model returned invalid speaker timestamps.")
        if end > duration + 0.05:
            raise DiarizeError("Diarization timestamp exceeds the processed audio duration.")
        label = str(speaker).strip()
        if not label or len(label) > 128:
            raise DiarizeError("Diarization model returned an invalid speaker label.")
        raw.append((start, end, label))
    raw.sort(key=lambda x: (x[0], x[1], x[2]))
    mapping = {}
    turns = []
    for start, end, label in raw:
        if label not in mapping:
            mapping[label] = f"speaker_{len(mapping) + 1}"
        turns.append({"start": round(start, 3), "end": round(end, 3),
                      "speaker": mapping[label]})
    return turns


def analyze(args: argparse.Namespace) -> dict:
    if not math.isfinite(args.max_duration) or args.max_duration < 0:
        raise DiarizeError("Maximum duration must be finite and non-negative.")
    if not math.isfinite(args.timeout) or args.timeout < 0:
        raise DiarizeError("Timeout must be finite and non-negative.")
    audio = selected_file(args.input)
    model = selected_pipeline(args.pipeline)
    output = new_output(args.out)
    ffprobe, ffmpeg = shutil.which(args.ffprobe or "ffprobe"), shutil.which(args.ffmpeg or "ffmpeg")
    if not ffprobe or not ffmpeg:
        raise DiarizeError("FFmpeg and FFprobe must already be available; installation is disabled.")
    duration = probe_audio(audio, ffprobe, args.timeout)
    processed = min(duration, args.max_duration) if args.max_duration else duration
    with tempfile.TemporaryDirectory(prefix="subtitlecraft-diarize-") as td:
        root = Path(td)
        source = audio
        if processed < duration:
            source = root / "audio-limited.wav"
            extract_audio(audio, source, ffmpeg, processed, args.timeout)
        cache = root / "empty-hf-cache"
        cache.mkdir()
        keys = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
                "PYANNOTE_METRICS_ENABLED", "HF_HUB_DISABLE_IMPLICIT_TOKEN", "HF_HOME",
                "HF_HUB_CACHE", "TRANSFORMERS_CACHE", "HF_ASSETS_CACHE")
        previous = {key: os.environ.get(key) for key in keys}
        try:
            pipeline = load_pipeline(model, cache)
            result = pipeline(str(source))
        except Exception as exc:
            if isinstance(exc, DiarizeError): raise
            raise DiarizeError("Local speaker diarization failed.") from exc
        finally:
            for key, value in previous.items():
                if value is None: os.environ.pop(key, None)
                else: os.environ[key] = value
        turns = collect_turns(result, processed)
    config = model / "config.yaml"
    report = {
        "schema": "subtitlecraft.speaker-diarization.v1",
        "status": "success",
        "input": {"filename": audio.name, "sha256": digest(audio),
                  "duration_seconds": round(duration, 3)},
        "pipeline": {"directory": model.name, "config_sha256": digest(config)},
        "processed_duration_seconds": round(processed, 3),
        "speaker_count": len({x["speaker"] for x in turns}),
        "turn_count": len(turns),
        "turns": turns,
        "overlap_policy": "Concurrent speaker turns are preserved as separate intervals.",
        "speaker_scope": "Speaker IDs are local to this recording and are not character identities.",
        "network_transfer": False,
        "model_download": False,
        "limitations": [
            "The selected local model must already exist and be licensed for the user's use.",
            "No model, package, token or remote service is requested or downloaded.",
            "Diarization estimates voice turns; it does not transcribe words or identify character names.",
            "Anime dialogue, dubbing, music, effects and overlapping speech require human review.",
            "Accuracy depends on the selected local pipeline and is not benchmarked by this tool.",
        ],
    }
    try:
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError as exc:
        raise DiarizeError("Refusing to overwrite an existing report.") from exc
    except OSError as exc:
        output.unlink(missing_ok=True)
        raise DiarizeError("Could not write diarization report.") from exc
    return report


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Offline speaker diarization with a selected local pyannote pipeline.")
    p.add_argument("input")
    p.add_argument("--pipeline", required=True, help="Existing local pyannote pipeline directory with config.yaml.")
    p.add_argument("--out", required=True)
    p.add_argument("--max-duration", type=float, default=DEFAULT_MAX_DURATION,
                   help="Seconds; 0 analyzes the full recording.")
    p.add_argument("--ffmpeg")
    p.add_argument("--ffprobe")
    p.add_argument("--timeout", type=float, default=900, help="External command timeout; 0 disables.")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        report = analyze(args)
        print(json.dumps({"status": "success", "report": Path(args.out).name,
                          "speakers": report["speaker_count"], "turns": report["turn_count"]},
                         ensure_ascii=False))
        return 0
    except (DiarizeError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
