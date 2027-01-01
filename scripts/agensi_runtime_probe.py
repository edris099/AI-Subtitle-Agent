#!/usr/bin/env python3
"""Read-only, offline capability probe for an Agensi-connected agent."""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "anime_subtitle.agensi_runtime_probe.v1"
MODULES = (
    "faster_whisper",
    "whisper",
    "av",
    "ctranslate2",
    "bandit_infer",
    "torch",
    "numpy",
    "cv2",
    "PIL",
    "pytesseract",
    "onnxruntime",
    "pyannote.audio",
    "speechbrain",
    "whisperx",
    "torchaudio",
    "transformers",
    "easyocr",
    "paddleocr",
    "df",
    "demucs",
    "tensorflow",
    "tensorflow_hub",
    "tflite_runtime",
    "ultralytics",
    "scenedetect",
)
COMMANDS = ("ffmpeg", "ffprobe", "whisper-cli", "yt-dlp", "tesseract")
VERSION_TIMEOUT_SECONDS = 8
MEDIA_TIMEOUT_SECONDS = 20
MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"
COMMAND_OUTPUT_LIMIT_BYTES = 1_000_000


def module_available(name: str) -> bool:
    """Check import discovery only; do not import or initialize the package."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def run_command(args: list[str], timeout: int, include_output: bool = False) -> dict[str, Any]:
    """Run a fixed command with disk-backed, byte-bounded output; never invoke a shell."""
    try:
        with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
            result = subprocess.run(
                args, stdin=subprocess.DEVNULL, stdout=stdout_file, stderr=stderr_file,
                timeout=timeout, check=False, shell=False,
            )
            if COMMAND_OUTPUT_LIMIT_BYTES and stdout_file.tell() + stderr_file.tell() > COMMAND_OUTPUT_LIMIT_BYTES:
                return {"status": "output_limit_exceeded", "returncode": result.returncode}
            stdout_file.seek(0)
            stdout = stdout_file.read(COMMAND_OUTPUT_LIMIT_BYTES + 1 if COMMAND_OUTPUT_LIMIT_BYTES else -1).decode("utf-8", "replace")
            stderr_file.seek(0)
            stderr = stderr_file.read(COMMAND_OUTPUT_LIMIT_BYTES + 1 if COMMAND_OUTPUT_LIMIT_BYTES else -1).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "returncode": None}
    except PermissionError:
        return {"status": "permission_denied", "returncode": None}
    except FileNotFoundError:
        return {"status": "not_found", "returncode": None}
    except OSError as exc:
        return {"status": "execution_error", "returncode": None,
                "detail": type(exc).__name__}

    output = (stdout or stderr).strip()
    for argument in args:
        candidate = Path(argument)
        if candidate.is_absolute():
            output = output.replace(argument, candidate.name or "<local-path>")
    first_line = output.splitlines()[0][:240] if output else ""
    report = {
        "status": "success" if result.returncode == 0 else "nonzero_exit",
        "returncode": result.returncode,
        "first_line": first_line,
    }
    if include_output:
        report["output"] = stdout
    return report


def check_temp_writing() -> dict[str, Any]:
    """Verify only the OS temp directory, and remove the probe file immediately."""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix="anime-subtitle-probe-",
            suffix=".tmp", delete=True
        ) as handle:
            handle.write("temporary write test")
            handle.flush()
        return {"status": "success"}
    except OSError as exc:
        return {"status": "failed", "detail": type(exc).__name__}


def inspect_media(path_text: str, ffprobe_path: str | None,
                  subprocess_status: str) -> dict[str, Any]:
    path = Path(path_text).expanduser()
    if path.is_symlink():
        return {"status": "symbolic_link_rejected", "name": path.name}
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            return {"status": "not_a_regular_file", "name": path.name}
        size = resolved.stat().st_size
    except FileNotFoundError:
        return {"status": "not_found", "name": path.name}
    except PermissionError:
        return {"status": "permission_denied", "name": path.name}
    except OSError as exc:
        return {"status": "access_error", "name": path.name,
                "detail": type(exc).__name__}

    result: dict[str, Any] = {
        "status": "file_accessible",
        "name": resolved.name,
        "extension": resolved.suffix.lower(),
        "size_bytes": size,
    }
    if not ffprobe_path:
        result["metadata_probe"] = "ffprobe_not_found"
        return result
    if subprocess_status != "success":
        result["metadata_probe"] = "subprocess_unavailable"
        return result

    args = [
        ffprobe_path, "-v", "error",
        "-show_entries",
        "format=format_name,duration,size:stream=codec_type,codec_name,width,height,sample_rate,channels",
        "-of", "json", "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS, str(resolved),
    ]
    command = run_command(args, MEDIA_TIMEOUT_SECONDS, include_output=True)
    if command["status"] != "success":
        result["metadata_probe"] = {
            "status": command["status"],
            "returncode": command.get("returncode"),
        }
        return result
    try:
        metadata = json.loads(command.get("output", "") or "{}")
    except json.JSONDecodeError:
        result["metadata_probe"] = "invalid_ffprobe_output"
        return result

    fmt = metadata.get("format", {})
    streams = metadata.get("streams", [])
    result["metadata_probe"] = {
        "status": "success",
        "container": fmt.get("format_name"),
        "duration_seconds": fmt.get("duration"),
        "streams": [
            {
                "type": item.get("codec_type"),
                "codec": item.get("codec_name"),
                "width": item.get("width"),
                "height": item.get("height"),
                "sample_rate": item.get("sample_rate"),
                "channels": item.get("channels"),
            }
            for item in streams if isinstance(item, dict)
        ],
    }
    return result


def inspect_model(path_text: str) -> dict[str, Any]:
    path = Path(path_text).expanduser()
    if path.is_symlink():
        return {"status": "symbolic_link_rejected", "name": path.name}
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_dir():
            return {"status": "not_a_directory", "name": path.name}
        files = {}
        missing = []
        for name in ("config.json", "model.bin", "tokenizer.json"):
            item = resolved / name
            if item.is_symlink():
                return {"status": "symbolic_link_rejected", "name": resolved.name,
                        "file": name}
            if not item.is_file():
                missing.append(name)
            else:
                try:
                    size = item.stat().st_size
                    if size > 0:
                        files[name] = size
                    else:
                        missing.append(name)
                except OSError:
                    missing.append(name)
        return {"status": "ready_for_load" if not missing else "incomplete",
                "name": resolved.name, "files": files, "missing": missing,
                "model_bytes": files.get("model.bin", 0)}
    except FileNotFoundError:
        return {"status": "not_found", "name": path.name}
    except PermissionError:
        return {"status": "permission_denied", "name": path.name}
    except OSError as exc:
        return {"status": "access_error", "name": path.name,
                "detail": type(exc).__name__}



def inspect_compute_backends() -> dict[str, Any]:
    """Query CTranslate2 backend capabilities without loading a model or model cache."""
    if not module_available("ctranslate2"):
        return {"status": "package_unavailable", "backends": {}}
    try:
        ct2 = importlib.import_module("ctranslate2")
    except Exception as exc:
        return {"status": "import_failed", "error_type": type(exc).__name__, "backends": {}}
    backends: dict[str, Any] = {}
    for device in ("cpu", "cuda", "mps"):
        item: dict[str, Any] = {}
        try:
            values = ct2.get_supported_compute_types(device)
            item["compute_types"] = sorted(str(value) for value in values)
            item["status"] = "available" if item["compute_types"] else "no_supported_compute_types"
        except Exception as exc:
            item.update(status="unavailable_or_unsupported", error_type=type(exc).__name__)
        if device in ("cuda", "mps"):
            counter = getattr(ct2, "get_cuda_device_count" if device == "cuda" else "get_mps_device_count", None)
            if not callable(counter):
                item["device_count_status"] = "not_exposed_by_installed_version"
            else:
                try:
                    count = counter()
                    item["device_count"] = count if isinstance(count, int) and count >= 0 else None
                    item["device_count_status"] = "reported" if item["device_count"] is not None else "invalid_result"
                    if item["device_count"] == 0:
                        item["status"] = "no_visible_device"
                except Exception as exc:
                    item["device_count_status"] = "check_failed"
                    item["device_count_error_type"] = type(exc).__name__
        backends[device] = item
    return {"status": "queried", "version": str(getattr(ct2, "__version__", "unknown")),
            "backends": backends, "model_loaded": False, "model_cache_scanned": False}

def build_report(media: str | None = None, model_dir: str | None = None) -> dict[str, Any]:
    commands = {name: shutil.which(name) for name in COMMANDS}
    subprocess_check = run_command(
        [sys.executable, "-c", "print('probe-ok')"], timeout=VERSION_TIMEOUT_SECONDS
    )
    subprocess_status = subprocess_check["status"]

    tool_report: dict[str, Any] = {}
    for name in COMMANDS:
        found = commands[name]
        item: dict[str, Any] = {"available": found is not None}
        if found and name in ("ffmpeg", "ffprobe") and subprocess_status == "success":
            version = run_command([found, "-version"], VERSION_TIMEOUT_SECONDS)
            item["version_check"] = version
        tool_report[name] = item

    ffprobe_path = commands["ffprobe"]
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "purpose": "offline read-only runtime capability check",
        "environment": {
            "os": platform.system(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "logical_cpu_count": os.cpu_count(),
        },
        "python_modules": {name: module_available(name) for name in MODULES},
        "compute_backend_probe": inspect_compute_backends(),
        "commands": tool_report,
        "subprocess_check": subprocess_check,
        "temporary_directory_write_check": check_temp_writing(),
        "model_probe": inspect_model(model_dir) if model_dir else {"status": "not_requested"},
        "media_probe": inspect_media(media, ffprobe_path, subprocess_status) if media else {
            "status": "not_requested"
        },
        "privacy_and_cost": {
            "network_used": False,
            "media_uploaded": False,
            "packages_installed": False,
            "models_downloaded": False,
            "environment_variables_read": False,
            "paid_tools_called": False,
            "user_files_modified": False,
        },
        "not_verified_by_this_probe": [
            "whether the agent can return an output file to the user",
            "whether an unselected model cache contains a compatible model",
            "whether model loading and actual transcription succeed",
            "sustained accelerator inference, memory use or runtime fit",
            "actual transcription accuracy or audio decoding quality",
            "frame extraction, OCR, diarization and sound-event model quality",
            "agent-specific execution time, memory and file-size limits",
        ],
    }
    return report


def main(argv: list[str] | None = None) -> int:
    global COMMAND_OUTPUT_LIMIT_BYTES
    parser = argparse.ArgumentParser(
        description="Inspect local Agensi-agent capabilities without installing, downloading or uploading."
    )
    parser.add_argument("--no-safety-limits", action="store_true", help="Disable the diagnostic command-output cap.")
    parser.add_argument("--max-output-bytes", type=int, default=COMMAND_OUTPUT_LIMIT_BYTES, help="Combined stdout/stderr cap per command; 0 disables it.")
    parser.add_argument(
        "--media", type=str, default=None,
        help="Optional path to a user-selected local media file; ffprobe reads metadata only.",
    )
    parser.add_argument("--model-dir", type=str, default=None,
                        help="Optional exact user-selected CTranslate2 model directory; checks required files only.")
    args = parser.parse_args(argv)
    previous_limit = COMMAND_OUTPUT_LIMIT_BYTES
    try:
        if args.max_output_bytes < 0:
            raise ValueError("Output-size limit must be non-negative; 0 disables it.")
        COMMAND_OUTPUT_LIMIT_BYTES = 0 if args.no_safety_limits else args.max_output_bytes
        report = build_report(args.media, args.model_dir)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:  # Keep the diagnostic report failure explicit and non-destructive.
        print(json.dumps({
            "schema": SCHEMA,
            "status": "probe_failed",
            "error_type": type(exc).__name__,
        }, ensure_ascii=False, indent=2))
        return 2
    finally:
        COMMAND_OUTPUT_LIMIT_BYTES = previous_limit


if __name__ == "__main__":
    raise SystemExit(main())
