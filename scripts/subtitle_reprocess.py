#!/usr/bin/env python3
"""Run ASR on an explicitly selected media interval and restore source timecodes."""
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


class ReprocessError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReprocessError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def file_path(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ReprocessError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ReprocessError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise ReprocessError(f"{label} must be a regular file.")
    return path


def directory_path(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ReprocessError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ReprocessError(f"{label} is unavailable.") from exc
    if not path.is_dir():
        raise ReprocessError(f"{label} must be an existing directory.")
    return path


def find_ffmpeg(value: str | None) -> str:
    path = shutil.which(value or "ffmpeg")
    if not path:
        raise ReprocessError("FFmpeg is unavailable; automatic installation is disabled.")
    return path


def run_command(command: list[str], timeout: float) -> None:
    i=command.index("-i");command[i:i]=["-format_whitelist","mov,matroska,avi,mpegts,webm,mp3,wav,flac,ogg"]
    if not math.isfinite(timeout) or timeout < 0:
        raise ReprocessError("FFmpeg timeout must be finite and non-negative; zero disables it.")
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, shell=False, timeout=timeout or None)
    except subprocess.TimeoutExpired as exc:
        raise ReprocessError("FFmpeg exceeded the configured timeout.") from exc
    except OSError as exc:
        raise ReprocessError("FFmpeg could not be started.") from exc
    if result.returncode:
        raise ReprocessError(f"FFmpeg failed with exit code {result.returncode}.")


def media_duration(source: Path, ffprobe_value: str | None, timeout: float) -> float:
    ffprobe = shutil.which(ffprobe_value or "ffprobe")
    if not ffprobe:
        raise ReprocessError("FFprobe is unavailable; automatic installation is disabled.")
    try:
        result = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                                 "-of", "default=noprint_wrappers=1:nokey=1", "-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,avi,mpegts,webm,mp3,wav,flac,ogg", str(source)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                shell=False, timeout=timeout or None, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ReprocessError("FFprobe exceeded the configured timeout.") from exc
    except OSError as exc:
        raise ReprocessError("FFprobe could not be started.") from exc
    if result.returncode or len(result.stdout) > 1024:
        raise ReprocessError("FFprobe could not inspect the selected media duration.")
    try:
        duration = float(result.stdout.decode("ascii").strip())
    except (ValueError, UnicodeError) as exc:
        raise ReprocessError("FFprobe returned an invalid duration.") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise ReprocessError("Selected media duration is invalid.")
    return duration


def build_pipeline_command(args: argparse.Namespace, source: Path, output: Path,
                           model: Path, script: Path) -> list[str]:
    command = [sys.executable, str(script), "--input", str(source), "--output-dir", str(output),
               "--model-dir", str(model), "--format", args.format, "--device", args.device,
               "--cpu-threads", str(args.cpu_threads), "--beam-size", str(args.beam_size),
               "--chunk-seconds", str(args.chunk_seconds), "--overlap-seconds", str(args.overlap_seconds),
               "--max-duration", str(args.max_duration), "--max-chunks", str(args.max_chunks),
               "--ffmpeg-timeout", str(args.ffmpeg_timeout), "--max-cue-duration", str(args.max_cue_duration),
               "--max-cpl", str(args.max_cpl), "--max-lines", str(args.max_lines),
               "--max-word-gap", str(args.max_word_gap)]
    if args.language:
        command.extend(["--language", args.language])
    if args.max_cps is not None:
        command.extend(["--max-cps", str(args.max_cps)])
    if args.ffmpeg:
        command.extend(["--ffmpeg", args.ffmpeg])
    if args.ffprobe:
        command.extend(["--ffprobe", args.ffprobe])
    command.append("--word-timestamps" if args.word_timestamps else "--no-word-timestamps")
    return command


def run_pipeline(command: list[str], timeout: float) -> tuple[int, dict | None, str]:
    if not math.isfinite(timeout) or timeout < 0:
        raise ReprocessError("Job timeout must be finite and non-negative; zero disables it.")
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    shell=False, timeout=timeout or None)
            if out.tell() > 2_000_000 or err.tell() > 2_000_000:
                raise ReprocessError("Pipeline output exceeded the 2 MB diagnostic limit.")
            out.seek(0); stdout = out.read(2_000_001).decode("utf-8", "replace")
            err.seek(0); stderr = err.read(2_000_001).decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        raise ReprocessError("Pipeline exceeded the configured job timeout.") from exc
    except OSError as exc:
        raise ReprocessError("Pipeline process could not be started.") from exc
    try:
        report = json.loads(stdout, object_pairs_hook=unique_object) if stdout.strip() else None
    except (json.JSONDecodeError, ReprocessError):
        report = None
    return result.returncode, report if isinstance(report, dict) else None, (stderr or stdout).strip()[:3000]


def parse_time(value: str) -> float:
    parts = value.replace(",", ".").split(":")
    if len(parts) != 3:
        raise ReprocessError("Generated subtitle contains an invalid timestamp.")
    try:
        hour, minute, seconds = int(parts[0]), int(parts[1]), float(parts[2])
    except ValueError as exc:
        raise ReprocessError("Generated subtitle contains an invalid timestamp.") from exc
    if not math.isfinite(seconds) or minute >= 60 or seconds >= 60 or seconds < 0:
        raise ReprocessError("Generated subtitle contains an out-of-range timestamp.")
    return hour * 3600 + minute * 60 + seconds


def format_time(seconds: float, separator: str) -> str:
    if not math.isfinite(seconds) or seconds < 0:
        raise ReprocessError("Time offset produced an invalid timestamp.")
    millis = int(round(seconds * 1000))
    hour, millis = divmod(millis, 3_600_000)
    minute, millis = divmod(millis, 60_000)
    second, millis = divmod(millis, 1000)
    return f"{hour:02}:{minute:02}:{second:02}{separator}{millis:03}"


def shift_subtitle(path: Path, offset: float) -> int:
    try:
        lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    except (OSError, UnicodeError) as exc:
        raise ReprocessError("Generated subtitle is not readable UTF-8 text.") from exc
    import re
    pattern = re.compile(r"^(\d{2,}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+(\d{2,}:\d{2}:\d{2}[,.]\d{3})(.*)$")
    changed = 0
    for index, line in enumerate(lines):
        match = pattern.fullmatch(line)
        if not match:
            continue
        start, end, extra = match.groups()
        separator = "," if "," in start else "."
        begin, finish = parse_time(start), parse_time(end)
        if finish <= begin:
            raise ReprocessError("Generated subtitle contains an invalid cue interval.")
        lines[index] = f"{format_time(begin + offset, separator)} --> {format_time(finish + offset, separator)}{extra}"
        changed += 1
    if not changed:
        raise ReprocessError("No generated cue timestamps could be shifted.")
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                         prefix=".subtitlecraft-range-", suffix=path.suffix,
                                         delete=False) as handle:
            temp = Path(handle.name); handle.write("\n".join(lines)); handle.flush(); os.fsync(handle.fileno())
        os.replace(temp, path)
    except OSError as exc:
        if temp is not None: temp.unlink(missing_ok=True)
        raise ReprocessError("Could not apply the range time offset.") from exc
    return changed


def atomic_report(path: Path, report: dict) -> None:
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                         prefix=".subtitlecraft-report-", suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name); json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
        os.replace(temp, path)
    except OSError as exc:
        if temp is not None: temp.unlink(missing_ok=True)
        raise ReprocessError("Could not update the processing report.") from exc


def run(args: argparse.Namespace) -> dict:
    source = file_path(args.input, "Media input")
    script = file_path(args.pipeline_script, "Pipeline script")
    model = directory_path(args.model_dir, "Model directory")
    output = directory_path(args.output_dir, "Output directory")
    if not math.isfinite(args.start) or not math.isfinite(args.end) or args.start < 0 or args.end <= args.start:
        raise ReprocessError("Range must have finite bounds with end greater than start.")
    if args.audio_stream < 0:
        raise ReprocessError("Audio stream index must be non-negative.")
    if not math.isfinite(args.ffmpeg_timeout) or args.ffmpeg_timeout < 0:
        raise ReprocessError("FFmpeg timeout must be finite and non-negative; zero disables it.")
    ffmpeg = find_ffmpeg(args.ffmpeg)
    duration = media_duration(source, args.ffprobe, args.ffmpeg_timeout)
    if args.end > duration + 0.001:
        raise ReprocessError(f"Selected range ends after the media duration ({duration:.3f}s).")
    with tempfile.TemporaryDirectory(prefix="subtitlecraft-range-", dir=output) as temp_dir:
        audio = Path(temp_dir) / "selected-range.wav"
        run_command([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-ss", str(args.start),
                     "-protocol_whitelist", "file", "-i", str(source), "-t", str(args.end - args.start), "-map", f"0:a:{args.audio_stream}",
                     "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio)], args.ffmpeg_timeout)
        if not audio.is_file() or audio.stat().st_size <= 44:
            raise ReprocessError("The selected range did not produce readable audio.")
        code, report, detail = run_pipeline(build_pipeline_command(args, audio, output, model, script), args.job_timeout)
    if report is None:
        raise ReprocessError("Pipeline returned no valid JSON report: " + detail[:500])
    result = report.get("output", {})
    folder_name = result.get("directory_name")
    if (not isinstance(folder_name, str) or folder_name in {"", ".", ".."} or
            Path(folder_name).name != folder_name or "/" in folder_name or "\\" in folder_name or "\x00" in folder_name):
        raise ReprocessError("Pipeline returned an unsafe output directory name.")
    folder = output / folder_name
    if folder.is_symlink() or not folder.is_dir():
        raise ReprocessError("Pipeline output directory is unavailable.")
    report_path = folder / "report.json"
    if report_path.is_symlink() or not report_path.is_file():
        raise ReprocessError("Pipeline report is unavailable.")
    status = report.get("status")
    if status not in {"success", "partial", "failed", "blocked"}:
        raise ReprocessError("Pipeline returned an unknown processing status.")
    subtitle_name = result.get("subtitle_file")
    subtitle = None
    if subtitle_name:
        if subtitle_name not in {"subtitles.srt", "subtitles.vtt"}:
            raise ReprocessError("Pipeline returned an unexpected subtitle filename.")
        subtitle = folder / subtitle_name
        if subtitle.is_symlink() or not subtitle.is_file():
            raise ReprocessError("Generated range subtitle is unavailable.")
    elif status == "success":
        raise ReprocessError("Pipeline reported success without a subtitle file.")
    if subtitle is not None:
        shift_subtitle(subtitle, args.start)
    report["range_reprocessing"] = {"source_file": source.name, "start_seconds": args.start,
                                    "end_seconds": args.end, "audio_stream": args.audio_stream,
                                    "timestamps_shifted_to_source_timeline": subtitle is not None}
    report["project_orchestrator"] = "subtitle_reprocess.py"
    atomic_report(report_path, report)
    return {"status": report.get("status", "failed"), "source": source.name,
            "range_seconds": [args.start, args.end], "return_code": code,
            "subtitle": subtitle.name if subtitle else None, "report": report_path.name, "output_directory": folder.name,
            "detail": None if code == 0 else detail[:1000],
            "limitations": ["Only the selected interval is regenerated; existing full-video cues are not merged or changed.",
                            "ASR accuracy still depends on the selected model and runtime; this tool does not add diarization or semantic correction."]}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Retranscribe an explicit time interval and preserve source timecodes.")
    p.add_argument("input"); p.add_argument("--start", type=float, required=True); p.add_argument("--end", type=float, required=True)
    p.add_argument("--audio-stream", type=int, default=0)
    p.add_argument("--pipeline-script", required=True); p.add_argument("--model-dir", required=True); p.add_argument("--output-dir", required=True)
    p.add_argument("--format", choices=("srt", "vtt"), default="srt"); p.add_argument("--language")
    p.add_argument("--device", choices=("auto", "cpu", "cuda", "mps"), default="auto")
    p.add_argument("--cpu-threads", type=int, default=0); p.add_argument("--beam-size", type=int, default=5)
    p.add_argument("--chunk-seconds", type=float, default=300); p.add_argument("--overlap-seconds", type=float, default=3)
    p.add_argument("--max-duration", type=float, default=21600); p.add_argument("--max-chunks", type=int, default=1000)
    p.add_argument("--ffmpeg-timeout", type=float, default=900); p.add_argument("--job-timeout", type=float, default=0)
    p.add_argument("--max-cue-duration", type=float, default=6); p.add_argument("--max-cpl", type=int, default=42)
    p.add_argument("--max-lines", type=int, default=2); p.add_argument("--max-cps", type=float)
    p.add_argument("--max-word-gap", type=float, default=0.8)
    p.add_argument("--word-timestamps", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--ffmpeg"); p.add_argument("--ffprobe")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        report = run(parser().parse_args(argv))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["status"] == "success" else 3 if report["status"] == "partial" else 2
    except ReprocessError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}, ensure_ascii=False), file=sys.stderr)
        return 3

if __name__ == "__main__":
    raise SystemExit(main())