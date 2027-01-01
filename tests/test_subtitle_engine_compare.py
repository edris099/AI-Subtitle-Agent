import json
from pathlib import Path

import pytest

from scripts import subtitle_engine_compare as ec


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_srt_one_to_one_alignment_reports_text_disagreement(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nI am here.\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,100 --> 00:00:02,100\nI'm here.\n")
    report=ec.compare_files(a,b,"Whisper A","Whisper B")
    assert report["summary"]["aligned_groups"]==1
    assert report["summary"]["text_disagreements"]==1
    assert report["differences"][0]["status"]=="text_disagreement"
    assert report["inputs"]["a"]["sha256"]


def test_split_and_merged_cues_form_one_segmentation_component(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:04,000\nHello there everyone.\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,000 --> 00:00:02,500\nHello there\n\n2\n00:00:02,500 --> 00:00:04,000\neveryone.\n")
    report=ec.compare_files(a,b)
    assert report["summary"]["aligned_groups"]==1
    assert report["summary"]["text_agreements"]==1
    assert report["summary"]["segmentation_differences"]==1
    assert report["differences"][0]["status"]=="segmentation_difference"


def test_unmatched_cues_are_not_called_omissions(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nA only\n")
    b=write(tmp_path/"b.srt","1\n00:00:10,000 --> 00:00:11,000\nB only\n")
    report=ec.compare_files(a,b)
    assert report["summary"]["only_in_a"]==1
    assert report["summary"]["only_in_b"]==1
    assert "not proof" in report["limitations"][3]


def test_time_tolerance_controls_boundary_matching(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:01,200\nSame\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,300 --> 00:00:01,500\nSame\n")
    close=ec.compare_files(a,b,time_tolerance=0.4)
    strict=ec.compare_files(a,b,time_tolerance=0.1)
    assert close["summary"]["aligned_groups"]==1
    assert strict["summary"]["aligned_groups"]==0


def test_webvtt_header_metadata_and_reserved_identifier_are_parsed(tmp_path):
    a=write(tmp_path/"a.vtt","WEBVTT\nLanguage: en\n\nNOTE plain note\n\nNOTE\n00:01.000 --> 00:02.000\nSpeech\n")
    b=write(tmp_path/"b.vtt","WEBVTT\n\n00:01.000 --> 00:02.000\nSpeech\n")
    report=ec.compare_files(a,b)
    assert report["inputs"]["a"]["format"]=="vtt"
    assert report["summary"]["text_agreements"]==1


def test_metadata_provenance_and_performance_deltas_are_reported(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nHi\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,000 --> 00:00:02,000\nHi\n")
    ma=write(tmp_path/"ma.json",json.dumps({"engine":"one","model":"small","elapsed_seconds":12,"peak_memory_mb":500,"cpu_seconds":4,"cpu_percent":80}))
    mb=write(tmp_path/"mb.json",json.dumps({"engine":"two","model":"medium","elapsed_seconds":20,"peak_memory_mb":700,"cpu_seconds":6,"cpu_percent":120}))
    report=ec.compare_files(a,b,metadata_a=ma,metadata_b=mb)
    assert report["reported_metric_deltas"]=={"elapsed_seconds_b_minus_a":8.0,"peak_memory_mb_b_minus_a":200,"cpu_seconds_b_minus_a":2.0,"cpu_percent_b_minus_a":40.0}


def test_interval_filter_limits_the_comparison_to_selected_segment(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nOne\n\n2\n00:00:10,000 --> 00:00:11,000\nTwo\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,000 --> 00:00:02,000\nUno\n\n2\n00:00:10,000 --> 00:00:11,000\nDos\n")
    report=ec.compare_files(a,b,start=9.0,end=12.0)
    assert report["summary"]["cues_a"]==1
    assert report["interval_seconds"]==[9.0,12.0]


def test_cli_writes_report_and_refuses_overwrite(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nA\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,000 --> 00:00:02,000\nB\n")
    out=tmp_path/"report.json"
    assert ec.main([str(a),str(b),"--out",str(out)])==0
    assert json.loads(out.read_text())["summary"]["text_disagreements"]==1
    assert ec.main([str(a),str(b),"--out",str(a)])==2


def test_invalid_metadata_paths_and_time_ranges_are_rejected(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nA\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,000 --> 00:00:02,000\nB\n")
    bad=write(tmp_path/"bad.json",'{"elapsed_seconds":NaN}')
    with pytest.raises(ValueError,match="Invalid numeric"):
        ec.compare_files(a,b,metadata_a=bad)
    with pytest.raises(ValueError,match="Both --start and --end"):
        ec.compare_files(a,b,start=1.0)
    with pytest.raises(ValueError,match="different files"):
        ec.compare_files(a,a)


def test_input_symlink_and_malformed_cues_are_rejected(tmp_path):
    a=write(tmp_path/"a.srt","1\n00:00:01,000 --> 00:00:02,000\nA\n")
    b=write(tmp_path/"b.srt","1\n00:00:01,000 --> 00:00:02,000\nB\n")
    link=tmp_path/"link.srt"
    try:
        link.symlink_to(a)
    except OSError:
        pytest.skip("symlinks unavailable")
    with pytest.raises(ValueError,match="non-symlink"):
        ec.compare_files(link,b)
    malformed=write(tmp_path/"bad.srt","1\n00:00:03,000 --> 00:00:02,000\nBad\n")
    with pytest.raises(ValueError,match="end after its start"):
        ec.compare_files(malformed,b)


def test_cli_no_safety_limits_is_reported_and_restored(tmp_path, monkeypatch):
    a = write(tmp_path / "a.srt", chr(10).join(["1", "00:00:01,000 --> 00:00:02,000", "Hello"]))
    b = write(tmp_path / "b.srt", chr(10).join(["1", "00:00:01,000 --> 00:00:02,000", "Hello"]))
    out = tmp_path / "report.json"
    for name in ("MAX_INPUT_BYTES", "MAX_METADATA_BYTES", "MAX_CUES",
                 "MAX_PAIR_CHECKS", "MAX_DETAILS", "MAX_REPORT_BYTES"):
        monkeypatch.setattr(ec, name, 1)
    assert ec.main(["--no-safety-limits", str(a), str(b), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["safety_limits_disabled"] is True
    for name in ("MAX_INPUT_BYTES", "MAX_METADATA_BYTES", "MAX_CUES",
                 "MAX_PAIR_CHECKS", "MAX_DETAILS", "MAX_REPORT_BYTES"):
        assert getattr(ec, name) == 1


def test_candidate_pair_limit_blocks_dense_alignment(tmp_path):
    a_text="".join(f"{i+1}\n00:00:01,000 --> 00:00:04,000\nA{i}\n\n" for i in range(502))
    b_text="".join(f"{i+1}\n00:00:01,000 --> 00:00:04,000\nB{i}\n\n" for i in range(502))
    a=write(tmp_path/"dense-a.srt",a_text)
    b=write(tmp_path/"dense-b.srt",b_text)
    with pytest.raises(ValueError,match="too dense"):
        ec.compare_files(a,b)

def test_long_previous_cue_does_not_count_future_nonoverlapping_pairs(tmp_path):
    a_text = '1\n00:00:00,000 --> 00:00:10,000\nLong\n\n' + ''.join(
        f'{i+2}\n00:00:02,000 --> 00:00:03,000\nA{i}\n\n' for i in range(501))
    b_text = ''.join(f'{i+1}\n00:00:05,000 --> 00:00:06,000\nB{i}\n\n' for i in range(501))
    a = write(tmp_path/'a.srt', a_text)
    b = write(tmp_path/'b.srt', b_text)
    report = ec.compare_files(a, b)
    assert report['summary']['candidate_pairs_checked'] == 501
    assert report['summary']['aligned_groups'] == 1
    assert report['summary']['only_in_a'] == 501

def test_detailed_report_is_bounded(tmp_path):
    a_text="".join(f"{i+1}\n00:{i//60:02d}:{i%60:02d},000 --> 00:{(i+1)//60:02d}:{(i+1)%60:02d},000\nA{i}\n\n" for i in range(1100))
    b_text=a_text.replace("\nA", "\nB")
    a=write(tmp_path/"a.srt",a_text)
    b=write(tmp_path/"b.srt",b_text)
    report=ec.compare_files(a,b)
    assert len(report["differences"])<=ec.MAX_DETAILS
    assert report["summary"]["details_omitted"]>0



def test_webvtt_comparison_rejects_invalid_signature(tmp_path):
    malformed = write(tmp_path / "bad.vtt",
                      "WEBVTTgarbage\n\n00:00:01.000 --> 00:00:02.000\nSpeech\n")
    with pytest.raises(ValueError, match="WEBVTT"):
        ec.parse_subtitles(malformed, malformed.read_bytes())


def test_no_safety_limits_late_binds_input_byte_limit(tmp_path, monkeypatch):
    large = tmp_path / "large.srt"
    large.write_bytes(b"1\n")
    with large.open("r+b") as handle:
        handle.truncate(20 * 1024 * 1024 + 1)
    monkeypatch.setattr(ec, "MAX_INPUT_BYTES", 0)
    path, raw = ec.input_file(large)
    assert path == large
    assert len(raw) == 20 * 1024 * 1024 + 1
