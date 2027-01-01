#!/usr/bin/env python3
"""Manage explicit, portable subtitle preference profiles without automatic memory."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SCHEMA = "subtitlecraft.preferences.v1"
MAX_BYTES = 1024 * 1024
MAX_PROJECTS = 500
DEFAULTS = {
    "target_language": None, "target_locale": None, "tone": "natural",
    "style_profile": "standard", "max_cpl": 42, "max_lines": 2,
    "max_cps": None, "non_speech_policy": "preserve",
}
ENUMS = {
    "tone": {"natural", "literal", "formal", "casual"},
    "style_profile": {"standard", "high-contrast", "compact"},
    "non_speech_policy": {"preserve", "translate", "review"},
}
PROJECT_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")


def validate_project_id(value: str) -> str:
    if not isinstance(value, str) or not PROJECT_ID.fullmatch(value):
        raise ValueError("Project ID must be a lowercase slug of 1–80 letters, digits, dots, underscores or hyphens")
    return value


def validate_settings(settings: dict, partial: bool = False) -> None:
    if not isinstance(settings, dict):
        raise ValueError("Settings must be a JSON object")
    if set(settings) - set(DEFAULTS) or (not partial and set(settings) != set(DEFAULTS)):
        raise ValueError("Settings contain unknown keys or omit required defaults")
    for key, value in settings.items():
        if key in ("target_language", "target_locale"):
            if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 80
                                      or any(ord(c) < 32 for c in value)):
                raise ValueError(f"{key} must be null or safe text up to 80 characters")
        elif key in ENUMS:
            if not isinstance(value, str) or value not in ENUMS[key]:
                raise ValueError(f"Invalid {key}: choose one of {sorted(ENUMS[key])}")
        elif key == "max_cpl":
            if isinstance(value, bool) or not isinstance(value, int) or not 10 <= value <= 100:
                raise ValueError("max_cpl must be an integer from 10 to 100")
        elif key == "max_lines":
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 3:
                raise ValueError("max_lines must be an integer from 1 to 3")
        elif key == "max_cps":
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                      or not 1 <= value <= 60):
                raise ValueError("max_cps must be null or a finite number from 1 to 60")


def validate_profile(data: dict) -> None:
    if not isinstance(data, dict) or set(data) != {"schema", "version", "revision", "defaults", "projects"}:
        raise ValueError("Invalid preference profile structure")
    if (data["schema"] != SCHEMA or type(data["version"]) is not int or data["version"] != 1
            or type(data["revision"]) is not int or data["revision"] < 1):
        raise ValueError("Unsupported preference profile schema/version")
    validate_settings(data["defaults"])
    projects = data["projects"]
    if not isinstance(projects, dict) or (MAX_PROJECTS and len(projects) > MAX_PROJECTS):
        raise ValueError("projects must be an object with no more than 500 entries")
    for project_id, settings in projects.items():
        validate_project_id(project_id)
        validate_settings(settings, partial=True)


def initial_profile() -> dict:
    return {"schema": SCHEMA, "version": 1, "revision": 1, "defaults": dict(DEFAULTS), "projects": {}}


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_profile(path: Path) -> dict:
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError("Input must not be a symbolic link")
    if not path.is_file():
        raise ValueError("Input must be a regular profile file")
    if MAX_BYTES and path.stat().st_size > MAX_BYTES:
        raise ValueError("Preference profile exceeds the configured file-size limit")
    raw = path.read_bytes()
    if MAX_BYTES and len(raw) > MAX_BYTES:
        raise ValueError("Preference profile exceeds the 1 MB safety limit")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"Invalid UTF-8 preference JSON: {exc}") from exc
    validate_profile(data)
    return data


def write_new(output: Path, data: dict, source: Path | None = None) -> Path:
    validate_profile(data)
    dst = output.expanduser()
    if dst.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    if source is not None and source.expanduser().resolve() == dst.resolve():
        raise ValueError("Output must be a different file from the input profile")
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if MAX_BYTES and len(raw) > MAX_BYTES:
        raise ValueError("Preference profile exceeds the 1 MB safety limit")
    dst.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=dst.parent, prefix=dst.name + ".", suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temp, dst)
        except FileExistsError:
            raise FileExistsError(f"Output already exists; choose a new versioned path: {dst}")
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
        if temp is not None:
            temp.unlink(missing_ok=True)


def resolve_profile(data: dict, project_id: str | None = None) -> dict:
    validate_profile(data)
    settings = dict(data["defaults"])
    if project_id is not None:
        validate_project_id(project_id)
        settings.update(data["projects"].get(project_id, {}))
    return settings


def set_preference(source: Path, output: Path, key: str, value, project_id: str | None = None) -> dict:
    data = load_profile(source)
    if key not in DEFAULTS:
        raise ValueError(f"Unknown preference key: {key}")
    validate_settings({key: value}, partial=True)
    if project_id is None:
        data["defaults"][key] = value
        scope = "defaults"
    else:
        validate_project_id(project_id)
        data["projects"].setdefault(project_id, {})[key] = value
        scope = "project"
    data["revision"] += 1
    path = write_new(output, data, source)
    return {"status": "written", "output": path.name, "scope": scope, "project_id": project_id, "key": key, "revision": data["revision"]}


def reset_profile(source: Path, output: Path, project_id: str | None = None) -> dict:
    data = load_profile(source)
    revision = data["revision"] + 1
    if project_id is None:
        data = initial_profile()
        data["revision"] = revision
        scope = "all"
    else:
        validate_project_id(project_id)
        data["projects"].pop(project_id, None)
        data["revision"] = revision
        scope = "project"
    path = write_new(output, data, source)
    return {"status": "reset", "output": path.name, "scope": scope, "project_id": project_id, "revision": data["revision"]}


def add_limit_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-file-bytes", type=int, default=MAX_BYTES,
                        help="Maximum profile JSON bytes; 0 disables this safety limit.")
    parser.add_argument("--max-projects", type=int, default=MAX_PROJECTS,
                        help="Maximum project overrides; 0 disables this count limit.")


def main(argv: list[str] | None = None) -> int:
    global MAX_BYTES, MAX_PROJECTS
    parser = argparse.ArgumentParser(description="Manage explicitly selected subtitle preference profiles.")
    parser.add_argument("--no-safety-limits", action="store_true", help="Disable preference JSON-size and project-count caps.")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    add_limit_options(init)
    init.add_argument("--out", type=Path, required=True)
    val = sub.add_parser("validate")
    add_limit_options(val)
    val.add_argument("profile", type=Path)
    resolve = sub.add_parser("resolve")
    add_limit_options(resolve)
    resolve.add_argument("profile", type=Path)
    resolve.add_argument("--project-id")
    update = sub.add_parser("set")
    add_limit_options(update)
    update.add_argument("profile", type=Path)
    update.add_argument("--key", required=True)
    update.add_argument("--value-json", required=True)
    update.add_argument("--project-id")
    update.add_argument("--out", type=Path, required=True)
    reset = sub.add_parser("reset")
    add_limit_options(reset)
    reset.add_argument("profile", type=Path)
    reset.add_argument("--project-id")
    reset.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    original_limits = (MAX_BYTES, MAX_PROJECTS)
    try:
        if args.no_safety_limits:
            args.max_file_bytes = args.max_projects = 0
        if min(args.max_file_bytes, args.max_projects) < 0:
            raise ValueError("Configured limits must be non-negative; 0 disables the corresponding cap")
        MAX_BYTES, MAX_PROJECTS = args.max_file_bytes, args.max_projects
        if args.command == "init":
            result = {"status": "created", "output": write_new(args.out, initial_profile()).name}
        elif args.command == "validate":
            data = load_profile(args.profile)
            result = {"status": "valid", "version": data["version"], "revision": data["revision"], "project_count": len(data["projects"])}
        elif args.command == "resolve":
            data = load_profile(args.profile)
            result = {"status": "resolved", "revision": data["revision"], "project_id": args.project_id,
                      "settings": resolve_profile(data, args.project_id)}
        elif args.command == "set":
            value = json.loads(args.value_json, object_pairs_hook=_unique_json_object)
            result = set_preference(args.profile, args.out, args.key, value, args.project_id)
        else:
            result = reset_profile(args.profile, args.out, args.project_id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        MAX_BYTES, MAX_PROJECTS = original_limits


if __name__ == "__main__":
    raise SystemExit(main())
