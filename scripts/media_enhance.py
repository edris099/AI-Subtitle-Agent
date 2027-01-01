#!/usr/bin/env python3
"""Optional local FFmpeg speech-audio cleanup; preserves all selected source files."""
from __future__ import annotations
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class EnhanceError(ValueError):
    pass


MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"


def selected_file(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise EnhanceError("Input must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EnhanceError("Input file is unavailable.") from exc
    if not path.is_file():
        raise EnhanceError("Input must be a regular file.")
    return path


def destination_path(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise EnhanceError("Refusing to overwrite an existing output.")
    if raw.suffix.lower() != ".wav":
        raise EnhanceError("Denoised output must use the .wav extension.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EnhanceError("Output directory must already exist.") from exc
    if not parent.is_dir():
        raise EnhanceError("Output parent is not a directory.")
    return parent / raw.name


def run(args: argparse.Namespace) -> dict:
    source = selected_file(args.input)
    destination = destination_path(args.out)
    if args.audio_stream < 0 or not 0.01 <= args.noise_reduction <= 97 or not -80 <= args.noise_floor <= -20:
        raise EnhanceError("Audio stream, noise reduction or noise floor is outside the documented FFmpeg range.")
    if not math.isfinite(args.timeout) or args.timeout < 0:
        raise EnhanceError("Timeout must be finite and non-negative; zero disables the timeout.")
    ffmpeg = shutil.which(args.ffmpeg or "ffmpeg")
    if not ffmpeg:
        raise EnhanceError("FFmpeg is unavailable; automatic installation is disabled.")
    temp = None
    try:
        fd, name = tempfile.mkstemp(prefix=".subtitlecraft-denoise-", suffix=".wav", dir=destination.parent)
        os.close(fd); Path(name).unlink(); temp = Path(name)
        filt = f"afftdn=nr={args.noise_reduction}:nf={args.noise_floor}:tn={1 if args.track_noise else 0}"
        command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
                   "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS, "-i", str(source), "-map", f"0:a:{args.audio_stream}", "-vn", "-sn", "-dn",
                   "-af", filt, "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(temp)]
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, shell=False,
                                    timeout=args.timeout or None, check=False)
        except subprocess.TimeoutExpired as exc:
            raise EnhanceError("Audio enhancement exceeded the configured timeout.") from exc
        except OSError as exc:
            raise EnhanceError("FFmpeg could not be started.") from exc
        if result.returncode:
            raise EnhanceError(f"FFmpeg failed with exit code {result.returncode}.")
        if not temp.is_file() or temp.stat().st_size <= 44:
            raise EnhanceError("FFmpeg did not create a valid WAV output.")
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(fd, "wb") as target, temp.open("rb") as inp:
                shutil.copyfileobj(inp, target, 1024 * 1024)
                target.flush(); os.fsync(target.fileno())
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    except FileExistsError as exc:
        raise EnhanceError("Output appeared during processing; it was not overwritten.") from exc
    except OSError as exc:
        raise EnhanceError("Could not finalize denoised audio output.") from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return {"status": "success", "source": source.name, "output": destination.name,
            "operation": "ffmpeg-afftdn", "filter": {"noise_reduction_db": args.noise_reduction,
            "noise_floor_db": args.noise_floor, "track_noise": args.track_noise,
            "audio_stream": args.audio_stream}, "sample_rate": 16000, "channels": 1,
            "source_modified": False, "network_transfer": False,
            "limitations": ["This is FFmpeg's FFT noise-reduction filter, not AI speech/music separation.",
                            "Aggressive settings can damage dialogue; compare the result with the original."]}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Create a denoised audio copy for subtitle processing.")
    p.add_argument("input"); p.add_argument("--out", required=True); p.add_argument("--ffmpeg")
    p.add_argument("--audio-stream", type=int, default=0)
    p.add_argument("--noise-reduction", type=float, default=12)
    p.add_argument("--noise-floor", type=float, default=-50)
    p.add_argument("--track-noise", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--timeout", type=float, default=0)
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        result = run(parser().parse_args(argv))
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except EnhanceError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr); return 2
    except Exception as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}, ensure_ascii=False), file=sys.stderr); return 3

if __name__ == "__main__":
    raise SystemExit(main())