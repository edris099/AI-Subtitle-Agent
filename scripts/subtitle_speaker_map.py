#!/usr/bin/env python3
"""Human-reviewed, per-recording speaker-to-character mapping store."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "subtitlecraft.speaker-map.v1"
CHARACTER_SCHEMA = "subtitlecraft.character-database.v1"
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_CHARACTERS = 300
SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
STATES = {"candidate", "approved", "rejected"}


class MapError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise MapError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_payload(path_text: str, max_file_bytes: int = MAX_FILE_BYTES) -> dict[str, Any]:
    raw = Path(path_text).expanduser()
    if raw.is_symlink():
        raise MapError("Selected JSON file must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise MapError("Selected JSON file is unavailable.") from exc
    if not path.is_file():
        raise MapError("Selected path must be a regular file.")
    if max_file_bytes < 0:
        raise MapError("File-size limit must be non-negative; 0 disables it.")
    if max_file_bytes and path.stat().st_size > max_file_bytes:
        raise MapError(f"Selected JSON exceeds the configured {max_file_bytes}-byte limit.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise MapError("Selected JSON is not valid readable UTF-8.") from exc
    if not isinstance(data, dict):
        raise MapError("Selected JSON root must be an object.")
    return data


def approved_character_ids(path_text: str, max_file_bytes: int = MAX_FILE_BYTES,
                           max_characters: int = 300) -> set[str]:
    if max_characters < 0:
        raise MapError("Character-count limit must be non-negative; 0 disables it.")
    payload = read_payload(path_text, max_file_bytes)
    if (payload.get("schema") != CHARACTER_SCHEMA or isinstance(payload.get("version"), bool)
            or payload.get("version") != 1):
        raise MapError("Selected file is not a supported A24 character database.")
    series = payload.get("series")
    if (not isinstance(series, dict) or not isinstance(series.get("source_language"), str)
            or not series["source_language"].strip()):
        raise MapError("Character database has invalid series metadata.")
    source_language = series["source_language"]
    characters = payload.get("characters")
    if not isinstance(characters, list) or (max_characters and len(characters) > max_characters):
        raise MapError("Character database has an invalid character list.")
    approved = set()
    seen = set()
    for item in characters:
        if not isinstance(item, dict):
            raise MapError("Character database contains a malformed record.")
        ident = item.get("id")
        status = item.get("status", "candidate")
        names = item.get("names")
        if not isinstance(ident, str) or not SLUG.fullmatch(ident) or ident in seen:
            raise MapError("Character database contains an invalid or duplicate ID.")
        if not isinstance(status, str) or status not in STATES:
            raise MapError(f"Character {ident} has an invalid review state.")
        if (not isinstance(names, dict) or not isinstance(names.get(source_language), dict)
                or not isinstance(names[source_language].get("canonical"), str)
                or not names[source_language]["canonical"].strip()):
            raise MapError(f"Character {ident} has no valid source-language name.")
        seen.add(ident)
        if status == "approved":
            approved.add(ident)
    return approved


def validate(data: Any) -> None:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise MapError("Unsupported speaker-map schema.")
    if (not isinstance(data.get("revision"), int) or isinstance(data["revision"], bool)
            or data["revision"] < 1):
        raise MapError("Invalid speaker-map revision.")
    if not isinstance(data.get("recording_id"), str) or not SLUG.fullmatch(data["recording_id"]):
        raise MapError("Invalid recording ID.")
    for key in ("series_name", "source_language", "target_language"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise MapError(f"Missing speaker-map field: {key}.")
    mappings = data.get("mappings")
    if not isinstance(mappings, list):
        raise MapError("Speaker mappings must be an array.")
    seen_ids = set()
    approved_speakers = set()
    for item in mappings:
        if not isinstance(item, dict):
            raise MapError("Each speaker mapping must be an object.")
        ident = item.get("id")
        if not isinstance(ident, str) or not SLUG.fullmatch(ident) or ident in seen_ids:
            raise MapError("Mapping IDs must be unique lowercase identifiers.")
        seen_ids.add(ident)
        for key in ("speaker_id", "character_id"):
            if not isinstance(item.get(key), str) or not SLUG.fullmatch(item[key]):
                raise MapError(f"Mapping {ident} requires a valid {key}.")
        if not isinstance(item.get("status"), str) or item["status"] not in STATES:
            raise MapError(f"Mapping {ident} has an invalid review state.")
        if not isinstance(item.get("notes"), str) or not item["notes"].strip():
            raise MapError(f"Mapping {ident} requires an explanation.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            raise MapError(f"Mapping {ident} requires evidence references.")
        for ref in evidence:
            if (not isinstance(ref, str) or not ref.strip() or ref.startswith("/") or ref.startswith("\\")
                    or re.match(r"^[A-Za-z]:[\\/]", ref)):
                raise MapError("Evidence must use cue/frame references, not local file paths.")
        if item.get("provider") is not None and (
                not isinstance(item["provider"], str) or not item["provider"].strip()):
            raise MapError("Provider must be non-empty text when supplied.")
        if item.get("confidence") is not None:
            value = item["confidence"]
            try:
                valid_confidence = (not isinstance(value, bool)
                                    and math.isfinite(float(value)) and 0 <= float(value) <= 1)
            except (OverflowError, TypeError, ValueError):
                valid_confidence = False
            if not isinstance(value, (int, float)) or not valid_confidence:
                raise MapError("Confidence must be a finite value from 0 to 1.")
        if item["status"] == "approved":
            if item["speaker_id"] in approved_speakers:
                raise MapError("Only one character mapping may be approved per recording and speaker.")
            approved_speakers.add(item["speaker_id"])


def write_new(source_text: str | None, output_text: str, data: dict[str, Any],
              max_file_bytes: int = MAX_FILE_BYTES) -> None:
    output = Path(output_text).expanduser()
    if output.is_symlink() or output.exists():
        raise MapError("Output already exists or is a symbolic link; choose a new path.")
    parent = output.parent.resolve(strict=True)
    if not parent.is_dir():
        raise MapError("Output parent must be an existing directory.")
    if source_text and Path(source_text).expanduser().resolve(strict=True) == (parent / output.name).resolve():
        raise MapError("Output must not overwrite the selected speaker map.")
    data["revision"] += 1
    validate(data)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if max_file_bytes < 0:
        raise MapError("File-size limit must be non-negative; 0 disables it.")
    if max_file_bytes and len(payload.encode("utf-8")) > max_file_bytes:
        raise MapError(f"Updated speaker map exceeds the configured {max_file_bytes}-byte limit.")
    fd = None
    created = False
    try:
        fd = os.open(parent / output.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            fd = None
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError as exc:
        raise MapError("Refusing to overwrite an existing speaker map.") from exc
    except OSError as exc:
        if fd is not None: os.close(fd)
        if created: (parent / output.name).unlink(missing_ok=True)
        raise MapError("Could not write private speaker-map revision.") from exc


def init_map(args: argparse.Namespace) -> None:
    data = {
        "schema": SCHEMA, "revision": 0, "recording_id": args.recording_id,
        "series_name": args.series_name, "source_language": args.source_language,
        "target_language": args.target_language, "mappings": [],
    }
    validate({**data, "revision": 1})
    write_new(None, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "created", "recording_id": args.recording_id,
                      "revision": 1, "output": Path(args.out).name}, ensure_ascii=False))


def add_mapping(args: argparse.Namespace) -> None:
    data = read_payload(args.input, args.max_file_bytes)
    validate(data)
    approved = approved_character_ids(args.characters, getattr(args, "max_character_file_bytes", MAX_FILE_BYTES), getattr(args, "max_characters", 300))
    if args.character_id not in approved:
        raise MapError("New mappings must reference an approved character in the selected A24 database.")
    if any(x["id"] == args.mapping_id for x in data["mappings"]):
        raise MapError("Mapping ID already exists.")
    if any(x["speaker_id"] == args.speaker_id and x["status"] == "approved" for x in data["mappings"]):
        raise MapError("This speaker already has an approved character mapping for the recording.")
    item = {
        "id": args.mapping_id, "speaker_id": args.speaker_id,
        "character_id": args.character_id, "status": "candidate",
        "notes": args.notes, "evidence": args.evidence,
    }
    if args.provider:
        item["provider"] = args.provider
    if args.confidence is not None:
        item["confidence"] = args.confidence
        item["confidence_note"] = "Provider score is uncalibrated and must not be compared across providers."
    data["mappings"].append(item)
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "candidate_added", "mapping_id": args.mapping_id,
                      "recording_id": data["recording_id"], "speaker_id": args.speaker_id,
                      "character_id": args.character_id, "revision": data["revision"],
                      "output": Path(args.out).name}, ensure_ascii=False))


def review_mapping(args: argparse.Namespace) -> None:
    data = read_payload(args.input, args.max_file_bytes)
    validate(data)
    item = next((x for x in data["mappings"] if x["id"] == args.mapping_id), None)
    if item is None:
        raise MapError("Speaker mapping was not found.")
    if args.status == "approved":
        if not args.characters: raise MapError("Approval requires the current A24 character database.")
        approved = approved_character_ids(args.characters, getattr(args, "max_character_file_bytes", MAX_FILE_BYTES), getattr(args, "max_characters", 300))
        if item["character_id"] not in approved:
            raise MapError("Approval requires a currently approved A24 character record.")
    item["status"] = args.status
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "reviewed", "mapping_id": args.mapping_id,
                      "review_state": args.status, "revision": data["revision"],
                      "output": Path(args.out).name}, ensure_ascii=False))


def list_mappings(args: argparse.Namespace) -> None:
    data = read_payload(args.input, args.max_file_bytes)
    validate(data)
    items = data["mappings"] if args.status == "all" else [
        x for x in data["mappings"] if x["status"] == args.status
    ]
    print(json.dumps({"recording_id": data["recording_id"], "revision": data["revision"],
                      "mappings": items}, ensure_ascii=False, indent=2))


def resolve_mapping(args: argparse.Namespace) -> None:
    data = read_payload(args.input, args.max_file_bytes)
    validate(data)
    approved = approved_character_ids(args.characters,
            getattr(args, "max_character_file_bytes", MAX_FILE_BYTES),
            getattr(args, "max_characters", MAX_CHARACTERS))
    matches = [x for x in data["mappings"]
               if x["speaker_id"] == args.speaker_id and x["status"] == "approved"
               and x["character_id"] in approved]
    if len(matches) > 1:
        raise MapError("Speaker map contains conflicting approved mappings.")
    print(json.dumps({"recording_id": data["recording_id"], "speaker_id": args.speaker_id,
                      "mapping": matches[0] if matches else None}, ensure_ascii=False))


def add_file_limit(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-file-bytes", type=int, default=MAX_FILE_BYTES,
                        help="Maximum speaker-map JSON bytes; 0 disables this safety limit.")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Manage human-reviewed speaker-to-character mappings.")
    sub = root.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    add_file_limit(p)
    p.add_argument("--out", required=True)
    p.add_argument("--recording-id", required=True)
    p.add_argument("--series-name", required=True)
    p.add_argument("--source-language", required=True)
    p.add_argument("--target-language", required=True)
    p = sub.add_parser("add")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--mapping-id", required=True)
    p.add_argument("--speaker-id", required=True)
    p.add_argument("--character-id", required=True)
    p.add_argument("--characters", required=True)
    p.add_argument("--max-character-file-bytes", type=int, default=MAX_FILE_BYTES)
    p.add_argument("--max-characters", type=int, default=MAX_CHARACTERS)
    p.add_argument("--evidence", action="append", required=True, help="Cue/frame evidence reference; repeat as needed.")
    p.add_argument("--provider")
    p.add_argument("--confidence", type=float)
    p.add_argument("--notes", required=True)
    p = sub.add_parser("review")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--mapping-id", required=True)
    p.add_argument("--status", choices=["approved", "rejected"], required=True)
    p.add_argument("--characters")
    p.add_argument("--max-character-file-bytes", type=int, default=MAX_FILE_BYTES)
    p.add_argument("--max-characters", type=int, default=300)
    p = sub.add_parser("list")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--status", choices=["all", *sorted(STATES)], default="all")
    p = sub.add_parser("resolve")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--speaker-id", required=True)
    p.add_argument("--characters", required=True)
    p.add_argument("--max-character-file-bytes", type=int, default=MAX_FILE_BYTES)
    p.add_argument("--max-characters", type=int, default=300)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "init":
            init_map(args)
        elif args.command == "add":
            add_mapping(args)
        elif args.command == "review":
            review_mapping(args)
        elif args.command == "list":
            list_mappings(args)
        else:
            resolve_mapping(args)
        return 0
    except (MapError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
