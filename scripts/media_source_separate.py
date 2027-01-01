#!/usr/bin/env python3
"""Optional offline Bandit v2 speech/music/effects separation.

Requires a preinstalled bandit-infer runtime and the exact user-selected
official checkpoint. Never searches caches, downloads weights or installs packages.
"""
from __future__ import annotations

import argparse
import importlib
from importlib import metadata
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

MODEL = "v2-multi"
BANDIT_INFER_VERSION = "0.1.0"
BANDIT_INFER_REPOSITORY = "https://github.com/openmirlab/bandit-infer.git"
BANDIT_INFER_COMMIT = "96ea0ec12aeb444f379c2f5145fb8ee58b58cf19"
CHECKPOINT_NAME = "checkpoint-multi.ckpt"
CHECKPOINT_BYTES = 446_680_129
CHECKPOINT_SHA256 = "abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc"
MODEL_LICENSE = "CC BY-SA 4.0"
MODEL_ATTRIBUTION = "Karn N. Watcharasupat, Chih-Wei Wu and Iroro Orife"
MODEL_RECORD = "https://zenodo.org/records/12701995"
MODEL_ATTRIBUTION = "Karn N. Watcharasupat, Chih-Wei Wu and Iroro Orife"
MODEL_RECORD = "https://zenodo.org/records/12701995"
SAMPLE_RATE = 48_000
STEMS = ("speech", "music", "effects")
FORMATS = "mov,matroska,avi,mpegts,mpeg,asf,flv,mxf,mp3,wav,flac,ogg,ac3,aac"


class SeparationError(ValueError):
    pass


def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise SeparationError(f"{label} must be a regular file.")
    return path


def output_location(value: str) -> tuple[Path, Path]:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise SeparationError("Output directory already exists; choose a new path.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Output parent must already exist.") from exc
    if not parent.is_dir() or not raw.name:
        raise SeparationError("Invalid output directory.")
    return parent, parent / raw.name


def run_command(args: list[str], timeout: float, output_limit: int = 1_000_000) -> subprocess.CompletedProcess[str]:
    if not args or any(not isinstance(value, str) or "\x00" in value for value in args):
        raise SeparationError("Invalid media-tool arguments.")
    try:
        with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
            result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=stdout_file,
                                    stderr=stderr_file, timeout=timeout or None,
                                    shell=False, check=False)
            total = stdout_file.tell() + stderr_file.tell()
            if output_limit and total > output_limit:
                raise SeparationError("Media-tool diagnostics exceeded the configured output limit.")
            stdout_file.seek(0)
            stderr_file.seek(0)
            stdout = stdout_file.read(output_limit + 1 if output_limit else -1).decode("utf-8", "replace")
            stderr = stderr_file.read(output_limit + 1 if output_limit else -1).decode("utf-8", "replace")
    except FileNotFoundError as exc:
        raise SeparationError(f"{Path(args[0]).name} is not installed or not available.") from exc
    except subprocess.TimeoutExpired as exc:
        raise SeparationError(f"{Path(args[0]).name} exceeded its subprocess timeout.") from exc
    except OSError as exc:
        raise SeparationError(f"Could not execute {Path(args[0]).name}.") from exc
    if result.returncode:
        detail = re.sub(r"\s+", " ", stderr).strip()[:1200]
        for argument in args:
            if Path(argument).is_absolute():
                detail = detail.replace(argument, Path(argument).name)
        raise SeparationError(f"{Path(args[0]).name} failed ({result.returncode}): {detail}")
    return subprocess.CompletedProcess(args, result.returncode, stdout, stderr)


def probe_audio(source: Path, ffprobe: str, timeout: float) -> tuple[float, int]:
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file",
            "-format_whitelist", FORMATS, "-select_streams", "a:0",
            "-show_entries", "format=duration:stream=channels",
            "-of", "json", str(source)]
    try:
        data = json.loads(run_command(args, timeout).stdout)
        duration = float(data["format"]["duration"])
        streams = data.get("streams", [])
        channels = int(streams[0]["channels"])
        if not math.isfinite(duration) or duration <= 0 or channels not in (1, 2):
            raise ValueError("unsupported duration or channel count")
        return duration, channels
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise SeparationError("Selected media must contain one readable mono/stereo audio stream.") from exc


def extract_audio(source: Path, destination: Path, ffmpeg: str, channels: int,
                  duration: float, timeout: float) -> None:
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "file", "-format_whitelist", FORMATS,
            "-i", str(source), "-map", "0:a:0", "-t", f"{duration:.3f}",
            "-vn", "-sn", "-dn", "-ac", str(channels), "-ar", str(SAMPLE_RATE),
            "-c:a", "pcm_s16le", "-f", "wav", str(destination)]
    run_command(args, timeout)


def read_audio(path: Path, expected_channels: int):
    np = importlib.import_module("numpy")
    try:
        with wave.open(str(path), "rb") as wav:
            if (wav.getnchannels() != expected_channels or wav.getframerate() != SAMPLE_RATE
                    or wav.getsampwidth() != 2 or wav.getcomptype() != "NONE"):
                raise SeparationError("Prepared audio is not native 48 kHz PCM16.")
            frames = wav.readframes(wav.getnframes())
    except (OSError, EOFError, wave.Error) as exc:
        raise SeparationError("Prepared audio could not be decoded.") from exc
    values = np.frombuffer(frames, dtype="<i2")
    if values.size == 0 or values.size % expected_channels:
        raise SeparationError("Prepared audio is empty or has an invalid channel layout.")
    return values.reshape(-1, expected_channels).T.astype(np.float32) / 32768.0


def write_float_wav(path: Path, audio, channels: int) -> None:
    np = importlib.import_module("numpy")
    values = np.asarray(audio, dtype="<f4")
    if (values.ndim != 2 or values.shape[0] != channels or values.shape[1] == 0
            or not np.all(np.isfinite(values))):
        raise SeparationError("Separator returned invalid or non-finite stem audio.")
    interleaved = np.ascontiguousarray(values.T).tobytes()
    data_size = len(interleaved)
    header = struct.pack("<4sI4s4sIHHIIHH4sI",
                         b"RIFF", 36 + data_size, b"WAVE", b"fmt ", 16,
                         3, channels, SAMPLE_RATE, SAMPLE_RATE * channels * 4,
                         channels * 4, 32, b"data", data_size)
    with path.open("xb") as handle:
        handle.write(header)
        handle.write(interleaved)


def verify_runtime_provenance() -> None:
    try:
        distribution = metadata.distribution("bandit-infer")
        direct_url = json.loads(distribution.read_text("direct_url.json") or "{}")
    except (metadata.PackageNotFoundError, OSError, TypeError, ValueError) as exc:
        raise SeparationError("Install the reviewed bandit-infer source revision explicitly; unpinned runtimes are rejected.") from exc
    repository = str(direct_url.get("url", "")).rstrip("/")
    expected = BANDIT_INFER_REPOSITORY.rstrip("/")
    vcs = direct_url.get("vcs_info")
    if (distribution.version != BANDIT_INFER_VERSION
            or repository.removesuffix(".git") != expected.removesuffix(".git")
            or not isinstance(vcs, dict) or vcs.get("vcs") != "git"
            or vcs.get("commit_id") != BANDIT_INFER_COMMIT):
        raise SeparationError("bandit-infer version or source commit is not the reviewed release.")


def verify_checkpoint(path: Path) -> None:
    if path.name != CHECKPOINT_NAME:
        raise SeparationError(f"Select the official {CHECKPOINT_NAME} file.")
    if path.stat().st_size != CHECKPOINT_BYTES:
        raise SeparationError("Selected checkpoint size does not match the official v2-multi artifact.")


def separate(args: argparse.Namespace) -> dict[str, Any]:
    source = selected_file(args.input, "Input media")
    checkpoint = selected_file(args.checkpoint, "Bandit checkpoint")
    _, destination = output_location(args.out_dir)
    if (not math.isfinite(args.max_duration) or not math.isfinite(args.timeout)
            or args.max_duration < 0 or args.timeout < 0):
        raise SeparationError("Duration and timeout limits must be finite and non-negative; 0 disables the local subprocess cap.")
    if not re.fullmatch(r"(?:auto|cpu|cuda|cuda:\d+)", args.device):
        raise SeparationError("Device must be auto, cpu, cuda, or cuda:N.")
    verify_checkpoint(checkpoint)
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise SeparationError("FFmpeg and FFprobe must already be installed; no installation was attempted.")
    duration, channels = probe_audio(source, ffprobe, args.timeout)
    processed = min(duration, args.max_duration) if args.max_duration else duration
    truncated = processed < duration
    verify_runtime_provenance()
    try:
        bandit = importlib.import_module("bandit_infer")
        session_type = getattr(bandit, "BanditSession")
    except Exception as exc:
        raise SeparationError("The bandit-infer package and its Torch dependencies must already be installed; no installation was attempted.") from exc
    final_created = False
    try:
        with tempfile.TemporaryDirectory(prefix="subtitlecraft-bandit-") as temp:
            work = Path(temp)
            mix_path = work / "selected-audio-48k.wav"
            extract_audio(source, mix_path, ffmpeg, channels, processed, args.timeout)
            audio = read_audio(mix_path, channels)
            session = session_type(MODEL, family="v2", device=args.device,
                                   checkpoint_path=checkpoint,
                                   checkpoint_sha256=CHECKPOINT_SHA256)
            try:
                session.load()  # Explicit checkpoint_path + checksum; no cache/download branch.
                stems = session.infer(audio, sample_rate=SAMPLE_RATE)
            except Exception as exc:
                raise SeparationError("Bandit runtime rejected or could not load the selected local checkpoint.") from exc
            finally:
                session.close()
            if set(stems) != set(STEMS):
                raise SeparationError("Bandit v2 must return exactly speech, music and effects stems.")
            for stem in STEMS:
                write_float_wav(work / f"{stem}.wav", stems[stem], channels)
            duration_out = audio.shape[1] / SAMPLE_RATE
            report = {
                "schema": "subtitlecraft.source-separation-report.v1",
                "status": "partial" if truncated else "success",
                "input_file": source.name,
                "model": MODEL,
                "checkpoint_file": CHECKPOINT_NAME,
                "checkpoint_sha256": CHECKPOINT_SHA256,
                "checkpoint_sha256_verified": True,
                "model_attribution": MODEL_ATTRIBUTION,
                "model_weight_record": MODEL_RECORD,
                "model_weights_license": MODEL_LICENSE,
                "model_attribution": MODEL_ATTRIBUTION,
                "model_weight_record": MODEL_RECORD,
                "sample_rate": SAMPLE_RATE,
                "channels": channels,
                "source_duration_seconds": round(duration, 3),
                "processed_duration_seconds": round(duration_out, 3),
                "truncated": truncated,
                "outputs": {stem: f"{stem}.wav" for stem in STEMS},
                "network_transfer": False,
                "model_download": False,
                "package_installation": False,
                "limitations": [
                    "Bandit v2 was trained for cinematic source separation, not specifically evaluated on the selected anime domain.",
                    "Speech/music/effects are model estimates; inspect artifacts and timing before subtitle use.",
                    "The official v2 checkpoint is CC BY-SA 4.0; retain attribution and comply with share-alike terms.",
                    "Inference runtime, memory and execution time depend on the selected agent and device.",
                ],
            }
            destination.mkdir(mode=0o700)
            final_created = True
            for stem in STEMS:
                (work / f"{stem}.wav").replace(destination / f"{stem}.wav")
            (destination / "separation-report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            return {**report, "output_directory_name": destination.name}
    except Exception:
        if final_created and destination.exists():
            shutil.rmtree(destination, ignore_errors=True)
        raise


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Separate a selected soundtrack into speech, music and effects.")
    root.add_argument("input")
    root.add_argument("--checkpoint", required=True, help="Exact local official checkpoint-multi.ckpt path; no cache lookup or download.")
    root.add_argument("--out-dir", required=True, help="New output directory inside an existing parent.")
    root.add_argument("--device", default="auto", help="auto, cpu, cuda or cuda:N.")
    root.add_argument("--max-duration", type=float, default=600,
                      help="Maximum media duration in seconds; 0 disables this local cap.")
    root.add_argument("--timeout", type=float, default=3600,
                      help="FFmpeg/FFprobe subprocess timeout in seconds; 0 disables the inner timeout.")
    return root


def main(argv: list[str] | None = None) -> int:
    try:
        report = separate(parser().parse_args(argv))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 3 if report["status"] == "partial" else 0
    except (SeparationError, OSError, RuntimeError, ValueError, ImportError) as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
