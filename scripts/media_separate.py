#!/usr/bin/env python3
"""Optional offline Demucs stem separation using only an explicitly selected local model repo."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

SCHEMA = "subtitlecraft.media-separation-report.v1"
DEFAULT_TIMEOUT = 6 * 60 * 60
DEFAULT_DIAGNOSTIC_BYTES = 2 * 1024 * 1024
DEFAULT_MAX_OUTPUT_BYTES = 4 * 1024 * 1024 * 1024
MAX_REPO_ENTRIES = 512
MAX_BAG_BYTES = 256 * 1024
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
    children = []
    try:
        for child in root.iterdir():
            if len(children) >= MAX_REPO_ENTRIES:
                raise SeparationError("Model repository contains too many entries.")
            children.append(child)
    except OSError as exc:
        raise SeparationError("Selected model repository cannot be listed.") from exc
    if any(child.is_symlink() for child in children):
        raise SeparationError("Model repository contains symbolic links.")
    model_files = [p for p in children if p.is_file() and p.suffix == ".th"]
    bag_files = [p for p in children if p.is_file() and p.suffix == ".yaml"]
    if not model_files and not bag_files:
        raise SeparationError("No local Demucs .th weights or .yaml model bags were found.")
    if any(p.stat().st_size > MAX_BAG_BYTES for p in bag_files):
        raise SeparationError("A local Demucs YAML model bag exceeds the 256 KiB safety limit.")

    # Demucs LocalRepo accepts both <signature>.th and <signature>-<checksum>.th.
    signatures: set[str] = set()
    for model_file in model_files:
        parts = model_file.stem.split("-")
        signature = parts[0]
        if not MODEL_NAME.fullmatch(signature) or len(parts) > 2:
            raise SeparationError("A local Demucs model filename has an unsupported signature/checksum form.")
        if len(parts) == 2 and not re.fullmatch(r"[0-9a-f]{1,64}", parts[1]):
            raise SeparationError("A checksummed Demucs weight filename must use a 1-64 character lowercase SHA-256 prefix.")
        if signature in signatures:
            raise SeparationError("The local model repository contains duplicate weights for one model signature.")
        signatures.add(signature)

    available_names = signatures | {p.stem for p in bag_files}
    if model_name not in available_names:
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


def _output_bytes(root: Path) -> int:
    total = 0
    for current, directories, files in os.walk(root, followlinks=False):
        base = Path(current)
        for name in directories + files:
            path = base / name
            if path.is_symlink():
                raise SeparationError("Demucs output unexpectedly contains a symbolic link.")
            if name in files:
                if not path.is_file():
                    raise SeparationError("Demucs output contains a non-regular file.")
                total += path.stat().st_size
    return total


def _run_demucs(command: list[str], env: dict[str, str], timeout: int,
               max_diagnostic_bytes: int, output_dir: Path,
               max_output_bytes: int) -> tuple[str, int, int, int]:
    """Drain both child pipes continuously and terminate on the configured byte cap."""
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=env,
    )
    total = [0]
    lock = threading.Lock()
    diagnostic_cap_reached = threading.Event()
    output_cap_reached = threading.Event()

    def drain(pipe) -> None:
        try:
            while True:
                chunk = pipe.read(65536)
                if not chunk:
                    break
                with lock:
                    total[0] += len(chunk)
                    if max_diagnostic_bytes and total[0] > max_diagnostic_bytes:
                        diagnostic_cap_reached.set()
        finally:
            pipe.close()

    readers = [
        threading.Thread(target=drain, args=(process.stdout,), daemon=True),
        threading.Thread(target=drain, args=(process.stderr,), daemon=True),
    ]
    for reader in readers:
        reader.start()

    def terminate_child() -> None:
        try:
            process.kill()
        except ProcessLookupError:
            pass

    deadline = time.monotonic() + timeout if timeout else None
    timed_out = False
    output_bytes = 0
    while process.poll() is None:
        try:
            output_bytes = _output_bytes(output_dir)
        except (OSError, SeparationError):
            terminate_child()
            process.wait()
            for reader in readers:
                reader.join()
            raise
        if diagnostic_cap_reached.is_set():
            terminate_child()
            break
        if max_output_bytes and output_bytes > max_output_bytes:
            output_cap_reached.set()
            terminate_child()
            break
        if deadline is not None and time.monotonic() >= deadline:
            timed_out = True
            terminate_child()
            break
        time.sleep(0.1)

    try:
        return_code = process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        terminate_child()
        return_code = process.wait()

    for reader in readers:
        reader.join()
    output_bytes = _output_bytes(output_dir)
    if diagnostic_cap_reached.is_set():
        return "diagnostic_cap", return_code, total[0], output_bytes
    if output_cap_reached.is_set() or (max_output_bytes and output_bytes > max_output_bytes):
        return "output_cap", return_code, total[0], output_bytes
    if timed_out:
        return "timeout", return_code, total[0], output_bytes
    return "completed", return_code, total[0], output_bytes


def separate(args) -> dict:
    if args.timeout < 0 or args.max_diagnostic_bytes < 0 or args.max_output_bytes < 0:
        raise SeparationError("Timeout and byte limits must be non-negative.")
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
    ]
    if args.device != "auto":
        command.extend(["--device", args.device])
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

    try:
        run_status, return_code, diagnostic_bytes, output_bytes = _run_demucs(
            command, env, args.timeout, args.max_diagnostic_bytes,
            output, args.max_output_bytes
        )
    except OSError as exc:
        raise SeparationError("Could not start the local Demucs process.") from exc

    report_path = output / "separation-report.json"
    failure = None
    if run_status == "timeout":
        failure = "Demucs exceeded the configured timeout."
    elif run_status == "diagnostic_cap":
        failure = "Demucs diagnostics exceeded the configured output cap; the child process was terminated."
    elif run_status == "output_cap":
        failure = "Demucs stem files exceeded the configured output-size cap; the child process was terminated."
    elif return_code != 0:
        failure = (
            f"Demucs exited with status {return_code}; process diagnostics were not copied into the report."
        )
    if failure:
        report = {
            "schema": SCHEMA, "status": "failed",
            "input": {"filename": source.name},
            "model": {"name": args.model, "source": "selected_local_repository"},
            "error": failure,
            "diagnostic_bytes_seen": diagnostic_bytes,
            "output_bytes_seen": output_bytes,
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
            "max_output_bytes": args.max_output_bytes,
        },
        "diagnostic_bytes_seen": diagnostic_bytes,
        "output_bytes_seen": output_bytes,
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
                   help="Combined stdout/stderr cap enforced while the child runs; 0 disables.")
    p.add_argument("--max-output-bytes", type=int, default=DEFAULT_MAX_OUTPUT_BYTES,
                   help="Combined stem-file output cap, default 4 GiB; 0 disables.")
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
