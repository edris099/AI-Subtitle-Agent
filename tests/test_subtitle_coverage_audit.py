import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "subtitle_coverage_audit.py"
spec = importlib.util.spec_from_file_location("subtitle_coverage_audit", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def write_reference(path, segments):
    path.write_text(json.dumps({"schema": module.SCHEMA, "language": "ja",
                                "segments": segments}, ensure_ascii=False), encoding="utf-8")


def test_temporal_coverage_flags_only_segments_below_threshold(tmp_path):
    ref = tmp_path / "reference.json"
    target = tmp_path / "target.srt"
    write_reference(ref, [
        {"id":"a","start":0,"end":5,"text":"Hello"},
        {"id":"b","start":10,"end":20,"text":"World"},
    ])
    target.write_text(
        "1\n00:00:00,000 --> 00:00:01,000\nHello\n\n"
        "2\n00:00:10,000 --> 00:00:20,000\nWorld\n", encoding="utf-8")
    language, source = module.read_reference(ref, 0, 0)
    cues = module.read_subtitles(target, 0, 0)
    result = module.audit(source, cues, 0.5)
    assert language == "ja"
    assert result["possible_omission_count"] == 1
    assert result["segments"][0]["possible_omission"] is True
    assert result["segments"][1]["coverage_ratio"] == 1.0



def test_webvtt_short_timestamps_are_accepted(tmp_path):
    target = tmp_path / "short.vtt"
    target.write_text(
        "WEBVTT\n\n00:01.000 --> 00:02.000\nHello\n", encoding="utf-8"
    )
    cues = module.read_subtitles(target, 0, 0)
    assert cues == [{"index": 1, "start": 1.0, "end": 2.0, "text": "Hello"}]


def test_overlapping_target_cues_are_counted_once(tmp_path):
    ref = tmp_path / "reference.json"
    write_reference(ref,[{"start":0,"end":10,"text":"Long segment"}])
    _, source = module.read_reference(ref,0,0)
    cues=[{"index":1,"start":0,"end":7,"text":"A"},
          {"index":2,"start":5,"end":10,"text":"B"}]
    result=module.audit(source,cues,0.5)
    assert result["segments"][0]["covered_seconds"] == 10
    assert result["possible_omission_count"] == 0


def test_pair_budget_blocks_dense_reference_cue_matrix():
    reference = [{"index": i, "start": 0, "end": 10, "text": "x"} for i in range(3)]
    cues = [{"index": i, "start": 0, "end": 10, "text": "x"} for i in range(4)]
    with pytest.raises(module.CoverageError, match="configured limit"):
        module.audit(reference, cues, 0.5, max_pairs=11)
    report = module.audit(reference, cues, 0.5, max_pairs=0)
    assert report["comparison_count"] == 12


def test_duplicate_reference_json_keys_and_bad_threshold_are_rejected(tmp_path):
    ref=tmp_path/"duplicate.json"
    ref.write_text('{"schema":"subtitlecraft.transcript.v1","schema":"bad","language":"ja","segments":[]}',encoding="utf-8")
    with pytest.raises(module.CoverageError,match="Duplicate"):
        module.read_reference(ref,0,0)
    with pytest.raises(module.CoverageError,match="coverage"):
        module.audit([{"index":1,"start":0,"end":1,"text":"x"}],[],float("nan"))


def test_no_overwrite_for_report(tmp_path):
    output=tmp_path/"report.json"
    output.write_text("keep",encoding="utf-8")
    with pytest.raises(module.CoverageError,match="overwrite"):
        module.new_output(str(output))
    assert output.read_text()=="keep"


def test_run_writes_owner_only_coverage_report_on_posix(tmp_path):
    import os
    if os.name != "posix":
        pytest.skip("POSIX file-mode assertion")
    ref = tmp_path / "reference.json"
    target = tmp_path / "target.srt"
    report = tmp_path / "coverage.json"
    write_reference(ref, [{"start":0,"end":1,"text":"Hello"}])
    target.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n", encoding="utf-8")
    args = module.parser().parse_args(["--reference",str(ref),"--subtitles",str(target),"--out",str(report)])
    module.run(args)
    assert report.stat().st_mode & 0o077 == 0
