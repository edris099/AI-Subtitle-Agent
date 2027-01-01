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
        "series": {"id":"demo","name":"Demo","source_language":"ja","target_language":"fa"},
        "characters": [{"id":"hero","status":"approved","names":{"ja":{"canonical":"Hero","aliases":[]}}}]}), encoding="utf-8")
    speaker = tmp_path / "speakers.json"
    speaker.write_text(json.dumps({"schema":module.SPEAKER_SCHEMA,"recording_id":"episode-1","series_name":"Demo","mappings":[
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
    result = module.resolve(args)
    assert result["observation"] is None
    data["observations"][0]["status"] = "approved"
    source.write_text(json.dumps(data),encoding="utf-8")
    result = module.resolve(args)
    assert result["observation"]["visibility"] == "offscreen"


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


def test_visibility_rejects_speaker_map_from_another_recording_or_series(tmp_path):
    speaker = tmp_path / "speakers.json"
    speaker.write_text(json.dumps({
        "schema": module.SPEAKER_SCHEMA, "recording_id": "episode-2", "series_name": "Demo",
        "mappings": [{"id": "sp-map", "speaker_id": "speaker_1", "character_id": "hero",
                      "status": "approved"}]
    }), encoding="utf-8")
    with pytest.raises(module.VisibilityError, match="this recording"):
        module.approved_speaker_mapping(str(speaker), 0, "speaker_1", "hero", "episode-1", "Demo")
    with pytest.raises(module.VisibilityError, match="this recording"):
        module.approved_speaker_mapping(str(speaker), 0, "speaker_1", "hero", "episode-2", "Another")
