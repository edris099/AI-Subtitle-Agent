#!/usr/bin/env python3
 
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence
F="mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"

class AnalysisError(RuntimeError):
    pass

MAX_OUTPUT_BYTES = 2_000_000

@dataclass(frozen=True)
class MediaInfo:
    duration: float
    container: str
    audio_stream: int | None
    video_stream: int | None
    audio_codec: str | None
    video_codec: str | None
    width: int | None
    height: int | None

def selected_file(value: str) -> Path:
    path = Path(value).expanduser()
    if path.is_symlink():
        raise AnalysisError("Input media must not be a symbolic link.")
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise AnalysisError("Media unavailable.") from exc
    if not resolved.is_file():
        raise AnalysisError("Media must be a file.")
    try:
        with resolved.open("rb") as handle:
            handle.read(1)
    except OSError as exc:
        raise AnalysisError("Media unreadable.") from exc
    return resolved

def selected_directory(value: str) -> Path:
    path = Path(value).expanduser()
    if path.is_symlink():
        raise AnalysisError("Output directory must not be a symbolic link.")
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise AnalysisError("Output directory is unavailable.") from exc
    if not resolved.is_dir():
        raise AnalysisError("Output path must be an existing directory.")
    return resolved

def executable(name: str) -> str | None:
    return shutil.which(name)

def run_command(args: Sequence[str], timeout: float, output_limit: int | None = None) -> subprocess.CompletedProcess[str]:
    if MAX_OUTPUT_BYTES == 0:
        output_limit = 0
    elif output_limit is None:
        output_limit = MAX_OUTPUT_BYTES
    else:
        output_limit = min(output_limit, MAX_OUTPUT_BYTES)
    if not args or any(not isinstance(arg, str) or "\x00" in arg for arg in args):
        raise AnalysisError("Invalid subprocess arguments.")
    if Path(args[0]).name.lower().startswith("ffmpeg") and "-i" in args:
        args = list(args); pos = args.index("-i"); args[pos:pos] = ["-format_whitelist", F]
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            result = subprocess.run(list(args), stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=err, timeout=timeout, shell=False, check=False)
            if output_limit and out.tell() + err.tell() > output_limit:
                raise AnalysisError("Media-tool output safety limit exceeded.")
            out.seek(0); stdout = out.read(output_limit + 1 if output_limit else -1).decode("utf-8", "replace")
            err.seek(0); stderr = err.read(output_limit + 1 if output_limit else -1).decode("utf-8", "replace")
    except FileNotFoundError as exc:
        raise AnalysisError(f"{Path(args[0]).name} was not found.") from exc
    except subprocess.TimeoutExpired as exc:
        raise AnalysisError(f"{Path(args[0]).name} timed out.") from exc
    except OSError as exc:
        raise AnalysisError(f"Could not start {Path(args[0]).name}.") from exc
    if result.returncode:
        detail = re.sub(r"\s+", " ", stderr).strip()[:2500]
        for argument in args:
            candidate = Path(argument)
            if candidate.is_absolute():
                detail = detail.replace(argument, candidate.name or "<local-path>")
        raise AnalysisError(f"{Path(args[0]).name} failed ({result.returncode}): {detail}")
    return subprocess.CompletedProcess(args,result.returncode,stdout,stderr)

def probe_media(path: Path, ffprobe: str) -> MediaInfo:
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file", "-format_whitelist", F, "-show_entries",
            "format=duration,format_name:stream=index,codec_type,codec_name,width,height",
            "-of", "json", str(path)]
    try:
        data = json.loads(run_command(args, 45).stdout)
        duration = float(data["format"]["duration"])
        streams = data["streams"]
        audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("invalid duration")
        return MediaInfo(
            duration=duration,
            container=str(data["format"].get("format_name", "unknown")),
            audio_stream=int(audio["index"]) if audio else None,
            video_stream=int(video["index"]) if video else None,
            audio_codec=str(audio.get("codec_name", "unknown")) if audio else None,
            video_codec=str(video.get("codec_name", "unknown")) if video else None,
            width=int(video["width"]) if video and video.get("width") else None,
            height=int(video["height"]) if video and video.get("height") else None,
        )
    except AnalysisError:
        raise
    except (ValueError, TypeError, KeyError, StopIteration, json.JSONDecodeError) as exc:
        raise AnalysisError("Invalid FFprobe metadata.") from exc

def audio_preflight(ffmpeg: str, source: Path, media: MediaInfo, duration_limit: float) -> dict[str, Any]:
    if media.audio_stream is None:
        return {"status": "unavailable", "reason": "no_audio_stream"}
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "info", "-protocol_whitelist", "file",
            "-i", str(source), "-map", f"0:{media.audio_stream}", "-t", f"{duration_limit:.3f}",
            "-vn", "-sn", "-dn", "-af", "volumedetect,silencedetect=n=-45dB:d=0.5",
            "-f", "null", "-"]
    try:
        output = run_command(args, max(60.0, duration_limit * 2)).stderr
    except AnalysisError as exc:
        return {"status": "failed", "reason": str(exc)}
    mean_match = re.search(r"mean_volume:\s*(-?inf|-?\d+(?:\.\d+)?)\s*dB", output, re.I)
    max_match = re.search(r"max_volume:\s*(-?inf|-?\d+(?:\.\d+)?)\s*dB", output, re.I)
    silence_starts = [float(x) for x in re.findall(r"silence_start:\s*(\d+(?:\.\d+)?)", output)]
    silence_ends = [float(x) for x in re.findall(r"silence_end:\s*(\d+(?:\.\d+)?)", output)]
    silence_spans = []
    for i, start in enumerate(silence_starts):
        end = silence_ends[i] if i < len(silence_ends) else None
        silence_spans.append({"start_seconds": start, "end_seconds": end,
                              "duration_seconds": round(end - start, 3) if end is not None else None})
    return {
        "status": "success",
        "mean_volume_db": mean_match.group(1) if mean_match else None,
        "max_volume_db": max_match.group(1) if max_match else None,
        "silence_threshold_db": -45,
        "minimum_silence_seconds": 0.5,
        "silence_regions": silence_spans,
        "assessment_limit_seconds": round(min(media.duration, duration_limit), 3),
        "interpretation": "Signal-level preflight only; it does not identify music, speech or sound effects.",
    }

def scene_changes(ffmpeg: str, source: Path, media: MediaInfo,
                  duration_limit: float, threshold: float, max_scenes: int) -> dict[str, Any]:
    if media.video_stream is None:
        return {"status": "unavailable", "reason": "no_video_stream"}
    vf = f"select='gt(scene,{threshold:.3f})',showinfo"
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "info", "-protocol_whitelist", "file",
            "-i", str(source), "-map", f"0:{media.video_stream}", "-t", f"{duration_limit:.3f}",
            "-vf", vf, "-an", "-sn", "-dn", "-f", "null", "-"]
    try:
        output = run_command(args, max(60.0, duration_limit * 2)).stderr
    except AnalysisError as exc:
        return {"status": "failed", "reason": str(exc)}
    values = [float(x) for x in re.findall(r"pts_time:(\d+(?:\.\d+)?)", output)]
    unique = []
    for value in values:
        if not unique or value - unique[-1] > 0.05:
            unique.append(value)
    return {"status": "success", "threshold": threshold,
            "assessment_limit_seconds": round(min(media.duration, duration_limit), 3),
            "scene_change_count": len(unique),
            "timestamps_seconds": [round(x, 3) for x in (unique[:max_scenes] if max_scenes else unique)],
            "truncated": bool(max_scenes and len(unique) > max_scenes),
            "interpretation": "Candidate visual cuts from FFmpeg scene score; not semantic scene understanding."}

def extract_frames(ffmpeg: str, source: Path, media: MediaInfo, work: Path,
                   interval: float, duration_limit: float, max_frames: int) -> list[Path]:
    pattern = work / "frame-%03d.jpg"
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file",
            "-i", str(source), "-map", f"0:{media.video_stream}", "-t", f"{duration_limit:.3f}",
            "-vf", f"fps=1/{interval:.3f},scale=1280:-2",
            "-q:v", "4", "-f", "image2", "-start_number", "0", str(pattern)]
    if max_frames: args[args.index("-q:v"):args.index("-q:v")] = ["-frames:v", str(max_frames)]
    run_command(args, max(60.0, duration_limit * 2), 30_000)
    frames = sorted(work.glob("frame-*.jpg"))
    if max_frames and len(frames) > max_frames:
        raise AnalysisError("Frame limit exceeded.")
    return frames

def tesseract_languages(tesseract: str) -> set[str]:
    result = run_command([tesseract, "--list-langs"], 10, 20_000).stdout
    return {line.strip() for line in result.splitlines()
            if line.strip() and not line.lower().startswith("list of available")}

def run_ocr(tesseract: str, frames: list[Path], interval: float,
            languages: str = "eng") -> dict[str, Any]:
    seen: dict[str, dict[str, Any]] = {}
    failures = 0
    for index, frame in enumerate(frames):
        try:
            text = run_command([tesseract, str(frame), "stdout", "--psm", "11", "-l", languages], 15, 20_000).stdout
        except AnalysisError:
            failures += 1
            continue
        normalized_lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
        if not normalized_lines:
            continue
        value = "\n".join(normalized_lines)[:2000]
        key = value.casefold()
        moment = round(index * interval, 3)
        if key in seen:
            seen[key]["last_seen_seconds"] = moment
            seen[key]["occurrences"] += 1
        else:
            seen[key] = {"text": value, "first_seen_seconds": moment,
                         "last_seen_seconds": moment, "occurrences": 1}
    return {"status": "partial" if failures else "success", "sampled_frames": len(frames),
            "frames_with_ocr_errors": failures, "unique_text_candidates": list(seen.values()),
            "interpretation": "Raw OCR candidates only; an agent must distinguish dialogue subtitles from signs, labels and other on-screen text."}

def write_report(work: Path, report: dict[str, Any]) -> Path:
    target = work / "media-analysis.json"
    try:
        with target.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError as exc:
        raise AnalysisError("Could not write media-analysis.json.") from exc
    return target

def analyze(args: argparse.Namespace) -> dict[str, Any]:
    source = selected_file(args.input)
    output = selected_directory(args.output_dir)
    if not math.isfinite(args.max_duration) or args.max_duration < 0:
        raise AnalysisError("Invalid max duration.")
    if not math.isfinite(args.sample_interval) or args.sample_interval <= 0 or args.max_frames < 0:
        raise AnalysisError("Sample interval and frame count must be positive.")
    if not math.isfinite(args.scene_threshold) or not 0 <= args.scene_threshold <= 1:
        raise AnalysisError("Invalid scene threshold.")
    if args.max_scenes < 0:
        raise AnalysisError("Maximum scene candidates must be positive.")
    ocr_languages = getattr(args, "ocr_languages", "eng")
    if not re.fullmatch(r"[A-Za-z0-9_+-]{2,80}", ocr_languages):
        raise AnalysisError("OCR language list contains unsupported characters.")
    ffprobe, ffmpeg = executable("ffprobe"), executable("ffmpeg")
    if not ffprobe:
        raise AnalysisError("FFprobe unavailable.")
    media = probe_media(source, ffprobe)
    duration_limit = min(media.duration, args.max_duration) if args.max_duration else media.duration
    duration_truncated = bool(args.max_duration and media.duration > args.max_duration + 0.001)
    try:
        work = Path(tempfile.mkdtemp(prefix="anime-subtitle-analysis-", dir=str(output)))
    except OSError as exc:
        raise AnalysisError("Could not create analysis workspace.") from exc
    report: dict[str, Any] = {
        "schema": "anime-subtitle.media-analysis.v1", "status": "success",
        "input": {"filename": source.name, "duration_seconds": round(media.duration, 3),
                  "container": media.container, "audio_stream": media.audio_stream,
                  "audio_codec": media.audio_codec, "video_stream": media.video_stream,
                  "video_codec": media.video_codec, "width": media.width, "height": media.height},
        "analysis_window": {
            "requested_limit_seconds": round(args.max_duration, 3),
            "processed_duration_seconds": round(duration_limit, 3),
            "truncated": duration_truncated,
            "status": "partial" if duration_truncated else "complete",
        },
        "analysis": {},
        "privacy": {"network_used": False, "media_uploaded": False,
                    "packages_installed": False, "models_downloaded": False,
                    "source_modified": False},
        "limitations": ["Audio level/silence statistics do not classify speech, music or effects.",
                        "Scene scores are cut candidates, not story or character recognition.",
                        "OCR text must be reviewed; it may include burned-in dialogue subtitles.",
                        "Speaker diarization, voice-character matching and visual character recognition are not performed by this script."],
    }
    if ffmpeg:
        report["analysis"]["audio_preflight"] = audio_preflight(ffmpeg, source, media, duration_limit)
        report["analysis"]["scene_changes"] = scene_changes(ffmpeg, source, media, duration_limit,
                                                                args.scene_threshold, args.max_scenes)
    else:
        report["analysis"]["audio_preflight"] = {"status": "unavailable", "reason": "ffmpeg_not_found"}
        report["analysis"]["scene_changes"] = {"status": "unavailable", "reason": "ffmpeg_not_found"}
    tesseract = executable("tesseract") if args.ocr else None
    if not args.ocr:
        report["analysis"]["ocr"] = {"status": "not_requested"}
    elif media.video_stream is None:
        report["analysis"]["ocr"] = {"status": "unavailable", "reason": "no_video_stream"}
    elif not ffmpeg or not tesseract:
        report["analysis"]["ocr"] = {"status": "unavailable", "reason": "ffmpeg_or_tesseract_not_found"}
    else:
        try:
            available_languages = tesseract_languages(tesseract)
            requested_languages = set(ocr_languages.split("+"))
            missing_languages = sorted(requested_languages - available_languages)
            if missing_languages:
                report["analysis"]["ocr"] = {
                    "status": "unavailable", "reason": "requested_ocr_language_data_not_installed",
                    "requested_languages": sorted(requested_languages),
                    "missing_languages": missing_languages,
                    "available_languages": sorted(available_languages),
                }
            else:
                frame_workspace = work / "frames" if args.keep_frames else work
                if args.keep_frames:
                    frame_workspace.mkdir()
                effective_interval = max(args.sample_interval, duration_limit / args.max_frames) if args.max_frames else args.sample_interval
                frames = extract_frames(ffmpeg, source, media, frame_workspace, effective_interval,
                                        duration_limit, args.max_frames)
                report["analysis"]["ocr"] = run_ocr(tesseract, frames, effective_interval, ocr_languages)
                report["analysis"]["ocr"]["sampling"] = {"strategy": "uniform_across_analysis_window", "requested_interval_seconds": args.sample_interval, "effective_interval_seconds": round(effective_interval, 3), "sampled_through_seconds": round(max(0, len(frames) - 1) * effective_interval, 3), "analysis_window_seconds": round(duration_limit, 3)}
                report["analysis"]["ocr"]["languages"] = sorted(requested_languages)
                if args.keep_frames:
                    report["analysis"]["ocr"]["retained_frames"] = [
                        {"file": str(frame.relative_to(work)),
                         "timestamp_seconds": round(i * effective_interval, 3)}
                        for i, frame in enumerate(frames)
                    ]
        except AnalysisError as exc:
            report["analysis"]["ocr"] = {"status": "failed", "reason": str(exc)}
        finally:
            if not args.keep_frames:
                for frame in work.glob("frame-*.jpg"):
                    try:
                        frame.unlink()
                    except OSError:
                        pass
    if args.ocr:
        report["analysis"]["ocr"]["assessment_limit_seconds"] = round(duration_limit, 3)
    stage_statuses = [item.get("status") for item in report["analysis"].values()]
    if duration_truncated:
        report["limitations"].append(
            "Analysis was truncated at the configured duration limit; the unprocessed tail of the media was not inspected."
        )
    if duration_truncated or any(status in ("failed", "partial") for status in stage_statuses):
        report["status"] = "partial"
    if not stage_statuses or all(status in ("unavailable", "not_requested") for status in stage_statuses):
        report["status"] = "partial"
    report["output_directory_name"] = work.name
    report["report_file"] = "media-analysis.json"
    write_report(work, report)
    return report

def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--ocr", action="store_true")
    parser.add_argument("--ocr-languages", default="eng")
    parser.add_argument("--keep-frames", action="store_true")
    parser.add_argument("--sample-interval", type=float, default=10)
    parser.add_argument("--max-frames", type=int, default=30)
    parser.add_argument("--max-duration", type=float, default=1800)
    parser.add_argument("--scene-threshold", type=float, default=0.35)
    parser.add_argument("--max-scenes", type=int, default=500)
    parser.add_argument("--no-safety-limits", action="store_true")
    args = parser.parse_args(argv)
    global MAX_OUTPUT_BYTES
    previous = MAX_OUTPUT_BYTES
    try:
        if args.no_safety_limits: MAX_OUTPUT_BYTES = args.max_duration = args.max_frames = args.max_scenes = 0
        result = analyze(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "success" else 3
    except AnalysisError as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    finally:
        MAX_OUTPUT_BYTES = previous

if __name__ == "__main__":
    raise SystemExit(main())
