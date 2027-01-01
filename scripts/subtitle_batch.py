#!/usr/bin/env python3
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
SCHEMA = "subtitlecraft.batch.v1"
class ProjectError(ValueError):
    pass

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProjectError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result
def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ProjectError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ProjectError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise ProjectError(f"{label} must be a regular file.")
    try:
        with path.open("rb") as handle:
            handle.read(1)
    except OSError as exc:
        raise ProjectError(f"{label} is not readable.") from exc
    return path
def selected_input_reference(value: str) -> Path:
    """Normalize an explicitly re-selected input, even when it is now missing."""
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ProjectError("A re-selected input must not be a symbolic link.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ProjectError("A re-selected input parent is unavailable.") from exc
    if not raw.name or raw.name in {".", ".."}:
        raise ProjectError("A re-selected input path is invalid.")
    return parent / raw.name


def selected_dir(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise ProjectError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ProjectError(f"{label} is unavailable.") from exc
    if not path.is_dir():
        raise ProjectError(f"{label} must be an existing directory.")
    return path
def digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise ProjectError(f"Could not hash selected file {path.name}.") from exc
    return digest.hexdigest()
def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    if path.is_symlink():
        raise ProjectError("Project manifest must not be a symbolic link.")
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                         prefix=".subtitlecraft-project-", suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except OSError as exc:
        if temp is not None:
            temp.unlink(missing_ok=True)
        raise ProjectError("Could not save project checkpoint.") from exc
def create_manifest(path: Path, payload: dict[str, Any]) -> None:
    fd = None
    created = False
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            fd = None
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except FileExistsError as exc:
        raise ProjectError("Manifest already exists; choose a new path or use resume.") from exc
    except OSError as exc:
        if fd is not None: os.close(fd)
        if created: path.unlink(missing_ok=True)
        raise ProjectError("Could not create private project manifest.") from exc


def read_manifest(path: Path, max_bytes: int = 50 * 1024 * 1024, max_files: int = 10000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ProjectError("Project manifest must be an existing regular file, not a symlink.")
    try:
        if max_bytes and path.stat().st_size > max_bytes:
            raise ProjectError("Project manifest exceeds the configured byte limit.")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError, ProjectError) as exc:
        raise ProjectError("Project manifest is unreadable, invalid JSON, or contains duplicate keys.") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("files"), list):
        raise ProjectError("Unsupported project manifest schema.")
    if max_files and len(data["files"]) > max_files:
        raise ProjectError("Project manifest contains too many file records.")
    options = data.get("options")
    if not isinstance(options, dict):
        raise ProjectError("Project manifest options are missing or invalid.")
    if "no_safety_limits" not in options:
        options = dict(options)
        options["no_safety_limits"] = False
        data["options"] = options
        data["options_sha256"] = hashlib.sha256(
            json.dumps(options, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
    if not isinstance(options.get("no_safety_limits"), bool):
        raise ProjectError("Project manifest safety-limit mode is invalid.")
    expected_options_hash = hashlib.sha256(
        json.dumps(options, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    if data.get("options_sha256") != expected_options_hash:
        raise ProjectError("Project manifest processing options failed their integrity check.")
    required = {"source_path", "source_name", "source_sha256", "status", "attempts"}
    allowed_status = {"pending", "running", "success", "partial", "failed", "interrupted", "stale_input", "missing_input"}
    for item in data["files"]:
        if not isinstance(item, dict) or not required.issubset(item):
            raise ProjectError("Project manifest contains an invalid file record.")
        if (not isinstance(item["source_path"], str) or not item["source_path"] or
                not isinstance(item["source_name"], str) or not item["source_name"] or
                not isinstance(item["source_sha256"], str) or
                not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"]) or
                item["status"] not in allowed_status or isinstance(item["attempts"], bool) or
                not isinstance(item["attempts"], int) or item["attempts"] < 0):
            raise ProjectError("Project manifest contains an invalid file record.")
    return data
def script_command(args: argparse.Namespace, source: Path, output_dir: Path,
                   model_dir: Path, script: Path) -> list[str]:
    command = [sys.executable, str(script), "--input", str(source), "--output-dir", str(output_dir),
               "--model-dir", str(model_dir), "--format", args.format,
               "--device", args.device, "--cpu-threads", str(args.cpu_threads),
               "--beam-size", str(args.beam_size), "--chunk-seconds", str(args.chunk_seconds),
               "--overlap-seconds", str(args.overlap_seconds), "--max-duration", str(args.max_duration),
               "--max-chunks", str(args.max_chunks), "--ffmpeg-timeout", str(args.ffmpeg_timeout),
               "--max-cue-duration", str(args.max_cue_duration), "--max-cpl", str(args.max_cpl),
               "--max-lines", str(args.max_lines), "--max-word-gap", str(args.max_word_gap)]
    if args.max_cps is not None:
        command.extend(["--max-cps", str(args.max_cps)])
    if args.language:
        command.extend(["--language", args.language])
    if args.ffmpeg:
        command.extend(["--ffmpeg", args.ffmpeg])
    if args.ffprobe:
        command.extend(["--ffprobe", args.ffprobe])
    command.append("--word-timestamps" if args.word_timestamps else "--no-word-timestamps")
    return command
def run_pipeline(command: list[str], timeout: float, max_diagnostic_bytes: int = 2_000_000) -> tuple[int, dict[str, Any] | None, str]:
    if not math.isfinite(timeout) or timeout < 0:
        raise ProjectError("Job timeout must be finite and non-negative; zero disables it.")
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    timeout=timeout or None, shell=False, check=False)
            if max_diagnostic_bytes and (out.tell() > max_diagnostic_bytes or err.tell() > max_diagnostic_bytes):
                raise ProjectError("Pipeline output exceeded the configured diagnostic limit.")
            out.seek(0); stdout = out.read(max_diagnostic_bytes + 1 if max_diagnostic_bytes else -1).decode("utf-8", "replace")
            err.seek(0); stderr = err.read(max_diagnostic_bytes + 1 if max_diagnostic_bytes else -1).decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        raise ProjectError("Pipeline job exceeded the configured timeout; its partial files were left for review.") from exc
    except OSError as exc:
        raise ProjectError("Pipeline process could not be started.") from exc
    try:
        report = json.loads(stdout, object_pairs_hook=unique_object) if stdout.strip() else None
    except (json.JSONDecodeError, ProjectError):
        report = None
    detail = stderr.strip()[:3000] or stdout.strip()[:3000]
    return result.returncode, report if isinstance(report, dict) else None, detail
def options_from(args: argparse.Namespace, pipeline_hash: str, model_dir: Path,
                 output_dir: Path) -> dict[str, Any]:
    return {"pipeline_sha256": pipeline_hash, "model_dir": str(model_dir), "output_dir": str(output_dir),
            "format": args.format, "language": args.language, "device": args.device,
            "cpu_threads": args.cpu_threads, "beam_size": args.beam_size,
            "chunk_seconds": args.chunk_seconds, "overlap_seconds": args.overlap_seconds,
            "max_duration": args.max_duration, "max_chunks": args.max_chunks,
            "ffmpeg_timeout": args.ffmpeg_timeout, "max_cue_duration": args.max_cue_duration,
            "max_cpl": args.max_cpl, "max_lines": args.max_lines, "max_cps": args.max_cps,
            "max_word_gap": args.max_word_gap, "word_timestamps": args.word_timestamps,
            "max_manifest_bytes": args.max_manifest_bytes, "max_files": args.max_files,
            "max_diagnostic_bytes": args.max_diagnostic_bytes, "no_safety_limits": getattr(args, "no_safety_limits", False),
            "ffmpeg": args.ffmpeg, "ffprobe": args.ffprobe, "job_timeout": args.job_timeout}
def run_batch(args: argparse.Namespace) -> dict[str, Any]:
    script = selected_file(args.pipeline_script, "Pipeline script")
    model = selected_dir(args.model_dir, "Model directory")
    output = selected_dir(args.output_dir, "Output directory")
    manifest_raw = Path(args.manifest).expanduser()
    if manifest_raw.is_symlink():
        raise ProjectError("Project manifest must not be a symbolic link.")
    manifest_path = manifest_raw.parent.resolve(strict=True) / manifest_raw.name
    pipeline_hash = digest_file(script)
    if min(args.max_manifest_bytes, args.max_files, args.max_diagnostic_bytes) < 0:
        raise ProjectError("Manifest, file and diagnostic limits must be non-negative; 0 disables them.")
    options = options_from(args, pipeline_hash, model, output)
    option_hash = hashlib.sha256(json.dumps(options, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if args.action == "batch":
        if manifest_path.exists():
            raise ProjectError("Manifest already exists; choose a new path or use resume.")
        paths = [selected_file(value, "Batch input") for value in args.inputs]
        if args.max_files and len(paths) > args.max_files:
            raise ProjectError("Batch input count exceeds the configured file limit.")
        if len({str(path) for path in paths}) != len(paths):
            raise ProjectError("Duplicate input paths are not allowed in one batch.")
        manifest = {"schema": SCHEMA, "revision": 0, "options": options,
                    "options_sha256": option_hash,
                    "files": [{"source_path": str(path), "source_name": path.name,
                               "source_sha256": digest_file(path), "status": "pending",
                               "attempts": 0, "last_result": None} for path in paths]}
        create_manifest(manifest_path, manifest)
    else:
        manifest = read_manifest(manifest_path, args.max_manifest_bytes, args.max_files)
        if manifest.get("options_sha256") != option_hash or manifest.get("options") != options:
            raise ProjectError("Resume options do not match the saved project; use the original model, output and processing settings.")
        selected_inputs = [selected_input_reference(value) for value in args.inputs]
        if len({str(path) for path in selected_inputs}) != len(selected_inputs):
            raise ProjectError("Duplicate re-selected input paths are not allowed.")
        recorded_inputs = [item["source_path"] for item in manifest["files"]]
        if [str(path) for path in selected_inputs] != recorded_inputs:
            raise ProjectError("For privacy, re-select the exact same input files in the original order before resuming.")
    manifest["revision"] = int(manifest.get("revision", 0))
    processed = 0
    for item in manifest["files"]:
        try:
            source = selected_file(item.get("source_path", ""), "Recorded batch input")
        except (ProjectError, TypeError):
            item["status"] = "missing_input"
            item["last_result"] = {"error": "Recorded input is missing or inaccessible; this item was not processed."}
            manifest["revision"] += 1
            atomic_json(manifest_path, manifest)
            continue
        actual_hash = digest_file(source)
        if actual_hash != item.get("source_sha256"):
            item["status"] = "stale_input"
            item["last_result"] = {"error": "Input changed since the checkpoint; this item was not processed."}
            manifest["revision"] += 1
            atomic_json(manifest_path, manifest)
            continue
        if item.get("status") == "success":
            continue
        item["status"] = "running"
        item["attempts"] = int(item.get("attempts", 0)) + 1
        manifest["revision"] += 1
        atomic_json(manifest_path, manifest)
        command = script_command(args, source, output, model, script)
        try:
            code, report, detail = run_pipeline(command, args.job_timeout, args.max_diagnostic_bytes)
            result_status = str((report or {}).get("status", "failed"))
            if code == 0 and result_status == "success":
                item["status"] = "success"
            elif result_status == "partial" or code == 3:
                item["status"] = "partial"
            else:
                item["status"] = "failed"
            item["last_result"] = {"return_code": code, "report": report,
                                   "detail": None if item["status"] == "success" else detail[:1000]}
        except ProjectError as exc:
            item["status"] = "interrupted" if "timeout" in str(exc).lower() else "failed"
            item["last_result"] = {"error": str(exc)}
        processed += 1
        manifest["revision"] += 1
        atomic_json(manifest_path, manifest)
    counts = {status: sum(item.get("status") == status for item in manifest["files"])
              for status in ("success", "partial", "failed", "interrupted", "stale_input", "missing_input", "pending", "running")}
    if counts["success"] == len(manifest["files"]):
        status = "success"
    elif counts["success"] or counts["partial"]:
        status = "partial"
    else:
        status = "failed"
    return {"status": status, "processed_this_run": processed, "counts": counts,
            "manifest": manifest_path.name, "revision": manifest["revision"],
            "limitations": ["Batch processing is sequential and checkpoints at file boundaries; an interrupted file must restart from its beginning.",
                            "The manifest stores exact local input paths and SHA-256 hashes; keep it private and reuse only with the same selected files and options."]}
def add_pipeline_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--pipeline-script", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--format", choices=("srt", "vtt"), default="srt")
    parser.add_argument("--language")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda", "mps"), default="auto")
    parser.add_argument("--cpu-threads", type=int, default=0)
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--chunk-seconds", type=float, default=300)
    parser.add_argument("--overlap-seconds", type=float, default=3)
    parser.add_argument("--max-duration", type=float, default=21600)
    parser.add_argument("--max-chunks", type=int, default=1000)
    parser.add_argument("--ffmpeg-timeout", type=float, default=900)
    parser.add_argument("--max-cue-duration", type=float, default=6)
    parser.add_argument("--max-cpl", type=int, default=42)
    parser.add_argument("--max-lines", type=int, default=2)
    parser.add_argument("--max-cps", type=float)
    parser.add_argument("--max-word-gap", type=float, default=0.8)
    parser.add_argument("--word-timestamps", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    parser.add_argument("--job-timeout", type=float, default=0, help="Per-file timeout in seconds; zero disables the outer timeout.")
    parser.add_argument("--max-manifest-bytes", type=int, default=50 * 1024 * 1024)
    parser.add_argument("--max-files", type=int, default=10000)
    parser.add_argument("--max-diagnostic-bytes", type=int, default=2_000_000)
def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Explicit-path batch, resume and targeted subtitle processing.")
    root.add_argument("--no-safety-limits", action="store_true", help="Disable manifest, file-count and diagnostic-output caps for this run.")
    commands = root.add_subparsers(dest="action", required=True)
    batch = commands.add_parser("batch")
    batch.add_argument("--input", dest="inputs", action="append", required=True)
    batch.add_argument("--manifest", required=True)
    add_pipeline_options(batch)
    resume = commands.add_parser("resume")
    resume.add_argument("--input", dest="inputs", action="append", required=True,
                        help="Re-select each original input in the same order; no manifest path is opened implicitly.")
    resume.add_argument("--manifest", required=True)
    add_pipeline_options(resume)
    return root
def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.no_safety_limits:
        args.max_manifest_bytes = args.max_files = args.max_diagnostic_bytes = 0
    try:
        result = run_batch(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "success" else 3 if result["status"] == "partial" else 2
    except ProjectError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}, ensure_ascii=False), file=sys.stderr)
        return 3
if __name__ == "__main__":
    raise SystemExit(main())