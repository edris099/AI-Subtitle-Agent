#!/usr/bin/env python3
"""Offline YAMNet/TFLite event scoring for an explicitly selected local model."""
from __future__ import annotations

import argparse
import csv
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
from typing import Any

DEFAULT_SAMPLE_RATE = 16_000
DEFAULT_WINDOW_SECONDS = 0.96
DEFAULT_HOP_SECONDS = 0.48
DEFAULT_MAX_WINDOWS = 10_000
DEFAULT_MAX_DURATION = 6 * 60 * 60
MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"


class EventError(ValueError):
    pass


def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise EventError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EventError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise EventError(f"{label} must be a regular file.")
    return path


def new_output(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise EventError("Refusing to overwrite an existing report.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EventError("Report parent directory must already exist.") from exc
    if not parent.is_dir() or not raw.name:
        raise EventError("Invalid report output path.")
    return parent / raw.name


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def class_names(path: Path) -> list[str]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or not {"index", "display_name"}.issubset(reader.fieldnames):
                raise EventError("Class-map CSV must contain index and display_name columns.")
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as exc:
        raise EventError("Class-map CSV is unreadable.") from exc
    try:
        indexed = [(int(row["index"]), str(row["display_name"]).strip()) for row in rows]
    except (KeyError, TypeError, ValueError) as exc:
        raise EventError("Class-map CSV contains an invalid class index.") from exc
    if not indexed:
        raise EventError("Class-map CSV is empty.")
    indexed.sort(key=lambda item: item[0])
    if [index for index, _ in indexed] != list(range(len(indexed))):
        raise EventError("Class-map indices must be unique, zero-based and contiguous.")
    if any(not name for _, name in indexed):
        raise EventError("Class-map display_name values must be non-empty.")
    return [name for _, name in indexed]

def create_interpreter(model: Path):
    errors = []
    try:
        module = importlib.import_module("tflite_runtime.interpreter")
        return module.Interpreter(model_path=str(model)), "tflite_runtime"
    except Exception as exc:
        errors.append(type(exc).__name__)
    try:
        tf = importlib.import_module("tensorflow")
        return tf.lite.Interpreter(model_path=str(model)), "tensorflow.lite"
    except Exception as exc:
        errors.append(type(exc).__name__)
    raise EventError("No existing TFLite runtime is available; no package installation was attempted. " +
                     ", ".join(errors))


def quantize_input(values, detail):
    dtype = detail["dtype"]
    if dtype in (getattr(__import__("numpy"), "float32"), getattr(__import__("numpy"), "float64")):
        return values.astype(dtype)
    scale, zero = detail.get("quantization", (0.0, 0))
    if not scale:
        raise EventError("Quantized model input has no usable scale.")
    np = importlib.import_module("numpy")
    info = np.iinfo(dtype)
    return np.clip(np.rint(values / scale + zero), info.min, info.max).astype(dtype)


def dequantize_output(values, detail):
    np = importlib.import_module("numpy")
    values = np.asarray(values)
    if np.issubdtype(values.dtype, np.integer):
        scale, zero = detail.get("quantization", (0.0, 0))
        if not scale:
            raise EventError("Quantized model output has no usable scale.")
        return (values.astype(np.float32) - float(zero)) * float(scale)
    return values.astype(np.float32)


def load_model(model: Path, label_count: int, requested_samples: int):
    np = importlib.import_module("numpy")
    interpreter, runtime_name = create_interpreter(model)
    inputs = interpreter.get_input_details()
    if len(inputs) != 1:
        raise EventError("The selected YAMNet-compatible TFLite model must have one waveform input.")
    detail = inputs[0]
    shape = [int(x) for x in detail["shape"]]
    signature = [int(x) for x in detail.get("shape_signature", shape)]
    if len(shape) == 1:
        sample_count = shape[0] if shape[0] > 1 else requested_samples
        desired_shape = [sample_count]
    elif len(shape) == 2 and shape[0] in (1, -1):
        sample_count = shape[1] if shape[1] > 1 else requested_samples
        desired_shape = [1, sample_count]
    else:
        raise EventError("Unsupported TFLite waveform input shape.")
    dynamic = any(x < 0 for x in signature) or any(x == 1 for x in shape)
    if dynamic and hasattr(interpreter, "resize_tensor_input"):
        interpreter.resize_tensor_input(detail["index"], desired_shape, strict=False)
    interpreter.allocate_tensors()
    inputs = interpreter.get_input_details()
    detail = inputs[0]
    sample_count = int(detail["shape"][-1])
    if sample_count <= 0:
        raise EventError("Could not determine model waveform window length.")
    outputs = interpreter.get_output_details()
    score_candidates = [item for item in outputs
                        if int(item["shape"][-1]) == label_count]
    if len(score_candidates) != 1:
        raise EventError("Selected model output does not uniquely match the supplied class-map length.")
    return interpreter, runtime_name, detail, score_candidates[0], sample_count


def extract_audio(source: Path, output: Path, ffmpeg: str, timeout: float) -> None:
    if not math.isfinite(timeout) or timeout < 0:
        raise EventError("FFmpeg timeout must be finite and non-negative; zero disables the inner timeout.")
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
               "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS, "-i", str(source), "-vn", "-sn", "-dn",
               "-ac", "1", "-ar", str(DEFAULT_SAMPLE_RATE), "-c:a", "pcm_s16le",
               "-f", "wav", "-n", str(output)]
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, shell=False, timeout=timeout or None)
    except subprocess.TimeoutExpired as exc:
        raise EventError("FFmpeg audio preparation exceeded the configured timeout.") from exc
    except OSError as exc:
        raise EventError("FFmpeg could not be started.") from exc
    if result.returncode or not output.is_file():
        raise EventError(f"FFmpeg audio preparation failed ({result.returncode}).")


def model_scores(interpreter, input_detail, output_detail, samples):
    np = importlib.import_module("numpy")
    values = np.asarray(samples, dtype=np.float32)
    target_shape = [int(x) for x in input_detail["shape"]]
    values = values.reshape(target_shape)
    interpreter.set_tensor(input_detail["index"], quantize_input(values, input_detail))
    interpreter.invoke()
    raw = interpreter.get_tensor(output_detail["index"])
    scores = dequantize_output(raw, output_detail).reshape(-1)
    if scores.size != int(output_detail["shape"][-1]) or not np.all(np.isfinite(scores)):
        raise EventError("Model returned invalid class scores.")
    return scores


def merge_event_windows(values: list[dict[str, float]], gap: float = 0.05) -> list[dict[str, float]]:
    ordered = sorted(values, key=lambda x: x["start"])
    merged = []
    for item in ordered:
        if not merged or item["start"] > merged[-1]["end"] + gap:
            merged.append({"start": item["start"], "end": item["end"],
                           "scores": [item["score"]]})
        else:
            merged[-1]["end"] = max(merged[-1]["end"], item["end"])
            merged[-1]["scores"].append(item["score"])
    return [{"start": round(item["start"], 3), "end": round(item["end"], 3),
             "window_count": len(item["scores"]),
             "max_score": max(item["scores"]),
             "mean_score": sum(item["scores"]) / len(item["scores"])}
            for item in merged]


def analyze(args: argparse.Namespace) -> dict[str, Any]:
    if args.max_duration < 0 or args.max_windows < 0 or args.top_k < 1:
        raise EventError("Duration/window limits must be non-negative and top-k must be positive.")
    if not math.isfinite(args.threshold) or not 0 <= args.threshold <= 1:
        raise EventError("Threshold must be finite and within [0, 1].")
    if not math.isfinite(args.ffmpeg_timeout) or args.ffmpeg_timeout < 0:
        raise EventError("FFmpeg timeout must be finite and non-negative.")
    source = selected_file(args.input, "Selected media")
    model = selected_file(args.model, "TFLite model")
    labels_file = selected_file(args.labels, "Class-map CSV")
    output = new_output(args.out)
    labels = class_names(labels_file)
    np = importlib.import_module("numpy")
    interpreter, runtime_name, input_detail, output_detail, window = load_model(
        model, len(labels), int(round(DEFAULT_WINDOW_SECONDS * DEFAULT_SAMPLE_RATE))
    )
    ffmpeg = shutil.which(args.ffmpeg or "ffmpeg")
    if not ffmpeg:
        raise EventError("FFmpeg is unavailable; automatic installation is disabled.")
    with tempfile.TemporaryDirectory(prefix="subtitlecraft-yamnet-") as td:
        wav_path = Path(td) / "audio-16k-mono.wav"
        extract_audio(source, wav_path, ffmpeg, args.ffmpeg_timeout)
        try:
            with wave.open(str(wav_path), "rb") as wav:
                if (wav.getnchannels() != 1 or wav.getframerate() != DEFAULT_SAMPLE_RATE
                        or wav.getsampwidth() != 2 or wav.getcomptype() != "NONE"):
                    raise EventError("Prepared audio is not 16 kHz mono PCM16.")
                total_samples = wav.getnframes()
                duration = total_samples / DEFAULT_SAMPLE_RATE
                if args.max_duration and duration > args.max_duration:
                    duration = args.max_duration
                    total_samples = min(total_samples, int(duration * DEFAULT_SAMPLE_RATE))
                hop = max(1, window // 2)
                starts = list(range(0, total_samples, hop))
                starts = [start for start in starts if start < total_samples]
                if args.max_windows and len(starts) > args.max_windows:
                    raise EventError(f"Audio requires {len(starts)} windows; configured cap is {args.max_windows}.")
                frames = []
                merged: dict[str, list[dict[str, float]]] = {}
                categories = ["Music", "Speech", "Conversation", "Singing", "Laughter",
                              "Crying, sobbing", "Shout", "Whispering"]
                for start in starts:
                    wav.setpos(start)
                    raw = wav.readframes(window)
                    values = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
                    available = len(values)
                    if not available:
                        continue
                    if available < window:
                        values = np.pad(values, (0, window - available))
                    scores = model_scores(interpreter, input_detail, output_detail, values)
                    order = np.argsort(scores)[::-1][:args.top_k]
                    top = [{"label": labels[int(i)], "score": float(scores[int(i)])} for i in order]
                    begin = start / DEFAULT_SAMPLE_RATE
                    end = min(duration, (start + min(available, window)) / DEFAULT_SAMPLE_RATE)
                    frames.append({"start": round(begin, 3), "end": round(end, 3),
                                   "padded": available < window, "top": top})
                    for label in categories:
                        idx = next((i for i, name in enumerate(labels) if name.casefold() == label.casefold()), None)
                        if idx is None or float(scores[idx]) < args.threshold:
                            continue
                        merged.setdefault(label, []).append({"start": begin, "end": end,
                                                              "score": float(scores[idx])})
        except (OSError, EOFError, wave.Error) as exc:
            raise EventError("Prepared WAV could not be decoded.") from exc
    events = [{"label": label, "segments": merge_event_windows(values)}
               for label, values in merged.items()]
    report = {
        "schema": "subtitlecraft.audio-event-report.v1",
        "status": "success",
        "input": {"filename": source.name, "sha256": digest(source)},
        "model": {"filename": model.name, "sha256": digest(model),
                  "runtime": runtime_name, "class_count": len(labels),
                  "window_samples": window, "window_seconds": round(window / DEFAULT_SAMPLE_RATE, 4),
                  "hop_seconds": round(hop / DEFAULT_SAMPLE_RATE, 4)},
        "audio": {"sample_rate": DEFAULT_SAMPLE_RATE, "channels": 1,
                  "duration_seconds_analyzed": round(duration, 3),
                  "windows_analyzed": len(frames)},
        "event_segments": events,
        "windows": frames,
        "threshold": args.threshold,
        "limitations": [
            "YAMNet predicts general AudioSet event classes; it is not anime-trained and does not provide calibrated probabilities.",
            "Music, speech, singing and vocal-event tags are candidate labels; overlap, effects and soundtrack mixing can confuse classes.",
            "This report is a sound-event aid, not speech transcription, source separation or proof that all dialogue was captured.",
            "Only the explicitly selected local TFLite model and labels file are used; no model download, network inference or package installation occurs.",
        ],
        "network_transfer": False,
        "model_download": False,
    }
    fd = None
    created = False
    try:
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            fd = None
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError as exc:
        raise EventError("Refusing to overwrite an existing report.") from exc
    except OSError as exc:
        if fd is not None:
            os.close(fd)
        if created:
            output.unlink(missing_ok=True)
        raise EventError("Could not write private event report.") from exc
    return report


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Local TFLite audio-event scoring with a selected YAMNet-compatible model.")
    p.add_argument("input")
    p.add_argument("--model", required=True, help="Existing local YAMNet-compatible .tflite model.")
    p.add_argument("--labels", required=True, help="Existing local class-map CSV with a display_name column.")
    p.add_argument("--out", required=True)
    p.add_argument("--ffmpeg")
    p.add_argument("--ffmpeg-timeout", type=float, default=900)
    p.add_argument("--max-duration", type=float, default=21_600, help="Seconds; 0 analyzes the full prepared audio.")
    p.add_argument("--max-windows", type=int, default=DEFAULT_MAX_WINDOWS, help="Inference windows; 0 disables the cap.")
    p.add_argument("--threshold", type=float, default=0.25)
    p.add_argument("--top-k", type=int, default=5)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = analyze(args)
        print(json.dumps({"status": result["status"], "report": Path(args.out).name,
                          "windows": result["audio"]["windows_analyzed"],
                          "events": len(result["event_segments"])}, ensure_ascii=False))
        return 0
    except (EventError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
