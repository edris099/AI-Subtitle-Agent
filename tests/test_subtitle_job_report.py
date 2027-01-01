import importlib.util
import json
from pathlib import Path
import pytest

PATH=Path(__file__).parents[1]/"scripts"/"subtitle_job_report.py"
spec=importlib.util.spec_from_file_location("subtitle_job_report",PATH)
jr=importlib.util.module_from_spec(spec); spec.loader.exec_module(jr)

def write(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False),encoding="utf-8")
    return path

def test_unified_success_report_uses_exact_selected_files(tmp_path):
    stage=write(tmp_path/"pipeline.json",{"status":"success","processing":{"engine":"faster-whisper"}})
    media=tmp_path/"episode.mp4"; media.write_bytes(b"media")
    output=tmp_path/"subtitles.srt"; output.write_text("subtitle",encoding="utf-8")
    args=jr.parser().parse_args(["--stage",f"pipeline={stage}","--input-media",str(media),
                                "--output-file",f"subtitle={output}","--out",str(tmp_path/"final.json")])
    result=jr.run(args)
    assert result["status"]=="success"
    assert result["stages"]["pipeline"]["status"]=="success"
    assert result["outputs"][0]["role"]=="subtitle"
    assert result["input_media"]["sha256"]

def test_partial_and_failed_stages_propagate(tmp_path):
    partial=write(tmp_path/"analysis.json",{"status":"partial","limitations":["truncated"]})
    args=jr.parser().parse_args(["--stage",f"analysis={partial}","--out",str(tmp_path/"report.json")])
    result=jr.run(args)
    assert result["status"]=="partial"
    assert result["limitations"][0]["limitation"]=="truncated"
    failed=write(tmp_path/"qc.json",{"status":"failed"})
    args=jr.parser().parse_args(["--stage",f"qc={failed}","--stage",f"analysis={partial}",
                                 "--out",str(tmp_path/"report2.json")])
    assert jr.run(args)["status"]=="failed"

def test_job_report_rejects_duplicate_names_and_marks_unknown_status_partial(tmp_path):
    first=write(tmp_path/"one.json",{"status":"success"})
    second=write(tmp_path/"two.json",{"status":"success"})
    args=jr.parser().parse_args(["--stage",f"stage={first}","--stage",f"stage={second}",
                                 "--out",str(tmp_path/"report.json")])
    with pytest.raises(jr.ReportError):
        jr.run(args)
    bad=write(tmp_path/"bad.json",{"status":"mystery"})
    args=jr.parser().parse_args(["--stage",f"bad={bad}","--out",str(tmp_path/"report2.json")])
    result=jr.run(args)
    assert result["status"]=="partial"
    assert result["stages"]["bad"]["status"]=="not_reported"
    assert result["stages"]["bad"]["reported_status"]=="mystery"

def test_stage_limits_are_configurable(tmp_path):
    stage=write(tmp_path/"large.json",{"status":"success","data":"x"*200})
    args=jr.parser().parse_args(["--stage",f"stage={stage}","--max-stage-bytes","1",
                                 "--out",str(tmp_path/"report.json")])
    with pytest.raises(jr.ReportError):
        jr.run(args)
    args.max_stage_bytes=0
    assert jr.run(args)["status"]=="success"

def test_job_report_does_not_overwrite(tmp_path):
    stage=write(tmp_path/"stage.json",{"status":"success"})
    out=tmp_path/"report.json"; out.write_text("existing")
    with pytest.raises(jr.ReportError):
        jr.new_output(str(out))


def test_job_report_normalizes_existing_stage_report_formats():
    assert jr.normalize_stage_status({"status":"written"})=="success"
    assert jr.normalize_stage_status({"status":"conflicts_found"})=="partial"
    assert jr.normalize_stage_status({"summary":{"passed":True}})=="success"
    assert jr.normalize_stage_status({"summary":{"passed":False}})=="partial"
    assert jr.normalize_stage_status({"status":"not_requested"})=="partial"
    assert jr.normalize_stage_status({})=="not_reported"


def test_job_report_records_unavailable_or_skipped_stages(tmp_path):
    stage=write(tmp_path/"pipeline.json",{"status":"success"})
    args=jr.parser().parse_args([
        "--stage",f"pipeline={stage}",
        "--not-run","diarization",
        "--not-run","ocr",
        "--out",str(tmp_path/"report.json")
    ])
    result=jr.run(args)
    assert result["status"]=="partial"
    assert result["stages"]["diarization"]["status"]=="not_run"
    assert result["stages"]["ocr"]["status"]=="not_run"
    assert any(x["stage"]=="diarization" for x in result["limitations"])

def test_job_report_rejects_stage_marked_reported_and_not_run(tmp_path):
    stage=write(tmp_path/"pipeline.json",{"status":"success"})
    args=jr.parser().parse_args([
        "--stage",f"pipeline={stage}",
        "--not-run","pipeline",
        "--out",str(tmp_path/"report.json")
    ])
    with pytest.raises(jr.ReportError):
        jr.run(args)


def test_job_report_rejects_duplicate_json_keys_in_stage_report(tmp_path):
    stage = tmp_path / "duplicate.json"
    stage.write_text('{"status":"success","status":"failed"}', encoding="utf-8")
    args = jr.parser().parse_args(["--stage", f"pipeline={stage}", "--out", str(tmp_path / "out.json")])
    with pytest.raises(jr.ReportError, match="duplicate keys"):
        jr.run(args)
