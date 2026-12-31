#!/usr/bin/env python3
"""Standalone ASS/dubbing export and optional FFmpeg subtitle delivery tools."""
from __future__ import annotations

import argparse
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
from typing import Any

TIME = re.compile(r"(?:(\d+):)?(\d{2}):(\d{2})[,.](\d{3})")
ARROW = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)(?:\s+.*)?$")


class DeliveryError(ValueError):
    pass


def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise DeliveryError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DeliveryError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise DeliveryError(f"{label} must be a regular file.")
    try:
        with path.open("rb") as handle:
            handle.read(1)
    except OSError as exc:
        raise DeliveryError(f"{label} is not readable.") from exc
    return path


def output_path(value: str, suffix: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise DeliveryError("Refusing to overwrite an existing output.")
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir() or raw.name in {"", ".", ".."}:
        raise DeliveryError("Output parent must be an existing directory.")
    if raw.suffix.lower() != suffix:
        raise DeliveryError(f"Output file must use the {suffix} extension.")
    return parent / raw.name


def parse_time(value: str) -> float:
    match = TIME.fullmatch(value.strip())
    if not match:
        raise DeliveryError("Invalid subtitle timestamp.")
    hours, minutes, seconds, millis = match.groups()
    minutes_value, seconds_value = int(minutes), int(seconds)
    if minutes_value >= 60 or seconds_value >= 60:
        raise DeliveryError("Subtitle minutes and seconds must be below 60.")
    total = int(hours or 0) * 3600 + minutes_value * 60 + seconds_value + int(millis) / 1000
    if not math.isfinite(total):
        raise DeliveryError("Non-finite subtitle timestamp.")
    return total


def parse_subtitles(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() not in {".srt", ".vtt"}:
        raise DeliveryError("Subtitle input must be an SRT or WebVTT file.")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise DeliveryError("Subtitle input must be readable UTF-8 text.") from exc
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n[ \t]*\n", text.strip())
    cues: list[dict[str, Any]] = []
    for block in blocks:
        lines = block.split("\n")
        if not lines:
            continue
        head = lines[0].strip().lstrip("\ufeff")
        if head.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        timing_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing_index is None:
            continue
        match = ARROW.fullmatch(lines[timing_index])
        if not match:
            raise DeliveryError("Malformed subtitle timing line.")
        start, end = parse_time(match.group(1)), parse_time(match.group(2))
        if end <= start:
            raise DeliveryError("Subtitle cue end must be after its start.")
        body = "\n".join(lines[timing_index + 1:]).strip()
        if not body:
            continue
        cues.append({"start": start, "end": end, "text": body})
    if not cues:
        raise DeliveryError("No valid subtitle cues were found.")
    return cues


def ass_text(value: str) -> str:
    value = html.unescape(value).replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    tokens: list[str] = []
    def mark(match: re.Match[str]) -> str:
        tag = match.group(1).lower()
        command = {"i": r"{\i1}", "/i": r"{\i0}", "b": r"{\b1}",
                   "/b": r"{\b0}", "u": r"{\u1}", "/u": r"{\u0}"}.get(tag)
        if command is None:
            return ""
        token = f"\x00{len(tokens)}\x00"
        tokens.append(command)
        return token
    value = re.sub(r"<\s*(/?)\s*(i|b|u)\s*>",
                   lambda m: mark(re.match(r"(.*)", ("/" if m.group(1) else "") + m.group(2))),
                   value, flags=re.I)
    value = re.sub(r"<[^>]*>", "", value)
    value = value.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")
    value = value.replace("\n", r"\N")
    for index, command in enumerate(tokens):
        value = value.replace(f"\x00{index}\x00", command)
    return value


def ass_time(value: float) -> str:
    centiseconds = int(round(value * 100))
    hours, centiseconds = divmod(centiseconds, 360000)
    minutes, centiseconds = divmod(centiseconds, 6000)
    seconds, centiseconds = divmod(centiseconds, 100)
    return f"{hours}:{minutes:02}:{seconds:02}.{centiseconds:02}"


def make_ass(cues: list[dict[str, Any]], args: argparse.Namespace) -> str:
    if min(args.play_res_x, args.play_res_y, args.font_size, args.margin) < 1:
        raise DeliveryError("Resolution, font size and margin must be positive.")
    if args.alignment not in range(1, 10):
        raise DeliveryError("ASS alignment must be an integer from 1 to 9.")
    if not re.fullmatch(r"[\w .-]{1,64}", args.font_name, flags=re.UNICODE):
        raise DeliveryError("Font name may contain letters, numbers, spaces, dots, dashes and underscores only.")
    styles = (
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
    )
    style = (f"Style: Default,{args.font_name},{args.font_size},&H00FFFFFF,&H0000FFFF,"
             f"&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2,1,{args.alignment},"
             f"{args.margin},{args.margin},{args.margin},1")
    rows = [
        "[Script Info]", "Title: SubtitleCraft export", "ScriptType: v4.00+",
        f"PlayResX: {args.play_res_x}", f"PlayResY: {args.play_res_y}",
        "ScaledBorderAndShadow: yes", "WrapStyle: 0", "", "[V4+ Styles]", styles,
        style, "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for cue in cues:
        rows.append(f"Dialogue: 0,{ass_time(cue['start'])},{ass_time(cue['end'])},Default,,0,0,0,,{ass_text(cue['text'])}")
    return "\n".join(rows) + "\n"


def write_new(path: Path, data: str) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(data)
    except FileExistsError as exc:
        raise DeliveryError("Refusing to overwrite an existing output.") from exc
    except OSError as exc:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise DeliveryError("Could not write output file.") from exc


def ffmpeg_path(value: str | None) -> str:
    found = shutil.which(value or "ffmpeg")
    if not found:
        raise DeliveryError("FFmpeg is unavailable; automatic installation is disabled.")
    return found


def run_ffmpeg(command: list[str], timeout: float, cwd: str | None = None) -> None:
    if not math.isfinite(timeout) or timeout < 0:
        raise DeliveryError("Timeout must be finite and non-negative; zero disables the timeout.")
    try:
        completed = subprocess.run(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=timeout or None, shell=False, check=False, cwd=cwd,
        )
    except subprocess.TimeoutExpired as exc:
        raise DeliveryError("FFmpeg exceeded the configured timeout.") from exc
    except OSError as exc:
        raise DeliveryError("FFmpeg could not be started.") from exc
    if completed.returncode:
        raise DeliveryError(f"FFmpeg failed with exit code {completed.returncode}; source files were not changed.")


def commit_temp_file(temp: Path, destination: Path) -> None:
    if not temp.is_file() or temp.stat().st_size <= 0:
        raise DeliveryError("FFmpeg did not create a non-empty output file.")
    fd = None
    try:
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as target, temp.open("rb") as source:
            fd = None
            shutil.copyfileobj(source, target, length=1024 * 1024)
            target.flush()
            os.fsync(target.fileno())
    except FileExistsError as exc:
        raise DeliveryError("Output appeared during processing; it was not overwritten.") from exc
    except OSError as exc:
        try:
            destination.unlink(missing_ok=True)
        except OSError:
            pass
        raise DeliveryError("Could not finalize FFmpeg output.") from exc
    finally:
        if fd is not None:
            os.close(fd)


def do_burn(args: argparse.Namespace) -> dict[str, Any]:
    video = selected_file(args.video, "Video input")
    subs = selected_file(args.subtitles, "Subtitle input")
    if subs.suffix.lower() not in {".srt", ".vtt", ".ass"}:
        raise DeliveryError("Subtitle input must be SRT, WebVTT or ASS.")
    if not 0 <= args.crf <= 51 or not re.fullmatch(r"[1-9][0-9]{0,3}k", args.audio_bitrate):
        raise DeliveryError("CRF must be 0–51 and audio bitrate must be a value such as 192k.")
    destination = output_path(args.out, ".mp4")
    ffmpeg = ffmpeg_path(args.ffmpeg)
    temp = temp_output(destination)
    try:
        with tempfile.TemporaryDirectory(prefix="subtitlecraft-caption-") as caption_dir:
            safe_subtitle = Path(caption_dir) / ("captions" + subs.suffix.lower())
            shutil.copyfile(subs, safe_subtitle)
            filter_text = f"subtitles=filename={safe_subtitle.name}"
            run_ffmpeg([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
                        "-i", str(video), "-vf", filter_text, "-map", "0:v:0", "-map", "0:a?",
                        "-map_metadata", "0", "-map_chapters", "0", "-c:v", "libx264",
                        "-preset", args.preset, "-crf", str(args.crf), "-c:a", "aac",
                        "-b:a", args.audio_bitrate, "-movflags", "+faststart", str(temp)],
                       args.timeout, cwd=caption_dir)
        commit_temp_file(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {"status": "success", "video": video.name, "subtitles": subs.name,
            "output": destination.name, "operation": "hard-subtitle-render",
            "video_codec": "libx264", "audio_codec": "aac",
            "limitations": ["Requires an FFmpeg build with the libass subtitles filter and available system fonts.",
                            "The selected font must already be installed on the processing host."]}


def do_ass(args: argparse.Namespace) -> dict[str, Any]:
    source = selected_file(args.input, "Subtitle input")
    destination = output_path(args.out, ".ass")
    cues = parse_subtitles(source)
    write_new(destination, make_ass(cues, args))
    return {"status": "success", "input": source.name, "output": destination.name,
            "format": "ass", "cue_count": len(cues),
            "limitations": ["Only basic italic, bold and underline markup is converted; other markup is stripped."]}


def do_dubbing(args: argparse.Namespace) -> dict[str, Any]:
    source = selected_file(args.input, "Subtitle input")
    destination = output_path(args.out, ".json")
    cues = parse_subtitles(source)
    result = {
        "schema": "subtitlecraft.dubbing-script.v1", "source_file": source.name,
        "source_format": source.suffix.lower().lstrip("."),
        "cues": [{"id": f"cue-{index:06}", "start_seconds": cue["start"],
                  "end_seconds": cue["end"], "duration_seconds": round(cue["end"] - cue["start"], 3),
                  "source_text": cue["text"], "speaker": None, "delivery": None,
                  "pronunciation_notes": None, "translation": None}
                 for index, cue in enumerate(cues, 1)],
        "limitations": ["Speaker, emotion and delivery labels are left empty; this export does not infer them."],
    }
    write_new(destination, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return {"status": "success", "input": source.name, "output": destination.name,
            "format": "dubbing-json", "cue_count": len(cues)}


def temp_output(destination: Path) -> Path:
    fd, name = tempfile.mkstemp(prefix=".subtitlecraft-", suffix=destination.suffix, dir=destination.parent)
    os.close(fd)
    Path(name).unlink()
    return Path(name)


def do_mux(args: argparse.Namespace) -> dict[str, Any]:
    video = selected_file(args.video, "Video input")
    subs = selected_file(args.subtitles, "Subtitle input")
    if subs.suffix.lower() not in {".srt", ".vtt", ".ass"}:
        raise DeliveryError("Subtitle input must be SRT, WebVTT or ASS.")
    destination = output_path(args.out, ".mkv")
    ffmpeg = ffmpeg_path(args.ffmpeg)
    temp = temp_output(destination)
    try:
        run_ffmpeg([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
                    "-i", str(video), "-i", str(subs), "-map", "0", "-map", "1:0",
                    "-c", "copy", "-map_metadata", "0", "-map_chapters", "0", str(temp)], args.timeout)
        commit_temp_file(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {"status": "success", "video": video.name, "subtitles": subs.name,
            "output": destination.name, "operation": "mux", "container": "matroska"}



def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Standalone subtitle export, mux and burn-in utilities.")
    commands = root.add_subparsers(dest="command", required=True)
    ass = commands.add_parser("export-ass", help="Convert SRT/WebVTT cues to a basic styled ASS file.")
    ass.add_argument("input"); ass.add_argument("--out", required=True)
    ass.add_argument("--play-res-x", type=int, default=1920); ass.add_argument("--play-res-y", type=int, default=1080)
    ass.add_argument("--font-name", default="Arial"); ass.add_argument("--font-size", type=int, default=48)
    ass.add_argument("--alignment", type=int, default=2); ass.add_argument("--margin", type=int, default=40)
    dub = commands.add_parser("dubbing-json", help="Create a timing-preserving dubbing preparation file.")
    dub.add_argument("input"); dub.add_argument("--out", required=True)
    for name in ("mux", "burn"):
        command = commands.add_parser(name)
        command.add_argument("video"); command.add_argument("subtitles"); command.add_argument("--out", required=True)
        command.add_argument("--ffmpeg"); command.add_argument("--timeout", type=float, default=0)
        if name == "burn":
            command.add_argument("--preset", choices=("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"), default="medium")
            command.add_argument("--crf", type=int, default=18); command.add_argument("--audio-bitrate", default="192k")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = {"export-ass": do_ass, "dubbing-json": do_dubbing,
                  "mux": do_mux, "burn": do_burn}[args.command](args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except DeliveryError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}, ensure_ascii=False), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())