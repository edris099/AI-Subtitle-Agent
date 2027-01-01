#!/usr/bin/env python3
"""Maintain portable, human-reviewed character records for a subtitle series."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

SCHEMA = "subtitlecraft.character-database.v1"
MAX_BYTES = 2 * 1024 * 1024
MAX_CHARACTERS = 300
MAX_ALIASES = 20
MAX_LANGUAGES = 12
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
LANGUAGE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{2,8})*$")
STATUSES = {"candidate", "approved", "rejected"}
KINDS = {"person", "animal", "creature", "other"}
CHARACTER_FIELDS = {"id", "names", "kind", "description", "notes", "status"}


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _text(value: object, label: str, limit: int, multiline: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    value = value.strip()
    if not value or len(value) > limit or "\0" in value:
        raise ValueError(f"{label} must contain 1 to {limit} characters")
    if not multiline and any(char in value for char in "\r\n"):
        raise ValueError(f"{label} must be one line")
    return value


def _aliases(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or (MAX_ALIASES and len(value) > MAX_ALIASES):
        raise ValueError(f"{label} must be an array of at most {MAX_ALIASES} names")
    names = [_text(item, f"{label} item", 200) for item in value]
    keys = [_key(name) for name in names]
    if len(set(keys)) != len(keys):
        raise ValueError(f"{label} contains duplicate aliases")
    return names


def _key(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def validate_payload(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        raise ValueError(f"Expected schema {SCHEMA}")
    version = payload.get("version")
    if isinstance(version, bool) or version != 1:
        raise ValueError("Character database version must be integer 1")
    series = payload.get("series")
    if not isinstance(series, dict):
        raise ValueError("Character database needs a series metadata object")
    series_id = series.get("id")
    if not isinstance(series_id, str) or not ID.fullmatch(series_id):
        raise ValueError("series.id must be a lowercase stable identifier")
    _text(series.get("name"), "series.name", 200)
    for field in ("source_language", "target_language"):
        language = series.get(field)
        if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
            raise ValueError(f"series.{field} must be a lowercase language tag such as ja or fa")
    characters = payload.get("characters")
    if not isinstance(characters, list) or (MAX_CHARACTERS and len(characters) > MAX_CHARACTERS):
        raise ValueError(f"characters must be an array of at most {MAX_CHARACTERS} records")
    seen_ids: set[str] = set()
    approved_names: dict[str, dict[str, str]] = {}
    counts = {status: 0 for status in STATUSES}
    for number, character in enumerate(characters, 1):
        if not isinstance(character, dict):
            raise ValueError(f"Character {number} must be an object")
        unknown = set(character) - CHARACTER_FIELDS
        if unknown:
            raise ValueError(f"Character {number} has unsupported fields: {', '.join(sorted(unknown))}")
        character_id = character.get("id")
        if not isinstance(character_id, str) or not ID.fullmatch(character_id):
            raise ValueError(f"Character {number} id must be a lowercase stable identifier")
        if character_id in seen_ids:
            raise ValueError(f"Duplicate character id: {character_id}")
        seen_ids.add(character_id)
        status = character.get("status", "candidate")
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError(f"Character {character_id} has an unsupported review status")
        kind = character.get("kind", "person")
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError(f"Character {character_id} has an unsupported kind")
        names = character.get("names")
        if not isinstance(names, dict) or not names or (MAX_LANGUAGES and len(names) > MAX_LANGUAGES):
            raise ValueError(f"Character {character_id} needs 1 to {MAX_LANGUAGES} language-name records")
        if series["source_language"] not in names:
            raise ValueError(f"Character {character_id} must include the series source language")
        local_seen: set[tuple[str, str]] = set()
        for language, name_record in names.items():
            if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
                raise ValueError(f"Character {character_id} has an invalid language tag: {language}")
            if not isinstance(name_record, dict) or set(name_record) - {"canonical", "aliases"}:
                raise ValueError(f"Character {character_id} language record must contain canonical and aliases only")
            canonical = _text(name_record.get("canonical"), f"{character_id}.{language}.canonical", 200)
            aliases = _aliases(name_record.get("aliases", []), f"{character_id}.{language}.aliases")
            terms = [canonical, *aliases]
            keys = [_key(term) for term in terms]
            if len(set(keys)) != len(keys):
                raise ValueError(f"Character {character_id} repeats its canonical name in {language} aliases")
            for key in keys:
                local_seen.add((language, key))
                if status == "approved":
                    owner = approved_names.setdefault(language, {}).get(key)
                    if owner is not None and owner != character_id:
                        raise ValueError(f"Ambiguous approved character name in {language}: {canonical}")
                    approved_names[language][key] = character_id
        description = character.get("description", "")
        notes = character.get("notes", "")
        if not isinstance(description, str) or len(description) > 1500 or "\0" in description:
            raise ValueError(f"Character {character_id} description must be text up to 1500 characters")
        if not isinstance(notes, str) or len(notes) > 1000 or "\0" in notes:
            raise ValueError(f"Character {character_id} notes must be text up to 1000 characters")
        counts[status] += 1
    return {
        "schema": "subtitlecraft.character-database-validation.v1",
        "series_id": series["id"],
        "series_name": series["name"],
        "source_language": series["source_language"],
        "target_language": series["target_language"],
        "character_count": len(characters),
        "status_counts": counts,
        "approved_names_by_language": {language: len(names) for language, names in approved_names.items()},
        "passed": True,
    }


def read_database(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Input must be an existing regular JSON file, not a symbolic link")
    if MAX_BYTES and path.stat().st_size > MAX_BYTES:
        raise ValueError("Character database exceeds the configured file-size limit")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Character database is not valid JSON: {exc}") from exc
    validate_payload(payload)
    return payload


def write_new(path: Path, payload: dict, source: Path | None = None) -> Path:
    validate_payload(payload)
    if path.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    target = path.expanduser().resolve()
    if source is not None and target == source.expanduser().resolve():
        raise ValueError("Output must be different from the source database")
    if target.exists():
        raise FileExistsError(f"Output already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if MAX_BYTES and len(data.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Character database exceeds configured file-size limit")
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


def init_database(output: Path, series_id: str, series_name: str,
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
        "characters": [],
    }
    report = validate_payload(payload)
    report["output"] = write_new(output, payload).name
    report["status"] = "created"
    return report


def add_character(source: Path, output: Path, record_json: str) -> dict:
    payload = read_database(source)
    try:
        record = json.loads(record_json, object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Character JSON is invalid: {exc}") from exc
    if not isinstance(record, dict):
        raise ValueError("Character JSON must be one object")
    if record.get("status", "candidate") != "candidate":
        raise ValueError("New characters must start as candidates; use set-status after human review")
    record["status"] = "candidate"
    payload["characters"].append(record)
    report = validate_payload(payload)
    report["output"] = write_new(output, payload, source).name
    report["status"] = "character-added"
    report["character_id"] = record.get("id")
    return report


def update_character(source: Path, output: Path, character_id: str, record_json: str) -> dict:
    payload = read_database(source)
    matches = [item for item in payload["characters"] if item["id"] == character_id]
    if len(matches) != 1:
        raise ValueError(f"Character id not found: {character_id}")
    try:
        record = json.loads(record_json, object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Character JSON is invalid: {exc}") from exc
    if not isinstance(record, dict) or record.get("id") != character_id:
        raise ValueError("Updated record must be an object with the same character id")
    current_status = matches[0].get("status", "candidate")
    if "status" in record and record["status"] != current_status:
        raise ValueError("Use set-status for review-state changes")
    record["status"] = current_status
    payload["characters"] = [
        record if item["id"] == character_id else item for item in payload["characters"]
    ]
    report = validate_payload(payload)
    report["output"] = write_new(output, payload, source).name
    report["status"] = "character-updated"
    report["character_id"] = character_id
    return report


def set_status(source: Path, output: Path, character_id: str, status: str) -> dict:
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("Status must be candidate, approved, or rejected")
    payload = read_database(source)
    matches = [item for item in payload["characters"] if item["id"] == character_id]
    if len(matches) != 1:
        raise ValueError(f"Character id not found: {character_id}")
    matches[0]["status"] = status
    report = validate_payload(payload)
    report["output"] = write_new(output, payload, source).name
    report["status"] = "status-updated"
    report["character_id"] = character_id
    report["new_character_status"] = status
    return report


def resolve_name(path: Path, language: str, name: str) -> dict:
    payload = read_database(path)
    if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
        raise ValueError("Language must be a lowercase tag such as ja or fa")
    query = _key(_text(name, "name", 200))
    approved = []
    candidates = []
    for character in payload["characters"]:
        names = character["names"].get(language)
        if names is None:
            continue
        terms = [names["canonical"], *names.get("aliases", [])]
        matched = next((term for term in terms if _key(term) == query), None)
        if matched is None:
            continue
        item = {"character_id": character["id"], "matched_name": matched,
                "canonical_name": names["canonical"], "match_type": "canonical" if matched == names["canonical"] else "alias"}
        status = character.get("status", "candidate")
        if status == "approved":
            approved.append(item)
        elif status == "candidate":
            candidates.append(character["id"])
    if candidates:
        return {"schema": "subtitlecraft.character-resolution.v1", "status": "review_required",
                "language": language, "query": name, "candidate_ids": sorted(candidates),
                "approved_match_ids": sorted(item["character_id"] for item in approved)}
    if len(approved) == 1:
        return {"schema": "subtitlecraft.character-resolution.v1", "status": "resolved",
                "language": language, "query": name, **approved[0]}
    if len(approved) > 1:
        raise ValueError("Ambiguous approved character match; review the database")
    return {"schema": "subtitlecraft.character-resolution.v1", "status": "not_found",
            "language": language, "query": name}


def add_limit_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-file-bytes", type=int, default=MAX_BYTES,
                        help="Maximum JSON bytes; 0 disables this safety limit.")
    parser.add_argument("--max-characters", type=int, default=MAX_CHARACTERS,
                        help="Maximum character records; 0 disables this count limit.")
    parser.add_argument("--max-aliases", type=int, default=MAX_ALIASES,
                        help="Maximum aliases per language name; 0 disables this count limit.")
    parser.add_argument("--max-languages", type=int, default=MAX_LANGUAGES,
                        help="Maximum language records per character; 0 disables this count limit.")


def main(argv: list[str] | None = None) -> int:
    global MAX_BYTES, MAX_CHARACTERS, MAX_ALIASES, MAX_LANGUAGES
    parser = argparse.ArgumentParser(description="Maintain explicit, portable series character records.")
    parser.add_argument("--no-safety-limits", action="store_true", help="Disable all character JSON, record, alias and language caps.")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("init", help="Create an empty character database without overwriting files")
    add_limit_options(create)
    create.add_argument("--out", type=Path, required=True)
    create.add_argument("--series-id", required=True)
    create.add_argument("--series-name", required=True)
    create.add_argument("--source-language", required=True)
    create.add_argument("--target-language", required=True)
    validate = sub.add_parser("validate", help="Validate records and approved-name ambiguity")
    add_limit_options(validate)
    validate.add_argument("input", type=Path)
    add = sub.add_parser("add", help="Add one candidate character record to a new database copy")
    add_limit_options(add)
    add.add_argument("input", type=Path)
    add.add_argument("--record-json", required=True)
    add.add_argument("--out", type=Path, required=True)
    update = sub.add_parser("update", help="Edit a character record in a new database copy")
    add_limit_options(update)
    update.add_argument("input", type=Path)
    update.add_argument("--character-id", required=True)
    update.add_argument("--record-json", required=True)
    update.add_argument("--out", type=Path, required=True)
    status = sub.add_parser("set-status", help="Change one character's review state in a new copy")
    add_limit_options(status)
    status.add_argument("input", type=Path)
    status.add_argument("--character-id", required=True)
    status.add_argument("--status", choices=sorted(STATUSES), required=True)
    status.add_argument("--out", type=Path, required=True)
    resolve = sub.add_parser("resolve", help="Resolve an exact approved name or alias; never fuzzy-match")
    add_limit_options(resolve)
    resolve.add_argument("input", type=Path)
    resolve.add_argument("--language", required=True)
    resolve.add_argument("--name", required=True)
    args = parser.parse_args(argv)
    original_limits = (MAX_BYTES, MAX_CHARACTERS, MAX_ALIASES, MAX_LANGUAGES)
    try:
        if args.no_safety_limits:
            args.max_file_bytes = args.max_characters = args.max_aliases = args.max_languages = 0
        if min(args.max_file_bytes, args.max_characters, args.max_aliases, args.max_languages) < 0:
            raise ValueError("Configured limits must be non-negative; 0 disables the corresponding cap")
        MAX_BYTES, MAX_CHARACTERS, MAX_ALIASES, MAX_LANGUAGES = (args.max_file_bytes, args.max_characters, args.max_aliases, args.max_languages)
        if args.command == "init":
            report = init_database(args.out, args.series_id, args.series_name,
                                   args.source_language, args.target_language)
        elif args.command == "validate":
            report = validate_payload(read_database(args.input))
        elif args.command == "add":
            report = add_character(args.input, args.out, args.record_json)
        elif args.command == "update":
            report = update_character(args.input, args.out, args.character_id,
                                      args.record_json)
        elif args.command == "set-status":
            report = set_status(args.input, args.out, args.character_id, args.status)
        else:
            report = resolve_name(args.input, args.language, args.name)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        MAX_BYTES, MAX_CHARACTERS, MAX_ALIASES, MAX_LANGUAGES = original_limits


if __name__ == "__main__":
    raise SystemExit(main())
