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

def test_delivery_edit_patch_limit_can_be_disabled():
    args = sd.parser().parse_args([
        "edit", "input.srt", "--patch", "patch.json", "--out", "output.srt",
        "--max-patch-bytes", "0",
    ])
    assert args.max_patch_bytes == 0


def test_delivery_rejects_duplicate_patch_json_keys(tmp_path):
    source = write(tmp_path / "input.srt", "1\\n00:00:01,000 --> 00:00:02,000\\nHello\\n")
    patch = write(tmp_path / "patch.json", '{"schema":"subtitlecraft.edit.v1","schema":"other"}')
    output = tmp_path / "edited.srt"
    result = sd.main(["edit", str(source), "--patch", str(patch), "--out", str(output)])
    assert result == 2
    assert not output.exists()


def test_delivery_patch_size_limit_override(tmp_path):
    source = write(tmp_path / "in.srt", "1\n00:00:01,000 --> 00:00:02,000\nHello\n")
    patch = write(tmp_path / "patch.json", json.dumps({
        "operations": [{"op": "replace", "cue": 1, "text": "Edited"}]
    }))
    blocked = tmp_path / "blocked.srt"
    assert sd.main(["edit", str(source), "--patch", str(patch), "--out", str(blocked),
                    "--max-patch-bytes", "1"]) == 2
    assert not blocked.exists()
    allowed = tmp_path / "allowed.srt"
    assert sd.main(["edit", str(source), "--patch", str(patch), "--out", str(allowed),
                    "--max-patch-bytes", "0"]) == 0
    assert "Edited" in allowed.read_text(encoding="utf-8")


def test_delivery_text_outputs_use_private_posix_permissions(tmp_path):
    import os
    if os.name != "posix":
        pytest.skip("POSIX mode assertion")
    output = tmp_path / "private-delivery.srt"
    sd.write_new(output, "subtitle text")
    assert output.stat().st_mode & 0o077 == 0


def test_mux_uses_separate_format_allowlists(tmp_path, monkeypatch):
    media=tmp_path/"source.mp4"; media.write_bytes(b"selected")
    sub=tmp_path/"captions.srt"; sub.write_text("1\n00:00:00,000 --> 00:00:01,000\nx\n")
    out=tmp_path/"out.mkv"
    seen={}
    monkeypatch.setattr(sd.shutil,"which",lambda _: "ffmpeg")
    def fake(cmd,timeout,redact_paths=(),cwd=None):
        seen["cmd"]=list(cmd); Path(cmd[-1]).write_bytes(b"mux")
    monkeypatch.setattr(sd,"run_ffmpeg",fake)
    sd.media_command(sd.parser().parse_args(["mux",str(media),str(sub),"--out",str(out)]))
    cmd=seen["cmd"]; positions=[i for i,v in enumerate(cmd) if v=="-i"]
    assert len(positions)==2
    assert cmd[positions[0]-2:positions[0]]==["-format_whitelist",sd.MEDIA_FORMATS]
    assert cmd[positions[1]-2:positions[1]]==["-format_whitelist",sd.SUBTITLE_FORMATS]
    assert out.read_bytes()==b"mux"


@pytest.mark.parametrize("action",["burn","preview"])
def test_burn_preview_reject_playlist_disguised_as_srt(tmp_path,monkeypatch,action):
    media=tmp_path/"source.mp4"; media.write_bytes(b"selected")
    sub=tmp_path/"fake.srt"
    sub.write_text("#EXTM3U\n#EXTINF:1,\nfile:///private/secret.ts\n\n1\n00:00:00,000 --> 00:00:01,000\nfake cue\n")
    out=tmp_path/"out.mp4"
    monkeypatch.setattr(sd.shutil,"which",lambda _: "ffmpeg")
    monkeypatch.setattr(sd,"run_ffmpeg",lambda *a,**k: pytest.fail("FFmpeg invoked"))
    with pytest.raises(sd.DeliveryError,match="Nested references"):
        sd.media_command(sd.parser().parse_args([action,str(media),str(sub),"--out",str(out)]))
    assert not out.exists()


def test_delivery_zero_ffmpeg_timeout_disables_child_timeout(monkeypatch):
    import io

    seen = {}
    class FakeProcess:
        def __init__(self):
            self.stderr = io.BytesIO()
            self.returncode = 0
        def wait(self, timeout=None):
            seen["timeout"] = timeout
        def kill(self):
            raise AssertionError("Unexpected process termination.")

    process = FakeProcess()
    monkeypatch.setattr(sd.subprocess, "Popen", lambda *a, **k: process)
    sd.run_ffmpeg(["ffmpeg", "-version"], 0)
    assert seen["timeout"] is None


def test_delivery_negative_ffmpeg_timeout_is_rejected():
    with pytest.raises(sd.DeliveryError, match="non-negative"):
        sd.run_ffmpeg(["ffmpeg", "-version"], -1)
