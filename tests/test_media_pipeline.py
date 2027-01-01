import json
from decimal import Decimal
import subprocess
from pathlib import Path
from types import SimpleNamespace
import pytest
from scripts import media_pipeline as mp


def test_probe_selects_audio_stream_and_restricts_protocol(monkeypatch,tmp_path):
    media=tmp_path/"clip.mp4"; media.write_bytes(b"media")
    payload={"format":{"duration":"12.5","format_name":"mp4"},
             "streams":[{"index":0,"codec_type":"video"},{"index":2,"codec_type":"audio","codec_name":"aac"}]}
    seen={}
    def fake(args,timeout):
        seen["args"]=args
        return subprocess.CompletedProcess(args,0,json.dumps(payload),"")
    monkeypatch.setattr(mp,"command",fake)
    info=mp.probe(media,"ffprobe")
    assert (info.duration,info.audio_index,info.audio_codec)==(12.5,2,"aac")
    assert "-protocol_whitelist" in seen["args"] and "file" in seen["args"]
    assert seen["args"][seen["args"].index("-format_whitelist") + 1] == mp.F


def test_probe_rejects_missing_audio(monkeypatch,tmp_path):
    media=tmp_path/"silent.mp4"; media.write_bytes(b"x")
    payload={"format":{"duration":"3"},"streams":[{"index":0,"codec_type":"video"}]}
    monkeypatch.setattr(mp,"command",lambda *a,**k:subprocess.CompletedProcess([],0,json.dumps(payload),""))
    with pytest.raises(mp.PipelineError,match="Invalid audio"):
        mp.probe(media,"ffprobe")


def test_local_paths_reject_symlinks(tmp_path):
    file=tmp_path/"f"; file.write_text("x")
    link=tmp_path/"link"; link.symlink_to(file)
    with pytest.raises(mp.PipelineError,match="symbolic link"): mp.local_path(str(link),"input")
    with pytest.raises(mp.PipelineError,match="symbolic link"): mp.local_path(str(link),"output",True)


def test_subprocess_is_shell_free_and_uses_configurable_timeout(monkeypatch):
    captured={}
    def fake(args,**kwargs):
        captured.update(kwargs); kwargs["stdout"].write(b"ok")
        return subprocess.CompletedProcess(args,0,None,None)
    monkeypatch.setattr(mp.subprocess,"run",fake)
    assert mp.command(["ffmpeg","-i","file.mp4"],10).stdout=="ok"
    assert captured["shell"] is False and captured["stdin"]==subprocess.DEVNULL
    assert captured["timeout"]==10



def test_zero_subprocess_timeout_disables_inner_timeout(monkeypatch):
    captured={}
    def fake(args,**kwargs):
        captured.update(kwargs)
        return subprocess.CompletedProcess(args,0,None,None)
    monkeypatch.setattr(mp.subprocess,"run",fake)
    mp.command(["ffmpeg","-version"],0)
    assert captured["timeout"] is None


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_subprocess_output_limit_is_enforced_without_pipe_capture(monkeypatch, stream):
    def fake(args, **kwargs):
        kwargs[stream].write(b"too much")
        return subprocess.CompletedProcess(args, 0, None, None)
    monkeypatch.setattr(mp.subprocess, "run", fake)
    with pytest.raises(mp.PipelineError, match="Output too large"):
        mp.command(["tool"], 5, limit=2)


def test_chunking_has_overlap_and_rejects_invalid_values():
    result=mp.chunks_for(610,300,3)
    assert [(x.start,x.end) for x in result]==[(0,300),(297,597),(594,610)]
    assert mp.chunks_for(20,300,3)[0].end==20
    assert len(mp.chunks_for(45,20,0))==3
    assert len(mp.chunks_for(5000,2000,40))==3
    for args in [(float("nan"),300,3),(0,300,3),(60,30,30),(60,20,20)]:
        with pytest.raises(mp.PipelineError): mp.chunks_for(*args)


def test_chunk_count_cap_is_configurable_and_can_be_disabled():
    with pytest.raises(mp.PipelineError,match="Chunk cap reached"):
        mp.chunks_for(120,30,0,2)
    assert len(mp.chunks_for(120,30,0,0))==4


def test_pipeline_parser_exposes_adaptive_defaults_and_unlimited_options():
    defaults=mp.parser().parse_args(["--input","in","--output-dir","out","--model-dir","model"])
    assert defaults.device=="auto" and defaults.cpu_threads==0
    args=mp.parser().parse_args(["--input","in","--output-dir","out","--model-dir","model",
                                 "--max-duration","0","--max-chunks","0"])
    assert args.max_duration==0 and args.max_chunks==0


def test_model_requires_local_assets_before_import(tmp_path,monkeypatch):
    model=tmp_path/"model"; model.mkdir()
    for name in ("config.json","model.bin"): (model/name).write_bytes(b"x")
    monkeypatch.setattr(mp.importlib,"import_module",lambda _:(_ for _ in ()).throw(AssertionError()))
    with pytest.raises(mp.PipelineError,match="tokenizer.json"): mp.load_model(str(model),2)


def test_model_uses_requested_backend_auto_compute_and_offline(tmp_path,monkeypatch):
    model=tmp_path/"model"; model.mkdir()
    for name in ("config.json","model.bin","tokenizer.json"): (model/name).write_bytes(b"x")
    called={}
    class Fake:
        def __init__(self,path,device="auto",compute_type="default",cpu_threads=0,num_workers=1,local_files_only=False):
            called.update(device=device,compute_type=compute_type,cpu_threads=cpu_threads,
                          num_workers=num_workers,local_files_only=local_files_only)
    monkeypatch.setattr(mp.importlib,"import_module",lambda _:SimpleNamespace(WhisperModel=Fake))
    mp.load_model(str(model),3,"cuda")
    assert called=={"device":"cuda","compute_type":"auto","cpu_threads":3,"num_workers":1,"local_files_only":True}


def test_cues_rebase_clamp_and_ignore_invalid():
    chunk=mp.Chunk(2,20,40)
    segments=[SimpleNamespace(start=2,end=4,text=" hi "),SimpleNamespace(start=float("nan"),end=5,text="bad")]
    assert mp.cues_from(segments,chunk,60)==[mp.Cue(22,24,"hi",2)]


def test_word_timestamp_segmentation_preserves_model_times_and_sentence_boundaries():
    chunk=mp.Chunk(2,10,20)
    segment=SimpleNamespace(words=[
        SimpleNamespace(start=0.0,end=0.25,word="This "),
        SimpleNamespace(start=0.25,end=0.45,word="is "),
        SimpleNamespace(start=0.45,end=0.9,word="one."),
        SimpleNamespace(start=1.5,end=1.9,word="Next "),
        SimpleNamespace(start=1.9,end=2.4,word="line."),
    ])
    cues,stats=mp.cues_from_word_timestamps([segment],chunk,60)
    assert cues==[
        mp.Cue(10.0,10.9,"This is one.",2),
        mp.Cue(11.5,12.4,"Next line.",2),
    ]
    assert stats=={"word_timed_segments":1,"segment_level_fallbacks":0}


def test_overlap_core_assigns_each_word_to_one_chunk():
    left=mp.Chunk(1,0,10); right=mp.Chunk(2,8,18)
    left_segment=SimpleNamespace(start=8.2,end=9.4,text="first. second.",words=[
        SimpleNamespace(start=8.2,end=8.6,word="first."),
        SimpleNamespace(start=9.1,end=9.4,word="second."),
    ])
    right_segment=SimpleNamespace(start=0.2,end=1.4,text="first. second.",words=[
        SimpleNamespace(start=0.2,end=0.6,word="first."),
        SimpleNamespace(start=1.1,end=1.4,word="second."),
    ])
    left_cues,_=mp.cues_from_word_timestamps([left_segment],left,18,core=(0,9))
    right_cues,_=mp.cues_from_word_timestamps([right_segment],right,18,core=(9,18))
    assert [cue.text for cue in left_cues+right_cues]==["first.","second."]
    assert [(cue.start,cue.end) for cue in left_cues+right_cues]==[(8.2,8.6),(9.1,9.4)]


def test_overlap_core_assigns_fallback_segment_to_one_chunk():
    left=mp.Chunk(1,0,10); right=mp.Chunk(2,8,18)
    left_segment=SimpleNamespace(start=8.2,end=9.4,text="fallback phrase")
    right_segment=SimpleNamespace(start=0.2,end=1.4,text="fallback phrase")
    left_cues,_=mp.cues_from_word_timestamps([left_segment],left,18,core=(0,9))
    right_cues,_=mp.cues_from_word_timestamps([right_segment],right,18,core=(9,18))
    assert [cue.text for cue in left_cues+right_cues]==["fallback phrase"]


def test_word_timestamp_segmentation_wraps_at_word_boundaries():
    words=[
        mp.TimedWord(0.0,0.2,"A long first phrase "),
        mp.TimedWord(0.2,0.4,"with several words "),
        mp.TimedWord(0.4,0.6,"that should wrap."),
    ]
    cues=mp.segment_word_timestamps(words,1,max_duration=6,max_cpl=40,max_lines=2)
    assert len(cues)==1
    assert cues[0].text.splitlines()==["A long first phrase with several words","that should wrap."]


def test_word_timestamp_falls_back_when_alignment_is_missing():
    chunk=mp.Chunk(1,0,10)
    segment=SimpleNamespace(start=1,end=2,text="Fallback text",words=[
        SimpleNamespace(start=0.0,end=None,word="Fallback ")
    ])
    cues,stats=mp.cues_from_word_timestamps([segment],chunk,10)
    assert cues==[mp.Cue(1,2,"Fallback text",1)]
    assert stats=={"word_timed_segments":0,"segment_level_fallbacks":1}


def test_reconcile_removes_only_matching_overlap():
    chunks=[mp.Chunk(1,0,10),mp.Chunk(2,8,18)]
    cues=[mp.Cue(8.5,9.5,"Hello!",1),mp.Cue(8.55,9.55,"hello",2),mp.Cue(8.6,9.6,"different",2)]
    result,removed=mp.reconcile(cues,chunks)
    assert removed==1 and len(result)==2


def test_render_and_no_overwrite(tmp_path):
    cues=[mp.Cue(1.25,2.5,"Hello",1)]
    assert "00:00:01,250 --> 00:00:02,500" in mp.render(cues,"srt")
    assert "00:00:01.250 --> 00:00:02.500" in mp.render(cues,"vtt")
    target=tmp_path/"out.srt"; mp.write_new(target,mp.render(cues,"srt"))
    with pytest.raises(mp.PipelineError,match="overwrite"): mp.write_new(target,"changed")


def args_for(source,out,model,**extra):
    values=dict(input=str(source),output_dir=str(out),model_dir=str(model),ffprobe="ffprobe",ffmpeg="ffmpeg",
        format="srt",language=None,chunk_seconds=30.0,overlap_seconds=3.0,max_duration=3600,
        ffmpeg_timeout=10.0,cpu_threads=2,beam_size=2)
    values.update(extra); return SimpleNamespace(**values)


def setup_files(tmp_path):
    source=tmp_path/"video.mp4"; source.write_bytes(b"video")
    out=tmp_path/"out"; out.mkdir()
    model=tmp_path/"model"; model.mkdir()
    for name in ("config.json","model.bin","tokenizer.json"): (model/name).write_bytes(b"x")
    return source,out,model


def test_pipeline_accepts_expanded_explicit_quality_and_chunk_settings(tmp_path,monkeypatch):
    source,out,model=setup_files(tmp_path)
    monkeypatch.setattr(mp,"executable",lambda value,name:name)
    monkeypatch.setattr(mp,"probe",lambda *a:mp.Media(15,"mp4",1,"aac"))
    captured={}
    segment=SimpleNamespace(start=1,end=2,text=" a longer test cue")
    def transcribe(*args,**kwargs):
        captured.update(kwargs)
        return ([segment],SimpleNamespace(language="en"))
    monkeypatch.setattr(mp,"load_model",lambda *a:SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(mp,"extract",lambda *a:a[4].write_bytes(b"0"*100))
    args=args_for(source,out,model,chunk_seconds=20,overlap_seconds=10,max_duration=0,
                  beam_size=32,max_cue_duration=60,max_cpl=140,max_lines=5,
                  max_cps=100,max_word_gap=10)
    report=mp.run(args)
    limits=report["processing"]["segmentation_limits"]
    assert captured["beam_size"]==32
    assert report["processing"]["beam_size"]==32
    assert report["processing"]["chunk_seconds"]==20
    assert report["processing"]["overlap_seconds"]==10
    assert limits["max_cue_duration_seconds"]==60
    assert limits["max_characters_per_line"]==140
    assert limits["max_lines"]==5
    assert limits["max_characters_per_second"]==100
    assert limits["max_inter_word_gap_seconds"]==10


def test_pipeline_success_and_partial_failure(tmp_path,monkeypatch):
    source,out,model=setup_files(tmp_path)
    monkeypatch.setattr(mp,"executable",lambda value,name:name)
    monkeypatch.setattr(mp,"probe",lambda *a:mp.Media(61,"mp4",1,"aac"))
    captured={}
    def transcribe(*args,**kwargs):
        captured.update(kwargs)
        return ([SimpleNamespace(start=1,end=2,text=" words")],
                SimpleNamespace(language="en",language_probability=.9))
    engine=SimpleNamespace(transcribe=transcribe)
    monkeypatch.setattr(mp,"load_model",lambda *a:engine)
    count={"n":0}
    def fake_extract(*a):
        count["n"]+=1
        if count["n"]==2: raise mp.PipelineError("chunk failure")
        a[4].write_bytes(b"0"*100)
    monkeypatch.setattr(mp,"extract",fake_extract)
    report=mp.run(args_for(source,out,model))
    assert report["status"]=="partial"
    folder=out/report["output"]["directory_name"]
    assert "directory" not in report["output"]
    assert str(tmp_path) not in json.dumps(report)
    assert (folder/"subtitles.srt").exists() and (folder/"report.json").exists()
    saved=json.loads((folder/"report.json").read_text())
    assert saved["processing"]["network_transfer"] is False
    assert captured["word_timestamps"] is True
    assert saved["output"]["cue_count"] == 2
    assert saved["processing"]["cue_segmentation"]["segment_level_fallbacks"] == 2
    assert all(score["mean"] is None for score in saved["cue_confidence"]["scores"])


def test_chunk_core_windows_partition_full_timeline():
    import random
    rng=random.Random(30122026)
    for _ in range(3000):
        duration=rng.uniform(0.01,21600)
        seconds=rng.uniform(30,1800)
        overlap=rng.uniform(0,min(9,seconds*0.49))
        chunks=mp.chunks_for(duration,seconds,overlap)
        assert chunks[0].start==0
        assert abs(chunks[-1].end-duration)<1e-7
        cores=[]
        for i,chunk in enumerate(chunks):
            lo=(chunks[i-1].end+chunk.start)/2 if i else chunk.start
            hi=(chunk.end+chunks[i+1].start)/2 if i<len(chunks)-1 else duration
            assert lo<=hi
            cores.append((lo,hi))
        assert abs(cores[0][0])<1e-9 and abs(cores[-1][1]-duration)<1e-7
        assert all(abs(cores[i][0]-cores[i-1][1])<1e-7 for i in range(1,len(cores)))


def test_pipeline_segment_only_mode_deduplicates_overlap_by_core_window(tmp_path,monkeypatch):
    source,out,model=setup_files(tmp_path)
    monkeypatch.setattr(mp,"executable",lambda value,name:name)
    monkeypatch.setattr(mp,"probe",lambda *a:mp.Media(35,"wav",0,"pcm_s16le"))
    monkeypatch.setattr(mp,"extract",lambda *a:a[4].write_bytes(b"0"*100))
    calls={"count":0}
    def transcribe(*args,**kwargs):
        calls["count"]+=1
        start=28 if calls["count"]==1 else 1
        return ([SimpleNamespace(start=start,end=start+1,text="same overlap phrase")],SimpleNamespace(language="en"))
    monkeypatch.setattr(mp,"load_model",lambda *a:SimpleNamespace(transcribe=transcribe))
    report=mp.run(args_for(source,out,model,word_timestamps=False))
    folder=out/report["output"]["directory_name"]
    subtitle=(folder/"subtitles.srt").read_text(encoding="utf-8")
    assert report["status"]=="success"
    assert report["processing"]["chunk_count"]==2
    assert report["output"]["cue_count"]==1
    assert subtitle.count("same overlap phrase")==1
    assert report["processing"]["cue_segmentation"]["segment_level_fallbacks"]==2


def test_pipeline_report_scopes_missing_timeout_to_model_inference(tmp_path,monkeypatch):
    source,out,model=setup_files(tmp_path)
    monkeypatch.setattr(mp,"executable",lambda value,name:name)
    monkeypatch.setattr(mp,"probe",lambda *a:mp.Media(20,"mp4",1,"aac"))
    segment=SimpleNamespace(start=1,end=2,text=" words")
    engine=SimpleNamespace(transcribe=lambda *a,**k:([segment],SimpleNamespace(language="en")))
    monkeypatch.setattr(mp,"load_model",lambda *a:engine)
    monkeypatch.setattr(mp,"extract",lambda *a:a[4].write_bytes(b"0"*100))
    report=mp.run(args_for(source,out,model,chunk_seconds=30,overlap_seconds=0))
    folder=out/report["output"]["directory_name"]
    saved=json.loads((folder/"report.json").read_text())
    limitation=saved["limitations"][0]
    assert "ASR timeout is Agent-controlled" in limitation
    assert str(tmp_path) not in json.dumps(saved)

def test_pipeline_all_chunks_failed_never_fabricates_subtitle(tmp_path,monkeypatch):
    source,out,model=setup_files(tmp_path)
    monkeypatch.setattr(mp,"executable",lambda value,name:name)
    monkeypatch.setattr(mp,"probe",lambda *a:mp.Media(20,"mp4",1,"aac"))
    monkeypatch.setattr(mp,"load_model",lambda *a:SimpleNamespace())
    monkeypatch.setattr(mp,"extract",lambda *a:(_ for _ in ()).throw(mp.PipelineError("failed")))
    report=mp.run(args_for(source,out,model))
    folder=out/report["output"]["directory_name"]
    assert report["status"]=="failed" and not (folder/"subtitles.srt").exists()
    assert (folder/"report.json").exists()


def test_word_probabilities_are_preserved_and_aggregated_per_cue():
    chunk=mp.Chunk(1,0,10)
    segment=SimpleNamespace(words=[
        SimpleNamespace(start=0,end=.2,word="Hello ",probability=Decimal("0.9")),
        SimpleNamespace(start=.2,end=.5,word="there.",probability=.7)])
    cues,stats=mp.cues_from_word_timestamps([segment],chunk,10)
    assert cues[0].probabilities==(.9,.7)
    assert sum(cues[0].probabilities)/len(cues[0].probabilities)==pytest.approx(.8)
    assert min(cues[0].probabilities)==pytest.approx(.7)
    assert stats=={"word_timed_segments":1,"segment_level_fallbacks":0}


def test_missing_or_invalid_word_probability_does_not_fake_a_score():
    chunk=mp.Chunk(1,0,10)
    segment=SimpleNamespace(words=[
        SimpleNamespace(start=0,end=.2,word="Hello ",probability=.9),
        SimpleNamespace(start=.2,end=.5,word="there.",probability=float("nan"))])
    cues,stats=mp.cues_from_word_timestamps([segment],chunk,10)
    assert len(cues)==1 and cues[0].text=="Hello there."
    assert cues[0].probabilities==()
    assert stats=={"word_timed_segments":1,"segment_level_fallbacks":0}



@pytest.mark.parametrize("probability", [True, False])
def test_boolean_word_probability_is_not_accepted_as_numeric_confidence(probability):
    chunk=mp.Chunk(1,0,10)
    segment=SimpleNamespace(words=[
        SimpleNamespace(start=0,end=.2,word="Hello",probability=probability)])
    cues,stats=mp.cues_from_word_timestamps([segment],chunk,10)
    assert len(cues)==1 and cues[0].text=="Hello"
    assert cues[0].probabilities==()
    assert stats=={"word_timed_segments":1,"segment_level_fallbacks":0}

def test_pipeline_report_contains_per_cue_uncalibrated_word_probabilities(tmp_path,monkeypatch):
    source,out,model=setup_files(tmp_path)
    monkeypatch.setattr(mp,"executable",lambda value,name:name)
    monkeypatch.setattr(mp,"probe",lambda *a:mp.Media(20,"mp4",1,"aac"))
    segment=SimpleNamespace(start=1,end=2,text=" Hello there.",words=[
        SimpleNamespace(start=1,end=1.4,word=" Hello ",probability=.9),
        SimpleNamespace(start=1.4,end=2,word="there.",probability=.7)])
    def transcribe(*args,**kwargs):
        return ([segment],SimpleNamespace(language="en",language_probability=.9))
    monkeypatch.setattr(mp,"load_model",lambda *a:SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(mp,"extract",lambda *a:a[4].write_bytes(b"0"*100))
    report=mp.run(args_for(source,out,model,chunk_seconds=30,overlap_seconds=0))
    saved=json.loads((out/report["output"]["directory_name"]/"report.json").read_text())
    confidence=saved["cue_confidence"]
    assert confidence["source"]=="Faster-Whisper word.probability"
    assert confidence["calibrated"] is False
    assert confidence["scores"]==[{"cue":1,"mean":.8,"min":.7,"words":2}]


def test_reconcile_finds_duplicate_after_more_than_eight_dense_cues():
    chunks=[mp.Chunk(1,0,20),mp.Chunk(2,8,28)]
    cues=[mp.Cue(8.0,10.0,"Anchor dialogue",1)]
    cues.extend(mp.Cue(8.05+i*0.04,8.07+i*0.04,f"intervening {i}",1) for i in range(10))
    cues.append(mp.Cue(8.5,10.5,"anchor dialogue",2))
    result,removed=mp.reconcile(cues,chunks)
    assert removed==1
    assert sum(mp.normalize(cue.text)=="anchor dialogue" for cue in result)==1
    assert any(cue.chunk==1 and cue.text=="Anchor dialogue" for cue in result)

def test_nan_max_duration_is_rejected_before_processing(tmp_path):
    source, out, model = setup_files(tmp_path)
    with pytest.raises(mp.PipelineError, match="Bad duration limit"):
        mp.run(args_for(source, out, model, max_duration=float("nan")))



def test_subprocess_rejects_embedded_nul_before_execution(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("subprocess must not be invoked for NUL arguments")
    monkeypatch.setattr(mp.subprocess, "run", forbidden)
    with pytest.raises(mp.PipelineError, match="Bad args"):
        mp.command(["tool\x00argument"], 1)


def test_subprocess_error_redacts_absolute_paths(monkeypatch, tmp_path):
    source = tmp_path / "private-video.mp4"
    source.write_bytes(b"video")
    def failing(args, **kwargs):
        kwargs["stderr"].write(f"could not process {source}".encode())
        return subprocess.CompletedProcess(args, 2, None, None)
    monkeypatch.setattr(mp.subprocess, "run", failing)
    with pytest.raises(mp.PipelineError) as error:
        mp.command(["ffmpeg", "-i", str(source)], 1)
    assert str(source) not in str(error.value)
    assert source.name in str(error.value)


def test_subprocess_error_detail_collapses_whitespace(monkeypatch):
    def failing(args, **kwargs):
        kwargs["stderr"].write(b"first line\n\t second   line")
        return subprocess.CompletedProcess(args, 2, None, None)
    monkeypatch.setattr(mp.subprocess, "run", failing)
    with pytest.raises(mp.PipelineError, match="first line second line"):
        mp.command(["tool"], 1)




def test_overlapping_word_timestamps_use_maximum_end_and_gap():
    words = [
        mp.TimedWord(0.0, 1.5, "first "),
        mp.TimedWord(0.5, 0.8, "overlap "),
        mp.TimedWord(1.4, 1.45, "still "),
        mp.TimedWord(2.1, 2.2, "next"),
    ]
    cues = mp.segment_word_timestamps(words, 1, max_gap=0.5)
    assert len(cues) == 2
    assert (cues[0].start, cues[0].end) == (0.0, 1.5)
    assert (cues[1].start, cues[1].end) == (2.1, 2.2)
