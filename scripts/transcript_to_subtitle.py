#!/usr/bin/env python3
"""Validate normalized timestamped transcript JSON and render SRT or WebVTT."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

SCHEMA = "subtitlecraft.transcript.v1"
DEFAULT_MAX_INPUT_BYTES = 50 * 1024 * 1024
DEFAULT_MAX_SEGMENTS = 250_000
SEGMENT_KEYS = {"id", "start", "end", "text", "speaker", "words", "kind"}
WORD_KEYS = {"start", "end", "text"}


class TranscriptError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise TranscriptError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise TranscriptError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise TranscriptError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise TranscriptError(f"{label} must be a regular file.")
    return path


def new_output(value: str, suffix: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise TranscriptError("Refusing to overwrite an existing output.")
    if raw.suffix.lower() != suffix:
        raise TranscriptError(f"Output must use the {suffix} extension.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise TranscriptError("Output directory must already exist.") from exc
    return parent / raw.name


def number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TranscriptError(f"{label} must be a finite numeric timestamp.")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise TranscriptError(f"{label} must be finite and non-negative.")
    return result


def valid_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise TranscriptError(f"{label} must contain non-empty text.")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    if any(not line.strip() for line in value.split("\n")):
        raise TranscriptError(f"{label} cannot contain blank lines.")
    if any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
        raise TranscriptError(f"{label} contains an unsupported control character.")
    return value.strip()


def valid_label(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or "-->" in value or any(ord(ch) < 32 for ch in value):
        raise TranscriptError(f"{label} must be a single-line string without control characters.")
    return value.strip()


def validate_document(path: Path, max_input_bytes: int,
                      max_segments: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if max_input_bytes < 0 or max_segments < 0:
        raise TranscriptError("Configured limits must be non-negative; 0 disables that limit.")
    if max_input_bytes and path.stat().st_size > max_input_bytes:
        raise TranscriptError(f"Transcript exceeds the {max_input_bytes}-byte input limit.")
    try:
        with path.open("rb") as handle:
            raw = handle.read(max_input_bytes + 1 if max_input_bytes else -1)
        if max_input_bytes and len(raw) > max_input_bytes:
            raise TranscriptError(f"Transcript exceeds the {max_input_bytes}-byte input limit.")
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise TranscriptError("Input must be readable UTF-8 JSON.") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise TranscriptError(f"Input must use schema {SCHEMA}.")
    language = valid_label(data.get("language"), "Transcript language")
    raw_segments = data.get("segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raise TranscriptError("Transcript must contain at least one timestamped segment.")
    if max_segments and len(raw_segments) > max_segments:
        raise TranscriptError(f"Transcript exceeds the {max_segments}-segment limit.")

    segments: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    previous_start = -1.0
    for index, raw in enumerate(raw_segments, 1):
        if not isinstance(raw, dict):
            raise TranscriptError(f"Segment {index} must be an object.")
        unknown = set(raw) - SEGMENT_KEYS
        missing = {"start", "end", "text"} - set(raw)
        if unknown or missing:
            raise TranscriptError(f"Segment {index} has unsupported or missing fields.")
        start = number(raw["start"], f"Segment {index} start")
        end = number(raw["end"], f"Segment {index} end")
        if end <= start:
            raise TranscriptError(f"Segment {index} end must be after start.")
        if start < previous_start:
            raise TranscriptError("Segments must be ordered by non-decreasing start time.")
        previous_start = start
        text = valid_text(raw["text"], f"Segment {index} text")
        ident = raw.get("id")
        if ident is not None:
            ident = valid_label(ident, f"Segment {index} cue identifier")
            if ident in seen_ids:
                raise TranscriptError(f"Duplicate cue identifier: {ident}")
            seen_ids.add(ident)
        speaker = raw.get("speaker")
        if speaker is not None:
            speaker = valid_label(speaker, f"Segment {index} speaker")
        kind = raw.get("kind", "dialogue")
        if not isinstance(kind, str) or kind not in {"dialogue", "event"}:
            raise TranscriptError(f"Segment {index} kind must be 'dialogue' or 'event'.")

        words = raw.get("words", [])
        if not isinstance(words, list):
            raise TranscriptError(f"Segment {index} words must be an array.")
        checked_words = []
        previous_word_start = -1.0
        for word_index, word in enumerate(words, 1):
            if not isinstance(word, dict) or set(word) != WORD_KEYS:
                raise TranscriptError(f"Segment {index} word {word_index} has unsupported or missing fields.")
            word_start = number(word["start"], f"Segment {index} word {word_index} start")
            word_end = number(word["end"], f"Segment {index} word {word_index} end")
            word_text = valid_text(word["text"], f"Segment {index} word {word_index} text")
            if word_end <= word_start or word_start < start or word_end > end:
                raise TranscriptError(f"Segment {index} word {word_index} is outside its segment interval.")
            if word_start < previous_word_start:
                raise TranscriptError(f"Segment {index} words are not chronologically ordered.")
            previous_word_start = word_start
            checked_words.append({"start": word_start, "end": word_end, "text": word_text})
        segments.append({"id": ident, "start": start, "end": end, "text": text,
                         "speaker": speaker,
                         "kind": kind, "words": checked_words})
    return {"schema": SCHEMA, "language": language.strip()}, segments


def milliseconds(value: float) -> int:
    return int(round(value * 1000))


def stamp(value: float, vtt: bool) -> str:
    total = milliseconds(value)
    hours, total = divmod(total, 3_600_000)
    minutes, total = divmod(total, 60_000)
    seconds, millis = divmod(total, 1000)
    separator = "." if vtt else ","
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{millis:03}"


def render(segments: list[dict[str, Any]], fmt: str,
           include_speakers: bool = False) -> tuple[str, list[str]]:
    vtt = fmt == "vtt"
    lines = ["WEBVTT", ""] if vtt else []
    warnings = []
    for index, segment in enumerate(segments, 1):
        start_ms, end_ms = milliseconds(segment["start"]), milliseconds(segment["end"])
        if end_ms <= start_ms:
            raise TranscriptError(f"Segment {index} is shorter than the output's 1 ms timing precision.")
        text = segment["text"]
        if include_speakers and segment["speaker"]:
            text = f"[{segment['speaker']}] {text}"
        if vtt and "-->" in text:
            text = text.replace("-->", "--&gt;")
            warnings.append(f"Segment {index}: escaped a literal arrow sequence for WebVTT syntax.")
        if vtt:
            if segment["id"]:
                lines.append(segment["id"])
            lines.extend([f"{stamp(segment['start'], True)} --> {stamp(segment['end'], True)}",
                          text, ""])
        else:
            lines.extend([str(index), f"{stamp(segment['start'], False)} --> {stamp(segment['end'], False)}",
                          text, ""])
    return "\n".join(lines).rstrip() + "\n", warnings


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def write_new(path: Path, content: str) -> None:
    created = False
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            created = True
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError as exc:
        raise TranscriptError("Refusing to overwrite an existing output.") from exc
    except OSError as exc:
        if created:
            path.unlink(missing_ok=True)
        raise TranscriptError("Could not write the new output file.") from exc


def convert(args: argparse.Namespace) -> dict[str, Any]:
    source = selected_file(args.input, "Transcript input")
    output_suffix = ".vtt" if args.format == "vtt" or (
        args.format == "auto" and args.out.lower().endswith(".vtt")
    ) else ".srt"
    fmt = "vtt" if output_suffix == ".vtt" else "srt"
    if args.format != "auto" and args.format != fmt:
        raise TranscriptError("Output extension and --format do not match.")
    output = new_output(args.out, output_suffix)
    report_path = new_output(args.report, ".json") if args.report else None
    if report_path is not None and report_path == output:
        raise TranscriptError("Subtitle and report outputs must be different files.")
    data, segments = validate_document(source, args.max_input_bytes, args.max_segments)
    rendered, warnings = render(segments, fmt, args.include_speakers)
    write_new(output, rendered)
    speaker_labels = sorted({item["speaker"] for item in segments if item["speaker"]})
    result = {
        "schema": "subtitlecraft.subtitle-output-report.v1",
        "status": "success",
        "input": {"filename": source.name, "sha256": digest(source)},
        "output": {"filename": output.name, "sha256": digest(output), "format": fmt,
                   "segment_count": len(segments), "word_count": sum(len(x["words"]) for x in segments)},
        "language": data["language"],
        "speaker_labels": speaker_labels,
        "speaker_labels_embedded": bool(args.include_speakers),
        "event_segment_count": sum(x["kind"] == "event" for x in segments),
        "word_timestamps": {
            "segments_with_words": sum(bool(x["words"]) for x in segments),
            "segments_without_words": sum(not bool(x["words"]) for x in segments),
            "coverage": "complete" if all(x["words"] for x in segments) else
                        "partial" if any(x["words"] for x in segments) else "not_provided",
        },
        "warnings": warnings,
        "source_modified": False,
        "network_transfer": False,
        "limitations": [
            "Only normalized subtitlecraft.transcript.v1 JSON is accepted; provider-specific raw JSON must first be mapped without inventing fields or timestamps.",
            "The script validates word timestamps but writes cue-level segment timestamps; it does not synthesize word times or infer missing cue boundaries.",
            "Speaker IDs are file-local voice labels, not character identities."
        ],
    }
    if report_path is not None:
        try:
            write_new(report_path, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        except Exception:
            output.unlink(missing_ok=True)
            raise
    return result


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Validate normalized timestamped transcripts and write SRT/WebVTT.")
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--format", choices=("auto", "srt", "vtt"), default="auto")
    p.add_argument("--report")
    p.add_argument("--include-speakers", action="store_true",
                   help="Prefix cue text with the file-local speaker label.")
    p.add_argument("--max-input-bytes", type=int, default=DEFAULT_MAX_INPUT_BYTES,
                   help="Maximum JSON bytes; 0 disables the local byte limit.")
    p.add_argument("--max-segments", type=int, default=DEFAULT_MAX_SEGMENTS,
                   help="Maximum segments; 0 disables the local count limit.")
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        result = convert(parser().parse_args(argv))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (TranscriptError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
