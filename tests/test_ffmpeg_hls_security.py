from __future__ import annotations
import importlib.util
import shutil
import subprocess
import sys
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"scripts"

def load(name):
    spec=importlib.util.spec_from_file_location(name,SCRIPTS/f"{name}.py")
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module

probe=load("agensi_runtime_probe")
pipeline=load("media_pipeline")
analysis=load("media_analysis")
reprocess=load("subtitle_reprocess")
delivery=load("subtitle_delivery")
enhance=load("media_enhance")
events=load("media_event_detect")
visual=load("media_visual_review")
diarize=load("media_diarize")
separate=load("media_source_separate")

@pytest.fixture(scope="module")
def media_files(tmp_path_factory):
    ffmpeg,ffprobe=shutil.which("ffmpeg"),shutil.which("ffprobe")
    if not ffmpeg or not ffprobe: pytest.skip("FFmpeg and FFprobe are required")
    root=tmp_path_factory.mktemp("subtitlecraft-hls")
    selected,private=root/"selected",root/"private"
    selected.mkdir(); private.mkdir()
    segment=private/"secret.ts"
    subprocess.run([ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y",
                    "-f","lavfi","-i","sine=frequency=440:duration=1",
                    "-c:a","mp2","-f","mpegts",str(segment)],
                   check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    playlist=selected/"selected.m3u8"
    playlist.write_text("#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n"
                        "#EXTINF:1.0,\n"+segment.as_uri()+"\n#EXT-X-ENDLIST\n",encoding="utf-8")
    mp4=selected/"ordinary.mp4"
    subprocess.run([ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y",
                    "-f","lavfi","-i","color=c=black:s=96x96:d=1",
                    "-f","lavfi","-i","sine=frequency=440:duration=1",
                    "-shortest","-c:v","mpeg4","-c:a","aac",str(mp4)],
                   check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    subtitle=selected/"captions.srt"
    subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n",encoding="utf-8")
    return SimpleNamespace(root=root,selected=selected,private=private,segment=segment,
                           playlist=playlist,mp4=mp4,subtitle=subtitle,ffmpeg=ffmpeg,ffprobe=ffprobe)

def test_hls_cannot_read_unselected_local_segment(media_files,tmp_path):
    hls=media_files.playlist
    report=probe.inspect_media(str(hls),media_files.ffprobe,"success")
    assert report["status"]=="file_accessible"
    assert report["metadata_probe"]["status"]!="success"
    with pytest.raises(events.EventError):
        events.extract_audio(hls,tmp_path/"events.wav",media_files.ffmpeg,20)
    with pytest.raises(diarize.DiarizeError):
        diarize.probe_audio(hls,media_files.ffprobe,20)
    with pytest.raises(separate.SeparationError):
        separate.probe_audio(hls,media_files.ffprobe,20)
    with pytest.raises(separate.SeparationError):
        separate.extract_audio(hls,tmp_path/"separate.wav",2,1,20)
    with pytest.raises(diarize.DiarizeError):
        diarize.extract_audio(hls,tmp_path/"diarize.wav",media_files.ffmpeg,1,20)
    with pytest.raises(visual.VisualError):
        visual.ffprobe_duration(hls,media_files.ffprobe,20)
    with pytest.raises(visual.VisualError):
        visual.extract_frame(hls,0.5,media_files.ffmpeg,20)
    with pytest.raises(pipeline.PipelineError):
        pipeline.probe(hls,media_files.ffprobe)
    with pytest.raises(pipeline.PipelineError):
        pipeline.extract(media_files.ffmpeg,hls,0,pipeline.Chunk(1,0,1),tmp_path/"bad.wav",20)
    with pytest.raises(analysis.AnalysisError):
        analysis.probe_media(hls,media_files.ffprobe)
    assert analysis.audio_preflight(media_files.ffmpeg,hls,
        analysis.MediaInfo(1,"hls",0,None,"mp2",None,None,None),1)["status"]=="failed"
    assert analysis.scene_changes(media_files.ffmpeg,hls,
        analysis.MediaInfo(1,"hls",None,0,None,"unknown",64,64),1,0.35,10)["status"]=="failed"
    with pytest.raises(analysis.AnalysisError):
        analysis.extract_frames(media_files.ffmpeg,hls,
            analysis.MediaInfo(1,"hls",None,0,None,"unknown",64,64),tmp_path,0.5,1,2)
    with pytest.raises(reprocess.ReprocessError):
        reprocess.media_duration(hls,media_files.ffprobe,20)
    with pytest.raises(enhance.EnhanceError):
        enhance.run(Namespace(input=str(hls),out=str(tmp_path/"bad.wav"),ffmpeg=media_files.ffmpeg,
                              audio_stream=0,noise_reduction=12,noise_floor=-50,track_noise=True,timeout=20))
    assert not (tmp_path/"bad.wav").exists()
    bad_media=tmp_path/"bad-media.mkv"
    with pytest.raises(delivery.DeliveryError):
        delivery.media_command(delivery.parser().parse_args(
            ["mux",str(hls),str(media_files.subtitle),"--out",str(bad_media),"--timeout","20"]))
    assert not bad_media.exists()
    bad_sub=tmp_path/"bad-subtitle.mkv"
    with pytest.raises(delivery.DeliveryError):
        delivery.media_command(delivery.parser().parse_args(
            ["mux",str(media_files.mp4),str(hls),"--out",str(bad_sub),"--timeout","20"]))
    assert not bad_sub.exists()

def test_normal_mp4_audio_and_srt_paths_remain_supported(media_files,tmp_path):
    report=probe.inspect_media(str(media_files.mp4),media_files.ffprobe,"success")
    assert report["metadata_probe"]["status"]=="success"
    info=pipeline.probe(media_files.mp4,media_files.ffprobe)
    assert info.audio_index>=0 and info.duration>0
    audio=tmp_path/"audio.wav"
    pipeline.extract(media_files.ffmpeg,media_files.mp4,info.audio_index,
                     pipeline.Chunk(1,0,info.duration),audio,30)
    assert audio.is_file() and audio.stat().st_size>44
    event_audio=tmp_path/"event-audio.wav"
    events.extract_audio(media_files.mp4,event_audio,media_files.ffmpeg,30)
    assert event_audio.is_file() and event_audio.stat().st_size>44
    assert visual.ffprobe_duration(media_files.mp4,media_files.ffprobe,20)>0
    assert diarize.probe_audio(media_files.mp4,media_files.ffprobe,20)>0
    diarized_audio=tmp_path/"diarized-audio.wav"
    diarize.extract_audio(media_files.mp4,diarized_audio,media_files.ffmpeg,1,30)
    assert diarized_audio.is_file() and diarized_audio.stat().st_size>44
    source_duration,source_channels=separate.probe_audio(media_files.mp4,media_files.ffprobe,20)
    assert source_duration>0 and source_channels in (1,2)
    separated_audio=tmp_path/"source-separation.wav"
    separate.extract_audio(media_files.mp4,separated_audio,source_channels,1,20)
    assert separated_audio.is_file() and separated_audio.stat().st_size>44
    metadata=analysis.probe_media(media_files.mp4,media_files.ffprobe)
    assert analysis.audio_preflight(media_files.ffmpeg,media_files.mp4,metadata,1)["status"]=="success"
    assert analysis.scene_changes(media_files.ffmpeg,media_files.mp4,metadata,1,0.35,10)["status"]=="success"
    frames=tmp_path/"frames"; frames.mkdir()
    assert analysis.extract_frames(media_files.ffmpeg,media_files.mp4,metadata,frames,0.5,1,2)
    assert reprocess.media_duration(media_files.mp4,media_files.ffprobe,20)>0
    cleaned=tmp_path/"cleaned.wav"
    result=enhance.run(Namespace(input=str(media_files.mp4),out=str(cleaned),ffmpeg=media_files.ffmpeg,
                                 audio_stream=0,noise_reduction=12,noise_floor=-50,track_noise=True,timeout=30))
    assert result["status"]=="success" and cleaned.stat().st_size>44
    muxed=tmp_path/"muxed.mkv"
    delivery.media_command(delivery.parser().parse_args(
        ["mux",str(media_files.mp4),str(media_files.subtitle),"--out",str(muxed),"--timeout","30"]))
    assert muxed.is_file() and muxed.stat().st_size>0

def test_reprocess_range_extraction_rejects_playlist_after_duration_preflight(media_files, tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    output_dir = tmp_path / "output"
    model_dir.mkdir()
    output_dir.mkdir()
    pipeline_script = SCRIPTS / "media_pipeline.py"
    monkeypatch.setattr(reprocess, "media_duration", lambda *_args, **_kwargs: 1.0)

    def unexpected_pipeline(*_args, **_kwargs):
        raise AssertionError("ASR pipeline must not run for a rejected playlist.")

    monkeypatch.setattr(reprocess, "run_pipeline", unexpected_pipeline)
    args = reprocess.parser().parse_args([
        str(media_files.playlist),
        "--start", "0",
        "--end", "1",
        "--pipeline-script", str(pipeline_script),
        "--model-dir", str(model_dir),
        "--output-dir", str(output_dir),
        "--ffmpeg", media_files.ffmpeg,
        "--ffprobe", media_files.ffprobe,
        "--ffmpeg-timeout", "20",
    ])
    with pytest.raises(reprocess.ReprocessError):
        reprocess.run(args)
    assert list(output_dir.iterdir()) == []


def test_burn_and_preview_reject_hls_media_and_disguised_playlist_subtitles(media_files, tmp_path):
    malicious = tmp_path / "playlist-disguised-as-subtitle.srt"
    malicious.write_text(
        "#EXTM3U\n#EXT-X-KEY:URI=file:///private/secret.key\n",
        encoding="utf-8",
    )

    for action in ("burn", "preview"):
        hls_output = tmp_path / f"{action}-hls.mp4"
        hls_args = [
            action, str(media_files.playlist), str(media_files.subtitle),
            "--out", str(hls_output), "--timeout", "20",
        ]
        if action == "preview":
            hls_args.extend(["--seek", "0", "--duration", "1"])
        with pytest.raises(delivery.DeliveryError):
            delivery.media_command(delivery.parser().parse_args(hls_args))
        assert not hls_output.exists()

        subtitle_output = tmp_path / f"{action}-malicious-subtitle.mp4"
        subtitle_args = [
            action, str(media_files.mp4), str(malicious),
            "--out", str(subtitle_output), "--timeout", "20",
        ]
        if action == "preview":
            subtitle_args.extend(["--seek", "0", "--duration", "1"])
        with pytest.raises(delivery.DeliveryError):
            delivery.media_command(delivery.parser().parse_args(subtitle_args))
        assert not subtitle_output.exists()


def test_normal_mp4_srt_burn_and_preview_paths_remain_supported(media_files, tmp_path):
    for action in ("burn", "preview"):
        output = tmp_path / f"normal-{action}.mp4"
        args = [
            action, str(media_files.mp4), str(media_files.subtitle),
            "--out", str(output), "--timeout", "30",
        ]
        if action == "preview":
            args.extend(["--seek", "0", "--duration", "1"])
        delivery.media_command(delivery.parser().parse_args(args))
        assert output.is_file() and output.stat().st_size > 0
