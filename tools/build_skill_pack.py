#!/usr/bin/env python3
"""Build and validate the small Agensi ZIP from the exact selected skill files."""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MAX_SCRIPT_BYTES = 20_000
MIN_SCRIPT_HEADROOM_BYTES = 100
MEDIA_PIPELINE_HEADROOM_BYTES = 150
MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
SCRIPT_PATHS = (
    "scripts/subtitle_localize.py",
    "scripts/subtitle_qc.py",
    "scripts/subtitle_glossary.py",
    "scripts/agensi_runtime_probe.py",
    "scripts/media_pipeline.py",
    "scripts/media_analysis.py",
    "scripts/media_event_detect.py",
    "scripts/media_visual_review.py",
    "scripts/subtitle_collision.py",
    "scripts/subtitle_style.py",
    "scripts/subtitle_glossary_store.py",
    "scripts/subtitle_character_store.py",
    "scripts/subtitle_preferences.py",
    "scripts/subtitle_engine_compare.py",
    "scripts/subtitle_coverage_audit.py",
    "scripts/subtitle_delivery.py",
    "scripts/subtitle_project.py",
    "scripts/subtitle_speaker_map.py",
    "scripts/subtitle_visibility_map.py",
    "scripts/subtitle_job_report.py",
    "scripts/subtitle_batch.py",
    "scripts/subtitle_reprocess.py",
    "scripts/media_enhance.py",
    "scripts/media_source_separate.py",
    "scripts/media_diarize.py",
    "scripts/subtitle_edit.py",
    "scripts/transcript_to_subtitle.py",
)
REQUIRED_ROOT_FILES = ("README.md", "MODEL_COMPATIBILITY.md", "LIMITS.md")
SKILL_ROOT = "skills"
FORBIDDEN_SUFFIXES = {".exe", ".dll", ".so", ".dylib", ".pyd", ".whl", ".pyc", ".bin"}


def parse_frontmatter(text: str, file_name: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        raise ValueError(f"{file_name}: SKILL.md must start with YAML frontmatter")
    end = re.search(r"(?m)^---\s*$", text[4:])
    if end is None:
        raise ValueError(f"{file_name}: closing YAML frontmatter delimiter is missing")
    block = text[4:4 + end.start()]
    fields: dict[str, str] = {}
    for key in ("name", "description"):
        match = re.search(rf"(?m)^{key}:\s*(.*?)\s*$", block)
        if match is None or not match.group(1).strip():
            raise ValueError(f"{file_name}: required frontmatter field {key!r} is missing")
        fields[key] = match.group(1).strip().strip("\"'")
    if not fields["name"] or not fields["description"]:
        raise ValueError(f"{file_name}: frontmatter name and description must be non-empty")
    return fields


def selected_files(root: Path = ROOT) -> list[Path]:
    files = [root / name for name in REQUIRED_ROOT_FILES]
    skill_files = sorted((root / SKILL_ROOT).glob("*/SKILL.md"))
    if not skill_files:
        raise ValueError("No skills/*/SKILL.md files were found")
    files.extend(skill_files)
    files.extend(root / name for name in SCRIPT_PATHS)
    for path in files:
        current = root
        for part in path.relative_to(root).parts:
            current = current / part
            if current.is_symlink():
                raise ValueError(f"Package source must not contain symbolic links: {path.relative_to(root)}")
    missing = [str(path.relative_to(root)) for path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required package files are missing: " + ", ".join(missing))
    return files


def validate_sources(root: Path = ROOT) -> dict:
    files = selected_files(root)
    skills = []
    seen_names: set[str] = set()
    for path in files:
        relative = path.relative_to(root).as_posix()
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            raise ValueError(f"Forbidden binary or compiled file in package: {relative}")
        if relative.endswith("/SKILL.md"):
            fields = parse_frontmatter(path.read_text(encoding="utf-8"), relative)
            key = fields["name"].casefold()
            if key in seen_names:
                raise ValueError(f"Duplicate skill name: {fields['name']}")
            seen_names.add(key)
            skills.append({"path": relative, **fields})
    script_sizes = {}
    for relative in SCRIPT_PATHS:
        path = root / relative
        size = path.stat().st_size
        script_sizes[relative] = size
        required_headroom = (MEDIA_PIPELINE_HEADROOM_BYTES
                             if relative == "scripts/media_pipeline.py"
                             else MIN_SCRIPT_HEADROOM_BYTES)
        if size > MAX_SCRIPT_BYTES - required_headroom:
            budget = MAX_SCRIPT_BYTES - required_headroom
            raise ValueError(
                f"{relative} is {size} bytes; project budget is {budget} bytes "
                f"to retain at least {required_headroom} bytes below the {MAX_SCRIPT_BYTES}-byte Agensi guideline"
            )
    if len(skills) < 2:
        raise ValueError("A multi-skill pack requires at least two SKILL.md files")
    return {
        "files": [path.relative_to(root).as_posix() for path in files],
        "skill_count": len(skills),
        "skills": skills,
        "script_sizes": script_sizes,
        "script_headroom_bytes": {name: MAX_SCRIPT_BYTES - size for name, size in script_sizes.items()},
        "file_count": len(files) + 1,
    }



def validate_standalone_scripts(root: Path = ROOT) -> dict:
    """Run each shipped script alone from a clean temporary directory."""
    checks = {}
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONPATH": "",
    }
    for relative in SCRIPT_PATHS:
        source = root / relative
        with tempfile.TemporaryDirectory(prefix="subtitlecraft-standalone-") as temp:
            script = Path(temp) / Path(relative).name
            script.write_bytes(source.read_bytes())
            try:
                result = subprocess.run(
                    [sys.executable, str(script), "--help"],
                    cwd=temp,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=15,
                    shell=False,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise ValueError(f"{relative} did not finish standalone --help within 15 seconds") from exc
            output_size = len(result.stdout) + len(result.stderr)
            if output_size > 256 * 1024:
                raise ValueError(f"{relative} produced excessive output during standalone --help")
            if result.returncode != 0:
                detail = (result.stderr or result.stdout).decode("utf-8", errors="replace")[:500]
                raise ValueError(f"{relative} failed standalone --help (exit {result.returncode}): {detail}")
            checks[relative] = {"exit_code": result.returncode, "output_bytes": output_size}
    return checks


def _manifest(root: Path, files: list[Path]) -> str:
    lines = []
    for path in sorted(files, key=lambda p: p.relative_to(root).as_posix()):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {path.relative_to(root).as_posix()}")
    return "\n".join(lines) + "\n"


def _safe_archive_name(name: str) -> bool:
    if not name or "\x00" in name or "\\" in name or PurePosixPath(name).is_absolute():
        return False
    parts = name.split("/")
    for part in parts:
        if part in ("", ".", "..") or part.startswith("-"):
            return False
        try:
            if len(part.encode("utf-8")) > 255:
                return False
        except UnicodeEncodeError:
            return False
        for char in part:
            category = unicodedata.category(char)
            allowed = category[0] in ("L", "N") or char in " .-_"
            if not allowed or category[0] == "C":
                return False
    return True


def verify_manifest(archive: zipfile.ZipFile) -> int:
    names = archive.namelist()
    if len(names) != len(set(names)) or names.count("MANIFEST.sha256") != 1:
        raise ValueError("ZIP has duplicate entries or no unique SHA-256 manifest")
    try:
        lines = archive.read("MANIFEST.sha256").decode("utf-8").splitlines()
    except (UnicodeDecodeError, KeyError) as exc:
        raise ValueError("ZIP SHA-256 manifest is missing or invalid UTF-8") from exc
    expected = {}
    for line in lines:
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if match is None:
            raise ValueError("ZIP SHA-256 manifest contains an invalid line")
        digest, name = match.groups()
        if not _safe_archive_name(name) or name in expected or name not in names:
            raise ValueError(f"Unsafe or duplicate manifest path: {name}")
        info = archive.getinfo(name)
        if stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK:
            raise ValueError(f"ZIP symlinks are forbidden: {name}")
        expected[name] = digest
    if set(expected) != set(names) - {"MANIFEST.sha256"}:
        raise ValueError("ZIP file list does not match the SHA-256 manifest")
    for name, digest in expected.items():
        if hashlib.sha256(archive.read(name)).hexdigest() != digest:
            raise ValueError(f"SHA-256 verification failed for {name}")
    return len(expected)


def build_archive(output: Path, root: Path = ROOT) -> dict:
    if output.expanduser().is_symlink():
        raise ValueError("Archive output must not be a symbolic link")
    report = validate_sources(root)
    standalone = validate_standalone_scripts(root)
    files = [root / name for name in report["files"]]
    manifest = _manifest(root, files)
    destination = output.expanduser().resolve()
    if destination in (path.resolve() for path in files):
        raise ValueError("Archive output must not overwrite a source package file")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("wb", suffix=".zip.tmp", prefix="subtitlecraft-", dir=destination.parent, delete=False) as handle:
            temporary = Path(handle.name)
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in files:
                name = path.relative_to(root).as_posix()
                info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, path.read_bytes())
            info = zipfile.ZipInfo("MANIFEST.sha256", date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, manifest.encode("utf-8"))
        with zipfile.ZipFile(temporary, "r") as archive:
            bad = archive.testzip()
            names = archive.namelist()
            if bad is not None:
                raise ValueError(f"ZIP CRC check failed for {bad}")
            for name in names:
                if not _safe_archive_name(name):
                    raise ValueError(f"Unsafe archive path: {name}")
            if len(names) != len(files) + 1:
                raise ValueError("ZIP file count does not match the manifest")
            if verify_manifest(archive) != len(files):
                raise ValueError("ZIP SHA-256 manifest count does not match selected files")
        size = temporary.stat().st_size
        if size > MAX_ARCHIVE_BYTES:
            raise ValueError(f"ZIP exceeds Agensi's 50 MB limit: {size} bytes")
        os.replace(temporary, destination)
        temporary = None
        return {**report, "standalone_help_checks": len(standalone), "archive": str(destination), "archive_bytes": size,
                "zip_integrity": "passed", "manifest": "included"}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and validate the Agensi subtitle skill pack.")
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "subtitlecraft-suite.zip")
    args = parser.parse_args(argv)
    try:
        report = build_archive(args.output)
        import json
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
