#!/usr/bin/env python3
"""Aggregate user-selected SubtitleCraft stage reports into one honest job report."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

NAME = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
DEFAULT_STAGE_LIMIT = 20 * 1024 * 1024

class ReportError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReportError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result

def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ReportError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except OSError as exc:
        raise ReportError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise ReportError(f"{label} must be a regular file.")
    return path

def new_output(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink() or raw.exists():
        raise ReportError("Report output already exists or is a symbolic link.")
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir():
        raise ReportError("Report output parent must be an existing directory.")
    return parent / raw.name

def digest_file(path: Path) -> dict[str, Any]:
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            sha.update(chunk)
            size += len(chunk)
    return {"filename": path.name, "bytes": size, "sha256": sha.hexdigest()}

def named_path(value: str, label: str) -> tuple[str, str]:
    name, sep, path = value.partition("=")
    if not sep or not NAME.fullmatch(name) or not path.strip():
        raise ReportError(f"{label} must use name=exact-path with a lowercase identifier.")
    return name, path

def normalize_stage_status(content: dict[str, Any]) -> str:
    status = content.get("status")
    if isinstance(status, str):
        value = status.strip().lower()
        aliases = {
            "written": "success", "prepared": "success", "resolved": "success",
            "clean": "success", "passed": "success", "conflicts_found": "partial",
            "complete": "success", "unavailable": "partial", "not_requested": "partial",
            "not_tested": "partial",
        }
        if value in ("success", "partial", "blocked", "failed"):
            return value
        if value in aliases:
            return aliases[value]
    summary = content.get("summary")
    if isinstance(summary, dict) and isinstance(summary.get("passed"), bool):
        return "success" if summary["passed"] else "partial"
    return "not_reported"

def read_stage(value: str, max_bytes: int) -> tuple[str, dict[str, Any]]:
    name, path_text = named_path(value, "Stage")
    path = selected_file(path_text, f"{name} report")
    if max_bytes < 0:
        raise ReportError("Stage report limit must be non-negative; 0 disables it.")
    if max_bytes and path.stat().st_size > max_bytes:
        raise ReportError(f"{name} report exceeds the configured {max_bytes}-byte limit.")
    try:
        content = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError, ReportError) as exc:
        raise ReportError(f"{name} report is not valid readable JSON or contains duplicate keys.") from exc
    if not isinstance(content, dict):
        raise ReportError(f"{name} report root must be a JSON object.")
    return name, {"report_file": path.name, "report_sha256": digest_file(path)["sha256"],
                  "status": normalize_stage_status(content), "reported_status": content.get("status"), "report": content}

def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.max_stage_bytes < 0:
        raise ReportError("Stage report limit must be non-negative; 0 disables it.")
    stages: dict[str, Any] = {}
    for value in args.stage:
        name, data = read_stage(value, args.max_stage_bytes)
        if name in stages:
            raise ReportError(f"Duplicate stage name: {name}.")
        stages[name] = data
    for value in args.not_run:
        if not NAME.fullmatch(value):
            raise ReportError("--not-run requires a lowercase stage identifier.")
        if value in stages:
            raise ReportError(f"Stage {value} cannot be both reported and not-run.")
        stages[value] = {
            "status": "not_run",
            "reported_status": None,
            "reason": "stage_not_executed_or_unavailable",
        }
    media = None
    if args.input_media:
        media = digest_file(selected_file(args.input_media, "Input media"))
    outputs = []
    seen_outputs = set()
    for value in args.output_file:
        name, path_text = named_path(value, "Output")
        if name in seen_outputs:
            raise ReportError(f"Duplicate output name: {name}.")
        seen_outputs.add(name)
        outputs.append({"role": name, **digest_file(selected_file(path_text, f"{name} output"))})
    if not stages:
        raise ReportError("At least one --stage name=report.json is required.")
    statuses = [str(item["status"]).lower() for item in stages.values()]
    known = {"success", "partial", "blocked", "failed", "not_run"}
    unexpected = [status for status in statuses if status not in known and status != "not_reported"]
    if unexpected:
        raise ReportError("Stage status must be success, partial, blocked, failed or omitted.")
    overall = "failed" if any(x in ("blocked", "failed") for x in statuses) else (
        "partial" if any(x in ("partial", "not_reported", "not_run") for x in statuses) else "success"
    )
    limitations = []
    for name, item in stages.items():
        values = item.get("report", {}).get("limitations", [])
        if isinstance(values, list):
            limitations.extend({"stage": name, "limitation": str(value)} for value in values)
        if item["status"] == "not_run":
            limitations.append({"stage": name, "limitation": "Stage was not run or was unavailable in this Agent runtime."})
    return {
        "schema": "subtitlecraft.unified-job-report.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": overall,
        "input_media": media,
        "stages": stages,
        "outputs": outputs,
        "stage_summary": [{"name": name, "status": item["status"]} for name, item in stages.items()],
        "limitations": limitations,
        "execution_boundary": (
            "This script only reads the exact user-selected stage reports, input media metadata/hash, "
            "and output files. It does not run transcription, translation, OCR, upload media, or call a network service."
        ),
    }

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build one transparent report from selected SubtitleCraft stage reports.")
    p.add_argument("--stage", action="append", default=[], metavar="NAME=JSON")
    p.add_argument("--not-run", action="append", default=[], metavar="STAGE",
                   help="Record a known stage that did not run or was unavailable; makes the job partial.")
    p.add_argument("--input-media")
    p.add_argument("--output-file", action="append", default=[], metavar="ROLE=PATH")
    p.add_argument("--max-stage-bytes", type=int, default=DEFAULT_STAGE_LIMIT,
                   help="Maximum size per stage report; 0 disables this bound.")
    p.add_argument("--out", required=True)
    return p

def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        output = new_output(args.out)
        report = run(args)
        payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
        print(json.dumps({"status": report["status"], "output": output.name,
                          "stage_count": len(report["stages"]), "output_count": len(report["outputs"])},
                         ensure_ascii=False))
        return 0 if report["status"] == "success" else 3 if report["status"] == "partial" else 2
    except (ReportError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
