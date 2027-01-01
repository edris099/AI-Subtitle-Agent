from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import agensi_runtime_probe as runtime_probe
from scripts import media_analysis, media_enhance, media_pipeline, subtitle_delivery, subtitle_reprocess


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
                    reason="FFmpeg and FFprobe are required for media security integration tests")
def test_hls_external_segment_is_rejected_and_normal_media_remains_supported(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    outside = tmp_path / "outside"
    selected = tmp_path / "selected"
    outside.mkdir()
    selected.mkdir()
    segment = outside / "segment.ts"
    subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                    "-i", "sine=frequency=1000:duration=1", "-c:a", "mp2", "-f", "mpegts",
                    "-y", str(segment)], check=True, timeout=30)
    playlist = selected / "episode.m3u8"
    playlist.write_text("#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n"
                        "#EXTINF:1.0,\n../outside/segment.ts\n#EXT-X-ENDLIST\n", encoding="utf-8")
    subtitle = tmp_path / "episode.srt"
    subtitle.write_text("1\n00:00:00,000 --> 00:00:00,800\nHello\n", encoding="utf-8")
    probe = runtime_probe.inspect_media(str(playlist), ffprobe, "success")
    assert probe["metadata_probe"].get("status") != "success"
    with pytest.raises(media_pipeline.PipelineError):
        media_pipeline.probe(playlist, ffprobe)
    with pytest.raises(media_analysis.AnalysisError):
        media_analysis.probe_media(playlist, ffprobe)
    with pytest.raises(subtitle_reprocess.ReprocessError):
        subtitle_reprocess.media_duration(playlist, ffprobe, 30)
    blocked_wav = tmp_path / "blocked.wav"
    enhance_args = media_enhance.parser().parse_args([str(playlist), "--out", str(blocked_wav), "--ffmpeg", ffmpeg])
    with pytest.raises(media_enhance.EnhanceError):
        media_enhance.run(enhance_args)
    blocked_mkv = tmp_path / "blocked.mkv"
    assert subtitle_delivery.main(["mux", str(playlist), str(subtitle), "--out", str(blocked_mkv),
                                   "--ffmpeg", ffmpeg]) != 0
    assert not blocked_wav.exists() and not blocked_mkv.exists()
    assert media_pipeline.probe(segment, ffprobe).duration > 0
    assert media_analysis.probe_media(segment, ffprobe).duration > 0
    assert subtitle_reprocess.media_duration(segment, ffprobe, 30) > 0
    normal_wav = tmp_path / "normal.wav"
    normal_args = media_enhance.parser().parse_args([str(segment), "--out", str(normal_wav), "--ffmpeg", ffmpeg])
    assert media_enhance.run(normal_args)["status"] == "success"
    normal_mkv = tmp_path / "normal.mkv"
    assert subtitle_delivery.main(["mux", str(segment), str(subtitle), "--out", str(normal_mkv),
                                   "--ffmpeg", ffmpeg]) == 0
    assert normal_wav.is_file() and normal_mkv.is_file()
