#!/usr/bin/env python3
"""Create and maintain explicit, user-managed series/project subtitle glossaries."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SCHEMA = "subtitlecraft.series-glossary.v1"
MAX_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 500
MAX_ALIASES = 20
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
CATEGORIES = {"character", "place", "term", "honorific", "sound", "other"}
STATUSES = {"candidate", "approved", "rejected"}
ENTRY_FIELDS = {
    "id", "source", "aliases", "target", "target_aliases", "category",
    "status", "case_sensitive", "whole_word", "required", "notes",
}


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _term(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    original = value
    value = value.strip()
    if not value or original != value or len(value) > 200 or any(char in value for char in "\r\n\0"):
        raise ValueError(f"{label} must contain 1 to 200 characters on one line")
    return value


def _terms(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or (MAX_ALIASES and len(value) > MAX_ALIASES):
        raise ValueError(f"{label} must be an array of at most {MAX_ALIASES} strings")
    result = [_term(item, f"{label} item") for item in value]
    folded = [item.casefold() for item in result]
    if len(set(folded)) != len(folded):
        raise ValueError(f"{label} contains duplicate terms")
    return result


def validate_payload(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        raise ValueError(f"Expected schema {SCHEMA}")
    if isinstance(payload.get("version"), bool) or payload.get("version") != 1:
        raise ValueError("Glossary version must be integer 1")
    series = payload.get("series")
    if not isinstance(series, dict):
        raise ValueError("Glossary needs a series metadata object")
    series_id = series.get("id")
    if not isinstance(series_id, str) or not ID.fullmatch(series_id):
        raise ValueError("series.id must be a lowercase stable identifier (1-64 characters)")
    for field in ("name", "source_language", "target_language"):
        _term(series.get(field), f"series.{field}")
    entries = payload.get("entries")
    if not isinstance(entries, list) or (MAX_ENTRIES and len(entries) > MAX_ENTRIES):
        raise ValueError(f"entries must be an array with at most {MAX_ENTRIES} terms")
    seen_ids: set[str] = set()
    seen_sources: dict[str, str] = {}
    counts = {status: 0 for status in STATUSES}
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"Entry {number} must be an object")
        unknown = set(entry) - ENTRY_FIELDS
        if unknown:
            raise ValueError(f"Entry {number} has unsupported fields: {', '.join(sorted(unknown))}")
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not ID.fullmatch(entry_id):
            raise ValueError(f"Entry {number} id must be a lowercase stable identifier")
        if entry_id in seen_ids:
            raise ValueError(f"Duplicate entry id: {entry_id}")
        seen_ids.add(entry_id)
        source = _term(entry.get("source"), f"Entry {entry_id} source")
        target = _term(entry.get("target"), f"Entry {entry_id} target")
        aliases = _terms(entry.get("aliases", []), f"Entry {entry_id} aliases")
        target_aliases = _terms(entry.get("target_aliases", []), f"Entry {entry_id} target_aliases")
        if source.casefold() in {item.casefold() for item in aliases}:
            raise ValueError(f"Entry {entry_id} repeats its canonical source in aliases")
        for term in [source, *aliases]:
            key = term.casefold()
            owner = seen_sources.get(key)
            if owner is not None:
                raise ValueError(f"Ambiguous source term {term!r} is already assigned to {owner}")
            seen_sources[key] = entry_id
        category = entry.get("category", "term")
        status = entry.get("status", "candidate")
        if not isinstance(category, str) or category not in CATEGORIES:
            raise ValueError(f"Entry {entry_id} has an unsupported category")
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError(f"Entry {entry_id} has an unsupported status")
        for flag in ("case_sensitive", "whole_word", "required"):
            if flag in entry and not isinstance(entry[flag], bool):
                raise ValueError(f"Entry {entry_id} {flag} must be a boolean")
        notes = entry.get("notes", "")
        if not isinstance(notes, str) or len(notes) > 1000 or "\0" in notes:
            raise ValueError(f"Entry {entry_id} notes must be text of at most 1000 characters")
        counts[status] += 1
        # Keep locals explicit so validation does not normalize or mutate user data.
        _ = target, target_aliases
    return {
        "schema": "subtitlecraft.series-glossary-validation.v1",
        "series_id": series["id"],
        "series_name": series["name"],
        "source_language": series["source_language"],
        "target_language": series["target_language"],
        "entry_count": len(entries),
        "status_counts": counts,
        "unique_source_terms": len(seen_sources),
        "passed": True,
    }


def read_glossary(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Input must be an existing regular JSON file, not a symbolic link")
    if MAX_BYTES and path.stat().st_size > MAX_BYTES:
        raise ValueError("Glossary exceeds the configured file-size limit")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Glossary is not valid JSON: {exc}") from exc
    validate_payload(payload)
    return payload


def write_new(path: Path, payload: dict, source: Path | None = None) -> Path:
    if path.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    target = path.expanduser().resolve()
    if source is not None and target == source.expanduser().resolve():
        raise ValueError("Output must be different from the source glossary")
    if target.exists():
        raise FileExistsError(f"Output already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if MAX_BYTES and len(data.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Glossary exceeds configured file-size limit")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                         dir=target.parent, prefix=target.name + ".",
                                         suffix=".tmp", delete=False) as handle:
            temporary = handle.name
            handle.write(data)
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


def init_glossary(output: Path, series_id: str, series_name: str,
                  source_language: str, target_language: str) -> dict:
    payload = {
        "schema": SCHEMA,
        "version": 1,
        "series": {
            "id": series_id,
            "name": series_name,
            "source_language": source_language,
            "target_language": target_language,
        },
        "entries": [],
    }
    report = validate_payload(payload)
    report["output"] = write_new(output, payload).name
    report["status"] = "created"
    return report


def add_entry(source: Path, output: Path, entry_json: str) -> dict:
    payload = read_glossary(source)
    try:
        entry = json.loads(entry_json, object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Entry JSON is invalid: {exc}") from exc
    if not isinstance(entry, dict):
        raise ValueError("Entry JSON must be one object")
    if entry.get("status", "candidate") != "candidate":
        raise ValueError("New terms must start as candidates; use set-status after human review")
    entry["status"] = "candidate"
    payload["entries"].append(entry)
    report = validate_payload(payload)
    report["output"] = write_new(output, payload, source).name
    report["status"] = "entry-added"
    report["entry_id"] = entry.get("id")
    return report


def set_status(source: Path, output: Path, entry_id: str, status: str) -> dict:
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("Status must be candidate, approved, or rejected")
    payload = read_glossary(source)
    matches = [entry for entry in payload["entries"] if entry["id"] == entry_id]
    if len(matches) != 1:
        raise ValueError(f"Entry id not found: {entry_id}")
    matches[0]["status"] = status
    report = validate_payload(payload)
    report["output"] = write_new(output, payload, source).name
    report["status"] = "status-updated"
    report["entry_id"] = entry_id
    report["new_entry_status"] = status
    return report


def add_limit_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-file-bytes", type=int, default=MAX_BYTES,
                        help="Maximum JSON bytes; 0 disables this safety limit.")
    parser.add_argument("--max-entries", type=int, default=MAX_ENTRIES,
                        help="Maximum glossary entries; 0 disables this count limit.")
    parser.add_argument("--max-aliases", type=int, default=MAX_ALIASES,
                        help="Maximum aliases per term; 0 disables this count limit.")


def main(argv: list[str] | None = None) -> int:
    global MAX_BYTES, MAX_ENTRIES, MAX_ALIASES
    parser = argparse.ArgumentParser(description="Maintain an explicit, portable series subtitle glossary.")
    parser.add_argument("--no-safety-limits", action="store_true", help="Disable all glossary JSON, term-count and alias-count caps.")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("init", help="Create an empty glossary without overwriting files")
    add_limit_options(create)
    create.add_argument("--out", type=Path, required=True)
    create.add_argument("--series-id", required=True)
    create.add_argument("--series-name", required=True)
    create.add_argument("--source-language", required=True)
    create.add_argument("--target-language", required=True)
    validate = sub.add_parser("validate", help="Validate glossary structure and ambiguity")
    add_limit_options(validate)
    validate.add_argument("input", type=Path)
    add = sub.add_parser("add", help="Add one candidate/approved term to a new glossary copy")
    add_limit_options(add)
    add.add_argument("input", type=Path)
    add.add_argument("--entry-json", required=True)
    add.add_argument("--out", type=Path, required=True)
    status = sub.add_parser("set-status", help="Change one term's review state in a new copy")
    add_limit_options(status)
    status.add_argument("input", type=Path)
    status.add_argument("--entry-id", required=True)
    status.add_argument("--status", choices=sorted(STATUSES), required=True)
    status.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    original_limits = (MAX_BYTES, MAX_ENTRIES, MAX_ALIASES)
    try:
        if args.no_safety_limits:
            args.max_file_bytes = args.max_entries = args.max_aliases = 0
        if min(args.max_file_bytes, args.max_entries, args.max_aliases) < 0:
            raise ValueError("Configured limits must be non-negative; 0 disables the corresponding cap")
        MAX_BYTES, MAX_ENTRIES, MAX_ALIASES = args.max_file_bytes, args.max_entries, args.max_aliases
        if args.command == "init":
            report = init_glossary(args.out, args.series_id, args.series_name,
                                   args.source_language, args.target_language)
        elif args.command == "validate":
            report = validate_payload(read_glossary(args.input))
        elif args.command == "add":
            report = add_entry(args.input, args.out, args.entry_json)
        else:
            report = set_status(args.input, args.out, args.entry_id, args.status)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        MAX_BYTES, MAX_ENTRIES, MAX_ALIASES = original_limits


if __name__ == "__main__":
    raise SystemExit(main())
