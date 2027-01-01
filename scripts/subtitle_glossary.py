#!/usr/bin/env python3
"""Check project glossary consistency between source and translated SRT/WebVTT."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_CUES = 100_000
MAX_ENTRIES = 500
MAX_ALIASES = 20
MAX_TERM_CHARS = 200
STAMP = r"(?:\d{2,}:)?\d{2}:\d{2}[,.]\d{1,3}"
TIMING = re.compile(r"^\s*(" + STAMP + r")\s+-->\s+(" + STAMP + r")(?:\s+.*)?$")
CJK = re.compile(r"[\u2e80-\u2eff\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


def _read(path: Path) -> str:
    if path.is_symlink():
        raise ValueError(f"Input must not be a symbolic link: {path.name}")
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    if MAX_INPUT_BYTES and path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("Subtitle/glossary exceeds the 20 MB safety limit")
    raw = path.read_bytes()
    if MAX_INPUT_BYTES and len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Subtitle/glossary exceeds the 20 MB safety limit")
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Unsupported text encoding in {path.name}; use UTF-8 or UTF-16")


def _seconds(value: str) -> float:
    parts = value.replace(",", ".").split(":")
    if len(parts) == 2:
        hours, minutes, seconds = 0, int(parts[0]), parts[1]
    elif len(parts) == 3:
        hours, minutes, seconds = int(parts[0]), int(parts[1]), parts[2]
    else:
        raise ValueError(f"Invalid timestamp: {value}")
    whole, fraction = seconds.split(".", 1)
    sec, millis = int(whole), int(fraction.ljust(3, "0"))
    if minutes > 59 or sec > 59 or hours < 0 or millis > 999:
        raise ValueError(f"Invalid timestamp component: {value}")
    result = hours * 3600 + minutes * 60 + sec + millis / 1000
    if not math.isfinite(result):
        raise ValueError(f"Timestamp is out of range: {value}")
    return result


def _blocks(text: str) -> list[str]:
    return [part.strip("\n") for part in re.split(r"\n[ \t]*\n+", text.strip()) if part.strip()]


def parse_subtitles(path: Path) -> list[Cue]:
    fmt = path.suffix.lower()
    if fmt not in (".srt", ".vtt"):
        raise ValueError(f"Unsupported subtitle format: {path.suffix}; use .srt or .vtt")
    text = _read(path).lstrip("\ufeff")
    if fmt == ".vtt":
        lines = text.rstrip().splitlines()
        if not lines or not re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]) or "-->" in lines[0]:
            raise ValueError("WebVTT file must begin with WEBVTT")
        separator = next((i for i, line in enumerate(lines[1:], 1) if not line.strip()), None)
        body = "" if separator is None else "\n".join(lines[separator + 1:])
    else:
        body = text
    cues: list[Cue] = []
    for number, block in enumerate(_blocks(body), 1):
        rows = block.splitlines()
        first = rows[0].strip()
        positions = [i for i, line in enumerate(rows) if TIMING.match(line)]
        metadata = (fmt == ".vtt" and
                    (first in ("NOTE", "STYLE", "REGION") or
                     first.startswith(("NOTE ", "NOTE\t", "REGION ", "REGION\t"))))
        if not positions and metadata:
            continue
        if len(positions) != 1 or (fmt == ".vtt" and positions[0] not in (0, 1)):
            raise ValueError(f"Subtitle block {number} has no unique valid timing line")
        pos = positions[0]
        match = TIMING.match(rows[pos])
        assert match is not None
        start, end = _seconds(match.group(1)), _seconds(match.group(2))
        if end <= start:
            raise ValueError(f"Cue {number} ends at or before it starts")
        cue_text = "\n".join(rows[pos + 1:]).strip()
        cues.append(Cue(start, end, cue_text))
        if MAX_CUES and len(cues) > MAX_CUES:
            raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    if not cues:
        raise ValueError(f"No subtitle cues found in {path.name}")
    return cues


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_glossary(path: Path, target_language: str = "") -> list[dict]:
    try:
        payload = json.loads(_read(path), object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Glossary is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Glossary must be a JSON object")
    schema = payload.get("schema")
    if schema == "subtitlecraft.series-glossary.v1":
        series = payload.get("series")
        if (not isinstance(series, dict) or payload.get("version") != 1
                or isinstance(payload.get("version"), bool)):
            raise ValueError("Series glossary is missing valid metadata or version")
        declared = series.get("target_language")
        if target_language and isinstance(declared, str) and declared.strip():
            if declared.strip().casefold() != target_language.strip().casefold():
                raise ValueError("Glossary target_language does not match the requested language")
        entries = payload.get("entries")
        if not isinstance(entries, list) or (MAX_ENTRIES and len(entries) > MAX_ENTRIES):
            raise ValueError("Series glossary entries must be an array of at most 500 items")
        normalized = []
        seen_ids: set[str] = set()
        seen_sources: set[str] = set()
        for index, entry in enumerate(entries, 1):
            if not isinstance(entry, dict):
                raise ValueError(f"Glossary entry {index} must be an object")
            entry_id = entry.get("id")
            source, target = entry.get("source"), entry.get("target")
            if not isinstance(entry_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", entry_id) or entry_id in seen_ids:
                raise ValueError(f"Glossary entry {index} has a missing or duplicate id")
            seen_ids.add(entry_id)
            if not isinstance(source, str) or not isinstance(target, str):
                raise ValueError(f"Glossary entry {index} needs string source and target terms")
            source, target = source.strip(), target.strip()
            if (not source or not target or (MAX_TERM_CHARS and (len(source) > MAX_TERM_CHARS or len(target) > MAX_TERM_CHARS))
                    or any(char in source + target for char in "\r\n\0")):
                raise ValueError(f"Glossary entry {index} has an invalid source or target")
            aliases = entry.get("aliases", [])
            target_aliases = entry.get("target_aliases", [])
            if (not isinstance(aliases, list) or not isinstance(target_aliases, list)
                    or (MAX_ALIASES and (len(aliases) > MAX_ALIASES or len(target_aliases) > MAX_ALIASES))
                    or any(not isinstance(item, str) or not item.strip() or (MAX_TERM_CHARS and len(item) > MAX_TERM_CHARS)
                           or any(char in item for char in "\r\n\0") for item in aliases + target_aliases)):
                raise ValueError(f"Glossary entry {entry_id} has invalid aliases")
            status = entry.get("status", "candidate")
            if not isinstance(status, str) or status not in ("candidate", "approved", "rejected"):
                raise ValueError(f"Glossary entry {entry_id} has an invalid review status")
            case_sensitive = entry.get("case_sensitive", False)
            whole_word = entry.get("whole_word", False)
            required = entry.get("required", True)
            if not all(isinstance(flag, bool) for flag in (case_sensitive, whole_word, required)):
                raise ValueError(f"Glossary entry {entry_id} flags must be booleans")
            sources = [source, *aliases]
            targets = [target, *target_aliases]
            for term in sources:
                key = term.casefold()
                if key in seen_sources:
                    raise ValueError(f"Ambiguous series glossary source term: {term}")
                seen_sources.add(key)
            if source.casefold() in {item.casefold() for item in aliases}:
                raise ValueError(f"Series glossary entry {entry_id} repeats its canonical term in aliases")
            if status == "approved":
                normalized.append({"source": source, "sources": sources, "target": target,
                                   "targets": targets, "case_sensitive": case_sensitive,
                                   "whole_word": whole_word, "required": required})
        return normalized
    if schema != "subtitlecraft.glossary.v1":
        raise ValueError("Expected glossary schema subtitlecraft.glossary.v1 or subtitlecraft.series-glossary.v1")
    declared = payload.get("target_language")
    if target_language and isinstance(declared, str) and declared.strip():
        if declared.strip().casefold() != target_language.strip().casefold():
            raise ValueError("Glossary target_language does not match the requested language")
    entries = payload.get("entries")
    if not isinstance(entries, list) or not entries or (MAX_ENTRIES and len(entries) > MAX_ENTRIES):
        raise ValueError("Glossary must contain 1 to 500 entries")
    normalized: list[dict] = []
    seen: set[tuple[str, bool, bool]] = set()
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"Glossary entry {index} must be an object")
        source, target = entry.get("source"), entry.get("target")
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError(f"Glossary entry {index} needs string source and target terms")
        source, target = source.strip(), target.strip()
        if (not source or not target or (MAX_TERM_CHARS and (len(source) > MAX_TERM_CHARS or len(target) > MAX_TERM_CHARS))
                or any(char in source + target for char in "\r\n\0")):
            raise ValueError(f"Glossary entry {index} has an empty, overlong, or invalid term")
        case_sensitive = entry.get("case_sensitive", False)
        whole_word = entry.get("whole_word", False)
        required = entry.get("required", True)
        if not all(isinstance(flag, bool) for flag in (case_sensitive, whole_word, required)):
            raise ValueError(f"Glossary entry {index} flags must be booleans")
        key = (source.casefold(), case_sensitive, whole_word)
        if key in seen:
            raise ValueError(f"Duplicate glossary source term: {source}")
        seen.add(key)
        normalized.append({"source": source, "sources": [source], "target": target,
                           "targets": [target], "case_sensitive": case_sensitive,
                           "whole_word": whole_word, "required": required})
    return normalized

def _contains(text: str, term: str, case_sensitive: bool, whole_word: bool) -> bool:
    if whole_word and CJK.search(term):
        return term in text if case_sensitive else term.casefold() in text.casefold()
    if whole_word:
        flags = 0 if case_sensitive else re.IGNORECASE
        return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, flags) is not None
    if case_sensitive:
        return term in text
    return term.casefold() in text.casefold()


def audit(source_path: Path, translated_path: Path, glossary_path: Path,
          target_language: str = "", time_tolerance: float = 0.0) -> dict:
    if source_path.resolve() == translated_path.resolve():
        raise ValueError("Source and translated subtitle paths must be different")
    if not math.isfinite(time_tolerance) or time_tolerance < 0:
        raise ValueError("Time tolerance must be finite and non-negative")
    source = parse_subtitles(source_path)
    translated = parse_subtitles(translated_path)
    glossary = load_glossary(glossary_path, target_language)
    issues: list[dict] = []
    for index, result in enumerate(translated, 1):
        if not result.text.strip():
            issues.append({"severity": "error", "code": "EMPTY_TRANSLATED_CUE",
                           "cue_id": f"cue-{index:06d}",
                           "message": "Translated cue contains no text"})
    if len(source) != len(translated):
        issues.append({"severity": "error", "code": "CUE_COUNT_MISMATCH",
                       "source_count": len(source), "translated_count": len(translated),
                       "message": "Source and translated files have different cue counts"})
    checked = 0
    for index, (original, result) in enumerate(zip(source, translated), 1):
        cue_id = f"cue-{index:06d}"
        if abs(original.start - result.start) > time_tolerance or abs(original.end - result.end) > time_tolerance:
            issues.append({"severity": "error", "code": "TIMING_CHANGED", "cue_id": cue_id,
                           "source": [original.start, original.end],
                           "translated": [result.start, result.end],
                           "message": "Translation changed the source cue timing"})
        for entry in glossary:
            if not entry["required"]:
                continue
            matched_sources = [term for term in entry["sources"]
                               if _contains(original.text, term, entry["case_sensitive"], entry["whole_word"])]
            if matched_sources:
                checked += 1
                matched_targets = [term for term in entry["targets"]
                                   if _contains(result.text, term, entry["case_sensitive"], entry["whole_word"])]
                if not matched_targets:
                    issues.append({"severity": "warning", "code": "GLOSSARY_MISMATCH", "cue_id": cue_id,
                                   "source_term": matched_sources[0], "required_target": entry["target"],
                                   "accepted_targets": entry["targets"],
                                   "message": "Required approved glossary term was not found in the translated cue"})
    errors = sum(issue["severity"] == "error" for issue in issues)
    warnings = len(issues) - errors
    return {"schema": "subtitlecraft.glossary-audit.v1", "target_language": target_language or None,
            "source_cues": len(source), "translated_cues": len(translated),
            "glossary_entries": len(glossary), "term_occurrences_checked": checked,
            "summary": {"errors": errors, "warnings": warnings, "passed": not issues},
            "issues": issues}


def main(argv: list[str] | None = None) -> int:
    global MAX_INPUT_BYTES, MAX_CUES, MAX_ENTRIES, MAX_ALIASES, MAX_TERM_CHARS
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-safety-limits", action="store_true")
    parser.add_argument("source", type=Path)
    parser.add_argument("translated", type=Path)
    parser.add_argument("--glossary", type=Path, required=True)
    parser.add_argument("--target-language", default="")
    parser.add_argument("--time-tolerance", type=float, default=0.0)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    previous_limits = (MAX_INPUT_BYTES, MAX_CUES, MAX_ENTRIES, MAX_ALIASES, MAX_TERM_CHARS)
    if args.no_safety_limits: MAX_INPUT_BYTES = MAX_CUES = MAX_ENTRIES = MAX_ALIASES = MAX_TERM_CHARS = 0
    try:
        report = audit(args.source, args.translated, args.glossary,
                       args.target_language, args.time_tolerance)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            if args.report.resolve() in (args.source.resolve(), args.translated.resolve(), args.glossary.resolve()):
                raise ValueError("Report path must be different from all input files")
            args.report.parent.mkdir(parents=True, exist_ok=True)
            with args.report.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(rendered)
        print(rendered, end="")
        return 0 if report["summary"]["passed"] else 1
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        MAX_INPUT_BYTES, MAX_CUES, MAX_ENTRIES, MAX_ALIASES, MAX_TERM_CHARS = previous_limits


if __name__ == "__main__":
    raise SystemExit(main())
