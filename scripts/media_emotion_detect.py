#!/usr/bin/env python3
"""Offline audio-emotion candidate scoring from an explicitly selected local classifier."""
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
import wave
from pathlib import Path

MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"
DEFAULT_MAX_DURATION = 6 * 60 * 60
DEFAULT_MAX_WINDOWS = 10_000
ALIASES = {
    "ang": "anger", "angry": "anger", "anger": "anger",
    "hap": "happiness", "happy": "happiness", "happiness": "happiness",
    "sad": "sadness", "sadness": "sadness",
    "neu": "neutral", "neutral": "neutral",
    "fearful": "fear", "fear": "fear",
    "disgusted": "disgust", "disgust": "disgust",
    "surprised": "surprise", "surprise": "surprise",
    "excited": "excitement", "excitement": "excitement",
    "calm": "calm",
}


class EmotionError(ValueError):
    pass


def selected_file(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise EmotionError("Media input must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EmotionError("Media input is unavailable.") from exc
    if not path.is_file():
        raise EmotionError("Media input must be a regular file.")
    return path


def selected_model(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise EmotionError("Model directory must not be a symbolic link.")
    try:
        root = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EmotionError("Local emotion model directory is unavailable.") from exc
    if not root.is_dir():
        raise EmotionError("Model path must be a directory.")
    weights = []
    for item in root.rglob("*"):
        if item.is_symlink():
            raise EmotionError("Model directory must not contain symbolic links.")
        try:
            item.resolve(strict=True).relative_to(root)
        except (OSError, RuntimeError, ValueError) as exc:
            raise EmotionError("Model files must stay inside the selected directory.") from exc
        if item.is_file() and (item.name.endswith(".safetensors") or item.name in {
                "pytorch_model.bin", "model.safetensors.index.json",
                "pytorch_model.bin.index.json"}):
            weights.append(item)
    config = root / "config.json"
    if config.is_symlink() or not config.is_file() or not weights:
        raise EmotionError("Local model needs config.json and existing model weights.")
    return root


def new_output(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise EmotionError("Refusing to overwrite an existing report.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EmotionError("Output parent must already exist.") from exc
    if not parent.is_dir() or not raw.name:
        raise EmotionError("Invalid report output path.")
    return parent / raw.name


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def model_manifest(root: Path) -> list[dict]:
    files = sorted(p for p in root.rglob("*") if p.is_file())
    return [{"path": str(p.relative_to(root)), "bytes": p.stat().st_size} for p in files]


def load_classifier(model_dir: Path, cache_dir: Path):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["HF_HOME"] = str(cache_dir)
    os.environ["HF_HUB_CACHE"] = str(cache_dir / "hub")
    os.environ["TRANSFORMERS_CACHE"] = str(cache_dir / "transformers")
    os.environ["HF_ASSETS_CACHE"] = str(cache_dir / "assets")
    try:
        transformers = importlib.import_module("transformers")
        torch = importlib.import_module("torch")
        extractor = transformers.AutoFeatureExtractor.from_pretrained(
            str(model_dir), local_files_only=True, trust_remote_code=False)
        model = transformers.AutoModelForAudioClassification.from_pretrained(
            str(model_dir), local_files_only=True, trust_remote_code=False)
    except Exception as exc:
        raise EmotionError("Could not load the selected local audio-classification model; no download or install was attempted.") from exc
    if getattr(model.config, "id2label", None) is None:
        raise EmotionError("Selected model has no id2label emotion mapping.")
    mapping = model.config.id2label
    try:
        count = model.config.num_labels
        if isinstance(count, bool) or not isinstance(count, int) or count < 2 or not isinstance(mapping, dict):
            raise ValueError
        labels = {int(k): str(v).strip() for k, v in mapping.items()}
    except (TypeError, ValueError, AttributeError) as exc:
        raise EmotionError("Selected model has an invalid emotion label map.") from exc
    expected = set(range(count))
    if set(labels) != expected:
        raise EmotionError("Model label IDs do not match its configured output count.")
    categories = {i: ALIASES[label.casefold()] for i, label in labels.items()
                  if label.casefold() in ALIASES}
    if len(categories) < 2:
        raise EmotionError("Selected model must expose at least two recognized emotion labels.")
    sample_rate = getattr(extractor, "sampling_rate", None)
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate < 8000:
        raise EmotionError("Selected feature extractor has an unsupported sample rate.")
    try:
        model.to("cpu")
        model.eval()
    except Exception as exc:
        raise EmotionError("Selected local model could not be prepared for CPU inference.") from exc
    return extractor, model, torch, labels, categories, sample_rate


def probe_media(path: Path, ffprobe: str, timeout: float) -> float:
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file",
            "-format_whitelist", MEDIA_FORMATS, "-show_entries",
            "format=duration:stream=codec_type", "-of", "json", str(path)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, shell=False, timeout=timeout or None)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise EmotionError("FFprobe could not inspect selected media.") from exc
    if result.returncode or len(result.stdout) > 64 * 1024:
        raise EmotionError("FFprobe failed or returned excessive metadata.")
    try:
        data = json.loads(result.stdout.decode("utf-8"))
        duration = float(data["format"]["duration"])
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        raise EmotionError("Media duration metadata is invalid.") from exc
    if not any(s.get("codec_type") == "audio" for s in data.get("streams", [])):
        raise EmotionError("Selected media has no audio stream.")
    if not math.isfinite(duration) or duration <= 0:
        raise EmotionError("Media duration must be finite and positive.")
    return duration


def extract_audio(source: Path, output: Path, ffmpeg: str,
                  duration: float, sample_rate: int, timeout: float) -> None:
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS,
            "-i", str(source), "-t", str(duration), "-vn", "-sn", "-dn",
            "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le",
            "-f", "wav", "-n", str(output)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, shell=False,
                                timeout=timeout or None)
    except subprocess.TimeoutExpired as exc:
        raise EmotionError("Audio preparation timed out.") from exc
    except OSError as exc:
        raise EmotionError("FFmpeg could not be started.") from exc
    if result.returncode or not output.is_file() or output.stat().st_size <= 44:
        raise EmotionError("Could not prepare selected audio.")


def classify_window(samples, extractor, model, torch, sample_rate: int,
                    labels: dict, categories: dict, top_k: int) -> list[dict]:
    try:
        inputs = extractor(samples, sampling_rate=sample_rate,
                           return_tensors="pt", padding=True)
        with torch.inference_mode():
            logits = model(**inputs).logits
            probs = torch.softmax(logits, dim=-1)[0].detach().cpu().tolist()
    except Exception as exc:
        raise EmotionError("Local emotion inference failed.") from exc
    if len(probs) != len(labels) or any(not math.isfinite(float(x)) for x in probs):
        raise EmotionError("Model returned invalid emotion scores.")
    order = sorted(categories, key=lambda i: float(probs[i]), reverse=True)[:top_k]
    return [{"label": labels[i], "category": categories[i],
             "score": round(float(probs[i]), 6)} for i in order]


def analyze(args: argparse.Namespace) -> dict:
    for value, name in ((args.max_duration, "duration"), (args.max_windows, "window"),
                        (args.window_seconds, "window size"), (args.hop_seconds, "hop"),
                        (args.timeout, "timeout")):
        if not math.isfinite(value) or value < 0:
            raise EmotionError(f"Invalid {name} limit.")
    if args.window_seconds <= 0 or args.hop_seconds <= 0 or args.top_k < 1:
        raise EmotionError("Window/hop must be positive and top-k must be positive.")
    media = selected_file(args.input)
    model_dir = selected_model(args.model)
    output = new_output(args.out)
    ffprobe, ffmpeg = shutil.which(args.ffprobe or "ffprobe"), shutil.which(args.ffmpeg or "ffmpeg")
    if not ffprobe or not ffmpeg:
        raise EmotionError("FFmpeg and FFprobe must already be available; installation is disabled.")
    try:
        import numpy as np
    except Exception as exc:
        raise EmotionError("NumPy must already be installed.") from exc
    with tempfile.TemporaryDirectory(prefix="subtitlecraft-emotion-") as td:
        root = Path(td)
        cache = root / "empty-hf-cache"
        cache.mkdir()
        keys = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
                "HF_HUB_DISABLE_IMPLICIT_TOKEN", "HF_HOME", "HF_HUB_CACHE",
                "TRANSFORMERS_CACHE", "HF_ASSETS_CACHE")
        previous = {key: os.environ.get(key) for key in keys}
        try:
            extractor, model, torch, labels, categories, sample_rate = load_classifier(model_dir, cache)
            duration = probe_media(media, ffprobe, args.timeout)
            processed = min(duration, args.max_duration) if args.max_duration else duration
            wav_path = root / "audio-emotion.wav"
            extract_audio(media, wav_path, ffmpeg, processed, sample_rate, args.timeout)
            windows = []
            window_samples = max(1, int(round(args.window_seconds * sample_rate)))
            hop_samples = max(1, int(round(args.hop_seconds * sample_rate)))
            with wave.open(str(wav_path), "rb") as wav:
                if wav.getnchannels() != 1 or wav.getframerate() != sample_rate or wav.getsampwidth() != 2:
                    raise EmotionError("Prepared audio does not match the selected classifier sample format.")
                total = wav.getnframes()
                starts = list(range(0, total, hop_samples))
                if args.max_windows and len(starts) > args.max_windows:
                    raise EmotionError(f"Audio requires {len(starts)} windows; configured cap is {args.max_windows}.")
                for start in starts:
                    wav.setpos(start)
                    raw = wav.readframes(window_samples)
                    values = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
                    available = len(values)
                    if available == 0:
                        continue
                    if available < window_samples:
                        values = np.pad(values, (0, window_samples - available))
                    scores = classify_window(values, extractor, model, torch, sample_rate,
                                              labels, categories, args.top_k)
                    windows.append({"start": round(start / sample_rate, 3),
                                    "end": round(min(processed, (start + available) / sample_rate), 3),
                                    "padded": available < window_samples,
                                    "candidates": scores})
        except (OSError, EOFError, wave.Error) as exc:
            raise EmotionError("Prepared audio could not be decoded.") from exc
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
    report = {
        "schema": "subtitlecraft.audio-emotion-candidates.v1",
        "status": "success",
        "input": {"filename": media.name, "sha256": file_digest(media),
                  "duration_seconds": round(duration, 3)},
        "model": {"directory": model_dir.name, "config_sha256": file_digest(model_dir / "config.json"),
                  "files": model_manifest(model_dir), "sample_rate": sample_rate,
                  "labels": {str(key): value for key, value in labels.items()}},
        "processed_duration_seconds": round(processed, 3),
        "window_seconds": args.window_seconds,
        "hop_seconds": args.hop_seconds,
        "window_count": len(windows),
        "windows": windows,
        "network_transfer": False,
        "model_download": False,
        "limitations": [
            "Labels are generic model emotion candidates, not validated measures of a character's inner state.",
            "Scores are not calibrated probabilities; acting, dubbing, music, effects and language can change predictions.",
            "A window may contain multiple speakers or mixed vocal styles; results are not speaker-specific unless reviewed with separate diarization.",
            "Anime and dubbed dialogue accuracy is unbenchmarked and requires human review.",
            "Only the explicitly selected local model directory is used; no cache fallback, token, download or remote inference is permitted.",
        ],
    }
    try:
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError as exc:
        raise EmotionError("Refusing to overwrite an existing report.") from exc
    except OSError as exc:
        output.unlink(missing_ok=True)
        raise EmotionError("Could not write emotion report.") from exc
    return report


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Offline audio-emotion candidate scoring from an existing local classifier.")
    p.add_argument("input")
    p.add_argument("--model", required=True, help="Local Transformers audio-classification model directory.")
    p.add_argument("--out", required=True)
    p.add_argument("--max-duration", type=float, default=DEFAULT_MAX_DURATION,
                   help="Seconds; 0 processes the full media file.")
    p.add_argument("--max-windows", type=int, default=DEFAULT_MAX_WINDOWS,
                   help="Inference windows; 0 disables the cap.")
    p.add_argument("--window-seconds", type=float, default=4.0)
    p.add_argument("--hop-seconds", type=float, default=2.0)
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--timeout", type=float, default=900, help="FFmpeg/FFprobe timeout; 0 disables.")
    p.add_argument("--ffmpeg")
    p.add_argument("--ffprobe")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        report = analyze(args)
        print(json.dumps({"status": "success", "report": Path(args.out).name,
                          "windows": report["window_count"]}, ensure_ascii=False))
        return 0
    except (EmotionError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
