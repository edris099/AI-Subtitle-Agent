#!/usr/bin/env python3
"""Safe, standalone subtitle export, editing and FFmpeg delivery utilities."""
from __future__ import annotations
import argparse
import csv
import html
import json
import math
import re
import shutil
import subprocess
import sys
import threading
import tempfile
from pathlib import Path
from typing import Any

TIME = re.compile(r"^(?:(\d+):)?(\d{2}):(\d{2})[,.](\d{1,3})$")
ARROW = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)(?:\s+(.*))?$")
MAX_PATCH_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_INPUT_BYTES = 100 * 1024 * 1024
DEFAULT_MAX_CUES = 250_000
MAX_FFMPEG_DIAGNOSTIC_BYTES = 2 * 1024 * 1024

class DeliveryError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DeliveryError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result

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
    return path

def output_path(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink() or raw.exists():
        raise DeliveryError("Output already exists or is a symbolic link; choose a new path.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise DeliveryError("Output parent is unavailable.") from exc
    if not parent.is_dir():
        raise DeliveryError("Output parent must be an existing directory.")
    return parent / raw.name

def parse_time(value: str) -> float:
    match = TIME.fullmatch(value.strip())
    if not match:
        raise DeliveryError(f"Invalid subtitle timestamp: {value!r}")
    h, m, s, ms = match.groups()
    if int(m) > 59 or int(s) > 59:
        raise DeliveryError("Minutes and seconds must be between 00 and 59.")
    result = int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000
    if not math.isfinite(result):
        raise DeliveryError("Timestamp is not finite.")
    return result

def stamp(value: float, separator: str = ",") -> str:
    if not math.isfinite(value) or value < 0:
        raise DeliveryError("Cue time must be finite and non-negative.")
    total = round(value * 1000)
    h, total = divmod(total, 3_600_000)
    m, total = divmod(total, 60_000)
    s, ms = divmod(total, 1000)
    return f"{h:02}:{m:02}:{s:02}{separator}{ms:03}"

def parse_subtitles(path: Path, max_input_bytes: int = DEFAULT_MAX_INPUT_BYTES,
                    max_cues: int = DEFAULT_MAX_CUES) -> tuple[str, list[dict[str, Any]]]:
    if max_input_bytes < 0 or max_cues < 0:
        raise DeliveryError("Input and cue limits must be non-negative; 0 disables the selected limit.")
    if path.suffix.lower() not in {".srt", ".vtt"}:
        raise DeliveryError("Subtitle input must use .srt or .vtt.")
    try:
        with path.open("rb") as handle:
            raw_bytes = handle.read(max_input_bytes + 1 if max_input_bytes else -1)
        if max_input_bytes and len(raw_bytes) > max_input_bytes:
            raise DeliveryError(f"Subtitle input exceeds the configured {max_input_bytes}-byte limit.")
        raw = raw_bytes.decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise DeliveryError("Subtitle input is unreadable or not UTF-8.") from exc
    fmt = "vtt" if path.suffix.lower() == ".vtt" else "srt"
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    cues: list[dict[str, Any]] = []
    for block in blocks:
        lines = block.replace("\r\n", "\n").split("\n")
        if not lines or not any(line.strip() for line in lines):
            continue
        match_at = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if match_at is None:
            reserved = re.match(r"^(?:WEBVTT|NOTE|STYLE|REGION)(?:[ \t]|$)", lines[0])
            if fmt == "vtt" and reserved:
                continue
            raise DeliveryError("Non-empty subtitle block has no valid cue timing line.")
        match = ARROW.fullmatch(lines[match_at])
        if not match:
            raise DeliveryError("Malformed cue timing line.")
        start, end = parse_time(match.group(1)), parse_time(match.group(2))
        if end <= start:
            raise DeliveryError("Cue end must be after cue start.")
        identifier = lines[match_at - 1].strip() if match_at else ""
        if fmt == "srt" and identifier.isdigit():
            identifier = ""
        if identifier and ("-->" in identifier or any(ord(ch) < 32 for ch in identifier)):
            raise DeliveryError("Subtitle cue identifier contains invalid characters.")
        text = validate_cue_text("\n".join(lines[match_at + 1:]))
        cues.append({"id": identifier, "start": start, "end": end,
                     "text": text, "settings": match.group(3) or ""})
        if max_cues and len(cues) > max_cues:
            raise DeliveryError(f"Subtitle exceeds the configured {max_cues}-cue limit.")
    if not cues:
        raise DeliveryError("No valid subtitle cues were found.")
    previous = -1.0
    for cue in cues:
        if cue["start"] < previous:
            raise DeliveryError("Cues are not in chronological order.")
        previous = cue["start"]
    return fmt, cues

def render_subtitles(cues: list[dict[str, Any]], fmt: str) -> str:
    lines = ["WEBVTT", ""] if fmt == "vtt" else []
    for index, cue in enumerate(cues, 1):
        sep = "." if fmt == "vtt" else ","
        start, end = stamp(cue["start"], sep), stamp(cue["end"], sep)
        if fmt == "vtt":
            if cue.get("id"):
                lines.append(str(cue["id"]))
            timing = f"{start} --> {end}"
            if cue.get("settings"):
                timing += " " + str(cue["settings"])
            lines.extend([timing, cue["text"], ""])
        else:
            lines.extend([str(index), f"{start} --> {end}", cue["text"], ""])
    return "\n".join(lines).rstrip() + "\n"

def write_new(path: Path, content: str) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    except FileExistsError as exc:
        raise DeliveryError("Refusing to overwrite an existing file.") from exc
    except OSError as exc:
        raise DeliveryError(f"Could not write {path.name}.") from exc

def ass_time(value: float) -> str:
    centis = round(value * 100)
    h, centis = divmod(centis, 360000)
    m, centis = divmod(centis, 6000)
    s, cs = divmod(centis, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"

def ass_text(value: str) -> str:
    text = html.unescape(value).replace("\r\n", "\n").replace("\r", "\n")
    markers = {
        "<i>": "__ASS_I_OPEN_57C1__", "</i>": "__ASS_I_CLOSE_57C1__",
        "<b>": "__ASS_B_OPEN_57C1__", "</b>": "__ASS_B_CLOSE_57C1__",
        "<u>": "__ASS_U_OPEN_57C1__", "</u>": "__ASS_U_CLOSE_57C1__",
    }
    for tag, marker in markers.items():
        text = re.sub(re.escape(tag), marker, text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("{", r"\{").replace("}", r"\}")
    for marker, override in {
        markers["<i>"]: r"{\i1}", markers["</i>"]: r"{\i0}",
        markers["<b>"]: r"{\b1}", markers["</b>"]: r"{\b0}",
        markers["<u>"]: r"{\u1}", markers["</u>"]: r"{\u0}",
    }.items():
        text = text.replace(marker, override)
    return text.replace("\n", r"\N")

def to_ass(cues: list[dict[str, Any]], font: str, size: float) -> str:
    if not font.strip() or any(c in font for c in ",\r\n"):
        raise DeliveryError("ASS font name must be non-empty and cannot contain commas or newlines.")
    if not math.isfinite(size) or size <= 0:
        raise DeliveryError("ASS font size must be finite and positive.")
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "WrapStyle: 2",
        "ScaledBorderAndShadow: yes", "PlayResX: 1920", "PlayResY: 1080", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{font},{size:g},&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,0,0,1,2,0,2,60,60,45,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]
    for cue in cues:
        lines.append(f"Dialogue: 0,{ass_time(cue['start'])},{ass_time(cue['end'])},Default,,0,0,0,,{ass_text(cue['text'])}")
    return "\n".join(lines) + "\n"

def validate_cue_text(value: object) -> str:
    if not isinstance(value, str):
        raise DeliveryError("Cue text must be a string.")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    if not value.strip() or any(not line.strip() for line in value.split("\n")) or "\x00" in value or any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
        raise DeliveryError("Cue text is invalid or contains blank lines.")
    return value.strip()


def patch_cues(cues: list[dict[str, Any]], patch: dict[str, Any]) -> list[dict[str, Any]]:
    operations = patch.get("operations") if isinstance(patch, dict) else None
    if not isinstance(operations, list) or not operations:
        raise DeliveryError("Patch must contain a non-empty operations array.")
    result = [dict(cue) for cue in cues]
    for op in operations:
        if not isinstance(op, dict):
            raise DeliveryError("Each patch operation must be an object.")
        kind = op.get("op")
        if kind == "insert":
            after = op.get("after", len(result))
            if not isinstance(after, int) or isinstance(after, bool) or not 0 <= after <= len(result):
                raise DeliveryError("Insert 'after' must be a cue position from 0 to the current cue count.")
            start, end = parse_time(str(op.get("start", ""))), parse_time(str(op.get("end", "")))
            text = validate_cue_text(op.get("text"))
            ident = op.get("id", "")
            if not isinstance(ident, str) or "-->" in ident or any(ord(ch) < 32 for ch in ident):
                raise DeliveryError("Inserted cue has an invalid WebVTT identifier.")
            item = {"id": ident.strip(), "start": start, "end": end, "text": text, "settings": ""}
            if end <= start:
                raise DeliveryError("Inserted cues need valid timing.")
            result.insert(after, item)
            continue
        index = op.get("cue")
        if not isinstance(index, int) or isinstance(index, bool) or not 1 <= index <= len(result):
            raise DeliveryError("Patch cue must be a 1-based position in the current cue list.")
        item = result[index - 1]
        if kind == "replace":
            item["text"] = validate_cue_text(op.get("text"))
        elif kind == "set_time":
            start, end = parse_time(str(op.get("start", ""))), parse_time(str(op.get("end", "")))
            if end <= start:
                raise DeliveryError("Cue end must be after cue start.")
            item["start"], item["end"] = start, end
        elif kind == "delete":
            result.pop(index - 1)
        else:
            raise DeliveryError(f"Unknown patch operation: {kind!r}")
    for cue in result:
        if cue["end"] <= cue["start"] or not cue["text"].strip():
            raise DeliveryError("Patch produced an invalid cue.")
    ids = [cue["id"] for cue in result if cue.get("id")]
    if len(ids) != len(set(ids)):
        raise DeliveryError("Patch produced duplicate cue identifiers.")
    if any(result[i]["start"] < result[i - 1]["start"] for i in range(1, len(result))):
        raise DeliveryError("Patch must leave cues in chronological order.")
    return result

def run_ffmpeg(args: list[str], timeout: float, redact_paths: tuple[Path, ...] = (), cwd: Path | None = None) -> None:
    if not math.isfinite(timeout) or timeout < 0:
        raise DeliveryError("FFmpeg timeout must be finite and non-negative.")
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.PIPE, shell=False, cwd=str(cwd) if cwd else None)
    except OSError as exc:
        raise DeliveryError("FFmpeg could not be started.") from exc
    captured = bytearray()
    overflow = [False]
    limit = MAX_FFMPEG_DIAGNOSTIC_BYTES
    def drain() -> None:
        assert process.stderr is not None
        while True:
            block = process.stderr.read(65536)
            if not block:
                break
            room = limit - len(captured) if limit else len(block)
            if limit and len(block) > room:
                if room > 0:
                    captured.extend(block[:room])
                overflow[0] = True
                try:
                    process.kill()
                except OSError:
                    pass
                break
            captured.extend(block)
    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        process.wait(timeout=timeout or None)
    except subprocess.TimeoutExpired as exc:
        process.kill()
        process.wait()
        reader.join()
        raise DeliveryError("FFmpeg timed out; any partial output is not a valid result.") from exc
    reader.join()
    if overflow[0]:
        raise DeliveryError("FFmpeg error output exceeded the configured diagnostic limit.")
    if process.returncode:
        detail = re.sub(r"\s+", " ", captured.decode("utf-8", "replace"))
        for path in redact_paths:
            detail = detail.replace(str(path), path.name)
        detail = detail[:1800]
        raise DeliveryError(f"FFmpeg failed ({process.returncode}): {detail}")

def ffmpeg_input(path: Path) -> str:
    return str(path)

def subtitle_filter_path(path: Path) -> str:
    # Use only a safe, generated basename; the caller runs FFmpeg inside its temp directory.
    if path.name != path.as_posix() or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", path.name):
        raise DeliveryError("Subtitle filter path must be a safe generated relative filename.")
    return "subtitles=filename='" + path.name + "'"

def media_command(args: argparse.Namespace) -> None:
    media = selected_file(args.media, "Media input")
    sub = selected_file(args.subtitle, "Subtitle input")
    out = output_path(args.out)
    ffmpeg = shutil.which(args.ffmpeg or "ffmpeg")
    if not ffmpeg:
        raise DeliveryError("FFmpeg is unavailable; no installation will be attempted.")
    if args.action == "mux":
        cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
               "-protocol_whitelist", "file", "-i", ffmpeg_input(media),
               "-protocol_whitelist", "file", "-i", ffmpeg_input(sub),
               "-map", "0", "-map", "1:0", "-c", "copy", "-c:s", args.subtitle_codec,
               "-metadata:s:s:0", "language=" + args.language, str(out)]
        run_ffmpeg(cmd, args.timeout, (media, sub, out))
    else:
        if args.action == "preview":
            if not math.isfinite(args.seek) or not math.isfinite(args.duration) or args.seek < 0 or args.duration <= 0:
                raise DeliveryError("Preview seek must be non-negative and duration must be positive.")
        # FFmpeg's filter grammar has nested escaping rules. Never interpolate a user path
        # into the subtitles filter; stage an exact local copy under a generated basename.
        with tempfile.TemporaryDirectory(prefix="subtitlecraft-") as temp_name:
            temp_dir = Path(temp_name)
            safe_subtitle = temp_dir / ("subtitle" + (sub.suffix.lower() or ".srt"))
            try:
                shutil.copyfile(sub, safe_subtitle)
            except OSError as exc:
                raise DeliveryError("Could not stage the selected subtitle in a temporary directory.") from exc
            cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n"]
            if args.action == "preview":
                cmd += ["-ss", str(args.seek)]
            cmd += ["-protocol_whitelist", "file", "-i", ffmpeg_input(media)]
            if args.action == "preview":
                cmd += ["-t", str(args.duration)]
            cmd += ["-vf", subtitle_filter_path(Path(safe_subtitle.name)), "-c:v", args.video_codec,
                    "-crf", str(args.crf), "-preset", args.preset, "-c:a", args.audio_codec, str(out)]
            run_ffmpeg(cmd, args.timeout, (media, sub, out, temp_dir), cwd=temp_dir)
    if not out.is_file() or out.stat().st_size == 0:
        raise DeliveryError("FFmpeg did not create a non-empty output file.")
    print(json.dumps({"status": "success", "output": out.name, "bytes": out.stat().st_size,
                      "operation": args.action, "source_preserved": True}, ensure_ascii=False))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Safe subtitle conversion, editing and media delivery.")
    sub = root.add_subparsers(dest="action", required=True)
    for name in ("to-ass", "dubbing-csv", "edit"):
        p = sub.add_parser(name)
        p.add_argument("input")
        p.add_argument("--out", required=True)
        p.add_argument("--max-input-bytes", type=int, default=DEFAULT_MAX_INPUT_BYTES, help="Maximum subtitle input bytes; 0 disables this safety limit.")
        p.add_argument("--max-cues", type=int, default=DEFAULT_MAX_CUES, help="Maximum parsed cues; 0 disables this safety limit.")
        if name == "to-ass":
            p.add_argument("--font", default="Arial")
            p.add_argument("--font-size", type=float, default=48)
        elif name == "edit":
            p.add_argument("--patch", required=True)
            p.add_argument("--max-patch-bytes", type=int, default=MAX_PATCH_BYTES,
                           help="Maximum patch JSON bytes; 0 disables this safety limit.")
    for name in ("mux", "burn", "preview"):
        p = sub.add_parser(name)
        p.add_argument("media")
        p.add_argument("subtitle")
        p.add_argument("--out", required=True)
        p.add_argument("--ffmpeg")
        p.add_argument("--timeout", type=float, default=3600, help="FFmpeg timeout seconds; 0 disables the inner timeout.")
        p.add_argument("--max-diagnostic-bytes", type=int, default=MAX_FFMPEG_DIAGNOSTIC_BYTES,
                       help="Maximum captured FFmpeg diagnostics; 0 disables this cap.")
        if name == "mux":
            p.add_argument("--subtitle-codec", default="copy")
            p.add_argument("--language", default="und")
        else:
            p.add_argument("--video-codec", default="libx264")
            p.add_argument("--audio-codec", default="copy")
            p.add_argument("--crf", type=int, default=18)
            p.add_argument("--preset", default="medium")
            if name == "preview":
                p.add_argument("--seek", type=float, default=0)
                p.add_argument("--duration", type=float, default=30)
    return root

def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.action in ("to-ass", "dubbing-csv", "edit"):
            source = selected_file(args.input, "Subtitle input")
            fmt, cues = parse_subtitles(source, args.max_input_bytes, args.max_cues)
            out = output_path(args.out)
            if args.action == "to-ass":
                write_new(out, to_ass(cues, args.font, args.font_size))
            elif args.action == "dubbing-csv":
                with out.open("x", encoding="utf-8-sig", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=["cue", "start", "end", "duration", "speaker", "delivery", "source_text", "translated_text"])
                    writer.writeheader()
                    for i, cue in enumerate(cues, 1):
                        writer.writerow({"cue": i, "start": stamp(cue["start"], "."), "end": stamp(cue["end"], "."),
                                         "duration": f"{cue['end']-cue['start']:.3f}", "speaker": "",
                                         "delivery": "", "source_text": cue["text"], "translated_text": ""})
            else:
                patch_path = selected_file(args.patch, "Patch file")
                if args.max_patch_bytes < 0:
                    raise DeliveryError("Patch byte limit cannot be negative.")
                with patch_path.open("rb") as handle:
                    patch_bytes = handle.read(args.max_patch_bytes + 1 if args.max_patch_bytes else -1)
                if args.max_patch_bytes and len(patch_bytes) > args.max_patch_bytes:
                    raise DeliveryError("Patch file exceeds the configured byte limit.")
                patch = json.loads(patch_bytes.decode("utf-8-sig"), object_pairs_hook=unique_object)
                write_new(out, render_subtitles(patch_cues(cues, patch), fmt))
            print(json.dumps({"status": "success", "operation": args.action, "input_format": fmt,
                              "cue_count": len(cues), "output": out.name,
                              "source_preserved": True}, ensure_ascii=False))
        else:
            if args.timeout < 0 or not math.isfinite(args.timeout):
                raise DeliveryError("FFmpeg timeout must be finite and non-negative.")
            if args.max_diagnostic_bytes < 0:
                raise DeliveryError("Diagnostic byte limit cannot be negative.")
            MAX_FFMPEG_DIAGNOSTIC_BYTES = args.max_diagnostic_bytes
            media_command(args)
        return 0
    except (DeliveryError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
