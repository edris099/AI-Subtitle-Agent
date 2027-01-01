#!/usr/bin/env python3
"""Conservative SRT/WebVTT collision repair with explicit timing-change reports."""
from __future__ import annotations

import argparse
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
MAX_ACTIVE_CUES = 200
STAMP = r"(?:(?:\d{2,}):)?\d{2}:\d{2}[,.]\d{1,3}"
TIMING = re.compile(r"^\s*(" + STAMP + r")\s+-->\s+(" + STAMP + r")(?:\s+(.*))?$")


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


def parse_time(value: str) -> int:
    match = re.fullmatch(r"(?:(\d{2,}):)?(\d{2}):(\d{2})[,.](\d{1,3})", value.strip())
    if not match:
        raise ValueError(f"Invalid timestamp: {value!r}")
    hours, minutes, seconds, fraction = match.groups()
    if int(minutes) > 59 or int(seconds) > 59:
        raise ValueError(f"Invalid timestamp component: {value!r}")
    return ((int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)) * 1000
            + int(fraction.ljust(3, "0")))


def format_time(value: int, separator: str) -> str:
    if isinstance(value, bool) or value < 0:
        raise ValueError("Timestamp must be a non-negative integer number of milliseconds")
    hours, rem = divmod(value, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{millis:03}"


def split_blocks(text: str) -> list[str]:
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
    for block_no, block in enumerate(split_blocks(text.lstrip("\ufeff")), 1):
        lines = block.splitlines()
        matches = [index for index, line in enumerate(lines) if TIMING.match(line)]
        if len(matches) != 1:
            raise ValueError(f"SRT block {block_no}: expected exactly one timing line")
        pos = matches[0]
        match = TIMING.match(lines[pos])
        assert match is not None
        start, end = parse_time(match.group(1)), parse_time(match.group(2))
        if end <= start:
            raise ValueError(f"SRT block {block_no}: cue end must be later than start")
        before = [line.strip() for line in lines[:pos] if line.strip()]
        identifier = before[-1] if before else ""
        if len(before) > 1:
            warnings.append(f"Block {block_no}: extra text before timing line")
        cues.append(Cue(start, end, "\n".join(lines[pos + 1:]).strip(), identifier, match.group(3) or ""))
    if not cues:
        raise ValueError("No subtitle cues found")
    if MAX_CUES and len(cues) > MAX_CUES:
        raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    return Document("srt", cues, [], list(cues), warnings)


def parse_vtt(text: str) -> Document:
    lines = text.lstrip("\ufeff").rstrip().splitlines()
    if not lines or not re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]) or "-->" in lines[0]:
        raise ValueError("WebVTT file must begin with WEBVTT")
    separator = next((index for index, line in enumerate(lines[1:], 1) if not line.strip()), None)
    if separator is None:
        header, body = [line for line in lines[1:] if line.strip()], ""
    else:
        header = [line for line in lines[1:separator] if line.strip()]
        body = "\n".join(lines[separator + 1:])
    cues: list[Cue] = []
    blocks: list[Union[Cue, str]] = []
    warnings: list[str] = []
    for block_no, block in enumerate(split_blocks(body), 1):
        block_lines = block.splitlines()
        first = block_lines[0].strip()
        matches = [index for index, line in enumerate(block_lines) if TIMING.match(line)]
        metadata = (first in ("STYLE", "REGION", "NOTE") or first.startswith(("NOTE ", "NOTE\t", "REGION ", "REGION\t")))
        if not matches and metadata:
            blocks.append(block)
            continue
        if len(matches) != 1 or matches[0] not in (0, 1):
            raise ValueError(f"WebVTT block {block_no}: malformed cue")
        pos = matches[0]
        match = TIMING.match(block_lines[pos])
        assert match is not None
        start, end = parse_time(match.group(1)), parse_time(match.group(2))
        if end <= start:
            raise ValueError(f"WebVTT block {block_no}: cue end must be later than start")
        cue = Cue(start, end, "\n".join(block_lines[pos + 1:]).strip(),
                  block_lines[0].strip() if pos == 1 else "", match.group(3) or "")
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
    if suffix in (".vtt", ".webvtt"):
        return parse_vtt(text)
    if suffix == ".srt":
        return parse_srt(text)
    raise ValueError("Input extension must be .srt, .vtt, or .webvtt")


def serialize(doc: Document) -> str:
    if doc.fmt == "srt":
        output: list[str] = []
        for index, cue in enumerate(doc.cues, 1):
            output.extend((str(index),
                           f"{format_time(cue.start_ms, ',')} --> {format_time(cue.end_ms, ',')}",
                           cue.text, ""))
        return "\n".join(output).rstrip() + "\n"
    output = ["WEBVTT", *doc.header, ""]
    for item in doc.blocks:
        if isinstance(item, str):
            output.extend((item, ""))
        else:
            if item.identifier:
                output.append(item.identifier)
            timing = f"{format_time(item.start_ms, '.')} --> {format_time(item.end_ms, '.')}"
            if item.settings:
                timing += " " + item.settings
            output.extend((timing, item.text, ""))
    return "\n".join(output).rstrip() + "\n"


def _conflicts(cues: list[Cue], gap_ms: int) -> list[dict]:
    active: list[tuple[int, Cue]] = []
    result: list[dict] = []
    for index, cue in enumerate(cues):
        threshold = cue.start_ms - gap_ms
        active = [(prior_index, prior) for prior_index, prior in active
                  if prior.end_ms > threshold]
        if MAX_ACTIVE_CUES and len(active) > MAX_ACTIVE_CUES:
            raise ValueError(f"More than {MAX_ACTIVE_CUES} simultaneously active cues; refusing unbounded repair")
        if active:
            latest_end = max(prior.end_ms for _, prior in active)
            result.append({
                "cue": index + 1,
                "conflicts_with": [prior_index + 1 for prior_index, _ in active],
                "conflict_count": len(active),
                "maximum_overlap_seconds": round(max(0, latest_end - cue.start_ms) / 1000, 3),
                "spacing_deficit_seconds": round(max(0, gap_ms - (cue.start_ms - latest_end)) / 1000, 3),
            })
        active.append((index, cue))
    return result


def _validate_timeline(cues: list[Cue]) -> None:
    if not cues:
        raise ValueError("No subtitle cues found")
    for index, cue in enumerate(cues):
        if cue.start_ms < 0 or cue.end_ms <= cue.start_ms:
            raise ValueError(f"Cue {index + 1} has invalid timing")
        if index and cue.start_ms < cues[index - 1].start_ms:
            raise ValueError("Cues are out of chronological start order; refusing to reorder subtitle meaning")


def audit_collisions(doc: Document, min_gap: float = 0.08) -> dict:
    if not math.isfinite(min_gap) or min_gap < 0:
        raise ValueError("minimum gap must be finite and non-negative")
    _validate_timeline(doc.cues)
    gap_ms = int(math.ceil(min_gap * 1000 - 1e-9))
    conflicts = _conflicts(doc.cues, gap_ms)
    return {
        "schema": "subtitlecraft.collision-audit.v1",
        "format": doc.fmt,
        "cue_count": len(doc.cues),
        "minimum_gap_seconds": round(gap_ms / 1000, 3),
        "conflict_cue_count": len(conflicts),
        "conflicts": conflicts,
        "status": "conflicts_found" if conflicts else "clean",
        "note": "Timecode-only check; it cannot determine whether overlapping dialogue is intentional.",
    }


def resolve_collisions(doc: Document, min_gap: float = 0.08, min_duration: float = 0.8,
                       allow_shift: bool = False) -> tuple[Document, dict]:
    for label, value, allow_zero in (("minimum gap", min_gap, True),
                                     ("minimum duration", min_duration, False)):
        if not math.isfinite(value) or value < 0 or (not allow_zero and value <= 0):
            requirement = "non-negative" if allow_zero else "greater than zero"
            raise ValueError(f"{label} must be finite and {requirement}")
    gap_ms = int(math.ceil(min_gap * 1000 - 1e-9))
    min_duration_ms = int(math.ceil(min_duration * 1000 - 1e-9))
    _validate_timeline(doc.cues)

    clones = [Cue(c.start_ms, c.end_ms, c.text, c.identifier, c.settings) for c in doc.cues]
    by_original_id = {id(original): clone for original, clone in zip(doc.cues, clones)}
    blocks = [by_original_id[id(item)] if isinstance(item, Cue) else item for item in doc.blocks]
    repaired = Document(doc.fmt, clones, list(doc.header), blocks, list(doc.warnings))
    before = _conflicts(clones, gap_ms)
    changes: list[dict] = []
    active: list[tuple[int, Cue]] = []

    for index, cue in enumerate(clones):
        threshold = cue.start_ms - gap_ms
        active = [(prior_index, prior) for prior_index, prior in active if prior.end_ms > threshold]
        if MAX_ACTIVE_CUES and len(active) > MAX_ACTIVE_CUES:
            raise ValueError(f"More than {MAX_ACTIVE_CUES} simultaneously active cues; refusing unbounded repair")

        if allow_shift:
            if index:
                previous_start = clones[index - 1].start_ms
                if cue.start_ms < previous_start:
                    delta = previous_start - cue.start_ms
                    cue.start_ms += delta
                    cue.end_ms += delta
                    changes.append({"cue": index + 1, "action": "shift_later",
                                    "seconds": round(delta / 1000, 3),
                                    "reason": "preserve chronological order"})
            threshold = cue.start_ms - gap_ms
            active = [(prior_index, prior) for prior_index, prior in active if prior.end_ms > threshold]
            if active:
                target_end = cue.start_ms - gap_ms
                can_trim_all = all(target_end - prior.start_ms >= min_duration_ms
                                   for _, prior in active)
                if can_trim_all:
                    for prior_index, prior in active:
                        old_end = prior.end_ms
                        prior.end_ms = target_end
                        changes.append({"cue": prior_index + 1, "action": "trim_previous_end",
                                        "seconds": round((old_end - target_end) / 1000, 3),
                                        "old_end": format_time(old_end, "," if doc.fmt == "srt" else "."),
                                        "new_end": format_time(target_end, "," if doc.fmt == "srt" else ".")})
                else:
                    required_start = max(prior.end_ms for _, prior in active) + gap_ms
                    delta = required_start - cue.start_ms
                    cue.start_ms += delta
                    cue.end_ms += delta
                    changes.append({"cue": index + 1, "action": "shift_later",
                                    "seconds": round(delta / 1000, 3),
                                    "reason": "preserve the earlier cue duration"})
        elif active:
            target_end = cue.start_ms - gap_ms
            can_trim_all = all(target_end - prior.start_ms >= min_duration_ms for _, prior in active)
            if can_trim_all:
                for prior_index, prior in active:
                    old_end = prior.end_ms
                    prior.end_ms = target_end
                    changes.append({"cue": prior_index + 1, "action": "trim_previous_end",
                                    "seconds": round((old_end - target_end) / 1000, 3),
                                    "old_end": format_time(old_end, "," if doc.fmt == "srt" else "."),
                                    "new_end": format_time(target_end, "," if doc.fmt == "srt" else ".")})
        active.append((index, cue))

    after = _conflicts(clones, gap_ms)
    changed_cues = sorted({item["cue"] for item in changes})
    report = {
        "schema": "subtitlecraft.collision-repair.v1",
        "format": doc.fmt,
        "cue_count": len(clones),
        "policy": "trim_then_shift_later" if allow_shift else "trim_previous_only",
        "minimum_gap_seconds": round(gap_ms / 1000, 3),
        "minimum_retained_duration_seconds": round(min_duration_ms / 1000, 3),
        "conflicts_before": len(before),
        "conflicts_after": len(after),
        "resolved_conflict_cues": max(0, len(before) - len(after)),
        "changed_cue_count": len(changed_cues),
        "changes": changes,
        "unresolved_conflicts": after,
        "status": "resolved" if not after else "partial",
        "notes": [
            "This is a timecode-only repair; it cannot determine whether overlapping dialogue is intentional.",
            "The default policy trims earlier cue ends only when the configured minimum duration is retained.",
            "Use --allow-shift only with explicit approval because moving later cues can reduce synchronization with the source audio.",
        ],
    }
    return repaired, report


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit and resolve subtitle timing collisions.")
    parser.add_argument("--no-safety-limits", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit", help="Report timing conflicts without changing subtitle files")
    audit.add_argument("input", type=Path)
    audit.add_argument("--min-gap", type=float, default=0.08)
    audit.add_argument("--report", type=Path)
    command = sub.add_parser("resolve", help="Write a collision-repaired copy and JSON findings")
    command.add_argument("input", type=Path)
    command.add_argument("--out", type=Path)
    command.add_argument("--report", type=Path)
    command.add_argument("--min-gap", type=float, default=0.08)
    command.add_argument("--min-duration", type=float, default=0.8)
    command.add_argument("--allow-shift", action="store_true",
                         help="Allow moving later cues forward when trimming would violate minimum duration")
    return parser


def main(argv: list[str] | None = None) -> int:
    global MAX_INPUT_BYTES, MAX_CUES, MAX_ACTIVE_CUES
    args = build_parser().parse_args(argv)
    previous_limits = (MAX_INPUT_BYTES, MAX_CUES, MAX_ACTIVE_CUES)
    if args.no_safety_limits: MAX_INPUT_BYTES = MAX_CUES = MAX_ACTIVE_CUES = 0
    try:
        doc = load_document(args.input)
        if args.command == "audit":
            report = audit_collisions(doc, args.min_gap)
            report_path = args.report
            if report_path:
                if report_path.is_symlink():
                    raise ValueError("Report must not be a symbolic link")
                resolved_report = report_path.expanduser().resolve()
                if resolved_report == args.input.expanduser().resolve():
                    raise ValueError("Report path must differ from source subtitle")
                report["report_file"] = resolved_report.name
                write_new_output(resolved_report, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1 if report["conflict_cue_count"] else 0
        output = args.out or args.input.with_name(args.input.stem + ".resolved" + args.input.suffix)
        if output.is_symlink():
            raise ValueError("Output must not be a symbolic link")
        if args.report and args.report.is_symlink():
            raise ValueError("Report must not be a symbolic link")
        output_path = output.expanduser().resolve()
        source_path = args.input.expanduser().resolve()
        if output_path == source_path:
            raise ValueError("Output must not overwrite the source subtitle")
        report_path = args.report.expanduser().resolve() if args.report else None
        if report_path and (report_path == source_path or report_path == output_path):
            raise ValueError("Report path must differ from both source and subtitle output")
        if output_path.exists() or (report_path and report_path.exists()):
            raise FileExistsError("Output or report already exists; choose new paths")
        repaired, report = resolve_collisions(doc, args.min_gap, args.min_duration, args.allow_shift)
        rendered = serialize(repaired)
        report["output"] = output_path.name
        if report_path:
            report["report_file"] = report_path.name
        write_new_output(output_path, rendered)
        if report_path:
            write_new_output(report_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["status"] == "resolved" else 3
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    finally:
        MAX_INPUT_BYTES, MAX_CUES, MAX_ACTIVE_CUES = previous_limits


if __name__ == "__main__":
    raise SystemExit(main())
