#!/usr/bin/env python3
"""Audit whether an independent timed transcript is covered by target subtitle cues."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "subtitlecraft.transcript.v1"
DEFAULT_MAX_BYTES = 50 * 1024 * 1024
DEFAULT_MAX_SEGMENTS = 250_000
TIME = re.compile(r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{1,3})")


class CoverageError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CoverageError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def selected_file(value: str, label: str, limit: int) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise CoverageError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise CoverageError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise CoverageError(f"{label} must be a regular file.")
    if limit and path.stat().st_size > limit:
        raise CoverageError(f"{label} exceeds the configured byte limit.")
    return path


def new_output(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise CoverageError("Refusing to overwrite an existing report.")
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir():
        raise CoverageError("Report parent must be an existing directory.")
    return parent / raw.name


def number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CoverageError(f"{label} must be numeric.")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise CoverageError(f"{label} must be finite and non-negative.")
    return result


def parse_timestamp(value: str) -> float:
    match = TIME.fullmatch(value.strip())
    if not match:
        raise CoverageError("Unsupported subtitle timecode.")
    h, m, s, ms = match.groups()
    h = h or "0"
    if int(m) >= 60 or int(s) >= 60:
        raise CoverageError("Invalid subtitle timecode.")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def read_reference(path: Path, max_bytes: int, max_segments: int) -> tuple[str, list[dict[str, Any]]]:
    if max_bytes and path.stat().st_size > max_bytes:
        raise CoverageError("Reference transcript exceeds the configured byte limit.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CoverageError("Reference transcript must be readable UTF-8 JSON.") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise CoverageError(f"Reference transcript must use {SCHEMA}.")
    language = data.get("language")
    raw = data.get("segments")
    if not isinstance(language, str) or not language.strip() or not isinstance(raw, list) or not raw:
        raise CoverageError("Reference transcript requires language and timed segments.")
    if max_segments and len(raw) > max_segments:
        raise CoverageError("Reference transcript exceeds the configured segment cap.")
    segments = []
    previous = -1.0
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise CoverageError(f"Reference segment {i} is malformed.")
        start = number(item.get("start"), f"Reference segment {i} start")
        end = number(item.get("end"), f"Reference segment {i} end")
        text = item.get("text")
        if end <= start or start < previous or not isinstance(text, str) or not text.strip():
            raise CoverageError(f"Reference segment {i} has invalid order, time or text.")
        previous = start
        segments.append({"index": i, "id": item.get("id"), "start": start,
                         "end": end, "text": text.strip()})
    return language.strip(), segments


def read_subtitles(path: Path, max_bytes: int, max_segments: int) -> list[dict[str, Any]]:
    if max_bytes and path.stat().st_size > max_bytes:
        raise CoverageError("Subtitle file exceeds the configured byte limit.")
    if path.suffix.lower() not in {".srt", ".vtt"}:
        raise CoverageError("Target subtitles must be SRT or WebVTT.")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise CoverageError("Subtitle file must be readable UTF-8.") from exc
    cues = []
    for block in re.split(r"\r?\n[ \t]*\r?\n", text.strip()):
        lines = block.splitlines()
        index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if index is None:
            continue
        parts = lines[index].split("-->")
        if len(parts) != 2:
            raise CoverageError("Malformed subtitle cue timing.")
        start, end = parse_timestamp(parts[0]), parse_timestamp(parts[1].strip().split()[0])
        content = "\n".join(lines[index + 1:]).strip()
        if end <= start:
            raise CoverageError("Subtitle cue end must be after start.")
        if not content:
            continue
        cues.append({"index": len(cues) + 1, "start": start, "end": end, "text": content})
        if max_segments and len(cues) > max_segments:
            raise CoverageError("Target subtitles exceed the configured cue cap.")
    if not cues:
        raise CoverageError("No timed subtitle cues were found.")
    return cues


def covered_seconds(start: float, end: float, cues: list[dict[str, Any]]) -> float:
    intervals = sorted((max(start, x["start"]), min(end, x["end"])) for x in cues
                       if x["end"] > start and x["start"] < end)
    total, cursor_start, cursor_end = 0.0, None, None
    for left, right in intervals:
        if right <= left:
            continue
        if cursor_start is None:
            cursor_start, cursor_end = left, right
        elif left <= cursor_end:
            cursor_end = max(cursor_end, right)
        else:
            total += cursor_end - cursor_start
            cursor_start, cursor_end = left, right
    if cursor_start is not None:
        total += cursor_end - cursor_start
    return total


def audit(reference: list[dict[str, Any]], cues: list[dict[str, Any]],
          min_coverage: float, max_pairs: int = 5_000_000) -> dict[str, Any]:
    if not math.isfinite(min_coverage) or not 0 <= min_coverage <= 1:
        raise CoverageError("Minimum coverage must be finite and within [0, 1].")
    if max_pairs < 0:
        raise CoverageError("Pair-check limit must be non-negative; 0 disables it.")
    pair_checks = len(reference) * len(cues)
    if max_pairs and pair_checks > max_pairs:
        raise CoverageError(
            f"Coverage audit would require {pair_checks} reference/cue checks; "
            f"the configured limit is {max_pairs}. Reduce inputs or use --max-pairs 0."
        )
    rows = []
    for item in reference:
        duration = item["end"] - item["start"]
        covered = covered_seconds(item["start"], item["end"], cues)
        ratio = min(1.0, covered / duration)
        candidates = [cue["index"] for cue in cues
                      if cue["end"] > item["start"] and cue["start"] < item["end"]]
        rows.append({"reference_index": item["index"], "reference_id": item["id"],
                     "start": round(item["start"], 3), "end": round(item["end"], 3),
                     "coverage_ratio": round(ratio, 4),
                     "covered_seconds": round(covered, 3),
                     "candidate_cue_indices": candidates,
                     "possible_omission": ratio < min_coverage,
                     "text": item["text"]})
    gaps = [x for x in rows if x["possible_omission"]]
    return {"reference_segment_count": len(reference), "target_cue_count": len(cues),
            "comparison_count": pair_checks, "minimum_coverage": min_coverage,
            "possible_omission_count": len(gaps), "segments": rows}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.max_bytes < 0 or args.max_segments < 0 or args.max_pairs < 0:
        raise CoverageError("Input limits must be non-negative; 0 disables them.")
    reference_path = selected_file(args.reference, "Reference transcript", args.max_bytes)
    subtitle_path = selected_file(args.subtitles, "Target subtitles", args.max_bytes)
    output = new_output(args.out)
    language, reference = read_reference(reference_path, args.max_bytes, args.max_segments)
    cues = read_subtitles(subtitle_path, args.max_bytes, args.max_segments)
    result = audit(reference, cues, args.min_coverage, args.max_pairs)
    report = {"schema": "subtitlecraft.subtitle-coverage-report.v1",
              "status": "partial" if result["possible_omission_count"] else "no_large_time_gaps_detected",
              "reference": {"filename": reference_path.name, "sha256": sha256(reference_path),
                            "language": language},
              "target": {"filename": subtitle_path.name, "sha256": sha256(subtitle_path),
                         "format": subtitle_path.suffix.lower().lstrip(".")},
              **result,
              "limitations": [
                  "This is temporal coverage analysis, not speech recognition or semantic comparison.",
                  "The reference must be independently produced from the audio; an incomplete reference cannot reveal its own omissions.",
                  "Shortened, translated, split or merged subtitle cues can be legitimate; low timing coverage is a review flag, not proof of omitted dialogue.",
                  "The report does not infer missing words or generate replacement subtitles.",
              ]}
    fd = None
    created = False
    try:
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            fd = None
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as exc:
        if fd is not None:
            os.close(fd)
        if created:
            output.unlink(missing_ok=True)
        raise CoverageError("Could not create a private coverage report.") from exc
    return report


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Flag possible subtitle time-coverage gaps against an independent timed transcript.")
    p.add_argument("--reference", required=True, help="Independent subtitlecraft.transcript.v1 JSON.")
    p.add_argument("--subtitles", required=True, help="Target SRT or WebVTT.")
    p.add_argument("--out", required=True)
    p.add_argument("--min-coverage", type=float, default=0.5)
    p.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES, help="Per-input bytes; 0 disables.")
    p.add_argument("--max-segments", type=int, default=DEFAULT_MAX_SEGMENTS, help="Per-file cues; 0 disables.")
    p.add_argument("--max-pairs", type=int, default=5_000_000,
                   help="Maximum reference/cue comparisons; 0 disables this local complexity cap.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        report = run(args)
        print(json.dumps({"status": report["status"],
                          "possible_omission_count": report["possible_omission_count"],
                          "report": Path(args.out).name}, ensure_ascii=False))
        return 0
    except (CoverageError, OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
