#!/usr/bin/env python3
"""Local YOLOX anime-character presence review at selected video/cue timestamps."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


class VisualError(ValueError):
    pass


MEDIA_FORMATS = "mov,matroska,avi,mp3,wav,flac,ogg,mpegts,mpeg,asf,flv,mxf,ac3,aac"
LOCAL_PROVIDERS = {"CPUExecutionProvider", "CUDAExecutionProvider", "CoreMLExecutionProvider",
                   "ROCMExecutionProvider", "OpenVINOExecutionProvider", "DmlExecutionProvider",
                   "TensorrtExecutionProvider", "MIGraphXExecutionProvider", "NnapiExecutionProvider",
                   "ACLExecutionProvider", "ArmNNExecutionProvider", "XNNPACKExecutionProvider"}
TIMING = re.compile(
    r"(?P<start>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*"
    r"(?P<end>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
)


def selected_file(value: str, label: str) -> Path:
    raw = Path(value).expanduser()
    if raw.is_symlink():
        raise VisualError(f"{label} must not be a symbolic link.")
    try:
        path = raw.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise VisualError(f"{label} is unavailable.") from exc
    if not path.is_file():
        raise VisualError(f"{label} must be a regular file.")
    return path


def new_directory(value: str) -> Path:
    raw = Path(value).expanduser()
    if raw.exists() or raw.is_symlink():
        raise VisualError("Refusing to overwrite an existing output directory.")
    try:
        parent = raw.parent.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise VisualError("Output parent directory must already exist.") from exc
    if not parent.is_dir() or not raw.name:
        raise VisualError("Invalid output directory.")
    return parent / raw.name


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def parse_timestamp(value: str) -> float:
    h, m, rest = value.replace(",", ".").split(":")
    sec, millis = rest.split(".")
    if int(m) >= 60 or int(sec) >= 60:
        raise VisualError("Invalid subtitle time.")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(millis.ljust(3, "0")) / 1000


def parse_subtitle_midpoints(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() not in {".srt", ".vtt"}:
        raise VisualError("Visual review supports SRT and WebVTT cue timing.")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise VisualError("Selected subtitle file must be readable UTF-8.") from exc
    blocks = re.split(r"\r?\n[ \t]*\r?\n", text.strip())
    cues = []
    for block in blocks:
        lines = block.splitlines()
        match_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if match_index is None:
            continue
        match = TIMING.search(lines[match_index])
        if not match:
            raise VisualError("Subtitle contains an unsupported cue timestamp.")
        start, end = parse_timestamp(match.group("start")), parse_timestamp(match.group("end"))
        if end <= start:
            raise VisualError("Subtitle cue end must be after start.")
        ident = next((line.strip() for line in lines[:match_index] if line.strip()), None)
        cues.append({"cue_index": len(cues) + 1, "cue_id": ident,
                     "start": start, "end": end, "midpoint": (start + end) / 2})
    if not cues:
        raise VisualError("No timed subtitle cues were found.")
    return cues


def sample_points(duration: float, *, start: float, end: float, interval: float,
                  max_frames: int, cues: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    if not all(math.isfinite(x) for x in (duration, start, end, interval)):
        raise VisualError("Sampling times must be finite.")
    if duration <= 0 or start < 0 or end <= start or end > duration:
        raise VisualError("Selected sampling interval is outside the video duration.")
    if interval <= 0 or max_frames < 0:
        raise VisualError("Frame interval must be positive and frame cap non-negative.")
    if cues is not None:
        points = [{"timestamp": c["midpoint"], "cue_indices": [c["cue_index"]],
                   "cue_ids": [c["cue_id"]] if c["cue_id"] else []}
                  for c in cues if start <= c["midpoint"] <= end]
    else:
        count = int((end - start) // interval) + 1
        if start + (count - 1) * interval < end: count += 1
        if max_frames and count > max_frames:
            stamps = [start + (end - start) * i / max(1, max_frames - 1) for i in range(max_frames)]
        else:
            stamps = [start + i * interval for i in range(count - 1)]
            stamps.append(end)
        points = [{"timestamp": x, "cue_indices": [], "cue_ids": []} for x in stamps]
    points.sort(key=lambda x: x["timestamp"])
    if max_frames and len(points) > max_frames:
        if max_frames == 1:
            indices = [len(points) // 2]
        else:
            indices = [round(i * (len(points) - 1) / (max_frames - 1))
                       for i in range(max_frames)]
        points = [points[i] for i in sorted(set(indices))]
    return points


def ffprobe_duration(source: Path, ffprobe: str, timeout: float) -> float:
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS, "-show_entries",
            "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(source)]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, shell=False, timeout=timeout or None)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VisualError("FFprobe could not inspect the selected video.") from exc
    if result.returncode or len(result.stdout) > 4096:
        raise VisualError("FFprobe failed or returned excessive metadata.")
    try:
        duration = float(result.stdout.decode("ascii").strip())
    except (ValueError, UnicodeError) as exc:
        raise VisualError("Video duration is invalid.") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise VisualError("Video duration must be finite and positive.")
    return duration


def extract_frame(source: Path, timestamp: float, ffmpeg: str, timeout: float):
    try:
        cv2 = __import__("cv2")
        np = __import__("numpy")
    except Exception as exc:
        raise VisualError("OpenCV and NumPy must already be installed for local image decoding.") from exc
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "file", "-format_whitelist", MEDIA_FORMATS, "-ss", f"{timestamp:.3f}", "-i", str(source),
            "-frames:v", "1", "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease",
            "-q:v", "3", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"]
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, shell=False, timeout=timeout or None)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VisualError("FFmpeg could not extract the selected frame.") from exc
    if result.returncode or not result.stdout or len(result.stdout) > 12 * 1024 * 1024:
        raise VisualError("FFmpeg frame extraction failed or exceeded its output limit.")
    image = cv2.imdecode(np.frombuffer(result.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None or image.ndim != 3 or image.shape[2] != 3:
        raise VisualError("Extracted frame could not be decoded.")
    return image, cv2, np


def create_session(model: Path, providers: list[str] | None):
    try:
        ort = __import__("onnxruntime")
        np = __import__("numpy")
        cv2 = __import__("cv2")
    except Exception as exc:
        raise VisualError("ONNX Runtime, NumPy and OpenCV must already be installed; no packages were installed.") from exc
    try:
        available = ort.get_available_providers()
        selected = providers or [x for x in available if x in LOCAL_PROVIDERS]
        if not selected or any(x not in LOCAL_PROVIDERS or x not in available for x in selected):
            raise VisualError("Only installed local ONNX Runtime providers are allowed.")
        session = ort.InferenceSession(str(model), providers=selected)
    except Exception as exc:
        raise VisualError("Selected local ONNX model could not be loaded.") from exc
    inputs = session.get_inputs()
    if len(inputs) != 1:
        raise VisualError("Character detector must expose exactly one image input.")
    input_shape = inputs[0].shape
    if len(input_shape) != 4 or input_shape[1] not in (3, "3"):
        raise VisualError("Selected ONNX model has an incompatible image input.")
    return session, inputs[0].name, ort, np, cv2


def letterbox(image, height: int, width: int, cv2, np):
    ratio = min(height / image.shape[0], width / image.shape[1])
    resized = cv2.resize(image, (int(image.shape[1] * ratio), int(image.shape[0] * ratio)),
                         interpolation=cv2.INTER_LINEAR)
    canvas = np.full((height, width, 3), 114, dtype=np.uint8)
    canvas[:resized.shape[0], :resized.shape[1]] = resized
    blob = np.ascontiguousarray(canvas.transpose(2, 0, 1)[None, ...], dtype=np.float32)
    return blob, ratio


def nms(boxes, scores, threshold: float, np):
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        current = int(order[0])
        keep.append(current)
        if order.size == 1:
            break
        rest = order[1:]
        x1 = np.maximum(boxes[current, 0], boxes[rest, 0])
        y1 = np.maximum(boxes[current, 1], boxes[rest, 1])
        x2 = np.minimum(boxes[current, 2], boxes[rest, 2])
        y2 = np.minimum(boxes[current, 3], boxes[rest, 3])
        inter = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
        area_a = np.maximum(0, boxes[current, 2] - boxes[current, 0]) * np.maximum(
            0, boxes[current, 3] - boxes[current, 1])
        area_b = np.maximum(0, boxes[rest, 2] - boxes[rest, 0]) * np.maximum(
            0, boxes[rest, 3] - boxes[rest, 1])
        overlap = inter / np.maximum(1e-8, area_a + area_b - inter)
        order = rest[overlap <= threshold]
    return keep


def decode_yolox(raw, ratio: float, original_shape, score_threshold: float,
                 nms_threshold: float, np):
    output = np.asarray(raw)
    if output.ndim == 3 and output.shape[0] == 1:
        output = output[0]
    if output.ndim != 2 or output.shape[1] != 6:
        raise VisualError("Model output must be YOLOX-s with one generic character class.")
    count = output.shape[0]
    strides = [8, 16, 32]
    grid_data = []
    for stride in strides:
        height, width = 640 // stride, 640 // stride
        yy, xx = np.meshgrid(np.arange(height), np.arange(width), indexing="ij")
        grid_data.append(np.stack((xx, yy), axis=-1).reshape(-1, 2))
    grids = np.concatenate(grid_data, axis=0)
    if len(grids) != count:
        raise VisualError("Model output size does not match the documented 640x640 YOLOX-s layout.")
    decoded = output.astype(np.float32, copy=True)
    strides_array = np.repeat(np.asarray(strides, dtype=np.float32),
                              [80 * 80, 40 * 40, 20 * 20])
    decoded[:, :2] = (decoded[:, :2] + grids) * strides_array[:, None]
    decoded[:, 2:4] = np.exp(np.clip(decoded[:, 2:4], -20, 20)) * strides_array[:, None]
    center, size = decoded[:, :2], decoded[:, 2:4]
    boxes = np.column_stack((center[:, 0] - size[:, 0] / 2,
                             center[:, 1] - size[:, 1] / 2,
                             center[:, 0] + size[:, 0] / 2,
                             center[:, 1] + size[:, 1] / 2)) / ratio
    scores = decoded[:, 4] * decoded[:, 5]
    mask = np.isfinite(scores) & (scores >= score_threshold)
    boxes, scores = boxes[mask], scores[mask]
    if not len(boxes):
        return []
    kept = nms(boxes, scores, nms_threshold, np)
    image_height, image_width = original_shape[:2]
    detections = []
    for idx in kept:
        box = boxes[idx]
        box[[0, 2]] = np.clip(box[[0, 2]], 0, image_width)
        box[[1, 3]] = np.clip(box[[1, 3]], 0, image_height)
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        detections.append({"label": "character", "score": float(scores[idx]),
                           "box": [round(float(x), 1) for x in box.tolist()]})
    return detections


def annotate(image, detections, cv2):
    result = image.copy()
    for detection in detections:
        x0, y0, x1, y1 = [int(x) for x in detection["box"]]
        cv2.rectangle(result, (x0, y0), (x1, y1), (0, 128, 255), 3)
        cv2.putText(result, f"character {detection['score']:.2f}",
                    (x0, max(18, y0 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (255, 255, 255), 2)
    return result


def review(args: argparse.Namespace) -> dict[str, Any]:
    if not math.isfinite(args.interval) or args.interval <= 0:
        raise VisualError("Sampling interval must be finite and positive.")
    if args.max_frames < 0 or not math.isfinite(args.max_duration) or args.max_duration < 0:
        raise VisualError("Frame/duration caps must be non-negative; zero disables the cap.")
    if not math.isfinite(args.score_threshold) or not 0 <= args.score_threshold <= 1:
        raise VisualError("Score threshold must be in [0, 1].")
    if not math.isfinite(args.nms_threshold) or not 0 < args.nms_threshold <= 1:
        raise VisualError("NMS threshold must be in (0, 1].")
    if not math.isfinite(args.ffmpeg_timeout) or args.ffmpeg_timeout < 0:
        raise VisualError("FFmpeg timeout must be finite and non-negative.")
    source = selected_file(args.input, "Selected video")
    model = selected_file(args.model, "ONNX character model")
    subtitles = selected_file(args.subtitles, "Selected subtitles") if args.subtitles else None
    output = new_directory(args.out_dir)
    ffmpeg, ffprobe = shutil.which(args.ffmpeg or "ffmpeg"), shutil.which(args.ffprobe or "ffprobe")
    if not ffmpeg or not ffprobe:
        raise VisualError("FFmpeg and FFprobe must already be available; automatic installation is disabled.")
    duration = ffprobe_duration(source, ffprobe, args.ffmpeg_timeout)
    end = duration if not args.max_duration else min(duration, args.start + args.max_duration)
    if subtitles:
        cues = parse_subtitle_midpoints(subtitles)
    else:
        cues = None
    points = sample_points(duration, start=args.start, end=end, interval=args.interval,
                           max_frames=args.max_frames, cues=cues)
    if not points:
        raise VisualError("No frame timestamps fall inside the selected interval.")
    session, input_name, _, np, cv2 = create_session(model, args.providers)
    input_shape = session.get_inputs()[0].shape
    target_height, target_width = 640, 640
    output.mkdir(parents=False, exist_ok=False)
    results = []
    try:
        for index, point in enumerate(points, 1):
            timestamp = float(point["timestamp"])
            frame, _, _ = extract_frame(source, timestamp, ffmpeg, args.ffmpeg_timeout)
            blob, ratio = letterbox(frame, target_height, target_width, cv2, np)
            raw = session.run(None, {input_name: blob})[0]
            detections = decode_yolox(raw, ratio, frame.shape, args.score_threshold,
                                      args.nms_threshold, np)
            filename = f"frame_{index:04d}_{round(timestamp * 1000):012d}.jpg"
            path = output / filename
            if path.exists() or path.is_symlink():
                raise VisualError("Generated frame filename already exists.")
            if not cv2.imwrite(str(path), annotate(frame, detections, cv2)):
                raise VisualError("Could not save reviewed frame.")
            results.append({"frame_ref": f"frame:{filename}@{timestamp:.3f}",
                            "timestamp": round(timestamp, 3),
                            "cue_indices": point["cue_indices"], "cue_ids": point["cue_ids"],
                            "annotated_frame": filename, "detection_count": len(detections),
                            "detections": detections})
        report = {
            "schema": "subtitlecraft.visual-review-report.v1",
            "status": "success",
            "input": {"filename": source.name, "sha256": digest(source)},
            "model": {"filename": model.name, "sha256": digest(model),
                      "task": "generic anime-character presence detection",
                      "input_size": [target_height, target_width],
                      "class": "character"},
            "subtitle_reference": {"filename": subtitles.name, "sha256": digest(subtitles)}
                                 if subtitles else None,
            "video_duration_seconds": round(duration, 3),
            "selected_interval": {"start": args.start, "end": round(end, 3)},
            "sampled_frame_count": len(results),
            "original_cue_count": len(cues) if cues else None,
            "sampling": {"interval_seconds": args.interval, "max_frames": args.max_frames,
                         "cue_midpoints_used": subtitles is not None},
            "frames": results,
            "limitations": [
                "The selected YOLOX-s model detects one generic character class; it does not identify character names, faces, voices or speakers.",
                "A detection is a candidate bounding box, not proof that a character is speaking or visible to a particular speaker.",
                "No detection does not prove a speaker is off-screen; small, occluded or stylized characters may be missed.",
                "Cue-midpoint frame sampling provides visual evidence for human synchronization review; it does not automatically judge lip-sync or cue accuracy.",
                "Only the explicitly selected local ONNX model is used; no model download, network inference or package installation occurs.",
            ],
            "network_transfer": False,
            "model_download": False,
        }
        report_path = output / "visual-review.json"
        with report_path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        return report
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Local anime-character presence and subtitle-frame review.")
    p.add_argument("input")
    p.add_argument("--model", required=True, help="Explicit local character.onnx YOLOX-s model.")
    p.add_argument("--out-dir", required=True, help="New output directory.")
    p.add_argument("--subtitles", help="Optional SRT/VTT; sample cue midpoints for visual review.")
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--max-duration", type=float, default=1800, help="Seconds; 0 selects through video end.")
    p.add_argument("--interval", type=float, default=5)
    p.add_argument("--max-frames", type=int, default=30, help="0 samples every selected subtitle cue or interval.")
    p.add_argument("--score-threshold", type=float, default=0.3)
    p.add_argument("--nms-threshold", type=float, default=0.45)
    p.add_argument("--ffmpeg")
    p.add_argument("--ffprobe")
    p.add_argument("--ffmpeg-timeout", type=float, default=900, help="0 disables the inner timeout.")
    p.add_argument("--providers", nargs="*")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = review(args)
        print(json.dumps({"status": "success", "frames": result["sampled_frame_count"],
                          "output_dir": Path(args.out_dir).name,
                          "subtitle_reference": result["subtitle_reference"]}, ensure_ascii=False))
        return 0
    except (VisualError, OSError, RuntimeError, ValueError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
