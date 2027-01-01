from __future__ import annotations
import importlib.util
import shutil
import subprocess
import sys
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
import pytest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module
probe = load("agensi_runtime_probe")
pipeline = load("media_pipeline")
analysis = load("media_analysis")
reprocess = load("subtitle_reprocess")
delivery = load("subtitle_delivery")
enhance = load("media_enhance")
events = load("media_event_detect")
visual = load("media_visual_review")
@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe: pytest.skip("FFmpeg/FFprobe required")
    root = tmp_path_factory.mktemp("subtitlecraft-demuxer")
    selected, private = root / "selected", root / "private"
    selected.mkdir(); private.mkdir()
    segment = private / "unselected.ts"
    subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-c:a", "mp2", "-f", "mpegts", str(segment)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    playlist = selected / "selected.m3u8"
    playlist.write_text("#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n"
                        "#EXTINF:1.0,\n" + segment.as_uri() + "\n#EXT-X-ENDLIST\n", encoding="utf-8")
    mp4 = selected / "ordinary.mp4"
    subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=black:s=96x96:d=1",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-shortest", "-c:v", "mpeg4", "-c:a", "aac", str(mp4)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    subtitle = selected / "captions.srt"
    subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n", encoding="utf-8")
    return SimpleNamespace(root=root, selected=selected, private=private, segment=segment,
                           playlist=playlist, mp4=mp4, subtitle=subtitle, ffmpeg=ffmpeg, ffprobe=ffprobe)
def test_hls_playlist_cannot_read_unselected_local_media(clips, tmp_path):
    hls = clips.playlist
    report = probe.inspect_media(str(hls), clips.ffprobe, "success")
    assert report["metadata_probe"]["status"] != "success"
    with pytest.raises(pipeline.PipelineError): pipeline.probe(hls, clips.ffprobe)
    with pytest.raises(pipeline.PipelineError):
        pipeline.extract(clips.ffmpeg, hls, 0, pipeline.Chunk(1, 0, 1), tmp_path / "bad.wav", 20)
    with pytest.raises(analysis.AnalysisError): analysis.probe_media(hls, clips.ffprobe)
    assert analysis.audio_preflight(clips.ffmpeg, hls,
        analysis.MediaInfo(1, "hls", 0, None, "mp2", None, None, None), 1)["status"] == "failed"
    assert analysis.scene_changes(clips.ffmpeg, hls,
        analysis.MediaInfo(1, "hls", None, 0, None, "unknown", 64, 64), 1, 0.35, 10)["status"] == "failed"
    with pytest.raises(analysis.AnalysisError):
        analysis.extract_frames(clips.ffmpeg, hls,
            analysis.MediaInfo(1, "hls", None, 0, None, "unknown", 64, 64), tmp_path, 0.5, 1, 2)
    with pytest.raises(reprocess.ReprocessError): reprocess.media_duration(hls, clips.ffprobe, 20)
    with pytest.raises(enhance.EnhanceError):
        enhance.run(Namespace(input=str(hls), out=str(tmp_path / "bad.wav"), ffmpeg=clips.ffmpeg,
                              audio_stream=0, noise_reduction=12, noise_floor=-50,
                              track_noise=True, timeout=20))
    with pytest.raises(events.EventError):
        events.extract_audio(hls, tmp_path / "event.wav", clips.ffmpeg, 20, 0)
    with pytest.raises(visual.VisualError):
        visual.ffprobe_duration(hls, clips.ffprobe, 20)
    import sys
    import types
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setitem(sys.modules, "cv2", types.SimpleNamespace())
    try:
        with pytest.raises(visual.VisualError):
            visual.extract_frame(hls, 0.5, clips.ffmpeg, 20)
    finally:
        monkeypatch.undo()
    assert not (tmp_path / "bad.wav").exists()
    mux_out = tmp_path / "bad-media.mkv"
    with pytest.raises(delivery.DeliveryError):
        delivery.media_command(delivery.parser().parse_args(
            ["mux", str(hls), str(clips.subtitle), "--out", str(mux_out), "--timeout", "20"]))
    assert not mux_out.exists()
    subtitle_out = tmp_path / "bad-subtitle.mkv"
    with pytest.raises(delivery.DeliveryError):
        delivery.media_command(delivery.parser().parse_args(
            ["mux", str(clips.mp4), str(hls), "--out", str(subtitle_out), "--timeout", "20"]))
    assert not subtitle_out.exists()
def test_ordinary_mp4_and_text_subtitles_still_work(clips, tmp_path):
    assert probe.inspect_media(str(clips.mp4), clips.ffprobe, "success")["metadata_probe"]["status"] == "success"
    info = pipeline.probe(clips.mp4, clips.ffprobe)
    assert info.audio_index >= 0 and info.duration > 0
    audio = tmp_path / "audio.wav"
    pipeline.extract(clips.ffmpeg, clips.mp4, info.audio_index, pipeline.Chunk(1, 0, info.duration), audio, 30)
    assert audio.is_file() and audio.stat().st_size > 44
    media = analysis.probe_media(clips.mp4, clips.ffprobe)
    assert analysis.audio_preflight(clips.ffmpeg, clips.mp4, media, 1)["status"] == "success"
    assert analysis.scene_changes(clips.ffmpeg, clips.mp4, media, 1, 0.35, 10)["status"] == "success"
    frames = tmp_path / "frames"; frames.mkdir()
    assert analysis.extract_frames(clips.ffmpeg, clips.mp4, media, frames, 0.5, 1, 2)
    assert reprocess.media_duration(clips.mp4, clips.ffprobe, 20) > 0
    cleaned = tmp_path / "cleaned.wav"
    assert enhance.run(Namespace(input=str(clips.mp4), out=str(cleaned), ffmpeg=clips.ffmpeg,
                                 audio_stream=0, noise_reduction=12, noise_floor=-50,
                                 track_noise=True, timeout=30))["status"] == "success"
    muxed = tmp_path / "muxed.mkv"
    delivery.media_command(delivery.parser().parse_args(
        ["mux", str(clips.mp4), str(clips.subtitle), "--out", str(muxed), "--timeout", "30"]))
    assert muxed.is_file() and muxed.stat().st_size > 0


def test_reprocess_range_extraction_rejects_hls_and_burn_preview_controls(clips, tmp_path, monkeypatch):
    pipeline_script = tmp_path / "pipeline.py"
    pipeline_script.write_text("pass\n", encoding="utf-8")
    model_dir, output_dir = tmp_path / "model", tmp_path / "range-output"
    model_dir.mkdir(); output_dir.mkdir()
    monkeypatch.setattr(reprocess, "media_duration", lambda *args, **kwargs: 1.0)
    args = reprocess.parser().parse_args([
        str(clips.playlist), "--start", "0", "--end", "0.8",
        "--pipeline-script", str(pipeline_script),
        "--model-dir", str(model_dir), "--output-dir", str(output_dir),
        "--ffmpeg", clips.ffmpeg, "--ffmpeg-timeout", "20",
    ])
    with pytest.raises(reprocess.ReprocessError, match="failed"):
        reprocess.run(args)
    assert not list(output_dir.iterdir())

    for action in ("burn", "preview"):
        blocked = tmp_path / f"blocked-{action}.mp4"
        bad_args = delivery.parser().parse_args([
            action, str(clips.playlist), str(clips.subtitle),
            "--out", str(blocked), "--timeout", "20",
        ])
        with pytest.raises(delivery.DeliveryError, match="failed"):
            delivery.media_command(bad_args)
        assert not blocked.exists()

    burned = tmp_path / "burned.mp4"
    delivery.media_command(delivery.parser().parse_args([
        "burn", str(clips.mp4), str(clips.subtitle),
        "--out", str(burned), "--timeout", "30",
    ]))
    assert burned.is_file() and burned.stat().st_size > 0

    previewed = tmp_path / "preview.mp4"
    delivery.media_command(delivery.parser().parse_args([
        "preview", str(clips.mp4), str(clips.subtitle),
        "--out", str(previewed), "--seek", "0", "--duration", "0.8", "--timeout", "30",
    ]))
    assert previewed.is_file() and previewed.stat().st_size > 0
