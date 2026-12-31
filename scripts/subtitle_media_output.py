#!/usr/bin/env python3
"""Offline subtitle exports and FFmpeg media mux/burn operations."""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class ExportError(ValueError):
    pass


def safe_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ExportError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except OSError as exc:
        raise ExportError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise ExportError(f"{label} must be a regular file.")
    return path


def output_file(value: str, inputs: tuple[Path, ...]) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise ExportError("Output already exists; refusing to overwrite.")
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir():
        raise ExportError("Output directory is unavailable.")
    dest = parent / raw.name
    if dest in inputs:
        raise ExportError("Output must not replace an input.")
    return dest


def timestamp_seconds(value: str) -> float:
    token = value.strip().split()[0]
    if "," in token:
        left, fraction = token.split(",", 1)
    elif "." in token:
        left, fraction = token.split(".", 1)
    else:
        raise ExportError("Invalid subtitle timestamp.")
    parts = left.split(":")
    if len(parts) == 2:
        hours = 0
        minutes, seconds = map(int, parts)
    elif len(parts) == 3:
        hours, minutes, seconds = map(int, parts)
    else:
        raise ExportError("Invalid subtitle timestamp.")
    if minutes > 59 or seconds > 59 or not fraction.isdigit() or len(fraction) > 3:
        raise ExportError("Invalid subtitle timestamp.")
    millis = int(fraction.ljust(3, "0"))
    result = hours * 3600 + minutes * 60 + seconds + millis / 1000
    if not math.isfinite(result):
        raise ExportError("Invalid subtitle timestamp.")
    return result


def read_cues(path: Path) -> list[tuple[float, float, str]]:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cues = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line == "WEBVTT" or line.startswith(("NOTE", "STYLE", "REGION")):
            i += 1
            while i < len(lines) and lines[i].strip():
                i += 1
            continue
        if "-->" not in line:
            i += 1
            continue
        left, right = line.split("-->", 1)
        try:
            start = timestamp_seconds(left)
            end = timestamp_seconds(right)
        except (ValueError, IndexError):
            i += 1
            continue
        i += 1
        body = []
        while i < len(lines) and lines[i].strip():
            body.append(lines[i])
            i += 1
        value = "\n".join(body).strip()
        if value and end > start:
            cues.append((start, end, value))
    if not cues:
        raise ExportError("No valid timed subtitle cues were found.")
    return cues


def ass_time(seconds: float) -> str:
    centiseconds = int(round(seconds * 100))
    hours, centiseconds = divmod(centiseconds, 360000)
    minutes, centiseconds = divmod(centiseconds, 6000)
    whole, centiseconds = divmod(centiseconds, 100)
    return f"{hours}:{minutes:02}:{whole:02}.{centiseconds:02}"


def ass_text(value: str) -> str:
    value = html.unescape(value)
    value = value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    tags = (
        (r"<\s*i\s*>", r"{\i1}"), (r"<\s*/\s*i\s*>", r"{\i0}"),
        (r"<\s*b\s*>", r"{\b1}"), (r"<\s*/\s*b\s*>", r"{\b0}"),
        (r"<\s*u\s*>", r"{\u1}"), (r"<\s*/\s*u\s*>", r"{\u0}"),
        (r"<\s*s\s*>", r"{\s1}"), (r"<\s*/\s*s\s*>", r"{\s0}"),
        (r"<\s*br\s*/?\s*>", r"\N"),
    )
    for pattern, replacement in tags:
        value = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]*>", "", value)
    return value.replace("\n", r"\N")


def render_ass(cues: list[tuple[float, float, str]], *,
               font_name: str = "Arial", font_size: float = 42,
               alignment: int = 2, margin_v: int = 42) -> str:
    font_name = font_name.strip()
    if not font_name or any(x in font_name for x in ",\r\n"):
        raise ExportError("Font name must be non-empty and cannot contain commas or newlines.")
    if not math.isfinite(font_size) or font_size <= 0 or alignment not in range(1, 10) or margin_v < 0:
        raise ExportError("Invalid ASS style parameters.")
    rows = [
        "[Script Info]", "Title: SubtitleCraft export", "ScriptType: v4.00+",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{font_name},{font_size:g},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2,0,{alignment},40,40,{margin_v},1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for start, end, text in cues:
        rows.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{ass_text(text)}")
    return "\n".join(rows) + "\n"


def export_dubbing_csv(cues: list[tuple[float, float, str]], output: Path) -> int:
    with output.open("x", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["cue", "start_seconds", "end_seconds", "duration_seconds", "dialogue"])
        for i, (start, end, text) in enumerate(cues, 1):
            writer.writerow([i, f"{start:.3f}", f"{end:.3f}", f"{end-start:.3f}", text])
    return len(cues)


def run_ffmpeg(args: list[str], timeout: float) -> dict:
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=timeout, check=False, shell=False)
    except subprocess.TimeoutExpired as exc:
        raise ExportError("FFmpeg timed out; output was not reported as complete.") from exc
    except OSError as exc:
        raise ExportError("Could not start FFmpeg.") from exc
    if result.returncode:
        detail = re.sub(r"\s+", " ", result.stderr or "").strip()[:3000]
        raise ExportError(f"FFmpeg failed ({result.returncode}): {detail}")
    return {"returncode": result.returncode}



def run_ffmpeg_output(args: list[str], timeout: float, output: Path) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".subtitlecraft-", suffix=output.suffix,
                                     dir=str(output.parent))
    os.close(fd)
    try:
        command = list(args)
        command[command.index("-n")] = "-y"
        command[-1] = temporary
        run_ffmpeg(command, timeout)
        try:
            os.link(temporary, output)
        except FileExistsError as exc:
            raise ExportError("Output appeared during processing; refusing to overwrite.") from exc
        except OSError:
            descriptor = None
            try:
                descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
                with open(temporary, "rb") as source:
                    with os.fdopen(descriptor, "wb") as destination:
                        descriptor = None
                        shutil.copyfileobj(source, destination)
            except OSError as exc:
                if descriptor is not None:
                    os.close(descriptor)
                try:
                    output.unlink(missing_ok=True)
                except OSError:
                    pass
                raise ExportError("Could not safely publish FFmpeg output.") from exc
    finally:
        try:
            Path(temporary).unlink(missing_ok=True)
        except OSError:
            pass

def filter_path(path: Path) -> str:
    value = str(path)
    for char in ("\\", ":", "'", ",", "[", "]"):
        value = value.replace(char, "\\" + char)
    return "subtitles=filename='" + value + "'"


def mux(video: Path, subtitle: Path, output: Path, ffmpeg: str, timeout: float) -> dict:
    ext = output.suffix.lower()
    if ext not in (".mkv", ".mp4"):
        raise ExportError("Mux output must use .mkv or .mp4.")
    codec = "mov_text" if ext == ".mp4" else "copy"
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
           "-i", str(video), "-i", str(subtitle),
           "-map", "0:v?", "-map", "0:a?", "-map", "0:s?", "-map", "1:0",
           "-map_metadata", "0", "-map_chapters", "0",
           "-c:v", "copy", "-c:a", "copy", "-c:s", codec, "-n", str(output)]
    run_ffmpeg_output(cmd, timeout, output)
    return {"operation": "mux", "video": video.name, "subtitle": subtitle.name,
            "output": output.name, "subtitle_codec": codec,
            "preserved_streams": "video, audio and mapped subtitle streams"}


def burn(video: Path, subtitle: Path, output: Path, ffmpeg: str,
         timeout: float, codec: str, crf: int) -> dict:
    if output.suffix.lower() not in (".mp4", ".mkv"):
        raise ExportError("Burn-in output must use .mp4 or .mkv.")
    if not 0 <= crf <= 51:
        raise ExportError("CRF must be between 0 and 51.")
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
           "-i", str(video), "-map", "0:v:0", "-map", "0:a?",
           "-vf", filter_path(subtitle), "-c:v", codec, "-crf", str(crf),
           "-preset", "medium", "-c:a", "copy", "-n", str(output)]
    run_ffmpeg_output(cmd, timeout, output)
    return {"operation": "burn", "video": video.name, "subtitle": subtitle.name,
            "output": output.name, "video_codec": codec, "crf": crf}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Offline ASS/dubbing exports and FFmpeg subtitle mux/burn.")
    sub = p.add_subparsers(dest="command", required=True)
    ass = sub.add_parser("ass", help="Convert SRT/WebVTT to ASS.")
    ass.add_argument("input")
    ass.add_argument("--out", required=True)
    ass.add_argument("--font-name", default="Arial")
    ass.add_argument("--font-size", type=float, default=42)
    ass.add_argument("--alignment", type=int, default=2)
    ass.add_argument("--margin-v", type=int, default=42)
    dub = sub.add_parser("dubbing", help="Export timestamped dialogue as UTF-8 CSV.")
    dub.add_argument("input")
    dub.add_argument("--out", required=True)
    for name, help_text in (("mux", "Mux a subtitle track without re-encoding video/audio."),
                            ("burn", "Render subtitles into new video pixels.")):
        item = sub.add_parser(name, help=help_text)
        item.add_argument("video")
        item.add_argument("subtitle")
        item.add_argument("--out", required=True)
        item.add_argument("--ffmpeg", default="ffmpeg")
        item.add_argument("--timeout", type=float, default=1800)
        if name == "burn":
            item.add_argument("--video-codec", default="libx264")
            item.add_argument("--crf", type=int, default=18)
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command in ("ass", "dubbing"):
            source = safe_file(args.input, "Subtitle input")
            output = output_file(args.out, (source,))
            cues = read_cues(source)
            if args.command == "ass":
                if output.suffix.lower() != ".ass":
                    raise ExportError("ASS output path must end in .ass.")
                with output.open("x", encoding="utf-8", newline="\\n") as handle:
                    handle.write(render_ass(cues, font_name=args.font_name,
                                             font_size=args.font_size,
                                             alignment=args.alignment,
                                             margin_v=args.margin_v))
                result = {"operation": "ass", "input": source.name,
                          "output": output.name, "cue_count": len(cues)}
            else:
                if output.suffix.lower() != ".csv":
                    raise ExportError("Dubbing output path must end in .csv.")
                count = export_dubbing_csv(cues, output)
                result = {"operation": "dubbing", "input": source.name,
                          "output": output.name, "cue_count": count}
        else:
            video = safe_file(args.video, "Video input")
            subtitle = safe_file(args.subtitle, "Subtitle input")
            output = output_file(args.out, (video, subtitle))
            if not math.isfinite(args.timeout) or args.timeout <= 0:
                raise ExportError("Timeout must be finite and positive.")
            ffmpeg = shutil.which(args.ffmpeg)
            if not ffmpeg:
                raise ExportError("FFmpeg is unavailable; automatic installation is disabled.")
            if args.command == "mux":
                result = mux(video, subtitle, output, ffmpeg, args.timeout)
            else:
                if not args.video_codec or any(x in args.video_codec for x in "\r\n"):
                    raise ExportError("Invalid video codec name.")
                result = burn(video, subtitle, output, ffmpeg, args.timeout,
                              args.video_codec, args.crf)
        result["status"] = "success"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ExportError, OSError, UnicodeError, csv.Error) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
