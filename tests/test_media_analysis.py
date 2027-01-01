import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import media_analysis as ma  # noqa: E402


def test_probe_extracts_both_stream_types(monkeypatch, tmp_path):
    source = tmp_path / "sample.mp4"
    source.write_bytes(b"video")
    payload = {"format": {"duration": "50.0", "format_name": "mov,mp4"},
               "streams": [{"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080},
                           {"index": 1, "codec_type": "audio", "codec_name": "aac"}]}
    monkeypatch.setattr(ma, "run_command", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, json.dumps(payload), ""))
    result = ma.probe_media(source, "ffprobe")
    assert result.duration == 50 and result.audio_stream == 1 and result.video_stream == 0
    assert result.width == 1920 and result.height == 1080


def test_probe_rejects_bad_duration(monkeypatch, tmp_path):
    source = tmp_path / "sample.mp4"
    source.write_bytes(b"video")
    monkeypatch.setattr(ma, "run_command", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, '{"format":{"duration":"NaN"},"streams":[]}', ""))
    with pytest.raises(ma.AnalysisError):
        ma.probe_media(source, "ffprobe")


def test_input_and_output_reject_symlinks(tmp_path):
    target = tmp_path / "target"
    target.write_text("x")
    link = tmp_path / "link"
    link.symlink_to(target)
    with pytest.raises(ma.AnalysisError, match="symbolic link"):
        ma.selected_file(str(link))
    with pytest.raises(ma.AnalysisError, match="symbolic link"):
        ma.selected_directory(str(link))


def test_runner_is_shell_free_and_timeout_bounded(monkeypatch):
    seen = {}
    def fake(args, **kwargs):
        seen.update(kwargs)
        kwargs["stdout"].write(b"ok")
        return subprocess.CompletedProcess(args, 0, None, None)
    monkeypatch.setattr(ma.subprocess, "run", fake)
    assert ma.run_command(["ffmpeg", "-i", "x"], 30).stdout == "ok"
    assert seen["shell"] is False and seen["stdin"] == subprocess.DEVNULL
    assert seen["timeout"] == 30



def test_runner_enforces_output_limit_without_pipe_capture(monkeypatch):
    def fake(args, **kwargs):
        kwargs["stdout"].write(b"too much")
        return subprocess.CompletedProcess(args, 0, None, None)
    monkeypatch.setattr(ma.subprocess, "run", fake)
    with pytest.raises(ma.AnalysisError, match="safety limit"):
        ma.run_command(["ffmpeg"], 30, output_limit=2)


def test_audio_preflight_parses_volume_and_silence(monkeypatch, tmp_path):
    source = tmp_path / "a.mp4"
    source.write_bytes(b"x")
    media = ma.MediaInfo(20, "mp4", 1, 0, "aac", "h264", 640, 360)
    output = "mean_volume: -21.4 dB\nmax_volume: -0.5 dB\nsilence_start: 4.0\nsilence_end: 5.2 | silence_duration: 1.2\n"
    monkeypatch.setattr(ma, "run_command", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, "", output))
    result = ma.audio_preflight("ffmpeg", source, media, 20)
    assert result["status"] == "success"
    assert result["mean_volume_db"] == "-21.4"
    assert result["silence_regions"][0]["duration_seconds"] == 1.2


def test_audio_preflight_no_audio_is_not_an_error(tmp_path):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"x")
    media = ma.MediaInfo(20, "mp4", None, 0, None, "h264", 640, 360)
    assert ma.audio_preflight("ffmpeg", source, media, 20)["reason"] == "no_audio_stream"


def test_scene_detection_deduplicates_timestamps(monkeypatch, tmp_path):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"x")
    media = ma.MediaInfo(30, "mp4", None, 0, None, "h264", 640, 360)
    monkeypatch.setattr(ma, "run_command", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, "", "pts_time:1.00 pts_time:1.02 pts_time:3.50"))
    result = ma.scene_changes("ffmpeg", source, media, 30, 0.35, 10)
    assert result["timestamps_seconds"] == [1.0, 3.5]


def test_ocr_groups_repeated_text(monkeypatch, tmp_path):
    frames = []
    for i in range(3):
        item = tmp_path / f"frame-{i}.jpg"
        item.write_bytes(b"img")
        frames.append(item)
    monkeypatch.setattr(ma, "run_command", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, "字幕\n", ""))
    result = ma.run_ocr("tesseract", frames, 5, "eng+jpn")
    assert result["status"] == "success"
    assert result["unique_text_candidates"][0]["occurrences"] == 3
    assert result["unique_text_candidates"][0]["last_seen_seconds"] == 10


def test_frame_extraction_is_local_bounded_and_shell_free(monkeypatch, tmp_path):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"x")
    work = tmp_path / "work"
    work.mkdir()
    media = ma.MediaInfo(80, "mp4", None, 0, None, "h264", 640, 360)
    captured = {}
    def fake(args, timeout, output_limit):
        captured["args"] = args
        (work / "frame-000.jpg").write_bytes(b"img")
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(ma, "run_command", fake)
    frames = ma.extract_frames("ffmpeg", source, media, work, 10, 80, 5)
    assert len(frames) == 1
    assert "-protocol_whitelist" in captured["args"] and "file" in captured["args"]
    assert "-frames:v" in captured["args"] and "5" in captured["args"]


def test_full_analysis_creates_report_and_cleans_frames(monkeypatch, tmp_path):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"x")
    out = tmp_path / "out"
    out.mkdir()
    media = ma.MediaInfo(35, "mp4", 1, 0, "aac", "h264", 640, 360)
    monkeypatch.setattr(ma, "executable", lambda name: name)
    monkeypatch.setattr(ma, "probe_media", lambda *a: media)
    monkeypatch.setattr(ma, "audio_preflight", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "scene_changes", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "extract_frames", lambda *a: [])
    monkeypatch.setattr(ma, "run_ocr", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "tesseract_languages", lambda *a: {"eng"})
    args = Namespace(input=str(source), output_dir=str(out), max_duration=30,
                     sample_interval=10, max_frames=30, scene_threshold=.35,
                     max_scenes=500, ocr=True, ocr_languages="eng", keep_frames=False)
    report = ma.analyze(args)
    saved = out / report["output_directory_name"] / "media-analysis.json"
    assert report["status"] == "partial"
    assert report["analysis_window"] == {
        "requested_limit_seconds": 30, "processed_duration_seconds": 30,
        "truncated": True, "status": "partial",
    }
    assert report["analysis"]["ocr"]["assessment_limit_seconds"] == 30
    serialized = saved.read_text()
    assert saved.is_file()
    assert str(tmp_path) not in serialized
    assert "unprocessed tail" in serialized
    assert json.loads(serialized)["privacy"]["media_uploaded"] is False


def test_invalid_sampling_limits_are_rejected(monkeypatch, tmp_path):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"x")
    out = tmp_path / "out"
    out.mkdir()
    args = Namespace(input=str(source), output_dir=str(out), max_duration=1800,
                     sample_interval=0, max_frames=30, scene_threshold=.35,
                     max_scenes=500, ocr=False, ocr_languages="eng", keep_frames=False)
    with pytest.raises(ma.AnalysisError, match="Sample interval and frame count"):
        ma.analyze(args)


def test_tesseract_language_listing_is_read_only(monkeypatch):
    monkeypatch.setattr(ma, "run_command", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, "List of available languages (2):\neng\njpn\n", ""))
    assert ma.tesseract_languages("tesseract") == {"eng", "jpn"}


def test_ocr_missing_language_pack_is_reported_without_download(monkeypatch, tmp_path):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"video")
    out = tmp_path / "out"
    out.mkdir()
    media = ma.MediaInfo(20, "mp4", 1, 0, "aac", "h264", 640, 360)
    monkeypatch.setattr(ma, "executable", lambda name: name)
    monkeypatch.setattr(ma, "probe_media", lambda *a: media)
    monkeypatch.setattr(ma, "audio_preflight", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "scene_changes", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "tesseract_languages", lambda *a: {"eng"})
    monkeypatch.setattr(ma, "extract_frames", lambda *a: (_ for _ in ()).throw(AssertionError("no extraction")))
    args = Namespace(input=str(source), output_dir=str(out), max_duration=1800,
                     sample_interval=10, max_frames=30, scene_threshold=.35,
                     max_scenes=500, ocr=True, ocr_languages="jpn", keep_frames=False)
    result = ma.analyze(args)
    assert result["analysis"]["ocr"]["status"] == "unavailable"
    assert result["analysis"]["ocr"]["missing_languages"] == ["jpn"]


def test_keep_frames_is_explicit_and_records_timestamp(tmp_path, monkeypatch):
    source = tmp_path / "v.mp4"
    source.write_bytes(b"video")
    out = tmp_path / "out"
    out.mkdir()
    media = ma.MediaInfo(20, "mp4", 1, 0, "aac", "h264", 640, 360)
    monkeypatch.setattr(ma, "executable", lambda name: name)
    monkeypatch.setattr(ma, "probe_media", lambda *a: media)
    monkeypatch.setattr(ma, "audio_preflight", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "scene_changes", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "tesseract_languages", lambda *a: {"eng"})
    def add_frame(ffmpeg, source, media, work, interval, duration, max_frames):
        work.mkdir(exist_ok=True)
        frame = work / "frame-000.jpg"
        frame.write_bytes(b"frame")
        return [frame]
    monkeypatch.setattr(ma, "extract_frames", add_frame)
    monkeypatch.setattr(ma, "run_ocr", lambda *a: {"status": "success"})
    args = Namespace(input=str(source), output_dir=str(out), max_duration=1800,
                     sample_interval=10, max_frames=30, scene_threshold=.35,
                     max_scenes=500, ocr=True, ocr_languages="eng", keep_frames=True)
    report = ma.analyze(args)
    entry = report["analysis"]["ocr"]["retained_frames"][0]
    assert entry["timestamp_seconds"] == 0
    assert (out / report["output_directory_name"] / entry["file"]).is_file()


def test_runner_rejects_embedded_nul_before_execution(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("subprocess must not be invoked for NUL arguments")
    monkeypatch.setattr(ma.subprocess, "run", forbidden)
    with pytest.raises(ma.AnalysisError, match="Invalid subprocess arguments"):
        ma.run_command(["tool\x00argument"], 1)


def test_runner_redacts_absolute_paths_from_tool_errors(monkeypatch, tmp_path):
    source = tmp_path / "private-video.mp4"
    source.write_bytes(b"video")
    def failing(args, **kwargs):
        kwargs["stderr"].write(f"failed to read {source}".encode())
        return subprocess.CompletedProcess(args, 2, None, None)
    monkeypatch.setattr(ma.subprocess, "run", failing)
    with pytest.raises(ma.AnalysisError) as error:
        ma.run_command(["ffmpeg", "-i", str(source)], 1)
    assert str(source) not in str(error.value)
    assert source.name in str(error.value)


def test_runner_error_detail_collapses_whitespace(monkeypatch):
    def failing(args, **kwargs):
        kwargs["stderr"].write(b"first line\n\t second   line")
        return subprocess.CompletedProcess(args, 2, None, None)
    monkeypatch.setattr(ma.subprocess, "run", failing)
    with pytest.raises(ma.AnalysisError, match="first line second line"):
        ma.run_command(["tool"], 1)

def test_ocr_sampling_spreads_frames_over_full_window_and_allows_more_than_60(tmp_path, monkeypatch):
    source = tmp_path / "long.mp4"
    source.write_bytes(b"video")
    out = tmp_path / "out"
    out.mkdir()
    media = ma.MediaInfo(1800, "mp4", 1, 0, "aac", "h264", 1280, 720)
    monkeypatch.setattr(ma, "executable", lambda name: name)
    monkeypatch.setattr(ma, "probe_media", lambda *a: media)
    monkeypatch.setattr(ma, "audio_preflight", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "scene_changes", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "tesseract_languages", lambda *a: {"eng"})
    seen = {}
    def fake_extract(ffmpeg, source, media, work, interval, duration, max_frames):
        seen.update(interval=interval, duration=duration, max_frames=max_frames)
        return [work / f"frame-{i:03}.jpg" for i in range(max_frames)]
    def fake_ocr(tesseract, frames, interval, languages):
        seen.update(ocr_interval=interval, frame_count=len(frames))
        return {"status": "success", "sampled_frames": len(frames), "frames_with_ocr_errors": 0}
    monkeypatch.setattr(ma, "extract_frames", fake_extract)
    monkeypatch.setattr(ma, "run_ocr", fake_ocr)
    args = Namespace(input=str(source), output_dir=str(out), max_duration=0,
                     sample_interval=10, max_frames=90, scene_threshold=.35,
                     max_scenes=500, ocr=True, ocr_languages="eng", keep_frames=False)
    report = ma.analyze(args)
    sampling = report["analysis"]["ocr"]["sampling"]
    assert seen == {"interval": 20, "duration": 1800, "max_frames": 90,
                    "ocr_interval": 20, "frame_count": 90}
    assert sampling["strategy"] == "uniform_across_analysis_window"
    assert sampling["sampled_through_seconds"] == 1780
    assert sampling["analysis_window_seconds"] == 1800
    assert report["analysis_window"]["truncated"] is False

def test_analysis_accepts_short_media_and_large_explicit_sampling_settings(tmp_path, monkeypatch):
    source = tmp_path / "short.mp4"
    source.write_bytes(b"video")
    out = tmp_path / "out"
    out.mkdir()
    media = ma.MediaInfo(10, "mp4", 1, 0, "aac", "h264", 1280, 720)
    monkeypatch.setattr(ma, "executable", lambda name: name)
    monkeypatch.setattr(ma, "probe_media", lambda *a: media)
    monkeypatch.setattr(ma, "audio_preflight", lambda *a: {"status": "success"})
    monkeypatch.setattr(ma, "scene_changes", lambda *a: {"status": "success"})
    args = Namespace(input=str(source), output_dir=str(out), max_duration=10,
                     sample_interval=.25, max_frames=2001, scene_threshold=0,
                     max_scenes=3001, ocr=False, ocr_languages="eng", keep_frames=False)
    report = ma.analyze(args)
    assert report["analysis_window"]["processed_duration_seconds"] == 10
    assert report["analysis_window"]["truncated"] is False
    assert report["analysis"]["ocr"]["status"] == "not_requested"



def test_zero_frame_and_scene_caps_are_explicitly_unbounded(tmp_path, monkeypatch):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"selected media")
    work = tmp_path / "frames"
    work.mkdir()
    media = ma.MediaInfo(10, "mp4", 0, 0, "aac", "h264", 1280, 720)
    seen = {}

    def fake_run(args, timeout, output_limit=2_000_000):
        seen["args"] = list(args)
        for index in range(2):
            (work / f"frame-{index:03}.jpg").write_bytes(b"frame")
        return None

    monkeypatch.setattr(ma, "run_command", fake_run)
    frames = ma.extract_frames("ffmpeg", source, media, work, 1.0, 10, 0)
    assert len(frames) == 2
    assert "-frames:v" not in seen["args"]

    monkeypatch.setattr(
        ma, "run_command",
        lambda *args: type("Result", (), {"stderr": "pts_time:1.000\\npts_time:2.000\\n"})(),
    )
    scenes = ma.scene_changes("ffmpeg", source, media, 10, 0.35, 0)
    assert scenes["scene_change_count"] == 2
    assert scenes["timestamps_seconds"] == [1.0, 2.0]
    assert scenes["truncated"] is False


def test_media_analysis_no_safety_limits_disables_and_restores_caps(monkeypatch):
    original = ma.MAX_OUTPUT_BYTES
    seen = {}
    def fake_analyze(args):
        seen["max_output"] = ma.MAX_OUTPUT_BYTES
        seen["max_duration"] = args.max_duration
        seen["max_frames"] = args.max_frames
        seen["max_scenes"] = args.max_scenes
        return {"status": "success"}
    monkeypatch.setattr(ma, "analyze", fake_analyze)
    assert ma.main(["--input", "unused.mp4", "--output-dir", "unused",
                    "--no-safety-limits"]) == 0
    assert seen == {"max_output": 0, "max_duration": 0, "max_frames": 0, "max_scenes": 0}
    assert ma.MAX_OUTPUT_BYTES == original


def test_run_command_adds_demuxer_allowlist_to_ffmpeg(monkeypatch):
    captured = {}
    def fake(args, **kwargs):
        captured["args"] = list(args)
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(ma.subprocess, "run", fake)
    ma.run_command(["ffmpeg", "-nostdin", "-i", "clip.mp4", "-f", "null", "-"], 10)
    args = captured["args"]
    pos = args.index("-format_whitelist")
    assert args[pos + 1] == ma.F
    assert pos < args.index("-i")
