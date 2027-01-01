#!/usr/bin/env python3
"""Prepare and apply reviewable, source-hash-locked subtitle edits."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

TIME = re.compile(r"^(?:(\d+):)?(\d{2}):(\d{2})[,.](\d{3})$")
TIMING = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)(.*)$")
SCHEMA = "subtitlecraft.edit.v1"
MAX_PATCH_BYTES = 5 * 1024 * 1024


class EditError(ValueError):
    pass


def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise EditError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EditError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise EditError(f"{label} must be a regular file.")
    return path


def new_output(value: str, suffix: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise EditError("Refusing to overwrite an existing output.")
    if raw.suffix.lower() != suffix:
        raise EditError(f"Output must use the {suffix} extension.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EditError("Output directory must already exist.") from exc
    return parent / raw.name


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EditError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_time(value: str) -> float:
    match = TIME.fullmatch(value.strip())
    if not match:
        raise EditError("Invalid subtitle timestamp.")
    hours, minutes, seconds, millis = match.groups()
    if int(minutes) >= 60 or int(seconds) >= 60:
        raise EditError("Subtitle minutes and seconds must be below 60.")
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000


def parse_document(path: Path, max_input_bytes: int, max_cues: int) -> tuple[str, list[str], list[dict[str, Any]]]:
    if max_input_bytes < 0 or max_cues < 0:
        raise EditError("Input and cue limits must be zero (unlimited) or positive.")
    if max_input_bytes and path.stat().st_size > max_input_bytes:
        raise EditError(f"Subtitle input exceeds the {max_input_bytes}-byte limit.")
    if path.suffix.lower() not in {".srt", ".vtt"}:
        raise EditError("Only SRT and WebVTT are supported.")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise EditError("Subtitle file must be readable UTF-8 text.") from exc
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n[ \t]*\n", text.strip())
    cues = []
    for block_index, block in enumerate(blocks):
        lines = block.split("\n")
        # Cue identifiers may begin with NOTE, STYLE, REGION or WEBVTT.
        # A block is metadata only when it has no cue timing line.
        timing_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing_index is None:
            marker = lines[0].strip()
            if path.suffix.lower() == ".vtt" and re.fullmatch(r"(?:WEBVTT(?:[ \t].*)?|NOTE(?:[ \t].*)?|STYLE|REGION)", marker):
                continue
            raise EditError("Non-empty subtitle block has no valid cue timing line.")
        match = TIMING.fullmatch(lines[timing_index])
        if not match:
            raise EditError("Malformed subtitle timing line.")
        start, end = parse_time(match.group(1)), parse_time(match.group(2))
        if end <= start:
            raise EditError("Cue end must be after its start.")
        body = "\n".join(lines[timing_index + 1:])
        if not body.strip():
            raise EditError("Empty subtitle cues cannot be edited safely.")
        if max_cues and len(cues) >= max_cues:
            raise EditError(f"Subtitle input exceeds the {max_cues}-cue limit.")
        cues.append({"id": f"cue-{len(cues)+1:06}", "block_index": block_index,
                     "timing_index": timing_index, "start_seconds": start,
                     "end_seconds": end, "text": body,
                     "start_token": match.group(1), "end_token": match.group(2),
                     "timing_extra": match.group(3)})
    if not cues:
        raise EditError("No valid subtitle cues were found.")
    return text, blocks, cues


def prepare(args: argparse.Namespace) -> dict:
    source = selected_file(args.input, "Subtitle input")
    destination = new_output(args.out, ".json")
    _, _, cues = parse_document(source, args.max_input_bytes, args.max_cues)
    payload = {"schema": SCHEMA, "source_file": source.name,
               "source_format": source.suffix.lower().lstrip("."),
               "source_sha256": hash_file(source),
               "instructions": "Edit cue text or times; keep every cue ID and order. Do not invent unclear dialogue.",
               "cues": [{"id": c["id"], "start_seconds": c["start_seconds"],
                         "end_seconds": c["end_seconds"], "text": c["text"]} for c in cues]}
    write_new(destination, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return {"status": "success", "source": source.name, "review_file": destination.name,
            "cue_count": len(cues), "source_sha256": payload["source_sha256"]}


def format_like(seconds: float, original: str) -> str:
    if not math.isfinite(seconds) or seconds < 0:
        raise EditError("Edited cue times must be finite and non-negative.")
    millis = int(round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    separator = "," if "," in original else "."
    if original.count(":") == 1 and hours == 0:
        return f"{minutes:02}:{secs:02}{separator}{millis:03}"
    return f"{hours:02}:{minutes:02}:{secs:02}{separator}{millis:03}"


def write_new(path: Path, text: str) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except FileExistsError as exc:
        raise EditError("Refusing to overwrite an existing output.") from exc
    except OSError as exc:
        path.unlink(missing_ok=True)
        raise EditError("Could not write edited subtitle.") from exc


def apply(args: argparse.Namespace) -> dict:
    source = selected_file(args.input, "Subtitle input")
    patch_path = selected_file(args.patch, "Edit JSON")
    destination = new_output(args.out, source.suffix.lower())
    report_path = new_output(args.report, ".json") if args.report else None
    if args.max_patch_bytes < 0:
        raise EditError("Patch byte limit cannot be negative.")
    try:
        with patch_path.open("rb") as handle:
            raw = handle.read(args.max_patch_bytes + 1 if args.max_patch_bytes else -1)
        if args.max_patch_bytes and len(raw) > args.max_patch_bytes:
            raise EditError("Edit JSON exceeds the configured byte limit.")
        patch = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError, EditError) as exc:
        raise EditError("Edit JSON is invalid or unreadable.") from exc
    if not isinstance(patch, dict) or set(patch) != {"schema", "source_file", "source_format", "source_sha256", "instructions", "cues"} or patch.get("schema") != SCHEMA:
        raise EditError("Unsupported edit JSON schema.")
    if patch.get("source_sha256") != hash_file(source):
        raise EditError("Edit JSON is stale; the source subtitle changed after review preparation.")
    _, blocks, original = parse_document(source, args.max_input_bytes, args.max_cues)
    updates = patch.get("cues")
    if not isinstance(updates, list) or len(updates) != len(original):
        raise EditError("Every source cue must appear exactly once in the edit file.")
    changed = 0
    for old, new in zip(original, updates):
        if not isinstance(new, dict) or set(new) != {"id", "start_seconds", "end_seconds", "text"} or new.get("id") != old["id"]:
            raise EditError("Cue IDs/order cannot be changed or removed; each cue must keep the expected fields.")
        text = new.get("text")
        start = new.get("start_seconds")
        end = new.get("end_seconds")
        if not isinstance(text, str) or not text.strip() or "\x00" in text:
            raise EditError(f"Cue {old['id']} needs non-empty text without NUL characters.")
        normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
        if any(not line.strip() for line in normalized_text.split("\n")):
            raise EditError(f"Cue {old['id']} cannot contain blank lines.")
        if not isinstance(start, (int, float)) or isinstance(start, bool) or not math.isfinite(start):
            raise EditError(f"Cue {old['id']} has an invalid start time.")
        if not isinstance(end, (int, float)) or isinstance(end, bool) or not math.isfinite(end) or end <= start:
            raise EditError(f"Cue {old['id']} has an invalid end time.")
        if any(ord(ch) < 32 and ch not in "\n\t" for ch in normalized_text):
            raise EditError(f"Cue {old['id']} contains unsupported control characters.")
        lines = blocks[old["block_index"]].split("\n")
        time_line = lines[old["timing_index"]]
        if start != old["start_seconds"] or end != old["end_seconds"]:
            lines[old["timing_index"]] = (
                f"{format_like(float(start), old['start_token'])} --> "
                f"{format_like(float(end), old['end_token'])}{old['timing_extra']}"
            )
        if normalized_text != old["text"]:
            lines = lines[:old["timing_index"] + 1] + normalized_text.split("\n")
        blocks[old["block_index"]] = "\n".join(lines)
        if normalized_text != old["text"] or start != old["start_seconds"] or end != old["end_seconds"]:
            changed += 1
    report = {"status": "success", "source": source.name, "output": destination.name,
              "cue_count": len(original), "changed_cues": changed,
              "source_sha256": patch["source_sha256"], "source_modified": False}
    if report_path is not None and report_path == destination:
        raise EditError("Subtitle and report outputs must be different files.")
    write_new(destination, "\n\n".join(blocks).rstrip() + "\n")
    if report_path is not None:
        try:
            write_new(report_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    return report


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Create and apply source-locked human subtitle edits.")
    commands = root.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare"); prep.add_argument("input"); prep.add_argument("--out", required=True)
    prep.add_argument("--max-input-bytes", type=int, default=20 * 1024 * 1024)
    prep.add_argument("--max-cues", type=int, default=100_000)
    edit = commands.add_parser("apply"); edit.add_argument("input"); edit.add_argument("patch")
    edit.add_argument("--out", required=True); edit.add_argument("--report")
    edit.add_argument("--max-input-bytes", type=int, default=20 * 1024 * 1024)
    edit.add_argument("--max-cues", type=int, default=100_000)
    edit.add_argument("--max-patch-bytes", type=int, default=MAX_PATCH_BYTES,
                      help="Maximum edit JSON bytes; 0 disables this safety limit.")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = prepare(args) if args.command == "prepare" else apply(args)
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except EditError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr); return 2
    except Exception as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}, ensure_ascii=False), file=sys.stderr); return 3

if __name__ == "__main__":
    raise SystemExit(main())