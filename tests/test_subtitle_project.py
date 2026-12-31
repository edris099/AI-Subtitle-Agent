import importlib.util
import json
from pathlib import Path
import pytest

PATH=Path(__file__).parents[1]/"scripts"/"subtitle_project.py"
spec=importlib.util.spec_from_file_location("subtitle_project",PATH)
sp=importlib.util.module_from_spec(spec); spec.loader.exec_module(sp)

def make_project():
    return {"schema":sp.SCHEMA,"revision":1,"project_id":"demo-series",
            "series_name":"Demo","source_language":"ja","target_language":"fa","items":[]}

def test_project_validates_and_requires_evidence():
    data=make_project()
    sp.validate(data)
    data["items"].append({"id":"x","kind":"fact","status":"candidate","text":"fact","evidence":[]})
    with pytest.raises(sp.ProjectError):
        sp.validate(data)

def test_relationship_requires_relationship_label_and_explicit_ids():
    item={"id":"friendship","kind":"relationship","status":"candidate",
          "from_character_id":"a","to_character_id":"b","text":"A and B are friends",
          "evidence":["episode-01 00:10:00"]}
    with pytest.raises(sp.ProjectError):
        sp.validate({**make_project(),"items":[item]})
    item["relation"]="friend"
    sp.validate({**make_project(),"items":[item]})

def test_only_approved_context_is_resolved(tmp_path,capsys):
    data=make_project()
    data["items"]=[
      {"id":"approved","kind":"fact","status":"approved","text":"Team leader is A","evidence":["episode 1 cue 4"]},
      {"id":"candidate","kind":"fact","status":"candidate","text":"Team leader is B","evidence":["unreviewed user note"]},
    ]
    source=tmp_path/"p.json"; source.write_text(json.dumps(data),encoding="utf-8")
    sp.resolve_items(type("Args",(),{"input":str(source),"query":"team leader"})())
    result=json.loads(capsys.readouterr().out)
    assert [x["id"] for x in result["matches"]]==["approved"]

def test_new_file_mutation_increments_revision_and_preserves_source(tmp_path):
    data=make_project(); source=tmp_path/"p.json"
    source.write_text(json.dumps(data),encoding="utf-8")
    new=tmp_path/"p.next.json"
    args=type("Args",(),{"input":str(source),"item_json":json.dumps(
      {"id":"plot-fact","kind":"fact","text":"The artifact was found","evidence":["episode 1 00:12:00"]}),
      "out":str(new)})()
    sp.add_item(args,"fact")
    output=json.loads(new.read_text(encoding="utf-8"))
    assert output["revision"]==2 and output["items"][0]["status"]=="candidate"
    assert json.loads(source.read_text(encoding="utf-8"))["items"]==[]

def test_write_refuses_overwrite(tmp_path):
    source=tmp_path/"p.json"; source.write_text(json.dumps(make_project()),encoding="utf-8")
    with pytest.raises(sp.ProjectError):
        sp.write_new(str(source),str(source),make_project())
