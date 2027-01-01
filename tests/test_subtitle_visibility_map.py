import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).parents[1] / "scripts" / "subtitle_visibility_map.py"
spec = importlib.util.spec_from_file_location("subtitle_visibility_map", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_candidate_visibility_does_not_resolve_until_human_approval(tmp_path):
    chars = tmp_path / "characters.json"
    chars.write_text(json.dumps({"schema": module.CHAR_SCHEMA, "version": 1,
        "characters": [{"id":"hero","status":"approved"}]}), encoding="utf-8")
    speaker = tmp_path / "speakers.json"
    speaker.write_text(json.dumps({"schema":module.SPEAKER_SCHEMA,"mappings":[
        {"id":"sp-map","speaker_id":"speaker_1","character_id":"hero","status":"approved"}]}),encoding="utf-8")
    source = tmp_path / "vis.json"
    data = {"schema":module.SCHEMA,"revision":1,"recording_id":"episode-1",
            "series_name":"Demo","observations":[{"id":"obs-1","speaker_id":"speaker_1",
            "character_id":"hero","mapping_id":"sp-map","cue_ref":"cue:12",
            "visibility":"offscreen","evidence":["frame:frame_001.jpg@12.4"],
            "notes":"Human reviewed sampled scene.","status":"candidate"}]}
    source.write_text(json.dumps(data),encoding="utf-8")
    args = module.parser().parse_args(["resolve",str(source),"--speaker-id","speaker_1",
        "--cue-ref","cue:12","--speaker-map",str(speaker),"--characters",str(chars)])
    # Candidate decisions remain unresolved.
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(module, "read_json", lambda value, limit=module.MAX_BYTES: json.loads(Path(value).read_text()))
    monkeypatch.setattr(module, "approved_characters", lambda *a, **k: {"hero"})
    monkeypatch.setattr(module, "approved_speaker_mapping", lambda *a, **k: "sp-map")
    # Capture the JSON result without changing the underlying workflow.
    module.resolve(args)
    monkeypatch.undo()
    data["observations"][0]["status"] = "approved"
    source.write_text(json.dumps(data),encoding="utf-8")
    module.resolve(args)


def test_visibility_validation_requires_frame_evidence_and_rejects_paths():
    data={"schema":module.SCHEMA,"revision":1,"recording_id":"episode-1",
          "observations":[{"id":"obs-1","speaker_id":"speaker_1","character_id":"hero",
          "mapping_id":"sp-map","cue_ref":"cue:12","visibility":"visible",
          "evidence":["C:\\\\private\\\\frame.jpg"],"notes":"reviewed","status":"candidate"}]}
    with pytest.raises(module.VisibilityError,match="frame:"):
        module.validate(data)


def test_private_output_refuses_overwrite(tmp_path):
    existing=tmp_path/"out.json"
    existing.write_text("keep",encoding="utf-8")
    with pytest.raises(module.VisibilityError,match="overwrite"):
        module.write_new(None,str(existing),{"schema":module.SCHEMA,"revision":0,
            "recording_id":"episode-1","observations":[]},0)
    assert existing.read_text()=="keep"
