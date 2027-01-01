#!/usr/bin/env python3
"""Prepare translation batches and safely apply agent translations to SRT/WebVTT."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Union

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_CUES = 100_000
STAMP = r"(?:\d{2,}:)?\d{2}:\d{2}[,.]\d{1,3}"
TIMING = re.compile(r"^\s*(" + STAMP + r")\s+-->\s+(" + STAMP + r")(?:\s+(.*))?$")
PROTECTED_TOKEN = re.compile(
    r"<[^<>]+>|\{\{[^{}]+\}\}|\{[^{}]+\}|\\[Nn]|"
    r"%(?:\d+\$)?[-+#0 ]*(?:\d+(?:\.\d+)?)?[diuoxXfFeEgGcs]|"
    r"\[[A-Z][A-Z0-9_.:-]{0,31}\]"
)


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


@dataclass
class Cue:
    start: float
    end: float
    text: str
    identifier: str = ""
    settings: str = ""


@dataclass
class Document:
    fmt: str
    cues: list[Cue]
    header: list[str]
    blocks: list[Union[Cue, str]]


def seconds(value: str) -> float:
    match = re.fullmatch(r"(?:(\d{2,}):)?(\d{2}):(\d{2})[,.](\d{1,3})", value.strip())
    if not match:
        raise ValueError(f"Invalid timestamp: {value!r}")
    hours, minutes, secs, fraction = match.groups()
    if int(minutes) > 59 or int(secs) > 59:
        raise ValueError(f"Invalid timestamp component: {value!r}")
    result = int(hours or 0) * 3600 + int(minutes) * 60 + int(secs) + int(fraction.ljust(3, "0")) / 1000
    if not math.isfinite(result):
        raise ValueError(f"Timestamp is out of range: {value!r}")
    return result


def stamp(value: float, separator: str) -> str:
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid cue timestamp")
    total = int(round(value * 1000))
    hours, rest = divmod(total, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02}{separator}{millis:03}"


def chunks(text: str) -> list[str]:
    return [part.strip("\n") for part in re.split(r"\n[ \t]*\n+", text.strip()) if part.strip()]


def read_text(path: Path) -> tuple[str, bytes]:
    if path.is_symlink():
        raise ValueError("Input must not be a symbolic link")
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    if MAX_INPUT_BYTES and path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("Input is larger than the 20 MB safety limit")
    raw = path.read_bytes()
    if MAX_INPUT_BYTES and len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Input is larger than the 20 MB safety limit")
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n"), raw
        except UnicodeDecodeError:
            continue
    raise ValueError("Unsupported encoding; use UTF-8 or UTF-16")


def timing(line: str) -> tuple[float, float, str]:
    match = TIMING.match(line)
    if not match:
        raise ValueError(f"Invalid cue timing: {line!r}")
    start, end = seconds(match.group(1)), seconds(match.group(2))
    if end <= start:
        raise ValueError("Cue end must be later than cue start")
    return start, end, (match.group(3) or "").strip()


def parse(path: Path) -> tuple[Document, str]:
    text, raw = read_text(path)
    fmt = path.suffix.lower().lstrip(".")
    if fmt == "srt":
        cues = []
        for number, block in enumerate(chunks(text.lstrip("\ufeff")), 1):
            lines = block.splitlines()
            rows = [i for i, line in enumerate(lines) if TIMING.match(line)]
            if len(rows) != 1:
                raise ValueError(f"SRT block {number} has no unique timing line")
            pos = rows[0]
            start, end, settings = timing(lines[pos])
            identifier = next((line.strip() for line in reversed(lines[:pos]) if line.strip()), "")
            cues.append(Cue(start, end, "\n".join(lines[pos + 1:]).strip(), identifier, settings))
            if MAX_CUES and len(cues) > MAX_CUES:
                raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
        if not cues:
            raise ValueError("No SRT cues found")
        return Document("srt", cues, [], list(cues)), hashlib.sha256(raw).hexdigest()
    if fmt != "vtt":
        raise ValueError("Only .srt and .vtt source files are supported")
    normalized = text.lstrip("\ufeff").rstrip()
    lines = normalized.splitlines()
    if not lines or not re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]) or "-->" in lines[0]:
        raise ValueError("WebVTT file must begin with WEBVTT")
    separator = next((i for i, line in enumerate(lines[1:], 1) if not line.strip()), None)
    if separator is None:
        header, body = [line for line in lines[1:] if line.strip()], ""
    else:
        header, body = [line for line in lines[1:separator] if line.strip()], "\n".join(lines[separator + 1:])
    cues, blocks = [], []
    for number, block in enumerate(chunks(body), 1):
        rows = block.splitlines()
        positions = [i for i, line in enumerate(rows) if TIMING.match(line)]
        first = rows[0].strip()
        metadata = (first in ("STYLE", "REGION", "NOTE") or first.startswith(("NOTE ", "NOTE\t", "REGION ", "REGION\t")))
        if not positions and metadata:
            blocks.append(block)
            continue
        if len(positions) != 1 or positions[0] not in (0, 1):
            raise ValueError(f"WebVTT block {number} is malformed")
        pos = positions[0]
        start, end, settings = timing(rows[pos])
        identifier = rows[0].strip() if pos == 1 else ""
        cue = Cue(start, end, "\n".join(rows[pos + 1:]).strip(), identifier, settings)
        cues.append(cue)
        blocks.append(cue)
        if MAX_CUES and len(cues) > MAX_CUES:
            raise ValueError(f"Subtitle exceeds the {MAX_CUES} cue safety limit")
    if not cues:
        raise ValueError("No WebVTT cues found")
    return Document("vtt", cues, header, blocks), hashlib.sha256(raw).hexdigest()


def serialize(doc: Document) -> str:
    if doc.fmt == "srt":
        out = []
        for i, cue in enumerate(doc.cues, 1):
            out.extend((str(i), f"{stamp(cue.start, ',')} --> {stamp(cue.end, ',')}", cue.text, ""))
        return "\n".join(out).rstrip() + "\n"
    out = ["WEBVTT", *doc.header, ""]
    for item in doc.blocks:
        if isinstance(item, str):
            out.extend((item, ""))
        else:
            if item.identifier:
                out.append(item.identifier)
            line = f"{stamp(item.start, '.')} --> {stamp(item.end, '.')}"
            if item.settings:
                line += " " + item.settings
            out.extend((line, item.text, ""))
    return "\n".join(out).rstrip() + "\n"


def safe_write(source: Path, destination: Path, content: str, force: bool) -> Path:
    if destination.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    src, dst = source.resolve(), destination.expanduser().resolve()
    if src == dst:
        raise ValueError("Output must be a different file from the source")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and not force:
        raise FileExistsError(f"Output exists; choose a new path or use --force: {dst}")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=dst.parent,
                                         prefix=dst.name + ".", suffix=".tmp", delete=False) as handle:
            temporary = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if force:
            os.replace(temporary, dst)
        else:
            try:
                os.link(temporary, dst)
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
            except FileExistsError:
                raise FileExistsError(f"Output already exists: {dst}")
            except OSError:
                fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output_file:
                        with open(temporary, "r", encoding="utf-8") as temp_file:
                            output_file.write(temp_file.read())
                    os.unlink(temporary)
                except Exception:
                    dst.unlink(missing_ok=True)
                    raise
        return dst
    except Exception:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
        raise


def prepare(source: Path, output: Path, batch_size: int, context: int, target: str) -> dict:
    doc, digest = parse(source)
    if any(not cue.text.strip() for cue in doc.cues):
        raise ValueError("Source contains an empty cue; repair it before translation")
    if not 1 <= batch_size <= 100 or not 0 <= context <= 3:
        raise ValueError("batch-size must be 1..100 and context must be 0..3")
    ids = [f"cue-{i:06d}" for i in range(1, len(doc.cues) + 1)]
    batches = []
    for offset in range(0, len(doc.cues), batch_size):
        items = []
        for index in range(offset, min(offset + batch_size, len(doc.cues))):
            cue = doc.cues[index]
            before = [doc.cues[j].text for j in range(max(0, index - context), index)]
            after = [doc.cues[j].text for j in range(index + 1, min(len(doc.cues), index + context + 1))]
            items.append({"id": ids[index], "source_text": cue.text,
                          "context_before": before, "context_after": after})
        batches.append({"batch": len(batches) + 1, "cues": items})
    return {"schema": "subtitlecraft.translation-batches.v1", "source_sha256": digest,
            "source_filename": source.name, "source_format": doc.fmt,
            "target_language": target or None, "cue_count": len(doc.cues),
            "batch_size": batch_size, "batches": batches,
            "agent_instructions": [
                "Translate source_text only; use context_before/context_after only as context.",
                "Return one translation for every cue ID, exactly once, in the same IDs.",
                "Do not edit cue IDs, timestamps, order, speaker labels, placeholders, or markup.",
                "Follow the user's glossary and locale/style guide. Do not invent missing content.",
                "Return JSON with schema subtitlecraft.translations.v1, source_sha256 copied exactly, target_language, and translations [{id, text}]."
            ]}


def apply(source: Path, translations_path: Path, output: Path, force: bool) -> dict:
    doc, digest = parse(source)
    if source.resolve() == translations_path.resolve():
        raise ValueError("Source and translation JSON must be different files")
    raw, _ = read_text(translations_path)
    try:
        payload = json.loads(raw, object_pairs_hook=_unique_json_object)
    except ValueError as exc:
        raise ValueError(f"Translations file is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("schema") != "subtitlecraft.translations.v1":
        raise ValueError("Unexpected translation JSON schema")
    if payload.get("source_sha256") != digest:
        raise ValueError("Source fingerprint mismatch; the source subtitle changed after batch preparation")
    entries = payload.get("translations")
    if not isinstance(entries, list):
        raise ValueError("translations must be a JSON array")
    expected = {f"cue-{i:06d}": i - 1 for i in range(1, len(doc.cues) + 1)}
    found = {}
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or not isinstance(entry.get("text"), str):
            raise ValueError(f"Translation item {index} must contain string id and text fields")
        cue_id, translated = entry["id"], entry["text"]
        if cue_id not in expected:
            raise ValueError(f"Unexpected cue ID: {cue_id}")
        if cue_id in found:
            raise ValueError(f"Duplicate cue ID: {cue_id}")
        if not translated.strip():
            raise ValueError(f"Translation is empty for {cue_id}")
        original = doc.cues[expected[cue_id]].text
        original_tokens = PROTECTED_TOKEN.findall(original)
        translated_tokens = PROTECTED_TOKEN.findall(translated)
        if original_tokens != translated_tokens:
            raise ValueError(
                f"Protected markup or placeholders changed in {cue_id}; "
                "preserve all tags, placeholders, and control tokens in order"
            )
        found[cue_id] = translated.strip()
    missing = sorted(set(expected) - set(found))
    if missing:
        preview = ", ".join(missing[:8])
        raise ValueError(f"Missing {len(missing)} translation(s): {preview}")
    for cue_id, index in expected.items():
        doc.cues[index].text = found[cue_id]
    rendered = serialize(doc)
    if translations_path.resolve() == output.expanduser().resolve():
        raise ValueError("Output must not replace the translation JSON file")
    expected_suffix = ".vtt" if doc.fmt == "vtt" else ".srt"
    if output.suffix.lower() != expected_suffix:
        raise ValueError(f"Output extension must match the source format ({expected_suffix})")
    path = safe_write(source, output, rendered, force)
    return {"status": "written", "output": path.name, "source_sha256": digest,
            "translated_cues": len(found), "target_language": payload.get("target_language"),
            "timings_preserved_from_source": True}



def compare_versions(source_path: Path, version_a_path: Path, version_b_path: Path,
                     label_a: str = "A", label_b: str = "B", time_tolerance: float = 0.0) -> dict:
    if not all(isinstance(x, str) and x.strip() for x in (label_a, label_b)):
        raise ValueError("Labels must be non-empty text")
    if isinstance(time_tolerance, bool) or not isinstance(time_tolerance, (int, float)) or not math.isfinite(time_tolerance) or time_tolerance < 0:
        raise ValueError("Time tolerance must be finite and non-negative")
    paths = [p.expanduser().resolve() for p in (source_path, version_a_path, version_b_path)]
    if len(set(paths)) != 3:
        raise ValueError("Source and translation versions must be different files")
    source, hs = parse(source_path)
    a, ha = parse(version_a_path)
    b, hb = parse(version_b_path)
    total = max(len(source.cues), len(a.cues), len(b.cues))
    counts = {"source": len(source.cues), "a": len(a.cues), "b": len(b.cues),
              "changed": 0, "identical": 0, "missing_a": max(0,len(source.cues)-len(a.cues)),
              "extra_a": max(0,len(a.cues)-len(source.cues)), "missing_b": max(0,len(source.cues)-len(b.cues)),
              "extra_b": max(0,len(b.cues)-len(source.cues)), "retimed_a": 0, "retimed_b": 0, "details_omitted": 0}
    details = []
    preview = lambda c: c.text[:200] + ("…" if len(c.text)>200 else "") if c else None
    for i in range(total):
        s = source.cues[i] if i<len(source.cues) else None
        x = a.cues[i] if i<len(a.cues) else None
        y = b.cues[i] if i<len(b.cues) else None
        changed = x is not None and y is not None and x.text != y.text
        if x is not None and y is not None: counts["changed" if changed else "identical"] += 1
        dx = [round(x.start-s.start,3),round(x.end-s.end,3)] if s and x else None
        dy = [round(y.start-s.start,3),round(y.end-s.end,3)] if s and y else None
        rx = dx is not None and any(abs(v)>time_tolerance for v in dx)
        ry = dy is not None and any(abs(v)>time_tolerance for v in dy)
        counts["retimed_a"] += int(rx); counts["retimed_b"] += int(ry)
        if not (changed or rx or ry or s is None or x is None or y is None): continue
        if len(details)>=1000: counts["details_omitted"] += 1
        else: details.append({"cue":i+1,"source":preview(s),"a":preview(x),"b":preview(y),"changed":changed,"delta_a":dx,"delta_b":dy})
    return {"schema":"subtitlecraft.translation-comparison.v1","alignment":"cue_position",
            "labels":{"a":label_a.strip(),"b":label_b.strip()},"time_tolerance_seconds":float(time_tolerance),
            "source":{"file":source_path.name,"sha256":hs},"version_a":{"file":version_a_path.name,"format":a.fmt,"sha256":ha},
            "version_b":{"file":version_b_path.name,"format":b.fmt,"sha256":hb},"summary":counts,"differences":details,
            "limitations":["Position alignment can drift after insertions/deletions; text comparison is literal, not semantic.",
                           "Timing is compared with source; details cap at 1,000 and previews at 200 characters."]}

def main(argv: list[str] | None = None) -> int:
    global MAX_INPUT_BYTES, MAX_CUES
    parser = argparse.ArgumentParser(description="Create subtitle translation batches and safely apply translations.")
    parser.add_argument("--no-safety-limits", action="store_true", help="Disable local caps.")
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("prepare", help="Export stable-ID translation batches")
    exp.add_argument("source", type=Path)
    exp.add_argument("--out", type=Path, required=True)
    exp.add_argument("--batch-size", type=int, default=40)
    exp.add_argument("--context", type=int, default=1)
    exp.add_argument("--target-language", default="")
    imp = sub.add_parser("apply", help="Apply a complete translation JSON to the unchanged source file")
    imp.add_argument("source", type=Path)
    imp.add_argument("translations", type=Path)
    imp.add_argument("--out", type=Path, required=True)
    imp.add_argument("--force", action="store_true")
    cmp = sub.add_parser("compare", help="Compare translations")
    for name in ("source", "version_a", "version_b"): cmp.add_argument(name, type=Path)
    cmp.add_argument("--out", type=Path, required=True)
    cmp.add_argument("--label-a", default="A")
    cmp.add_argument("--label-b", default="B")
    cmp.add_argument("--time-tolerance", type=float, default=0.0)
    args = parser.parse_args(argv)
    if args.no_safety_limits: MAX_INPUT_BYTES = MAX_CUES = 0
    try:
        if args.command == "compare":
            report = compare_versions(args.source, args.version_a, args.version_b,
                                      args.label_a, args.label_b, args.time_tolerance)
            if args.out.expanduser().resolve() in {p.expanduser().resolve() for p in (args.source,args.version_a,args.version_b)}:
                raise ValueError("Report output must differ from inputs")
            rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            if MAX_INPUT_BYTES and len(rendered.encode("utf-8")) > MAX_INPUT_BYTES: raise ValueError("Report exceeds the 20 MB limit")
            path = safe_write(args.source, args.out, rendered, False)
            print(json.dumps({"status":"written","output":path.name,"summary":report["summary"]},ensure_ascii=False,indent=2))
        elif args.command == "prepare":
            data = prepare(args.source, args.out, args.batch_size, args.context, args.target_language.strip())
            rendered = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
            path = safe_write(args.source, args.out, rendered, False)
            print(json.dumps({"status": "prepared", "output": path.name, "cue_count": data["cue_count"],
                              "batch_count": len(data["batches"]), "source_sha256": data["source_sha256"]},
                             ensure_ascii=False, indent=2))
        else:
            result = apply(args.source, args.translations, args.out, args.force)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
