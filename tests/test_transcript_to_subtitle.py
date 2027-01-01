import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "transcript_to_subtitle.py"
spec = importlib.util.spec_from_file_location("transcript_to_subtitle", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def write_input(path, segments, **extra):
    payload = {"schema": module.SCHEMA, "language": "ja", "segments": segments, **extra}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_srt_conversion_preserves_real_segment_times_and_reports_metadata(tmp_path):
    source = tmp_path / "transcript.json"
    write_input(source, [{
        "id": "cue-1", "start": 1.125, "end": 2.750, "text": "こんにちは",
        "speaker": "speaker_1", "words": [
            {"start": 1.125, "end": 1.5, "text": "こん"},
            {"start": 1.5, "end": 2.75, "text": "にちは"},
        ],
    }])
    output = tmp_path / "result.srt"
    report = tmp_path / "report.json"
    result = module.convert(module.parser().parse_args([
        str(source), "--out", str(output), "--report", str(report)
    ]))
    assert "00:00:01,125 --> 00:00:02,750" in output.read_text(encoding="utf-8")
    assert result["language"] == "ja"
    assert result["speaker_labels"] == ["speaker_1"]
    assert result["word_timestamps"]["coverage"] == "complete"
    assert json.loads(report.read_text(encoding="utf-8"))["output"]["sha256"]


def test_vtt_conversion_preserves_ids_and_escapes_invalid_arrow_payload(tmp_path):
    source = tmp_path / "transcript.json"
    write_input(source, [{
        "id": "line-1", "start": 0.5, "end": 1.25, "text": "A --> B",
    }])
    output = tmp_path / "result.vtt"
    result = module.convert(module.parser().parse_args([
        str(source), "--out", str(output), "--format", "vtt"
    ]))
    text = output.read_text(encoding="utf-8")
    assert text.startswith("WEBVTT")
    assert "line-1" in text
    assert "--&gt;" in text
    assert result["warnings"]


def test_speaker_labels_are_only_embedded_when_requested(tmp_path):
    source = tmp_path / "transcript.json"
    write_input(source, [{"start": 0, "end": 1, "text": "Hello", "speaker": "speaker_2"}])
    default = tmp_path / "default.srt"
    module.convert(module.parser().parse_args([str(source), "--out", str(default)]))
    assert "[speaker_2]" not in default.read_text(encoding="utf-8")
    labeled = tmp_path / "labeled.srt"
    module.convert(module.parser().parse_args([
        str(source), "--out", str(labeled), "--include-speakers"
    ]))
    assert "[speaker_2] Hello" in labeled.read_text(encoding="utf-8")


@pytest.mark.parametrize("segment", [
    {"start": 1, "end": 1, "text": "bad"},
    {"start": -1, "end": 2, "text": "bad"},
    {"start": 0, "end": 1, "text": ""},
    {"start": 0, "end": 1, "text": "bad", "unknown": "field"},
])
def test_invalid_segment_is_rejected(tmp_path, segment):
    source = tmp_path / "transcript.json"
    write_input(source, [segment])
    with pytest.raises(module.TranscriptError):
        module.validate_document(source, 50 * 1024 * 1024, 250_000)


def test_word_time_outside_segment_and_unordered_segments_are_rejected(tmp_path):
    source = tmp_path / "transcript.json"
    write_input(source, [{
        "start": 1, "end": 2, "text": "Hello",
        "words": [{"start": 0.5, "end": 1.2, "text": "Hello"}],
    }])
    with pytest.raises(module.TranscriptError, match="outside"):
        module.validate_document(source, 0, 0)
    write_input(source, [
        {"start": 2, "end": 3, "text": "Second"},
        {"start": 1, "end": 2, "text": "First"},
    ])
    with pytest.raises(module.TranscriptError, match="ordered"):
        module.validate_document(source, 0, 0)


def test_duplicate_json_keys_and_output_overwrite_are_rejected(tmp_path):
    source = tmp_path / "transcript.json"
    source.write_text(
        '{"schema":"subtitlecraft.transcript.v1","language":"ja",'
        '"segments":[{"start":0,"start":1,"end":2,"text":"Hello"}]}',
        encoding="utf-8",
    )
    with pytest.raises(module.TranscriptError, match="Duplicate"):
        module.validate_document(source, 0, 0)
    source = tmp_path / "good.json"
    write_input(source, [{"start": 0, "end": 1, "text": "Hello"}])
    output = tmp_path / "existing.srt"
    output.write_text("keep", encoding="utf-8")
    with pytest.raises(module.TranscriptError, match="overwrite"):
        module.convert(module.parser().parse_args([str(source), "--out", str(output)]))
    assert output.read_text(encoding="utf-8") == "keep"


def test_blank_lines_and_unsafe_labels_are_rejected(tmp_path):
    source = tmp_path / "transcript.json"
    write_input(source, [{"start": 0, "end": 1, "text": "one\n\ntwo"}])
    with pytest.raises(module.TranscriptError, match="blank lines"):
        module.validate_document(source, 0, 0)
    write_input(source, [{"start": 0, "end": 1, "text": "hello", "speaker": "speaker\ninjected"}])
    with pytest.raises(module.TranscriptError, match="single-line"):
        module.validate_document(source, 0, 0)
    write_input(source, [{"start": 0, "end": 1, "text": "hello", "id": "cue\ninjected"}])
    with pytest.raises(module.TranscriptError, match="single-line"):
        module.validate_document(source, 0, 0)
    write_input(source, [{"start": 0, "end": 1, "text": "hello", "kind": []}])
    with pytest.raises(module.TranscriptError, match="kind"):
        module.validate_document(source, 0, 0)


def test_text_line_endings_are_normalized_without_blank_cues(tmp_path):
    source = tmp_path / "transcript.json"
    write_input(source, [{"start": 0, "end": 1, "text": "first\r\nsecond"}])
    _, segments = module.validate_document(source, 0, 0)
    assert segments[0]["text"] == "first\nsecond"
