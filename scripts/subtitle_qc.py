#!/usr/bin/env python3
"""Standalone SRT/WebVTT inspection, QA, conversion, and timecode utility."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Union

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_CUES = 100_000
STAMP = r"(?:\d{2,}:)?\d{2}:\d{2}[,.]\d{1,3}"
TIMING = re.compile(r"^\s*(" + STAMP + r")\s+-->\s+(" + STAMP + r")(?:\s+(.*))?$")
TAG = re.compile(r"<[^>]*>")


@dataclass
class Cue:
    start: float
    end: float
    text: str
    identifier: str = ""
    settings: str = ""


@dataclass
class Document:
    fmt: str
    cues: list[Cue]
    header: list[str]
    blocks: list[Union[Cue, str]]
    warnings: list[str]


def timestamp_seconds(value: str) -> float:
    match = re.fullmatch(r"(?:(\d{2,}):)?(\d{2}):(\d{2})[,.](\d{1,3})", value.strip())
    if not match:
        raise ValueError(f"Invalid timestamp: {value!r}")
    hours, minutes, seconds, fraction = match.groups()
    minutes_i, seconds_i = int(minutes), int(seconds)
    if minutes_i > 59 or seconds_i > 59:
        raise ValueError(f"Invalid timestamp component: {value!r}")
    millis = int(fraction.ljust(3, "0"))
    result = int(hours or 0) * 3600 + minutes_i * 60 + seconds_i + millis / 1000
    if not math.isfinite(result):
        raise ValueError(f"Timestamp is out of range: {value!r}")
    return result


def format_timestamp(value: float, separator: str) -> str:
    if isinstance(value, bool) or not math.isfinite(value) or value < 0:
        raise ValueError("Timecode must be a finite, non-negative number")
    total_ms = int(round(value * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{millis:03}"


def _blocks(text: str) -> list[str]:
    return [part.strip("\n") for part in re.split(r"\n[ \t]*\n+", text.strip()) if part.strip()]


def _read_text(path: Path) -> str:
    if path.is_symlink():
        raise ValueError("Input must not be a symbolic link")
    if not path.is_file():
        raise ValueError(f"Input is not a regular file: {path}")
    size = path.stat().st_size
    if size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MB safety limit")
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            pass
    raise ValueError("Unsupported text encoding; save the subtitle as UTF-8 or UTF-16")


def _parse_timing(line: str, line_number: int) -> tuple[float, float, str]:
    match = TIMING.match(line)
    if not match:
        raise ValueError(f"Invalid timing line at block line {line_number}: {line!r}")
    start = timestamp_seconds(match.group(1))
    end = timestamp_seconds(match.group(2))
    if end <= start:
        raise ValueError(f"Cue end must be later than start (line {line_number})")
    return start, end, (match.group(3) or "").strip()


def parse_srt(text: str) -> Document:
    cues: list[Cue] = []
    warnings: list[str] = []
    for block_no, block in enumerate(_blocks(text.lstrip("\ufeff")), 1):
        lines = block.splitlines()
        matches = [i for i, line in enumerate(lines) if TIMING.match(line)]
        if len(matches) != 1:
            raise ValueError(f"SRT block {block_no}: expected exactly one timing line")
        pos = matches[0]
        start, end, settings = _parse_timing(lines[pos], pos + 1)
        before = [line.strip() for line in lines[:pos] if line.strip()]
        identifier = before[-1] if before else ""
        if len(before) > 1:
            warnings.append(f"Block {block_no}: extra text before timing line")
        cue_text = "\n".join(lines[pos + 1:]).strip()
        cues.append(Cue(start, end, cue_text, identifier, settings))
        if len(cues) > MAX_CUES:
            raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    if not cues:
        raise ValueError("No subtitle cues found")
    return Document("srt", cues, [], list(cues), warnings)


def parse_vtt(text: str) -> Document:
    normalized = text.lstrip("\ufeff").rstrip()
    lines = normalized.splitlines()
    if not lines or not re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]) or "-->" in lines[0]:
        raise ValueError("WebVTT file must begin with WEBVTT")
    separator = next((i for i, line in enumerate(lines[1:], 1) if not line.strip()), None)
    if separator is None:
        header, body = [line for line in lines[1:] if line.strip()], ""
    else:
        header = [line for line in lines[1:separator] if line.strip()]
        body = "\n".join(lines[separator + 1:])
    cues: list[Cue] = []
    blocks: list[Union[Cue, str]] = []
    warnings: list[str] = []
    for block_no, block in enumerate(_blocks(body), 1):
        block_lines = block.splitlines()
        first = block_lines[0].strip()
        matches = [i for i, line in enumerate(block_lines) if TIMING.match(line)]
        metadata = (first in ("STYLE", "REGION", "NOTE") or first.startswith(("NOTE ", "NOTE\t", "REGION ", "REGION\t")))
        if not matches and metadata:
            blocks.append(block)
            if first == "STYLE" or first == "REGION" or first.startswith(("REGION ", "REGION\t")):
                warnings.append(f"WebVTT {first.split()[0]} block preserved; conversion to SRT cannot retain it")
            continue
        if len(matches) != 1 or matches[0] not in (0, 1):
            raise ValueError(f"WebVTT block {block_no}: malformed cue")
        pos = matches[0]
        start, end, settings = _parse_timing(block_lines[pos], pos + 1)
        identifier = block_lines[0].strip() if pos == 1 else ""
        cue_text = "\n".join(block_lines[pos + 1:]).strip()
        cue = Cue(start, end, cue_text, identifier, settings)
        cues.append(cue)
        blocks.append(cue)
        if len(cues) > MAX_CUES:
            raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    if not cues:
        raise ValueError("No WebVTT cues found")
    return Document("vtt", cues, header, blocks, warnings)


def load_document(path: Path, fmt: str | None = None) -> Document:
    chosen = (fmt or path.suffix.lstrip(".")).lower()
    if chosen not in ("srt", "vtt", "webvtt"):
        raise ValueError("Input format must be .srt or .vtt (or use --format)")
    return parse_vtt(_read_text(path)) if chosen in ("vtt", "webvtt") else parse_srt(_read_text(path))


def serialize(doc: Document, fmt: str) -> tuple[str, list[str]]:
    fmt = "vtt" if fmt in ("vtt", "webvtt") else fmt
    if fmt not in ("srt", "vtt"):
        raise ValueError("Output format must be srt or vtt")
    warnings: list[str] = []
    if fmt == "srt":
        if doc.fmt == "vtt":
            if doc.header:
                warnings.append("WebVTT header metadata cannot be represented in SRT")
            if any(isinstance(item, str) for item in doc.blocks):
                warnings.append("WebVTT NOTE/STYLE/REGION blocks cannot be represented in SRT")
            if any(c.identifier or c.settings for c in doc.cues):
                warnings.append("WebVTT cue identifiers/settings cannot be represented in SRT")
        elif any(c.settings for c in doc.cues):
            warnings.append("Cue settings cannot be represented in SRT")
        out = []
        for i, cue in enumerate(doc.cues, 1):
            out.extend((str(i), f"{format_timestamp(cue.start, ',')} --> {format_timestamp(cue.end, ',')}", cue.text, ""))
        return "\n".join(out).rstrip() + "\n", warnings
    out = ["WEBVTT", *doc.header, ""]
    for item in doc.blocks:
        if isinstance(item, str):
            out.extend((item, ""))
        else:
            cue = item
            if cue.identifier:
                out.append(cue.identifier)
            timing = f"{format_timestamp(cue.start, '.')} --> {format_timestamp(cue.end, '.')}"
            if cue.settings:
                timing += " " + cue.settings
            out.extend((timing, cue.text, ""))
    return "\n".join(out).rstrip() + "\n", warnings


def _visible(text: str) -> str:
    return TAG.sub("", text).replace("\u200b", "")



def direction_profile(text: str) -> dict:
    """Describe Unicode bidirectional content without changing subtitle text.

    This is a QA hint, not language detection or a renderer. Players should
    apply the Unicode Bidirectional Algorithm; subtitle characters must never
    be reversed manually.
    """
    rtl = ltr = numeric = 0
    first_strong = "neutral"
    for char in _visible(text):
        bidi = unicodedata.bidirectional(char)
        if bidi in ("R", "AL"):
            rtl += 1
            if first_strong == "neutral":
                first_strong = "rtl"
        elif bidi == "L":
            ltr += 1
            if first_strong == "neutral":
                first_strong = "ltr"
        elif bidi in ("EN", "AN"):
            numeric += 1
    if rtl and ltr:
        content_direction = "mixed"
    elif rtl:
        content_direction = "rtl"
    elif ltr:
        content_direction = "ltr"
    else:
        content_direction = "neutral"
    return {
        "base_direction": first_strong,
        "content_direction": content_direction,
        "rtl_characters": rtl,
        "ltr_characters": ltr,
        "numeric_characters": numeric,
    }


def audit(doc: Document, max_cpl: int | None = None, max_lines: int | None = None,
          max_cps: float | None = None, overlap_tolerance: float = 0.0) -> dict:
    for label, value in (("max_cpl", max_cpl), ("max_lines", max_lines), ("max_cps", max_cps)):
        if value is not None and (not math.isfinite(value) or value <= 0):
            raise ValueError(f"{label} must be finite and greater than zero")
    if not math.isfinite(overlap_tolerance) or overlap_tolerance < 0:
        raise ValueError("overlap tolerance must be finite and non-negative")
    issues: list[dict] = []
    def add(level: str, code: str, cue: int | None, message: str, **extra) -> None:
        issues.append({"severity": level, "code": code, "cue": cue, "message": message, **extra})
    if not doc.cues:
        add("error", "NO_CUES", None, "No subtitle cues were found")
    previous_start = -1.0
    max_end = -1.0
    previous_text = ""
    previous_end = -1.0
    seen_ids: set[str] = set()
    for i, cue in enumerate(doc.cues, 1):
        if not cue.text.strip():
            add("error", "EMPTY_TEXT", i, "Cue contains no visible text")
        if doc.fmt == "srt" and cue.identifier != str(i):
            add("warning", "SEQUENCE_NUMBER", i, "SRT cue index is missing or not sequential")
        if cue.start < previous_start:
            add("warning", "OUT_OF_ORDER", i, "Cue starts before the previous cue")
        if cue.start < max_end - overlap_tolerance:
            add("warning", "OVERLAP", i, "Cue overlaps an earlier cue", overlap_seconds=round(max_end - cue.start, 3))
        previous_start = cue.start
        max_end = max(max_end, cue.end)
        text = _visible(cue.text)
        lines = [line for line in text.splitlines() if line.strip()]
        if max_lines is not None and len(lines) > max_lines:
            add("warning", "TOO_MANY_LINES", i, f"Cue has {len(lines)} lines; limit is {max_lines}", measured=len(lines), limit=max_lines)
        if max_cpl is not None:
            longest = max((len(line) for line in lines), default=0)
            if longest > max_cpl:
                add("warning", "LINE_TOO_LONG", i, f"Longest line has {longest} characters; limit is {max_cpl}", measured=longest, limit=max_cpl)
        if max_cps is not None and cue.end > cue.start:
            chars = len(re.sub(r"\s", "", text))
            cps = chars / (cue.end - cue.start)
            if cps > max_cps:
                add("warning", "READING_SPEED", i, f"Reading speed is {cps:.1f} characters/second; limit is {max_cps}", measured=round(cps, 2), limit=max_cps)
        normalized = re.sub(r"\W+", "", text.casefold(), flags=re.UNICODE)
        if normalized and normalized == previous_text and cue.start <= previous_end + 1.0:
            add("warning", "DUPLICATE_TEXT", i, "Cue repeats the immediately preceding cue")
        previous_text, previous_end = normalized, cue.end
        if cue.identifier:
            if cue.identifier in seen_ids:
                add("warning", "DUPLICATE_CUE_ID", i, "Cue identifier is duplicated")
            seen_ids.add(cue.identifier)
    for warning in doc.warnings:
        add("warning", "FORMAT_WARNING", None, warning)
    errors = sum(1 for item in issues if item["severity"] == "error")
    warnings = len(issues) - errors
    cue_directions = [{"cue": index, **direction_profile(cue.text)}
                      for index, cue in enumerate(doc.cues, 1)]
    direction_summary = {
        "rtl_base_cues": sum(item["base_direction"] == "rtl" for item in cue_directions),
        "ltr_base_cues": sum(item["base_direction"] == "ltr" for item in cue_directions),
        "mixed_content_cues": sum(item["content_direction"] == "mixed" for item in cue_directions),
        "neutral_cues": sum(item["base_direction"] == "neutral" for item in cue_directions),
    }
    return {"schema": "subtitlecraft.audit.v1", "format": doc.fmt, "cue_count": len(doc.cues),
            "summary": {"errors": errors, "warnings": warnings, "passed": errors == 0 and warnings == 0},
            "direction_summary": direction_summary, "cue_directions": cue_directions,
            "issues": issues}


def write_output(source: Path, destination: Path, content: str, force: bool = False) -> Path:
    if destination.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    source_resolved = source.resolve()
    destination_resolved = destination.expanduser().resolve()
    if source_resolved == destination_resolved:
        raise ValueError("Output path must be different from the source file")
    destination_resolved.parent.mkdir(parents=True, exist_ok=True)
    if destination_resolved.exists() and not force:
        raise FileExistsError(f"Output already exists (use --force to replace): {destination_resolved}")
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=destination_resolved.parent,
                                         prefix=destination_resolved.name + ".", suffix=".tmp", delete=False) as handle:
            temp_name = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if force:
            os.replace(temp_name, destination_resolved)
        else:
            try:
                os.link(temp_name, destination_resolved)
                os.unlink(temp_name)
            except FileExistsError:
                raise FileExistsError(f"Output already exists: {destination_resolved}")
            except OSError:
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                fd = os.open(destination_resolved, flags, 0o666)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output_file:
                        with open(temp_name, "r", encoding="utf-8") as source_file:
                            output_file.write(source_file.read())
                    os.unlink(temp_name)
                except Exception:
                    destination_resolved.unlink(missing_ok=True)
                    raise
    except Exception:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    return destination_resolved


def _output_arg(args, suffix: str) -> Path:
    return Path(args.out) if args.out else args.input.with_name(args.input.stem + suffix)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inspect, validate, convert, and retime SRT/WebVTT subtitles.")
    sub = parser.add_subparsers(dest="command", required=True)
    qa = sub.add_parser("audit", help="Run structural and optional reading-layout checks")
    qa.add_argument("input", type=Path)
    qa.add_argument("--format", choices=("srt", "vtt"))
    qa.add_argument("--max-cpl", type=int)
    qa.add_argument("--max-lines", type=int)
    qa.add_argument("--max-cps", type=float)
    qa.add_argument("--overlap-tolerance", type=float, default=0.0)
    qa.add_argument("--report", type=Path)
    cv = sub.add_parser("convert", help="Convert between SRT and WebVTT")
    cv.add_argument("input", type=Path)
    cv.add_argument("--to", choices=("srt", "vtt"), required=True)
    cv.add_argument("--out", type=Path)
    cv.add_argument("--force", action="store_true")
    for name in ("shift", "scale"):
        cmd = sub.add_parser(name, help="Adjust subtitle timecodes")
        cmd.add_argument("input", type=Path)
        cmd.add_argument("--out", type=Path)
        cmd.add_argument("--force", action="store_true")
        if name == "shift":
            cmd.add_argument("--offset", type=float, required=True)
        else:
            cmd.add_argument("--factor", type=float, required=True)
            cmd.add_argument("--anchor", type=float, default=0.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        doc = load_document(args.input, getattr(args, "format", None))
        if args.command == "audit":
            for label, value in (("--max-cpl", args.max_cpl), ("--max-lines", args.max_lines), ("--max-cps", args.max_cps)):
                if value is not None and (not math.isfinite(value) or value <= 0):
                    raise ValueError(f"{label} must be greater than zero")
            if not math.isfinite(args.overlap_tolerance) or args.overlap_tolerance < 0:
                raise ValueError("overlap tolerance must be finite and non-negative")
            report = audit(doc, args.max_cpl, args.max_lines, args.max_cps, args.overlap_tolerance)
            rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            if args.report:
                write_output(args.input, args.report, rendered, False)
            print(rendered, end="")
            return 0 if report["summary"]["passed"] else 1
        if args.command == "shift":
            if not math.isfinite(args.offset):
                raise ValueError("offset must be finite")
            for cue in doc.cues:
                cue.start += args.offset
                cue.end += args.offset
                if cue.start < 0:
                    raise ValueError("Shift would create a negative timestamp; no output written")
            fmt = doc.fmt
            suffix = "." + fmt
        elif args.command == "scale":
            if not math.isfinite(args.factor) or args.factor <= 0 or not math.isfinite(args.anchor) or args.anchor < 0:
                raise ValueError("factor must be positive and anchor must be finite and non-negative")
            for cue in doc.cues:
                cue.start = args.anchor + (cue.start - args.anchor) * args.factor
                cue.end = args.anchor + (cue.end - args.anchor) * args.factor
                if cue.start < 0 or cue.end <= cue.start:
                    raise ValueError("Scale would create invalid timestamps; no output written")
            fmt = doc.fmt
            suffix = "." + fmt
        else:
            fmt = args.to
            suffix = "." + fmt
        output, warnings = serialize(doc, fmt)
        destination = _output_arg(args, suffix)
        result_path = write_output(args.input, destination, output, getattr(args, "force", False))
        print(json.dumps({"status": "written", "output": str(result_path), "format": fmt,
                          "cue_count": len(doc.cues), "warnings": warnings}, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
