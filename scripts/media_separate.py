#!/usr/bin/env python3
"""Optional offline Demucs stem separation using only an explicitly selected local model repo."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "subtitlecraft.media-separation-report.v1"
DEFAULT_TIMEOUT = 6 * 60 * 60
DEFAULT_DIAGNOSTIC_BYTES = 2 * 1024 * 1024
MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
AUDIO_EXTENSIONS = {
    ".aac", ".aiff", ".alac", ".flac", ".m4a", ".mka", ".mp3",
    ".oga", ".ogg", ".opus", ".wav", ".wma",
}


class SeparationError(ValueError):
    pass


def selected_audio(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError("Selected audio must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Selected audio is unavailable.") from exc
    if not path.is_file():
        raise SeparationError("Selected input must be a regular audio file.")
    if path.suffix.lower() not in AUDIO_EXTENSIONS:
        raise SeparationError("Input must use a supported audio-file extension.")
    return path


def selected_model_repo(value: str, model_name: str) -> Path:
    if not MODEL_NAME.fullmatch(model_name):
        raise SeparationError("Model name contains unsupported characters.")
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError("Model repository must not be a symbolic link.")
    try:
        root = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Selected local model repository is unavailable.") from exc
    if not root.is_dir():
        raise SeparationError("Selected model repository must be a directory.")
    try:
        children = list(root.iterdir())
    except OSError as exc:
        raise SeparationError("Selected model repository cannot be listed.") from exc
    if any(child.is_symlink() for child in children):
        raise SeparationError("Model repository contains symbolic links.")
    model_files = [p for p in children if p.is_file() and p.suffix == ".th"]
    bag_files = [p for p in children if p.is_file() and p.suffix == ".yaml"]
    if not model_files and not bag_files:
        raise SeparationError("No local Demucs .th weights or .yaml model bags were found.")
    if not any(p.stem == model_name for p in model_files + bag_files):
        raise SeparationError("The selected model name is not present in this local repository.")
    if model_name in {p.stem for p in bag_files} and not model_files:
        raise SeparationError("The selected model bag has no local .th weight files.")
    return root


def new_output_directory(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise SeparationError("Refusing to overwrite an existing output directory.")
    if raw.name in ("", ".", ".."):
        raise SeparationError("Output directory name is invalid.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Output parent directory must already exist.") from exc
    if not parent.is_dir():
        raise SeparationError("Output parent must be a directory.")
    return parent / raw.name


def _write_private_report(path: Path, report: dict) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def _diagnostic_size(stdout_file, stderr_file) -> int:
    return stdout_file.tell() + stderr_file.tell()


def separate(args) -> dict:
    if args.timeout < 0 or args.max_diagnostic_bytes < 0:
        raise SeparationError("Timeout and diagnostic-byte limits must be non-negative.")
    if args.segment is not None and args.segment <= 0:
        raise SeparationError("Demucs segment length must be a positive integer.")
    source = selected_audio(args.input)
    model_root = selected_model_repo(args.repo, args.model)
    output = new_output_directory(args.out_dir)

    try:
        output.mkdir(mode=0o700)
    except OSError as exc:
        raise SeparationError("Could not create a private output directory.") from exc
    if os.name == "posix":
        os.chmod(output, 0o700)

    command = [
        sys.executable, "-m", "demucs.separate",
        "--repo", str(model_root),
        "--name", args.model,
        "--out", str(output),
        "--device", args.device if args.device != "auto" else "cpu",
    ]
    if args.device == "auto":
        command.pop()
        command.pop()
    if args.mode == "vocals-vs-rest":
        command.extend(["--two-stems", "vocals"])
    if args.segment is not None:
        command.extend(["--segment", str(args.segment)])
    command.append(str(source))

    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env["WANDB_MODE"] = "offline"
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy",
                "https_proxy", "all_proxy"):
        env.pop(key, None)

    timed_out = False
    try:
        with tempfile.TemporaryFile(mode="w+b") as stdout_file, tempfile.TemporaryFile(mode="w+b") as stderr_file:
            try:
                result = subprocess.run(
                    command,
                    stdin=subprocess.DEVNULL,
                    stdout=stdout_file,
                    stderr=stderr_file,
                    timeout=args.timeout or None,
                    shell=False,
                    check=False,
                    env=env,
                )
            except subprocess.TimeoutExpired:
                timed_out = True
                result = None
            diagnostic_bytes = _diagnostic_size(stdout_file, stderr_file)
            if args.max_diagnostic_bytes and diagnostic_bytes > args.max_diagnostic_bytes:
                raise SeparationError("Demucs diagnostics exceeded the configured output cap.")
    except OSError as exc:
        raise SeparationError("Could not start the local Demucs process.") from exc

    report_path = output / "separation-report.json"
    if timed_out:
        report = {
            "schema": SCHEMA, "status": "failed",
            "input": {"filename": source.name},
            "model": {"name": args.model, "source": "selected_local_repository"},
            "error": "Demucs exceeded the configured timeout.",
            "network_transfer": False, "model_download": False,
        }
        _write_private_report(report_path, report)
        return report
    if result is None or result.returncode != 0:
        code = None if result is None else result.returncode
        report = {
            "schema": SCHEMA, "status": "failed",
            "input": {"filename": source.name},
            "model": {"name": args.model, "source": "selected_local_repository"},
            "error": f"Demucs exited with status {code}; process diagnostics were not copied into the report.",
            "network_transfer": False, "model_download": False,
        }
        _write_private_report(report_path, report)
        return report

    stems = []
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise SeparationError("Demucs output unexpectedly contains a symbolic link.")
        if path.is_file() and path.suffix.lower() in {".wav", ".flac", ".mp3"}:
            stems.append(path.relative_to(output).as_posix())
    if not stems:
        raise SeparationError("Demucs completed without producing recognized stem files.")

    report = {
        "schema": SCHEMA,
        "status": "success",
        "input": {"filename": source.name},
        "model": {"name": args.model, "source": "selected_local_repository"},
        "options": {
            "mode": args.mode,
            "device": args.device,
            "segment_seconds": args.segment,
            "timeout_seconds": args.timeout,
        },
        "stem_files": stems,
        "review": [
            "Stems are model estimates and may contain leakage or artifacts.",
            "Vocals may include singing; instrumental stems may retain dialogue/effects.",
            "This does not guarantee dialogue/music/effect separation or anime-domain accuracy.",
            "Listen to the original and each output before using stems for transcription.",
        ],
        "network_transfer": False,
        "model_download": False,
        "source_modified": False,
        "report_file": report_path.name,
    }
    _write_private_report(report_path, report)
    return report


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Run opt-in offline source separation with a trusted, pre-existing local Demucs model."
    )
    p.add_argument("input", help="Explicitly selected audio file.")
    p.add_argument("--repo", required=True, help="Explicit local Demucs repository containing .th weights and/or .yaml bags.")
    p.add_argument("--model", required=True, help="Model signature or bag name present in the selected local repository.")
    p.add_argument("--out-dir", required=True, help="New output directory; existing paths are never overwritten.")
    p.add_argument("--mode", choices=("all", "vocals-vs-rest"), default="all")
    p.add_argument("--device", choices=("auto", "cpu", "cuda", "mps"), default="auto")
    p.add_argument("--segment", type=int, help="Optional positive Demucs segment length in seconds.")
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="Child timeout in seconds; 0 disables.")
    p.add_argument("--max-diagnostic-bytes", type=int, default=DEFAULT_DIAGNOSTIC_BYTES,
                   help="Combined stdout/stderr cap checked after process exit; 0 disables.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        report = separate(args)
        print(json.dumps({
            "status": report["status"],
            "stem_count": len(report.get("stem_files", [])),
            "output_directory": Path(args.out_dir).name,
            "report": report.get("report_file"),
            "error": report.get("error"),
        }, ensure_ascii=False))
        return 0 if report["status"] == "success" else 2
    except (SeparationError, OSError, RuntimeError, ValueError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
