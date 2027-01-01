#!/usr/bin/env python3
"""Local-only Demucs source separation using a user-selected model repository."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any


class SeparationError(ValueError):
    pass


def file_path(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise SeparationError(f"{label} must be a regular file.")
    return path


def model_repository(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise SeparationError("Model repository must not be a symbolic link.")
    try:
        root = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Select an existing local Demucs model repository.") from exc
    if not root.is_dir():
        raise SeparationError("Model repository must be a directory.")
    files = list(root.iterdir())
    if not files:
        raise SeparationError("Selected local model repository is empty.")
    for item in files:
        if item.is_symlink():
            raise SeparationError("Model repository must not contain symbolic links.")
        if item.suffix in {".th", ".yaml"} and not item.is_file():
            raise SeparationError("Model files must be regular files.")
    if not any(item.is_file() and item.suffix in {".th", ".yaml"} for item in files):
        raise SeparationError("No local Demucs .th or .yaml model files were found.")
    return root


def output_directory(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise SeparationError("Refusing to overwrite an existing output directory.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SeparationError("Output parent directory must already exist.") from exc
    if not parent.is_dir():
        raise SeparationError("Output parent must be a directory.")
    return parent / raw.name


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_options(args: argparse.Namespace) -> None:
    if not args.model.strip():
        raise SeparationError("A local Demucs model name is required.")
    if args.jobs < 0 or args.shifts < 0:
        raise SeparationError("Jobs and shifts must be non-negative.")
    if not math.isfinite(args.overlap) or not 0 <= args.overlap < 1:
        raise SeparationError("Overlap must be finite and in [0, 1).")
    if args.segment is not None and args.segment <= 0:
        raise SeparationError("Segment length must be positive.")
    if args.device not in {"auto", "cpu", "cuda"}:
        raise SeparationError("Device must be auto, cpu or cuda.")


def convert(args: argparse.Namespace) -> dict[str, Any]:
    parse_options(args)
    source = file_path(args.input, "Audio input")
    repo = model_repository(args.model_repo)
    destination = output_directory(args.out_dir)

    try:
        api = importlib.import_module("demucs.api")
        torch = importlib.import_module("torch")
    except Exception as exc:
        raise SeparationError("Demucs and its PyTorch dependencies must already be installed.") from exc

    try:
        available = api.list_models(repo)
    except Exception as exc:
        raise SeparationError("Could not inspect the selected local Demucs model repository.") from exc
    names = set((available.get("single") or {}).keys()) | set((available.get("bag") or {}).keys())
    if args.model not in names:
        raise SeparationError("Requested model is not present in the selected local repository; no download was attempted.")

    cuda = bool(torch.cuda.is_available())
    if args.device == "cuda" and not cuda:
        raise SeparationError("CUDA was requested but is not available.")
    device = "cuda" if args.device == "cuda" or (args.device == "auto" and cuda) else "cpu"

    destination.mkdir(parents=False, exist_ok=False)
    created = True
    try:
        separator = api.Separator(
            model=args.model,
            repo=repo,
            device=device,
            shifts=args.shifts,
            overlap=args.overlap,
            split=True,
            segment=args.segment,
            jobs=args.jobs,
            progress=False,
        )
        _, stems = separator.separate_audio_file(source)
        if not isinstance(stems, dict) or not stems:
            raise SeparationError("Demucs returned no source stems.")
        if args.mode == "vocals":
            if "vocals" not in stems:
                raise SeparationError("Selected model has no vocals stem.")
            other = [value for key, value in stems.items() if key != "vocals"]
            if not other:
                raise SeparationError("A non-vocal accompaniment stem is unavailable.")
            accompaniment = other[0]
            for value in other[1:]:
                accompaniment = accompaniment + value
            outputs = {"vocals": stems["vocals"], "accompaniment": accompaniment}
        else:
            outputs = stems

        saved = []
        for name, audio in outputs.items():
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
                raise SeparationError("Demucs returned an unsupported stem name.")
            target = destination / f"{name}.wav"
            if target.exists() or target.is_symlink():
                raise SeparationError("A stem output already exists; refusing overwrite.")
            api.save_audio(audio, str(target), samplerate=separator.samplerate,
                           bits_per_sample=16, clip="rescale")
            if not target.is_file():
                raise SeparationError("Demucs did not create an expected stem file.")
            saved.append({"filename": target.name, "sha256": sha256(target)})

        report = {
            "schema": "subtitlecraft.source-separation-report.v1",
            "status": "success",
            "engine": "Demucs",
            "model": args.model,
            "mode": args.mode,
            "device": device,
            "input": {"filename": source.name, "sha256": sha256(source)},
            "outputs": saved,
            "network_transfer": False,
            "model_download": False,
            "limitations": [
                "The model is loaded only from the explicitly selected local repository; there is no remote-model fallback.",
                "Demucs separates music source stems such as vocals, drums, bass and other; it does not reliably separate anime dialogue from sound effects or identify speakers.",
                "Separation artifacts and speech leakage are possible. Review the stems and retain the original audio.",
                "The selected Demucs checkpoint is a local executable model artifact; use only weights from a trusted source."
            ],
        }
        report_path = destination / "separation-report.json"
        with report_path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        return report
    except Exception:
        if created:
            shutil.rmtree(destination, ignore_errors=True)
        raise


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Separate music stems using a selected local Demucs model.")
    result.add_argument("input", help="Explicit local audio file.")
    result.add_argument("--model-repo", required=True, help="Explicit local Demucs repository containing .th/YAML files.")
    result.add_argument("--model", default="htdemucs", help="Model name/signature already in that repository.")
    result.add_argument("--out-dir", required=True, help="New output directory; it must not already exist.")
    result.add_argument("--mode", choices=("vocals", "all"), default="vocals")
    result.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    result.add_argument("--segment", type=int, help="Optional chunk length in seconds for lower accelerator memory.")
    result.add_argument("--shifts", type=int, default=1)
    result.add_argument("--overlap", type=float, default=0.25)
    result.add_argument("--jobs", type=int, default=0)
    return result


def main(argv: list[str] | None = None) -> int:
    try:
        result = convert(parser().parse_args(argv))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (SeparationError, OSError, RuntimeError, ValueError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
