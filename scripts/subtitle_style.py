#!/usr/bin/env python3
"""Inspect and apply conservative, embedded WebVTT subtitle style profiles."""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Union

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_CUES = 100_000
TIME = re.compile(r"^(?:(\d{2,}):)?(\d{2}):(\d{2})[,.](\d{1,3})$")
TIMING = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)(?:\s+(.*))?$")
TAG = re.compile(r"<[^<>]+>")
PROFILE_MARKER = "/* subtitlecraft-profile:"
MANAGED_RE = re.compile(r"/\*\s*subtitlecraft-profile:\s*([a-z0-9_-]+)\s*\*/", re.I)


@dataclass
class Cue:
    start_ms: int
    end_ms: int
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


PROFILES = {
    "standard": {
        "css": [
            "color: #FFFFFF",
            "background-color: rgba(0, 0, 0, 0.78)",
            "font-family: sans-serif",
            "font-size: 1em",
            "font-style: normal",
            "font-weight: 400",
            "text-shadow: 0 1px 2px #000000",
        ],
        "cue_defaults": {"line": "85%", "position": "50%", "size": "90%", "align": "center"},
    },
    "high-contrast": {
        "css": [
            "color: #FFFFFF",
            "background-color: rgba(0, 0, 0, 0.96)",
            "font-family: sans-serif",
            "font-size: 1.1em",
            "font-style: normal",
            "font-weight: 700",
            "text-shadow: 0 1px 2px #000000",
        ],
        "cue_defaults": {"line": "85%", "position": "50%", "size": "92%", "align": "center"},
    },
    "compact": {
        "css": [
            "color: #FFFFFF",
            "background-color: rgba(0, 0, 0, 0.78)",
            "font-family: sans-serif",
            "font-size: 0.9em",
            "font-style: normal",
            "font-weight: 400",
            "text-shadow: 0 1px 2px #000000",
        ],
        "cue_defaults": {"line": "90%", "position": "50%", "size": "82%", "align": "center"},
    },
}


def timestamp_ms(value: str) -> int:
    match = TIME.fullmatch(value.strip())
    if not match:
        raise ValueError(f"Invalid timestamp: {value!r}")
    hours, minutes, seconds, fraction = match.groups()
    if int(minutes) > 59 or int(seconds) > 59:
        raise ValueError(f"Invalid timestamp component: {value!r}")
    return ((int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)) * 1000
            + int(fraction.ljust(3, "0")))


def format_time(value: int) -> str:
    if isinstance(value, bool) or value < 0:
        raise ValueError("Timestamp must be a non-negative integer number of milliseconds")
    hours, rem = divmod(value, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def chunks(text: str) -> list[str]:
    return [part.strip("\n") for part in re.split(r"\n[ \t]*\n+", text.strip()) if part.strip()]


def read_text(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Input must be an existing regular file, not a symbolic link")
    if MAX_INPUT_BYTES and path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MB safety limit")
    raw = path.read_bytes()
    if MAX_INPUT_BYTES and len(raw) > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MB safety limit")
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            pass
    raise ValueError("Unsupported text encoding; use UTF-8 or UTF-16")


def parse_srt(text: str) -> Document:
    cues: list[Cue] = []
    warnings: list[str] = []
    for number, block in enumerate(chunks(text.lstrip("\ufeff")), 1):
        rows = block.splitlines()
        matches = [index for index, row in enumerate(rows) if TIMING.match(row)]
        if len(matches) != 1:
            raise ValueError(f"SRT block {number}: expected exactly one timing line")
        pos = matches[0]
        match = TIMING.match(rows[pos])
        assert match is not None
        start, end = timestamp_ms(match.group(1)), timestamp_ms(match.group(2))
        if end <= start:
            raise ValueError(f"SRT block {number}: cue end must be later than start")
        before = [row.strip() for row in rows[:pos] if row.strip()]
        identifier = before[-1] if before else ""
        if len(before) > 1:
            warnings.append(f"Block {number}: extra text before timing line")
        cues.append(Cue(start, end, "\n".join(rows[pos + 1:]).strip(), identifier, match.group(3) or ""))
    if not cues:
        raise ValueError("No subtitle cues found")
    if MAX_CUES and len(cues) > MAX_CUES:
        raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    return Document("srt", cues, [], list(cues), warnings)


def parse_vtt(text: str) -> Document:
    rows = text.lstrip("\ufeff").rstrip().splitlines()
    if not rows or not re.fullmatch(r"WEBVTT(?:[ \t].*)?", rows[0]) or "-->" in rows[0]:
        raise ValueError("WebVTT file must begin with WEBVTT")
    separator = next((index for index, row in enumerate(rows[1:], 1) if not row.strip()), None)
    if separator is None:
        header, body = [row for row in rows[1:] if row.strip()], ""
    else:
        header, body = [row for row in rows[1:separator] if row.strip()], "\n".join(rows[separator + 1:])
    cues: list[Cue] = []
    blocks: list[Union[Cue, str]] = []
    warnings: list[str] = []
    for number, block in enumerate(chunks(body), 1):
        lines = block.splitlines()
        first = lines[0].strip()
        positions = [index for index, line in enumerate(lines) if TIMING.match(line)]
        metadata = (first in ("STYLE", "REGION", "NOTE") or first.startswith(("NOTE ", "NOTE\t", "REGION ", "REGION\t")))
        if not positions and metadata:
            blocks.append(block)
            continue
        if len(positions) != 1 or positions[0] not in (0, 1):
            raise ValueError(f"WebVTT block {number}: malformed cue")
        pos = positions[0]
        match = TIMING.match(lines[pos])
        assert match is not None
        start, end = timestamp_ms(match.group(1)), timestamp_ms(match.group(2))
        if end <= start:
            raise ValueError(f"WebVTT block {number}: cue end must be later than start")
        cue = Cue(start, end, "\n".join(lines[pos + 1:]).strip(),
                  lines[0].strip() if pos == 1 else "", match.group(3) or "")
        cues.append(cue)
        blocks.append(cue)
    if not cues:
        raise ValueError("No WebVTT cues found")
    if MAX_CUES and len(cues) > MAX_CUES:
        raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    return Document("vtt", cues, header, blocks, warnings)


def load_document(path: Path) -> Document:
    suffix = path.suffix.lower()
    text = read_text(path)
    if suffix == ".srt":
        return parse_srt(text)
    if suffix in (".vtt", ".webvtt"):
        return parse_vtt(text)
    raise ValueError("Input extension must be .srt, .vtt, or .webvtt")


def serialize(doc: Document) -> str:
    if doc.fmt == "srt":
        output: list[str] = []
        for index, cue in enumerate(doc.cues, 1):
            output.extend((str(index),
                           f"{format_time(cue.start_ms).replace('.', ',')} --> {format_time(cue.end_ms).replace('.', ',')}",
                           cue.text, ""))
        return "\n".join(output).rstrip() + "\n"
    output = ["WEBVTT", *doc.header, ""]
    for item in doc.blocks:
        if isinstance(item, str):
            output.extend((item, ""))
        else:
            if item.identifier:
                output.append(item.identifier)
            timing = f"{format_time(item.start_ms)} --> {format_time(item.end_ms)}"
            if item.settings:
                timing += " " + item.settings
            output.extend((timing, item.text, ""))
    return "\n".join(output).rstrip() + "\n"


def _inline_tags(cues: list[Cue]) -> dict:
    counts: collections.Counter[str] = collections.Counter()
    for cue in cues:
        counts.update(TAG.findall(cue.text))
    return dict(sorted(counts.items()))


def inspect_document(doc: Document) -> dict:
    style_blocks = [item for item in doc.blocks if isinstance(item, str) and item.strip().startswith("STYLE")]
    region_blocks = [item for item in doc.blocks if isinstance(item, str) and item.strip().startswith("REGION")]
    note_blocks = [item for item in doc.blocks if isinstance(item, str) and item.strip().startswith("NOTE")]
    markers = [match.group(1) for block in style_blocks for match in MANAGED_RE.finditer(block)]
    settings = collections.Counter()
    for cue in doc.cues:
        for token in cue.settings.split():
            if ":" in token:
                settings[token.split(":", 1)[0]] += 1
    return {
        "schema": "subtitlecraft.style-inspection.v1",
        "format": doc.fmt,
        "cue_count": len(doc.cues),
        "header_metadata_lines": len(doc.header),
        "style_block_count": len(style_blocks),
        "region_block_count": len(region_blocks),
        "note_block_count": len(note_blocks),
        "managed_profiles": markers,
        "cue_identifiers": sum(bool(cue.identifier) for cue in doc.cues),
        "cue_setting_counts": dict(sorted(settings.items())),
        "inline_markup_counts": _inline_tags(doc.cues),
        "warnings": list(doc.warnings),
        "limitations": (["SRT has no standard embedded global font, color, or position stylesheet; inline markup is preserved."]
                        if doc.fmt == "srt" else
                        ["WebVTT style support and rendering can vary by player; inspect the result in the target player."]),
    }


def _style_block(profile: str) -> str:
    rules = PROFILES[profile]["css"]
    return "STYLE\n" + PROFILE_MARKER + " " + profile + " */\n::cue {\n" + "".join(
        "  " + rule + ";\n" for rule in rules
    ) + "}"


def _apply_defaults(cue: Cue, defaults: dict[str, str]) -> list[str]:
    tokens = cue.settings.split()
    present = {token.split(":", 1)[0] for token in tokens if ":" in token}
    added = []
    safe_defaults = defaults
    if "region" in present:
        # WebVTT region association is ignored when line, size or vertical is set.
        safe_defaults = {key: value for key, value in defaults.items()
                         if key not in ("line", "size", "vertical")}
    for key, value in safe_defaults.items():
        if key not in present:
            token = f"{key}:{value}"
            tokens.append(token)
            present.add(key)
            added.append(token)
    cue.settings = " ".join(tokens)
    return added


def apply_profile(doc: Document, profile: str) -> tuple[Document, dict]:
    if doc.fmt != "vtt":
        raise ValueError("Embedded global style profiles require WebVTT; SRT supports preserved inline markup only")
    if profile not in PROFILES:
        raise ValueError(f"Unknown style profile: {profile}")
    clones = [Cue(c.start_ms, c.end_ms, c.text, c.identifier, c.settings) for c in doc.cues]
    mapping = {id(original): clone for original, clone in zip(doc.cues, clones)}
    blocks: list[Union[Cue, str]] = [
        mapping[id(item)] if isinstance(item, Cue) else item for item in doc.blocks
    ]
    managed_indexes = [index for index, item in enumerate(blocks)
                       if isinstance(item, str) and MANAGED_RE.search(item)]
    duplicate_managed = max(0, len(managed_indexes) - 1)
    first_cue = next((index for index, item in enumerate(blocks) if isinstance(item, Cue)), len(blocks))
    retained: list[Union[Cue, str]] = []
    for item in blocks:
        if isinstance(item, str) and MANAGED_RE.search(item):
            continue
        retained.append(item)
    first_cue = next((index for index, item in enumerate(retained) if isinstance(item, Cue)), len(retained))
    retained.insert(first_cue, _style_block(profile))
    defaults_added = []
    for index, cue in enumerate(clones, 1):
        added = _apply_defaults(cue, PROFILES[profile]["cue_defaults"])
        if added:
            defaults_added.append({"cue": index, "settings_added": added})
    result = Document(doc.fmt, clones, list(doc.header), retained, list(doc.warnings))
    report = {
        "schema": "subtitlecraft.style-application.v1",
        "profile": profile,
        "cue_count": len(clones),
        "managed_style_blocks_replaced": len(managed_indexes),
        "duplicate_managed_blocks_removed": duplicate_managed,
        "cue_default_settings_added": defaults_added,
        "custom_style_blocks_preserved": sum(
            isinstance(item, str) and item.strip().startswith("STYLE") and not MANAGED_RE.search(item)
            for item in retained
        ),
        "region_blocks_preserved": sum(
            isinstance(item, str) and item.strip().startswith("REGION") for item in retained
        ),
        "note_blocks_preserved": sum(
            isinstance(item, str) and item.strip().startswith("NOTE") for item in retained
        ),
        "inline_markup_preserved": True,
        "status": "written",
        "warning": "Visual style, font availability, and cue placement must be verified in the target subtitle player.",
    }
    return result, report


def write_new_output(destination: Path, content: str) -> Path:
    if destination.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    target = destination.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                         dir=target.parent, prefix=target.name + ".",
                                         suffix=".tmp", delete=False) as handle:
            temporary = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, target)
            os.unlink(temporary)
        except FileExistsError:
            raise FileExistsError(f"Output already exists: {target}")
        return target
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def _paths_safe(source: Path, output: Path, report: Path | None) -> None:
    if output.is_symlink() or (report and report.is_symlink()):
        raise ValueError("Output and report paths must not be symbolic links")
    source_path = source.expanduser().resolve()
    output_path = output.expanduser().resolve()
    if source_path == output_path or (report and source_path == report.expanduser().resolve()):
        raise ValueError("Output/report path must differ from the source")
    if report and output_path == report.expanduser().resolve():
        raise ValueError("Subtitle output and JSON report paths must differ")
    if output_path.exists() or (report and report.expanduser().resolve().exists()):
        raise FileExistsError("Output or report already exists; choose new paths")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inspect and style SRT/WebVTT subtitles.")
    parser.add_argument("--no-safety-limits", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)
    inspect = sub.add_parser("inspect", help="Inspect existing formatting and presentation metadata")
    inspect.add_argument("input", type=Path)
    inspect.add_argument("--report", type=Path)
    apply = sub.add_parser("apply", help="Apply a managed style profile to a WebVTT file")
    apply.add_argument("input", type=Path)
    apply.add_argument("--profile", choices=tuple(PROFILES), required=True)
    apply.add_argument("--out", type=Path)
    apply.add_argument("--report", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    global MAX_INPUT_BYTES, MAX_CUES
    args = build_parser().parse_args(argv)
    previous_limits = (MAX_INPUT_BYTES, MAX_CUES)
    if args.no_safety_limits: MAX_INPUT_BYTES = MAX_CUES = 0
    try:
        doc = load_document(args.input)
        if args.command == "inspect":
            report = inspect_document(doc)
            if args.report:
                if args.report.is_symlink() or args.report.expanduser().resolve() == args.input.expanduser().resolve():
                    raise ValueError("Report path must be a new, non-symlink path distinct from source")
                report_path = args.report.expanduser().resolve()
                report["report_file"] = report_path.name
                write_new_output(report_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        output = args.out or args.input.with_name(args.input.stem + ".styled.vtt")
        _paths_safe(args.input, output, args.report)
        if output.suffix.lower() not in (".vtt", ".webvtt"):
            raise ValueError("Styled WebVTT output must use .vtt or .webvtt extension")
        styled, report = apply_profile(doc, args.profile)
        report["output"] = output.name
        if args.report:
            report["report_file"] = args.report.name
        if args.report:
            write_new_output(args.report, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        try:
            write_new_output(output, serialize(styled))
        except Exception:
            if args.report:
                args.report.expanduser().resolve().unlink(missing_ok=True)
            raise
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    finally:
        MAX_INPUT_BYTES, MAX_CUES = previous_limits


if __name__ == "__main__":
    raise SystemExit(main())
