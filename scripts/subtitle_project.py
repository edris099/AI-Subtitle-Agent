#!/usr/bin/env python3
"""Portable, human-reviewed, file-based continuity store for subtitle projects."""
from __future__ import annotations
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SCHEMA = "subtitlecraft.project-context.v1"
MAX_FILE_BYTES = 10 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
ITEM_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
KINDS = {"fact", "episode_summary", "character_fact", "relationship", "term", "note"}
STATES = {"candidate", "approved", "rejected"}

class ProjectError(ValueError):
    pass

def read_json(path_text: str, max_file_bytes: int = MAX_FILE_BYTES) -> dict[str, Any]:
    raw = Path(path_text).expanduser()
    if raw.is_symlink():
        raise ProjectError("Project file must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except OSError as exc:
        raise ProjectError("Project file is unavailable.") from exc
    if not path.is_file():
        raise ProjectError("Project path must be a regular file.")
    if max_file_bytes < 0:
        raise ProjectError("File-size limit must be non-negative; 0 disables it.")
    if max_file_bytes and path.stat().st_size > max_file_bytes:
        raise ProjectError(f"Project file exceeds the configured {max_file_bytes}-byte limit.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProjectError("Project file is not valid readable JSON.") from exc
    validate(data)
    return data

def validate(data: Any) -> None:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ProjectError("Unsupported project-context schema.")
    if not isinstance(data.get("revision"), int) or isinstance(data["revision"], bool) or data["revision"] < 1:
        raise ProjectError("Invalid project revision.")
    if not isinstance(data.get("project_id"), str) or not SLUG.fullmatch(data["project_id"]):
        raise ProjectError("Invalid project ID.")
    for key in ("series_name", "source_language", "target_language"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ProjectError(f"Missing project field: {key}.")
    items = data.get("items")
    if not isinstance(items, list):
        raise ProjectError("Project items must be an array.")
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            raise ProjectError("Each project item must be an object.")
        ident = item.get("id")
        if not isinstance(ident, str) or not ITEM_ID.fullmatch(ident) or ident in seen:
            raise ProjectError("Project item IDs must be unique lowercase identifiers.")
        seen.add(ident)
        if item.get("kind") not in KINDS or item.get("status") not in STATES:
            raise ProjectError(f"Invalid kind or review state for item {ident}.")
        if not isinstance(item.get("text"), str) or not item["text"].strip():
            raise ProjectError(f"Project item {ident} has no text.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list) or not evidence or any(not isinstance(x, str) or not x.strip() for x in evidence):
            raise ProjectError(f"Project item {ident} requires explicit evidence references.")
        if item["kind"] == "relationship":
            if not isinstance(item.get("from_character_id"), str) or not isinstance(item.get("to_character_id"), str):
                raise ProjectError("Relationship items require source and target character IDs.")
            if item["from_character_id"] == item["to_character_id"]:
                raise ProjectError("A character cannot be related to itself.")
            if not isinstance(item.get("relation"), str) or not item["relation"].strip():
                raise ProjectError("Relationship items require an explicit relationship label.")

def write_new(source_text: str | None, output_text: str, data: dict[str, Any],
              max_file_bytes: int = MAX_FILE_BYTES) -> None:
    output = Path(output_text).expanduser()
    if output.is_symlink() or output.exists():
        raise ProjectError("Output already exists or is a symbolic link; choose a new path.")
    parent = output.parent.resolve(strict=True)
    if not parent.is_dir():
        raise ProjectError("Output parent must be an existing directory.")
    if source_text:
        source = Path(source_text).expanduser().resolve(strict=True)
        if source == (parent / output.name).resolve():
            raise ProjectError("Output must not overwrite the selected project.")
    data["revision"] += 1
    if max_file_bytes < 0:
        raise ProjectError("File-size limit must be non-negative; 0 disables it.")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if max_file_bytes and len(payload.encode("utf-8")) > max_file_bytes:
        raise ProjectError(f"Updated project would exceed the configured {max_file_bytes}-byte limit.")
    try:
        with (parent / output.name).open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
    except FileExistsError as exc:
        raise ProjectError("Refusing to overwrite an existing project file.") from exc
    except OSError as exc:
        raise ProjectError("Could not write the new project version.") from exc

def new_project(args: argparse.Namespace) -> None:
    if not SLUG.fullmatch(args.project_id):
        raise ProjectError("Project ID must be 2–64 lowercase letters, digits, dots, underscores or hyphens.")
    data = {"schema": SCHEMA, "revision": 0, "project_id": args.project_id,
            "series_name": args.series_name, "source_language": args.source_language,
            "target_language": args.target_language, "items": []}
    for key in ("series_name", "source_language", "target_language"):
        if not data[key].strip():
            raise ProjectError(f"{key} cannot be empty.")
    write_new(None, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "created", "project_id": args.project_id, "revision": 1}, ensure_ascii=False))

def add_item(args: argparse.Namespace, kind: str) -> None:
    data = read_json(args.input, args.max_file_bytes)
    try:
        item = json.loads(args.item_json)
    except json.JSONDecodeError as exc:
        raise ProjectError("Item data must be valid JSON.") from exc
    if not isinstance(item, dict):
        raise ProjectError("Item data must be a JSON object.")
    if item.get("kind", kind) != kind:
        raise ProjectError("Item kind does not match the selected command.")
    if "status" in item:
        raise ProjectError("New facts and relationships always start as candidates.")
    item["kind"] = kind
    item["status"] = "candidate"
    data["items"].append(item)
    validate(data)
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "added_candidate", "id": item["id"], "revision": data["revision"]}, ensure_ascii=False))

def review_item(args: argparse.Namespace) -> None:
    data = read_json(args.input, args.max_file_bytes)
    item = next((x for x in data["items"] if x["id"] == args.item_id), None)
    if item is None:
        raise ProjectError("Project item was not found.")
    item["status"] = args.status
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "updated", "id": item["id"], "review_state": item["status"],
                      "revision": data["revision"]}, ensure_ascii=False))

def update_item(args: argparse.Namespace) -> None:
    data = read_json(args.input, args.max_file_bytes)
    index = next((i for i, item in enumerate(data["items"]) if item["id"] == args.item_id), None)
    if index is None:
        raise ProjectError("Project item was not found.")
    try:
        item = json.loads(args.item_json)
    except json.JSONDecodeError as exc:
        raise ProjectError("Updated item must be valid JSON.") from exc
    if not isinstance(item, dict) or item.get("id") != args.item_id:
        raise ProjectError("Updated item must be an object with the same item ID.")
    if "status" in item:
        raise ProjectError("Content edits must be reviewed again; do not supply a status.")
    if item.get("kind") not in KINDS:
        raise ProjectError("Updated item kind is missing or invalid.")
    item["status"] = "candidate"
    data["items"][index] = item
    validate(data)
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "updated_candidate", "id": item["id"],
                      "revision": data["revision"], "review_required": True}, ensure_ascii=False))

def remove_item(args: argparse.Namespace) -> None:
    data = read_json(args.input, args.max_file_bytes)
    before = len(data["items"])
    data["items"] = [item for item in data["items"] if item["id"] != args.item_id]
    if len(data["items"]) == before:
        raise ProjectError("Project item was not found.")
    validate(data)
    write_new(args.input, args.out, data, args.max_file_bytes)
    print(json.dumps({"status": "removed_from_new_revision", "id": args.item_id,
                      "revision": data["revision"], "source_preserved": True}, ensure_ascii=False))

def resolve_items(args: argparse.Namespace) -> None:
    data = read_json(args.input, args.max_file_bytes)
    query = unicodedata.normalize("NFKC", args.query).casefold().strip()
    if not query:
        raise ProjectError("Query cannot be empty.")
    matches = []
    for item in data["items"]:
        if item["status"] != "approved":
            continue
        haystack = unicodedata.normalize("NFKC", " ".join(
            [item["text"], *item["evidence"], str(item.get("relation", "")),
             str(item.get("from_character_id", "")), str(item.get("to_character_id", ""))]
        )).casefold()
        if query in haystack:
            matches.append(item)
    print(json.dumps({"project_id": data["project_id"], "query": args.query,
                      "matches": matches, "candidate_or_rejected_excluded": True},
                     ensure_ascii=False, indent=2))

def list_items(args: argparse.Namespace) -> None:
    data = read_json(args.input, args.max_file_bytes)
    items = data["items"] if args.status == "all" else [x for x in data["items"] if x["status"] == args.status]
    print(json.dumps({"project_id": data["project_id"], "revision": data["revision"],
                      "items": items}, ensure_ascii=False, indent=2))

def add_file_limit(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-file-bytes", type=int, default=MAX_FILE_BYTES,
                        help="Maximum project JSON bytes; 0 disables this safety limit.")

def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Manage explicit, human-reviewed subtitle project continuity.")
    sub = root.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    add_file_limit(p)
    p.add_argument("--out", required=True)
    p.add_argument("--project-id", required=True)
    p.add_argument("--series-name", required=True)
    p.add_argument("--source-language", required=True)
    p.add_argument("--target-language", required=True)
    p = sub.add_parser("validate")
    add_file_limit(p)
    p.add_argument("input")
    for name, kind in (("add-fact", "fact"), ("add-summary", "episode_summary"),
                       ("add-character-fact", "character_fact"), ("add-relationship", "relationship"),
                       ("add-term", "term"), ("add-note", "note")):
        p = sub.add_parser(name)
        add_file_limit(p)
        p.add_argument("input")
        p.add_argument("--item-json", required=True)
        p.add_argument("--out", required=True)
        p.set_defaults(item_kind=kind)
    p = sub.add_parser("update-item")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--item-id", required=True)
    p.add_argument("--item-json", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("remove-item")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--item-id", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("set-status")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--item-id", required=True)
    p.add_argument("--status", choices=sorted(STATES), required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("resolve")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--query", required=True)
    p = sub.add_parser("list")
    add_file_limit(p)
    p.add_argument("input")
    p.add_argument("--status", choices=["all", *sorted(STATES)], default="approved")
    return root

def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "init":
            new_project(args)
        elif args.command == "validate":
            data = read_json(args.input, args.max_file_bytes)
            print(json.dumps({"status": "valid", "project_id": data["project_id"],
                              "revision": data["revision"], "item_count": len(data["items"])}, ensure_ascii=False))
        elif args.command.startswith("add-"):
            add_item(args, args.item_kind)
        elif args.command == "update-item":
            update_item(args)
        elif args.command == "remove-item":
            remove_item(args)
        elif args.command == "set-status":
            review_item(args)
        elif args.command == "resolve":
            resolve_items(args)
        else:
            list_items(args)
        return 0
    except (ProjectError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
