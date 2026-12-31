#!/usr/bin/env python3
"""Maintain portable, human-reviewed series facts and character relationships."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "subtitlecraft.series-context.v1"
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
STATUS = {"candidate", "approved", "rejected"}
MAX_BYTES = 5 * 1024 * 1024
MAX_ITEMS = 5000


class ContextError(ValueError):
    pass


def text(value: object, label: str, limit: int = 2000, optional: bool = False) -> str:
    if optional and value in (None, ""):
        return ""
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\0" in value:
        raise ContextError(f"{label} must be non-empty text up to {limit} characters.")
    return value.strip()


def file_path(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ContextError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ContextError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise ContextError(f"{label} must be a regular file.")
    return path


def output_path(value: str, source: Path | None = None) -> Path:
    raw = Path(value).expanduser()
    if not raw.name or raw.name in {".", ".."}:
        raise ContextError("Output filename is invalid.")
    if raw.exists() or raw.is_symlink():
        raise ContextError("Refusing to overwrite an existing context file.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ContextError("Output directory must already exist.") from exc
    target = parent / raw.name
    if source and target == source.resolve():
        raise ContextError("Output must be different from the source context file.")
    return target


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContextError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def validate(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        raise ContextError(f"Expected schema {SCHEMA}.")
    if payload.get("version") != 1 or isinstance(payload.get("version"), bool):
        raise ContextError("Series context version must be integer 1.")
    series = payload.get("series")
    if (not isinstance(series, dict) or not isinstance(series.get("id"), str) or
            not ID.fullmatch(series.get("id", ""))):
        raise ContextError("Series metadata needs a stable lowercase id.")
    text(series.get("name"), "series.name", 200)
    for key in ("facts", "relationships"):
        values = payload.get(key)
        if not isinstance(values, list) or len(values) > MAX_ITEMS:
            raise ContextError(f"{key} must be an array of at most {MAX_ITEMS} entries.")
    used: set[tuple[str, str]] = set()
    counts = {status: 0 for status in STATUS}
    for kind in ("facts", "relationships"):
        for index, item in enumerate(payload[kind], 1):
            if not isinstance(item, dict):
                raise ContextError(f"{kind} entry {index} must be an object.")
            item_id = item.get("id")
            if not isinstance(item_id, str) or not ID.fullmatch(item_id):
                raise ContextError(f"{kind} entry {index} needs a stable lowercase id.")
            key = (kind, item_id)
            if key in used:
                raise ContextError(f"Duplicate {kind} id: {item_id}")
            used.add(key)
            state = item.get("status", "candidate")
            if not isinstance(state, str) or state not in STATUS:
                raise ContextError(f"{kind} entry {item_id} has invalid review status.")
            item["status"] = state
            allowed = ({"id", "episode", "category", "content", "evidence", "status"}
                       if kind == "facts" else
                       {"id", "episode", "from_character_id", "to_character_id", "relation", "evidence", "status"})
            if set(item) - allowed:
                raise ContextError(f"{kind} entry {item_id} has unsupported fields: {', '.join(sorted(set(item) - allowed))}")
            text(item.get("episode"), f"{item_id}.episode", 120)
            if kind == "facts":
                text(item.get("category"), f"{item_id}.category", 80)
                text(item.get("content"), f"{item_id}.content", 4000)
            else:
                from_id = text(item.get("from_character_id"), f"{item_id}.from_character_id", 64)
                to_id = text(item.get("to_character_id"), f"{item_id}.to_character_id", 64)
                if not ID.fullmatch(from_id) or not ID.fullmatch(to_id):
                    raise ContextError(f"Relationship {item_id} must reference stable character IDs.")
                text(item.get("relation"), f"{item_id}.relation", 200)
                if from_id == to_id:
                    raise ContextError(f"Relationship {item_id} cannot link a character to itself.")
            evidence = item.get("evidence", {})
            if not isinstance(evidence, dict) or set(evidence) - {"source", "quote", "timecode", "note"}:
                raise ContextError(f"{item_id}.evidence contains unsupported fields.")
            for field, limit in (("source", 200), ("quote", 2000), ("timecode", 80), ("note", 1000)):
                if field in evidence and evidence[field] != "":
                    text(evidence[field], f"{item_id}.evidence.{field}", limit)
            counts[state] += 1
    return {"schema": "subtitlecraft.series-context-validation.v1", "series_id": series["id"],
            "fact_count": len(payload["facts"]), "relationship_count": len(payload["relationships"]),
            "status_counts": counts, "passed": True}


def read_context(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ContextError("Context input must be an existing regular JSON file, not a symlink.")
    if path.stat().st_size > MAX_BYTES:
        raise ContextError("Context file exceeds the 5 MB safety limit.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_json)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ContextError("Context input is unreadable or invalid JSON.") from exc
    validate(payload)
    return payload


def write_copy(source: Path | None, output: Path, payload: dict) -> Path:
    validate(payload)
    data = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if len(data.encode("utf-8")) > MAX_BYTES:
        raise ContextError("Context file exceeds the 5 MB safety limit.")
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=output.parent,
                                         prefix=".subtitlecraft-context-", suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name); handle.write(data); handle.flush(); os.fsync(handle.fileno())
        os.link(temp, output)
        temp.unlink()
    except FileExistsError as exc:
        raise ContextError("Output appeared during processing; it was not overwritten.") from exc
    except OSError as exc:
        raise ContextError("Could not save new context file.") from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return output


def init_context(args: argparse.Namespace) -> dict:
    target = output_path(args.out)
    payload = {"schema": SCHEMA, "version": 1,
               "series": {"id": args.series_id, "name": args.series_name},
               "facts": [], "relationships": []}
    report = validate(payload)
    report["output"] = write_copy(None, target, payload).name
    report["status"] = "created"
    return report


def add_item(args: argparse.Namespace) -> dict:
    source = file_path(args.input, "Context input")
    target = output_path(args.out, source)
    payload = read_context(source)
    try:
        record = json.loads(args.record_json, object_pairs_hook=unique_json)
    except (json.JSONDecodeError, ContextError) as exc:
        raise ContextError(f"Record JSON is invalid: {exc}") from exc
    if not isinstance(record, dict) or record.get("status", "candidate") != "candidate":
        raise ContextError("A new item must be an object with candidate review status.")
    record["status"] = "candidate"
    kind = "fact" if args.command == "add-fact" else "relationship"
    bucket = "facts" if kind == "fact" else "relationships"
    payload[bucket].append(record)
    report = validate(payload)
    write_copy(source, target, payload)
    report.update({"status": "added", "item_kind": kind, "item_id": record.get("id"), "output": target.name})
    return report


def set_status(args: argparse.Namespace) -> dict:
    source = file_path(args.input, "Context input")
    target = output_path(args.out, source)
    payload = read_context(source)
    kind = args.kind
    bucket = "facts" if kind == "fact" else "relationships"
    found = [item for item in payload[bucket] if item["id"] == args.item_id]
    if len(found) != 1:
        raise ContextError(f"{args.kind} id not found: {args.item_id}")
    found[0]["status"] = args.status
    report = validate(payload)
    write_copy(source, target, payload)
    report.update({"status": "review-state-updated", "item_kind": args.kind,
                   "item_id": args.item_id, "new_status": args.status, "output": target.name})
    return report


def resolve(args: argparse.Namespace) -> dict:
    source = file_path(args.input, "Context input")
    payload = read_context(source)
    facts = [item for item in payload["facts"] if item["status"] == "approved" and
             (args.episode is None or item["episode"] == args.episode)]
    relations = [item for item in payload["relationships"] if item["status"] == "approved" and
                 (args.episode is None or item["episode"] == args.episode)]
    candidates = [item for item in payload["facts"] + payload["relationships"]
                  if item["status"] == "candidate" and (args.episode is None or item["episode"] == args.episode)]
    return {"schema": "subtitlecraft.series-context-resolution.v1", "series": payload["series"],
            "episode_filter": args.episode, "approved_facts": facts,
            "approved_relationships": relations,
            "candidate_ids_requiring_human_review": [item["id"] for item in candidates],
            "rejected_entries_included": False,
            "note": "Only approved user-reviewed entries are returned as context; candidates are flagged and rejected items are excluded."}


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Explicit, portable, human-reviewed story context and character relationships.")
    commands = root.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init"); init.add_argument("--out", required=True)
    init.add_argument("--series-id", required=True); init.add_argument("--series-name", required=True)
    for command in ("add-fact", "add-relationship"):
        add = commands.add_parser(command); add.add_argument("input"); add.add_argument("--record-json", required=True)
        add.add_argument("--out", required=True)
    state = commands.add_parser("set-status"); state.add_argument("input")
    state.add_argument("--kind", choices=("fact", "relationship"), required=True)
    state.add_argument("--item-id", required=True); state.add_argument("--status", choices=sorted(STATUS), required=True)
    state.add_argument("--out", required=True)
    get = commands.add_parser("resolve"); get.add_argument("input"); get.add_argument("--episode")
    check = commands.add_parser("validate"); check.add_argument("input")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "init":
            report = init_context(args)
        elif args.command.startswith("add-"):
            args.kind = "fact" if args.command == "add-fact" else "relationship"
            report = add_item(args)
        elif args.command == "set-status":
            report = set_status(args)
        elif args.command == "resolve":
            report = resolve(args)
        else:
            report = validate(read_context(file_path(args.input, "Context input")))
        print(json.dumps(report, ensure_ascii=False, indent=2)); return 0
    except (ContextError, OSError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())