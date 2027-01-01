#!/usr/bin/env python3
"""Compare two independently produced SRT/WebVTT transcripts without running ASR."""
from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_METADATA_BYTES = 64 * 1024
MAX_CUES = 20000
MAX_PAIR_CHECKS = 250000
MAX_DETAILS = 1000
MAX_REPORT_BYTES = 10 * 1024 * 1024
MAX_PREVIEW = 300
METADATA_KEYS = {"engine", "model", "language", "device", "elapsed_seconds", "peak_memory_mb", "cpu_seconds", "cpu_percent"}


@dataclass(frozen=True)
class Cue:
    position: int
    start: float
    end: float
    text: str


def input_file(path: Path, limit: int = MAX_INPUT_BYTES) -> tuple[Path, bytes]:
    path = path.expanduser()
    if path.is_symlink() or not path.is_file():
        raise ValueError("Input must be a regular, non-symlink file")
    if limit and path.stat().st_size > limit:
        raise ValueError("Input exceeds the configured size limit")
    raw = path.read_bytes()
    if limit and len(raw) > limit:
        raise ValueError("Input exceeds the configured size limit")
    return path, raw


def parse_time(value: str) -> float:
    value = value.strip().replace(",", ".")
    parts = value.split(":")
    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours, minutes, seconds = "0", parts[0], parts[1]
    else:
        raise ValueError(f"Invalid subtitle timestamp: {value}")
    if "." not in seconds:
        raise ValueError(f"Invalid subtitle timestamp: {value}")
    whole, fraction = seconds.split(".", 1)
    if not (hours.isdigit() and minutes.isdigit() and whole.isdigit()
            and 1 <= len(fraction) <= 3 and fraction.isdigit()):
        raise ValueError(f"Invalid subtitle timestamp: {value}")
    h, m, sec = int(hours), int(minutes), int(whole)
    if m > 59 or sec > 59:
        raise ValueError(f"Out-of-range subtitle timestamp: {value}")
    millis = int(fraction.ljust(3, "0"))
    return h * 3600 + m * 60 + sec + millis / 1000


def parse_subtitles(path: Path, raw: bytes) -> tuple[str, list[Cue]]:
    suffix = path.suffix.casefold()
    if suffix not in {".srt", ".vtt"}:
        raise ValueError("Only .srt and .vtt inputs are supported")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Subtitle input must be UTF-8") from exc
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if suffix == ".vtt":
        first = normalized.splitlines()[0] if normalized.splitlines() else ""
        if not re.fullmatch(r"WEBVTT(?:[ \t].*)?", first) or "-->" in first:
            raise ValueError("WebVTT file must begin with WEBVTT")
    cues = []
    for block in re.split(r"\n[ \t]*\n", normalized):
        lines = block.splitlines()
        timing = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing is None:
            continue
        if lines[timing].count("-->") != 1:
            raise ValueError("Malformed cue timing line")
        left, right = lines[timing].split("-->")
        start = parse_time(left.strip())
        end_token = right.strip().split()[0] if right.strip() else ""
        end = parse_time(end_token)
        content = "\n".join(lines[timing + 1:]).strip()
        if not content or end <= start:
            raise ValueError("Cue text must be non-empty and end after its start")
        cues.append(Cue(len(cues) + 1, start, end, content))
        if MAX_CUES and len(cues) > MAX_CUES:
            raise ValueError("Subtitle cue count exceeds 20,000")
    if not cues:
        raise ValueError("No valid subtitle cues were found")
    return ("vtt" if suffix == ".vtt" else "srt"), cues


def load_metadata(path: Path | None) -> dict | None:
    if path is None:
        return None
    _, raw = input_file(path, MAX_METADATA_BYTES)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"Invalid engine metadata JSON: {exc}") from exc
    if not isinstance(data, dict) or set(data) - METADATA_KEYS:
        raise ValueError("Engine metadata must be an object containing only supported fields")
    for key, value in data.items():
        if key in {"engine", "model", "language", "device"}:
            if not isinstance(value, str) or not value.strip() or len(value) > 120 or any(ord(c) < 32 for c in value):
                raise ValueError(f"Invalid metadata field: {key}")
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid numeric metadata field: {key}")
    if "elapsed_seconds" in data and data["elapsed_seconds"] > 86400:
        raise ValueError("elapsed_seconds exceeds one day")
    if "peak_memory_mb" in data and data["peak_memory_mb"] > 1_000_000:
        raise ValueError("peak_memory_mb exceeds the supported range")
    if "cpu_seconds" in data and data["cpu_seconds"] > 86400:
        raise ValueError("cpu_seconds exceeds one day")
    if "cpu_percent" in data and data["cpu_percent"] > 1000:
        raise ValueError("cpu_percent exceeds the supported range")
    return data


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def selected(cues: list[Cue], start: float | None, end: float | None) -> list[Cue]:
    if start is None:
        return cues
    return [cue for cue in cues if cue.end > start and cue.start < end]


def compare_cues(a: list[Cue], b: list[Cue], tolerance: float,
                 label_a: str, label_b: str, meta_a: dict | None, meta_b: dict | None,
                 interval: list[float] | None) -> dict:
    left = sorted(a, key=lambda cue: (cue.start, cue.end, cue.position))
    right = sorted(b, key=lambda cue: (cue.start, cue.end, cue.position))
    na, nb = len(left), len(right)
    parent = list(range(na + nb))
    rank = [0] * (na + nb)

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(first: int, second: int) -> None:
        first, second = find(first), find(second)
        if first == second:
            return
        if rank[first] < rank[second]:
            first, second = second, first
        parent[second] = first
        if rank[first] == rank[second]:
            rank[first] += 1

    active = {}
    expiry = []
    pointer = checked = edges = 0
    right_index = sorted(range(nb), key=lambda i: (right[i].start, right[i].end))
    for ai, cue_a in enumerate(left):
        while pointer < nb and right[right_index[pointer]].start <= cue_a.end + tolerance:
            bi = right_index[pointer]
            active[bi] = right[bi]
            heapq.heappush(expiry, (right[bi].end, bi))
            pointer += 1
        while expiry and expiry[0][0] < cue_a.start - tolerance:
            _, bi = heapq.heappop(expiry)
            active.pop(bi, None)
        for bi, cue_b in active.items():
            if cue_b.start > cue_a.end + tolerance:
                continue
            checked += 1
            if MAX_PAIR_CHECKS and checked > MAX_PAIR_CHECKS:
                raise ValueError("Temporal alignment is too dense; compare a narrower interval")
            overlap = max(0.0, min(cue_a.end, cue_b.end) - max(cue_a.start, cue_b.start))
            shorter = min(cue_a.end - cue_a.start, cue_b.end - cue_b.start)
            close_bounds = (abs(cue_a.start - cue_b.start) <= tolerance
                            and abs(cue_a.end - cue_b.end) <= tolerance)
            if close_bounds or (shorter > 0 and overlap / shorter >= 0.5):
                union(ai, na + bi)
                edges += 1

    groups = {}
    for i, cue in enumerate(left):
        groups.setdefault(find(i), [[], []])[0].append(cue)
    for i, cue in enumerate(right):
        groups.setdefault(find(na + i), [[], []])[1].append(cue)
    ordered = sorted(groups.values(), key=lambda pair: min(
        [x.start for x in pair[0]] + [x.start for x in pair[1]]))
    summary = {"cues_a": na, "cues_b": nb, "aligned_groups": 0, "text_agreements": 0,
               "text_disagreements": 0, "segmentation_differences": 0,
               "only_in_a": 0, "only_in_b": 0, "timing_differences": 0,
               "details_omitted": 0, "candidate_pairs_checked": checked, "alignment_edges": edges}
    details = []

    def preview(value: str) -> str:
        return value[:MAX_PREVIEW] + ("…" if MAX_PREVIEW and len(value) > MAX_PREVIEW else "")

    for cues_a, cues_b in ordered:
        if cues_a and not cues_b:
            status = "only_in_a"
            summary["only_in_a"] += 1
        elif cues_b and not cues_a:
            status = "only_in_b"
            summary["only_in_b"] += 1
        else:
            summary["aligned_groups"] += 1
            text_a = " ".join(c.text for c in cues_a)
            text_b = " ".join(c.text for c in cues_b)
            same = normalized(text_a) == normalized(text_b)
            segmentation = len(cues_a) != len(cues_b)
            if same:
                summary["text_agreements"] += 1
                if segmentation:
                    status = "segmentation_difference"
                    summary["segmentation_differences"] += 1
                else:
                    status = "agreement"
            else:
                status = "text_disagreement"
                summary["text_disagreements"] += 1
                if segmentation:
                    summary["segmentation_differences"] += 1
            delta = [round(min(c.start for c in cues_b) - min(c.start for c in cues_a), 3),
                     round(max(c.end for c in cues_b) - max(c.end for c in cues_a), 3)]
            timing_diff = any(abs(x) > tolerance for x in delta)
            summary["timing_differences"] += int(timing_diff)
        if MAX_DETAILS and len(details) >= MAX_DETAILS:
            summary["details_omitted"] += 1
            continue
        text_a = " ".join(c.text for c in cues_a)
        text_b = " ".join(c.text for c in cues_b)
        span_a = ([round(min(c.start for c in cues_a), 3), round(max(c.end for c in cues_a), 3)]
                  if cues_a else None)
        span_b = ([round(min(c.start for c in cues_b), 3), round(max(c.end for c in cues_b), 3)]
                  if cues_b else None)
        details.append({
            "status": status, "a_positions": [c.position for c in cues_a],
            "b_positions": [c.position for c in cues_b],
            "a_text": preview(text_a), "b_text": preview(text_b),
            "a_timing": span_a, "b_timing": span_b,
            "b_minus_a_timing": ([round(span_b[0]-span_a[0], 3), round(span_b[1]-span_a[1], 3)]
                                 if span_a and span_b else None),
            "a_cue_count": len(cues_a), "b_cue_count": len(cues_b),
        })
    performance = {}
    if meta_a and meta_b:
        for key in ("elapsed_seconds", "peak_memory_mb", "cpu_seconds", "cpu_percent"):
            if key in meta_a and key in meta_b:
                performance[key + "_b_minus_a"] = round(meta_b[key] - meta_a[key], 3)
    return {
        "schema": "subtitlecraft.asr-engine-comparison.v1",
        "alignment": "temporal-overlap-components",
        "engines": {"a": {"label": label_a, "metadata": meta_a},
                    "b": {"label": label_b, "metadata": meta_b}},
        "interval_seconds": interval, "time_tolerance_seconds": tolerance,
        "summary": summary, "differences": details, "reported_metric_deltas": performance,
        "limitations": [
            "This tool compares existing subtitle outputs; it does not run, install, or verify ASR engines.",
            "Temporal overlap is a heuristic for alignment and can merge or split cues differently across engines.",
            "Text agreement is literal after Unicode normalization and whitespace collapse, not semantic correctness or measured accuracy; no ground truth is used.",
            "A cue present in only one output is unmatched, not proof that the other engine omitted audible speech.",
            "Performance metadata is user-supplied and is not measured or independently verified by this tool.",
            "No engine is ranked and no automatic winner is selected.",
            "Only the first 1,000 difference groups are expanded; text previews are limited to 300 characters.",
        ],
    }


def compare_files(path_a: Path, path_b: Path, label_a: str = "Engine A", label_b: str = "Engine B",
                  time_tolerance: float = 0.5, start: float | None = None, end: float | None = None,
                  metadata_a: Path | None = None, metadata_b: Path | None = None) -> dict:
    for label in (label_a, label_b):
        if not isinstance(label, str) or not label.strip() or len(label) > 80 or any(ord(c) < 32 for c in label):
            raise ValueError("Engine labels must be 1–80 safe characters")
    if isinstance(time_tolerance, bool) or not isinstance(time_tolerance, (int, float)) or not math.isfinite(time_tolerance) or not 0 <= time_tolerance <= 5:
        raise ValueError("time_tolerance must be finite and between 0 and 5 seconds")
    if (start is None) != (end is None):
        raise ValueError("Both --start and --end are required for interval filtering")
    if start is not None and (isinstance(start, bool) or isinstance(end, bool)
                              or not isinstance(start, (int, float)) or not isinstance(end, (int, float))
                              or not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start):
        raise ValueError("Interval must contain finite values with 0 <= start < end")
    pa, raw_a = input_file(path_a)
    pb, raw_b = input_file(path_b)
    if pa.resolve() == pb.resolve():
        raise ValueError("Engine outputs must be different files")
    fmt_a, cues_a = parse_subtitles(pa, raw_a)
    fmt_b, cues_b = parse_subtitles(pb, raw_b)
    all_a, all_b = len(cues_a), len(cues_b)
    cues_a = selected(cues_a, start, end)
    cues_b = selected(cues_b, start, end)
    if not cues_a or not cues_b:
        raise ValueError("Both engines must have at least one cue in the selected interval")
    meta_a, meta_b = load_metadata(metadata_a), load_metadata(metadata_b)
    interval = [float(start), float(end)] if start is not None else None
    report = compare_cues(cues_a, cues_b, float(time_tolerance), label_a.strip(), label_b.strip(),
                          meta_a, meta_b, interval)
    report["inputs"] = {
        "a": {"file": pa.name, "format": fmt_a, "sha256": hashlib.sha256(raw_a).hexdigest(),
              "total_cues_before_interval": all_a},
        "b": {"file": pb.name, "format": fmt_b, "sha256": hashlib.sha256(raw_b).hexdigest(),
              "total_cues_before_interval": all_b},
    }
    return report


def write_report(output: Path, report: dict, inputs: list[Path]) -> Path:
    dst = output.expanduser()
    if dst.is_symlink():
        raise ValueError("Report output must not be a symbolic link")
    if any(dst.resolve() == path.expanduser().resolve() for path in inputs if path is not None):
        raise ValueError("Report output must differ from all input and metadata files")
    raw = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if MAX_REPORT_BYTES and len(raw) > MAX_REPORT_BYTES:
        raise ValueError("Comparison report exceeds the 10 MB limit")
    dst.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=dst.parent, prefix=dst.name + ".", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, dst)
        except FileExistsError:
            raise FileExistsError(f"Report already exists; choose a new output path: {dst}")
        except OSError:
            fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw)
            except Exception:
                dst.unlink(missing_ok=True)
                raise
        return dst
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    global MAX_INPUT_BYTES, MAX_METADATA_BYTES, MAX_CUES, MAX_PAIR_CHECKS, MAX_DETAILS, MAX_REPORT_BYTES, MAX_PREVIEW
    parser = argparse.ArgumentParser(description="Compare SRT/WebVTT transcripts.")
    parser.add_argument("--no-safety-limits", action="store_true")
    parser.add_argument("engine_a", type=Path)
    parser.add_argument("engine_b", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--label-a", default="Engine A")
    parser.add_argument("--label-b", default="Engine B")
    parser.add_argument("--time-tolerance", type=float, default=0.5)
    parser.add_argument("--start", type=float)
    parser.add_argument("--end", type=float)
    parser.add_argument("--metadata-a", type=Path)
    parser.add_argument("--metadata-b", type=Path)
    args = parser.parse_args(argv)
    previous_limits = (MAX_INPUT_BYTES, MAX_METADATA_BYTES, MAX_CUES, MAX_PAIR_CHECKS, MAX_DETAILS, MAX_REPORT_BYTES, MAX_PREVIEW)
    if args.no_safety_limits: MAX_INPUT_BYTES = MAX_METADATA_BYTES = MAX_CUES = MAX_PAIR_CHECKS = MAX_DETAILS = MAX_REPORT_BYTES = MAX_PREVIEW = 0
    try:
        report = compare_files(args.engine_a, args.engine_b, args.label_a, args.label_b,
                               args.time_tolerance, args.start, args.end, args.metadata_a, args.metadata_b)
        report["safety_limits_disabled"] = args.no_safety_limits
        path = write_report(args.out, report,
                            [args.engine_a, args.engine_b, args.metadata_a, args.metadata_b])
        print(json.dumps({"status": "written", "output": path.name, "summary": report["summary"]},
                         ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    finally:
        MAX_INPUT_BYTES, MAX_METADATA_BYTES, MAX_CUES, MAX_PAIR_CHECKS, MAX_DETAILS, MAX_REPORT_BYTES, MAX_PREVIEW = previous_limits


if __name__ == "__main__":
    raise SystemExit(main())
