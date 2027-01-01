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
    sp.resolve_items(type("Args",(),{"input":str(source),"query":"team leader","max_file_bytes":sp.MAX_FILE_BYTES})())
    result=json.loads(capsys.readouterr().out)
    assert [x["id"] for x in result["matches"]]==["approved"]

def test_new_file_mutation_increments_revision_and_preserves_source(tmp_path):
    data=make_project(); source=tmp_path/"p.json"
    source.write_text(json.dumps(data),encoding="utf-8")
    new=tmp_path/"p.next.json"
    args=type("Args",(),{"input":str(source),"item_json":json.dumps(
      {"id":"plot-fact","kind":"fact","text":"The artifact was found","evidence":["episode 1 00:12:00"]}),
      "out":str(new),"max_file_bytes":sp.MAX_FILE_BYTES})()
    sp.add_item(args,"fact")
    output=json.loads(new.read_text(encoding="utf-8"))
    assert output["revision"]==2 and output["items"][0]["status"]=="candidate"
    assert json.loads(source.read_text(encoding="utf-8"))["items"]==[]

def test_write_refuses_overwrite(tmp_path):
    source=tmp_path/"p.json"; source.write_text(json.dumps(make_project()),encoding="utf-8")
    with pytest.raises(sp.ProjectError):
        sp.write_new(str(source),str(source),make_project())


def test_update_requires_reapproval_and_preserves_source(tmp_path):
    data=make_project()
    data["items"]=[{"id":"plot-fact","kind":"fact","status":"approved",
                    "text":"The key is in the tower","evidence":["episode 1 cue 40"]}]
    source=tmp_path/"p.json"; source.write_text(json.dumps(data),encoding="utf-8")
    output=tmp_path/"p.updated.json"
    args=type("Args",(),{"input":str(source),"item_id":"plot-fact",
        "item_json":json.dumps({"id":"plot-fact","kind":"fact","text":"The key is in the temple",
                                "evidence":["episode 2 cue 18"]}),"out":str(output),"max_file_bytes":sp.MAX_FILE_BYTES})()
    sp.update_item(args)
    result=json.loads(output.read_text(encoding="utf-8"))
    assert result["revision"]==2
    assert result["items"][0]["text"]=="The key is in the temple"
    assert result["items"][0]["status"]=="candidate"
    assert json.loads(source.read_text(encoding="utf-8"))["items"][0]["status"]=="approved"

def test_remove_item_writes_new_revision_and_keeps_source(tmp_path):
    data=make_project()
    data["items"]=[{"id":"old-fact","kind":"fact","status":"candidate",
                    "text":"Old fact","evidence":["episode 1 cue 1"]}]
    source=tmp_path/"p.json"; source.write_text(json.dumps(data),encoding="utf-8")
    output=tmp_path/"p.removed.json"
    args=type("Args",(),{"input":str(source),"item_id":"old-fact","out":str(output),"max_file_bytes":sp.MAX_FILE_BYTES})()
    sp.remove_item(args)
    assert json.loads(output.read_text(encoding="utf-8"))["items"]==[]
    assert len(json.loads(source.read_text(encoding="utf-8"))["items"])==1


def test_project_file_size_limit_is_configurable_and_can_be_disabled(tmp_path):
    data=make_project()
    source=tmp_path/"project.json"
    source.write_text(json.dumps(data),encoding="utf-8")
    with pytest.raises(sp.ProjectError):
        sp.read_json(str(source), max_file_bytes=1)
    assert sp.read_json(str(source), max_file_bytes=0)["project_id"]=="demo-series"

def test_project_write_limit_is_configurable_and_can_be_disabled(tmp_path):
    data=make_project()
    with pytest.raises(sp.ProjectError):
        sp.write_new(None,str(tmp_path/"blocked.json"),data,max_file_bytes=1)
    result=tmp_path/"unlimited.json"
    sp.write_new(None,str(result),make_project(),max_file_bytes=0)
    assert json.loads(result.read_text(encoding="utf-8"))["project_id"]=="demo-series"


def character_database(path, statuses=("approved", "approved")):
    records = []
    for ident, status, ja, fa in (
        ("character-a", statuses[0], "A", "الف"),
        ("character-b", statuses[1], "B", "ب"),
    ):
        records.append({
            "id": ident,
            "names": {"ja": {"canonical": ja, "aliases": []},
                      "fa": {"canonical": fa, "aliases": []}},
            "kind": "person", "description": "", "notes": "", "status": status,
        })
    payload = {
        "schema": "subtitlecraft.character-database.v1", "version": 1,
        "series": {"id": "demo-series", "name": "Demo", "source_language": "ja", "target_language": "fa"},
        "characters": records,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def relationship_item():
    return {"id": "friendship", "kind": "relationship", "from_character_id": "character-a",
            "to_character_id": "character-b", "relation": "friend",
            "text": "A and B are friends", "evidence": ["episode 1 cue 12"]}


def test_relationship_add_and_approval_require_approved_a24_ids(tmp_path):
    source = tmp_path / "project.json"
    source.write_text(json.dumps(make_project()), encoding="utf-8")
    chars = character_database(tmp_path / "characters.json", ("approved", "candidate"))
    args = type("Args", (), {
        "input": str(source), "item_json": json.dumps(relationship_item()),
        "out": str(tmp_path / "candidate.json"), "max_file_bytes": sp.MAX_FILE_BYTES,
        "characters": str(chars),
    })()
    with pytest.raises(sp.ProjectError, match="approved character records"):
        sp.add_item(args, "relationship")
    chars = character_database(tmp_path / "characters-approved.json")
    args.characters = str(chars)
    sp.add_item(args, "relationship")
    candidate = tmp_path / "candidate.json"
    approval = type("Args", (), {
        "input": str(candidate), "item_id": "friendship", "status": "approved",
        "out": str(tmp_path / "approved.json"), "max_file_bytes": sp.MAX_FILE_BYTES,
        "characters": str(chars),
    })()
    sp.review_item(approval)
    approved = json.loads((tmp_path / "approved.json").read_text(encoding="utf-8"))
    assert approved["items"][0]["status"] == "approved"


def test_relationship_resolution_requires_current_approved_character_database(tmp_path, capsys):
    data = make_project()
    item = relationship_item()
    item["status"] = "approved"
    data["items"] = [item]
    source = tmp_path / "project.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    args = type("Args", (), {
        "input": str(source), "query": "friends", "max_file_bytes": sp.MAX_FILE_BYTES,
    })()
    sp.resolve_items(args)
    without_db = json.loads(capsys.readouterr().out)
    assert without_db["matches"] == []
    assert without_db["relationships_excluded_without_character_database"] is True
    chars = character_database(tmp_path / "characters.json")
    args.characters = str(chars)
    sp.resolve_items(args)
    with_db = json.loads(capsys.readouterr().out)
    assert [x["id"] for x in with_db["matches"]] == ["friendship"]


def test_project_rejects_duplicate_json_keys(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text(
        '{"schema":"subtitlecraft.project-context.v1","schema":"other",'
        '"revision":1,"project_id":"demo-series","series_name":"Demo",'
        '"source_language":"ja","target_language":"fa","items":[]}',
        encoding="utf-8",
    )
    with pytest.raises(sp.ProjectError, match="Duplicate"):
        sp.read_json(str(path))

def test_project_rejects_duplicate_character_database_keys(tmp_path):
    path = tmp_path / "characters.json"
    path.write_text(
        '{"schema":"subtitlecraft.character-database.v1","schema":"other"}',
        encoding="utf-8",
    )
    with pytest.raises(sp.ProjectError, match="Duplicate JSON key"):
        sp.approved_character_ids(str(path))


def test_project_character_database_caps_can_be_disabled(tmp_path):
    chars = character_database(tmp_path / "characters.json", ("approved", "candidate"))
    sp.MAX_CHARACTER_DB_BYTES = 1
    sp.MAX_CHARACTER_RECORDS = 1
    with pytest.raises(sp.ProjectError, match="configured size"):
        sp.approved_character_ids(str(chars))
    assert sp.approved_character_ids(str(chars), 0, 0) == {"character-a"}


def test_project_cli_no_safety_limits_disables_character_db_caps(tmp_path):
    data = make_project()
    item = relationship_item()
    item["status"] = "candidate"
    data["items"] = [item]
    project_path = tmp_path / "project.json"
    project_path.write_text(json.dumps(data), encoding="utf-8")
    chars = character_database(tmp_path / "characters.json")
    sp.MAX_CHARACTER_DB_BYTES = 1
    sp.MAX_CHARACTER_RECORDS = 1
    output = tmp_path / "approved.json"
    assert sp.main(["--no-safety-limits", "set-status", str(project_path),
                    "--item-id", "friendship", "--status", "approved",
                    "--characters", str(chars), "--out", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["items"][0]["status"] == "approved"


def test_update_relationship_requires_current_character_database(tmp_path):
    data = make_project()
    item = relationship_item()
    item["status"] = "candidate"
    data["items"] = [item]
    source = tmp_path / "project.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    updated = {key: value for key, value in item.items() if key != "status"}
    updated["text"] = "A and B support each other"
    args = type("Args", (), {
        "input": str(source), "item_id": "friendship",
        "item_json": json.dumps(updated), "out": str(tmp_path / "updated.json"),
        "max_file_bytes": sp.MAX_FILE_BYTES,
    })()
    with pytest.raises(sp.ProjectError, match="Select the A24"):
        sp.update_item(args)
    chars = character_database(tmp_path / "characters.json")
    args.characters = str(chars)
    sp.update_item(args)
    result = json.loads((tmp_path / "updated.json").read_text(encoding="utf-8"))
    assert result["items"][0]["status"] == "candidate"
    assert result["items"][0]["text"] == "A and B support each other"


def test_project_revision_files_use_private_posix_permissions(tmp_path):
    import os
    if os.name != "posix":
        pytest.skip("POSIX permissions are not available.")
    output = tmp_path / "private-project.json"
    sp.write_new(None, str(output), make_project())
    assert output.stat().st_mode & 0o077 == 0
