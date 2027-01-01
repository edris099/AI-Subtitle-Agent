#!/usr/bin/env python3
"""Human-reviewed visible/off-screen observations tied to approved speaker maps."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = "subtitlecraft.visibility-map.v1"
CHAR_SCHEMA = "subtitlecraft.character-database.v1"
SPEAKER_SCHEMA = "subtitlecraft.speaker-map.v1"
MAX_BYTES = 2 * 1024 * 1024
MAX_CHARACTERS = 300
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
FRAME_REF = re.compile(r"^frame:[A-Za-z0-9_.-]+@\d+(?:\.\d+)?$")
CUE_REF = re.compile(r"^cue:[A-Za-z0-9_.:-]+$")


class VisibilityError(ValueError):
    pass


def unique_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise VisibilityError(f"Duplicate JSON key: {key}")
        data[key] = value
    return data


def read_json(value: str, limit: int = MAX_BYTES) -> dict:
    raw = Path(value).expanduser()
    if raw.is_symlink() or not raw.is_file():
        raise VisibilityError("Selected JSON must be a regular non-symlink file.")
    if limit < 0:
        raise VisibilityError("Byte limits must be non-negative.")
    if limit and raw.stat().st_size > limit:
        raise VisibilityError("Selected JSON exceeds its configured byte limit.")
    try:
        data = json.loads(raw.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VisibilityError("Selected JSON is not readable UTF-8 JSON.") from exc
    if not isinstance(data, dict):
        raise VisibilityError("JSON root must be an object.")
    return data


def approved_characters(value: str, max_bytes: int, max_count: int,
                        expected_series_name: str | None = None) -> set[str]:
    if max_count < 0:
        raise VisibilityError("Character-count limit must be non-negative.")
    data = read_json(value, max_bytes)
    if data.get("schema") != CHAR_SCHEMA or not isinstance(data.get("version"), int) or isinstance(data.get("version"), bool) or data.get("version") != 1:
        raise VisibilityError("Selected file is not a supported A24 character database.")
    series = data.get("series")
    if not isinstance(series, dict) or not isinstance(series.get("name"), str) or not series["name"].strip():
        raise VisibilityError("A24 character database has invalid series metadata.")
    if expected_series_name is not None and series["name"] != expected_series_name:
        raise VisibilityError("A24 character database belongs to a different series.")
    chars = data.get("characters")
    if not isinstance(chars, list) or (max_count and len(chars) > max_count):
        raise VisibilityError("A24 character list exceeds the supported shape or configured cap.")
    result, seen = set(), set()
    for item in chars:
        if not isinstance(item, dict):
            raise VisibilityError("Malformed A24 character record.")
        ident, status = item.get("id"), item.get("status")
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in seen:
            raise VisibilityError("Invalid or duplicate A24 character ID.")
        if status not in {"candidate", "approved", "rejected"}:
            raise VisibilityError("Invalid A24 character review state.")
        names = item.get("names")
        source_language = series.get("source_language")
        if (not isinstance(names, dict) or not isinstance(source_language, str)
                or not isinstance(names.get(source_language), dict)
                or not isinstance(names[source_language].get("canonical"), str)
                or not names[source_language]["canonical"].strip()):
            raise VisibilityError("A24 character record lacks its canonical source-language name.")
        seen.add(ident)
        if status == "approved":
            result.add(ident)
    return result


def approved_speaker_mapping(value: str, max_bytes: int, speaker_id: str,
                             character_id: str, recording_id: str, series_name: str) -> str:
    data = read_json(value, max_bytes)
    if (data.get("schema") != SPEAKER_SCHEMA or data.get("recording_id") != recording_id
            or data.get("series_name") != series_name or not isinstance(data.get("mappings"), list)):
        raise VisibilityError("Speaker map must match this recording and series.")
    items = [x for x in data["mappings"] if isinstance(x, dict)
             and x.get("speaker_id") == speaker_id and x.get("character_id") == character_id
             and x.get("status") == "approved"]
    if (len(items) != 1 or not isinstance(items[0].get("id"), str)
            or not ID.fullmatch(items[0]["id"])):
        raise VisibilityError("Visibility review requires exactly one valid approved speaker-to-character mapping.")
    return items[0]["id"]


def validate(data: dict) -> None:
    if (data.get("schema") != SCHEMA or not isinstance(data.get("revision"), int)
            or isinstance(data.get("revision"), bool) or data["revision"] < 1):
        raise VisibilityError("Unsupported visibility map or revision.")
    if not isinstance(data.get("recording_id"), str) or not ID.fullmatch(data["recording_id"]):
        raise VisibilityError("Invalid recording ID.")
    if not isinstance(data.get("series_name"), str) or not data["series_name"].strip():
        raise VisibilityError("Missing visibility-map series name.")
    observations = data.get("observations")
    if not isinstance(observations, list):
        raise VisibilityError("Visibility observations must be an array.")
    seen, approved = set(), set()
    for item in observations:
        if not isinstance(item, dict):
            raise VisibilityError("Malformed visibility observation.")
        ident = item.get("id")
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in seen:
            raise VisibilityError("Invalid or duplicate observation ID.")
        seen.add(ident)
        for field in ("speaker_id", "character_id", "mapping_id"):
            if not isinstance(item.get(field), str) or not ID.fullmatch(item[field]):
                raise VisibilityError(f"Invalid {field}.")
        if not isinstance(item.get("cue_ref"), str) or not CUE_REF.fullmatch(item["cue_ref"]):
            raise VisibilityError("Cue reference must start with cue:.")
        if item.get("visibility") not in {"visible", "offscreen"}:
            raise VisibilityError("Visibility must be visible or offscreen.")
        if item.get("status") not in {"candidate", "approved", "rejected"}:
            raise VisibilityError("Invalid review state.")
        if not isinstance(item.get("notes"), str) or not item["notes"].strip():
            raise VisibilityError("Human visibility notes are required.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or not evidence or any(
                not isinstance(ref, str) or not FRAME_REF.fullmatch(ref) for ref in evidence):
            raise VisibilityError("Evidence must contain frame: references, not local paths.")
        if item["status"] == "approved":
            pair = (item["speaker_id"], item["cue_ref"])
            if pair in approved:
                raise VisibilityError("Only one approved visibility decision is allowed per speaker and cue.")
            approved.add(pair)


def write_new(source: str | None, destination: str, data: dict, max_bytes: int) -> None:
    out = Path(destination).expanduser()
    if out.exists() or out.is_symlink():
        raise VisibilityError("Refusing to overwrite an existing visibility map.")
    parent = out.parent.resolve(strict=True)
    if source and Path(source).expanduser().resolve(strict=True) == parent / out.name:
        raise VisibilityError("Output must differ from selected input.")
    data["revision"] += 1
    validate(data)
    rendered = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if max_bytes < 0 or (max_bytes and len(rendered.encode("utf-8")) > max_bytes):
        raise VisibilityError("Updated visibility map exceeds the configured byte limit.")
    fd = None
    created = False
    try:
        fd = os.open(parent / out.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            fd = None
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as exc:
        if fd is not None:
            os.close(fd)
        if created:
            (parent / out.name).unlink(missing_ok=True)
        raise VisibilityError("Could not write private visibility-map revision.") from exc


def init_map(args) -> None:
    data = {"schema": SCHEMA, "revision": 0, "recording_id": args.recording_id,
            "series_name": args.series_name, "observations": []}
    if not ID.fullmatch(args.recording_id):
        raise VisibilityError("Invalid recording ID.")
    write_new(None, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "created", "output": Path(args.out).name}, ensure_ascii=False))


def add_observation(args) -> None:
    data = read_json(args.input, args.max_file_bytes)
    validate(data)
    chars = approved_characters(args.characters, args.max_character_file_bytes, args.max_characters, data["series_name"])
    if args.character_id not in chars:
        raise VisibilityError("Observation must reference a currently approved A24 character.")
    mapping_id = approved_speaker_mapping(args.speaker_map, args.max_file_bytes,
                                          args.speaker_id, args.character_id, data["recording_id"], data["series_name"])
    if any(x["id"] == args.observation_id for x in data["observations"]):
        raise VisibilityError("Observation ID already exists.")
    item = {"id": args.observation_id, "speaker_id": args.speaker_id,
            "character_id": args.character_id, "mapping_id": mapping_id,
            "cue_ref": args.cue_ref, "visibility": args.visibility,
            "evidence": args.evidence, "notes": args.notes, "status": "candidate"}
    data["observations"].append(item)
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "candidate", "observation_id": args.observation_id,
                      "output": Path(args.out).name}, ensure_ascii=False))


def review(args) -> None:
    data = read_json(args.input, args.max_file_bytes)
    validate(data)
    item = next((x for x in data["observations"] if x["id"] == args.observation_id), None)
    if item is None:
        raise VisibilityError("Observation was not found.")
    if args.status == "approved":
        if not args.characters or not args.speaker_map:
            raise VisibilityError("Approval requires the current A24 character database and speaker map.")
        chars = approved_characters(args.characters, args.max_character_file_bytes, args.max_characters, data["series_name"])
        if item["character_id"] not in chars:
            raise VisibilityError("Approval requires a currently approved A24 character.")
        current_mapping = approved_speaker_mapping(args.speaker_map, args.max_file_bytes,
                                                   item["speaker_id"], item["character_id"], data["recording_id"], data["series_name"])
        if current_mapping != item["mapping_id"]:
            raise VisibilityError("Speaker-to-character mapping changed; review the observation again.")
        if any(x is not item and x["status"] == "approved" and
               (x["speaker_id"], x["cue_ref"]) == (item["speaker_id"], item["cue_ref"])
               for x in data["observations"]):
            raise VisibilityError("A visibility decision already exists for this speaker and cue.")
    item["status"] = args.status
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": args.status, "observation_id": args.observation_id,
                      "output": Path(args.out).name}, ensure_ascii=False))


def resolve(args) -> None:
    data = read_json(args.input, args.max_file_bytes)
    validate(data)
    chars = approved_characters(args.characters, args.max_character_file_bytes, args.max_characters, data["series_name"])
    items = [x for x in data["observations"] if x["speaker_id"] == args.speaker_id
             and x["cue_ref"] == args.cue_ref and x["status"] == "approved"
             and x["character_id"] in chars]
    if len(items) > 1:
        raise VisibilityError("Conflicting visibility observations.")
    if items:
        current_mapping = approved_speaker_mapping(args.speaker_map, args.max_file_bytes,
                                                  args.speaker_id, items[0]["character_id"], data["recording_id"], data["series_name"])
        if current_mapping != items[0]["mapping_id"]:
            raise VisibilityError("Speaker-to-character mapping changed; re-review visibility evidence.")
    result = {"recording_id": data["recording_id"], "speaker_id": args.speaker_id,
              "cue_ref": args.cue_ref, "observation": items[0] if items else None}
    print(json.dumps(result, ensure_ascii=False))
    return result


def add_limits(p, characters=False):
    p.add_argument("--max-file-bytes", type=int, default=MAX_BYTES)
    if characters:
        p.add_argument("--max-character-file-bytes", type=int, default=MAX_BYTES)
        p.add_argument("--max-characters", type=int, default=MAX_CHARACTERS)


def parser():
    root = argparse.ArgumentParser(description="Human-reviewed per-cue visual context.")
    sub = root.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    add_limits(p)
    p.add_argument("--out", required=True)
    p.add_argument("--recording-id", required=True)
    p.add_argument("--series-name", required=True)
    p = sub.add_parser("add")
    add_limits(p, True)
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--observation-id", required=True)
    p.add_argument("--speaker-id", required=True)
    p.add_argument("--character-id", required=True)
    p.add_argument("--speaker-map", required=True)
    p.add_argument("--characters", required=True)
    p.add_argument("--cue-ref", required=True)
    p.add_argument("--visibility", choices=["visible", "offscreen"], required=True)
    p.add_argument("--evidence", action="append", required=True)
    p.add_argument("--notes", required=True)
    p = sub.add_parser("review")
    add_limits(p, True)
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--observation-id", required=True)
    p.add_argument("--status", choices=["approved", "rejected"], required=True)
    p.add_argument("--speaker-map")
    p.add_argument("--characters")
    p = sub.add_parser("resolve")
    add_limits(p, True)
    p.add_argument("input")
    p.add_argument("--speaker-id", required=True)
    p.add_argument("--cue-ref", required=True)
    p.add_argument("--speaker-map", required=True)
    p.add_argument("--characters", required=True)
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "init":
            init_map(args)
        elif args.command == "add":
            add_observation(args)
        elif args.command == "review":
            review(args)
        else:
            resolve(args)
        return 0
    except (VisibilityError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
