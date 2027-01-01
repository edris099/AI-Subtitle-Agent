import csv
import json
from pathlib import Path
import importlib.util
import pytest

PATH = Path(__file__).parents[1] / "scripts" / "subtitle_delivery.py"
spec = importlib.util.spec_from_file_location("subtitle_delivery", PATH)
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)

def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path

def test_parse_and_render_srt_roundtrip(tmp_path):
    source = write(tmp_path / "in.srt", "1\n00:00:01,100 --> 00:00:02,200\nHello\n\n2\n00:00:03,000 --> 00:00:04,000\nWorld\n")
    fmt, cues = sd.parse_subtitles(source)
    assert fmt == "srt" and len(cues) == 2
    rendered = sd.render_subtitles(cues, fmt)
    assert "00:00:01,100 --> 00:00:02,200" in rendered
    assert "World" in rendered

def test_parse_vtt_settings_and_identifier(tmp_path):
    source = write(tmp_path / "in.vtt", "WEBVTT\n\ncue-1\n00:01.100 --> 00:02.200 align:start\nHello\n")
    fmt, cues = sd.parse_subtitles(source)
    assert fmt == "vtt" and cues[0]["id"] == "cue-1"
    assert cues[0]["settings"] == "align:start"
    assert "align:start" in sd.render_subtitles(cues, fmt)

def test_parse_rejects_bad_timing(tmp_path):
    source = write(tmp_path / "bad.srt", "1\n00:00:03,000 --> 00:00:02,000\nBad\n")
    with pytest.raises(sd.DeliveryError):
        sd.parse_subtitles(source)

def test_ass_export_uses_real_timestamps_and_keeps_italic(tmp_path):
    source = write(tmp_path / "in.srt", "1\n00:00:01,000 --> 00:00:02,500\n<i>Hello</i>\n")
    _, cues = sd.parse_subtitles(source)
    result = sd.to_ass(cues, "Arial", 48)
    assert "Dialogue: 0,0:00:01.00,0:00:02.50" in result
    assert r"{\i1}Hello{\i0}" in result

def test_patch_replace_insert_delete_and_no_source_mutation(tmp_path):
    source = write(tmp_path / "in.srt", "1\n00:00:01,000 --> 00:00:02,000\nFirst\n\n2\n00:00:03,000 --> 00:00:04,000\nSecond\n")
    fmt, cues = sd.parse_subtitles(source)
    patched = sd.patch_cues(cues, {"operations": [
        {"op": "replace", "cue": 1, "text": "One"},
        {"op": "insert", "after": 1, "start": "00:00:02,000", "end": "00:00:02,500", "text": "Inserted"},
        {"op": "delete", "cue": 3}
    ]})
    assert [x["text"] for x in patched] == ["One", "Inserted"]
    assert "First" in source.read_text()

def test_patch_rejects_non_chronological_output():
    cues = [
        {"id":"","start":1.0,"end":2.0,"text":"a","settings":""},
        {"id":"","start":3.0,"end":4.0,"text":"b","settings":""},
    ]
    with pytest.raises(sd.DeliveryError):
        sd.patch_cues(cues, {"operations":[{"op":"set_time","cue":2,"start":"00:00:00,500","end":"00:00:01,500"}]})

def test_ass_rejects_unsafe_font_name():
    with pytest.raises(sd.DeliveryError):
        sd.to_ass([], "Arial,Malicious", 40)

def test_output_refuses_overwrite(tmp_path):
    out = write(tmp_path / "out.srt", "existing")
    with pytest.raises(sd.DeliveryError):
        sd.output_path(str(out))

def test_symlink_input_is_rejected(tmp_path):
    source = write(tmp_path / "source.srt", "1\n00:00:01,000 --> 00:00:02,000\nHello\n")
    link = tmp_path / "link.srt"
    try:
        link.symlink_to(source)
    except OSError:
        pytest.skip("symlinks unavailable")
    with pytest.raises(sd.DeliveryError):
        sd.selected_file(str(link), "Input")


def test_vtt_reserved_word_prefixes_are_valid_cue_ids(tmp_path):
    source = write(tmp_path / "prefixes.vtt",
        "WEBVTT\n\nNOTEBOOK\n00:00.000 --> 00:01.000\nNote as cue\n\nSTYLEGUIDE\n00:01.000 --> 00:02.000\nStyle as cue\n\nREGION_NAME\n00:02.000 --> 00:03.000\nRegion as cue\n")
    fmt, cues = sd.parse_subtitles(source)
    assert fmt == "vtt"
    assert [cue["id"] for cue in cues] == ["NOTEBOOK", "STYLEGUIDE", "REGION_NAME"]

def test_parser_rejects_malformed_un_timed_blocks(tmp_path):
    source = write(tmp_path / "bad.srt", "1\n00:00:01,000 --> 00:00:02,000\nGood\n\nun-timed garbage\n")
    with pytest.raises(sd.DeliveryError):
        sd.parse_subtitles(source)

def test_parser_has_user_configurable_resource_safeguards(tmp_path):
    source = write(tmp_path / "in.srt", "1\n00:00:01,000 --> 00:00:02,000\nOne\n\n2\n00:00:02,000 --> 00:00:03,000\nTwo\n")
    with pytest.raises(sd.DeliveryError):
        sd.parse_subtitles(source, max_input_bytes=1)
    with pytest.raises(sd.DeliveryError):
        sd.parse_subtitles(source, max_cues=1)
    assert len(sd.parse_subtitles(source, max_input_bytes=0, max_cues=0)[1]) == 2


def test_ffmpeg_error_redacts_selected_absolute_paths(tmp_path):
    import os
    import pytest
    if os.name == "nt":
        pytest.skip("POSIX executable fixture")
    executable = tmp_path / "fake-ffmpeg"
    media = tmp_path / "private-user-video.mp4"
    media.write_bytes(b"placeholder")
    executable.write_text("#!/bin/sh\nprintf '%s\\n' \"$1\" >&2\nexit 7\n", encoding="utf-8")
    executable.chmod(0o755)
    with pytest.raises(sd.DeliveryError) as exc:
        sd.run_ffmpeg([str(executable), str(media)], 5, (media,))
    assert str(media) not in str(exc.value)
    assert media.name in str(exc.value)


def test_burn_handles_subtitle_path_with_filter_special_characters(tmp_path):
    import shutil
    import subprocess
    import sys
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is unavailable")
    awkward = tmp_path / "space,comma'quote folder"
    awkward.mkdir()
    media = awkward / "source.mp4"
    subtitle = awkward / "captions file.srt"
    output = awkward / "burned.mp4"
    subprocess.run([
        shutil.which("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=320x180:d=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(media)
    ], check=True)
    subtitle.write_text("1\n00:00:00,500 --> 00:00:01,500\nHello\n", encoding="utf-8")
    result = subprocess.run([
        sys.executable, str(PATH), "burn", str(media), str(subtitle),
        "--out", str(output), "--timeout", "120"
    ], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert output.exists() and output.stat().st_size > 0
    assert media.exists() and subtitle.exists()


def test_srt_text_starting_with_webvtt_is_not_misclassified(tmp_path):
    source = write(tmp_path / "text.srt", "1\n00:00:01,000 --> 00:00:02,000\nWEBVTT\n")
    fmt, cues = sd.parse_subtitles(source)
    assert fmt == "srt" and cues[0]["text"] == "WEBVTT"


def test_patch_rejects_blank_lines_and_duplicate_ids():
    cues = [{"id": "", "start": 1.0, "end": 2.0, "text": "original", "settings": ""}]
    with pytest.raises(sd.DeliveryError, match="blank lines"):
        sd.patch_cues(cues, {"operations": [{"op": "replace", "cue": 1, "text": "one\n\ntwo"}]})
    with pytest.raises(sd.DeliveryError, match="Duplicate cue IDs"):
        sd.patch_cues(cues, {"operations": [
            {"op": "insert", "after": 1, "id": "same", "start": "00:00:02,000",
             "end": "00:00:03,000", "text": "two"},
            {"op": "insert", "after": 2, "id": "same", "start": "00:00:03,000",
             "end": "00:00:04,000", "text": "three"}
        ]})


def test_patch_json_rejects_duplicate_keys(tmp_path):
    source = write(tmp_path / "in.srt", "1\n00:00:01,000 --> 00:00:02,000\nHello\n")
    patch = write(tmp_path / "patch.json", '{"operations":[],"operations":[]}')
    out = tmp_path / "out.srt"
    assert sd.main(["edit", str(source), "--patch", str(patch), "--out", str(out)]) == 2
    assert not out.exists()


def test_ffmpeg_diagnostic_cap_zero_is_unbounded():
    import sys
    old = sd.MAX_FFMPEG_DIAGNOSTIC_BYTES
    sd.MAX_FFMPEG_DIAGNOSTIC_BYTES = 0
    try:
        sd.run_ffmpeg([sys.executable, "-c", "import sys; sys.stderr.write('x' * 2200000)"], 5)
    finally:
        sd.MAX_FFMPEG_DIAGNOSTIC_BYTES = old


def test_media_parser_accepts_zero_diagnostic_limit():
    args = sd.parser().parse_args(["burn", "media.mp4", "sub.srt", "--out", "out.mp4",
                                   "--max-diagnostic-bytes", "0", "--timeout", "0"])
    assert args.max_diagnostic_bytes == 0 and args.timeout == 0
