import json

import pytest

from frame_annotator.exporters import export_json, import_json
from frame_annotator.models import BoundingBox, MediaInfo, Point
from frame_annotator.state import ProjectState
from frame_annotator.storage import decode_project, encode_project, load_project, save_project


@pytest.fixture
def info():
    return MediaInfo("clip.avi", "video", 100, 60, 10.0, 4)


def test_json_round_trip_and_annotated_frames_only(tmp_path, info):
    point = Point.create("nose", 12.5, 20)
    box = BoundingBox.create("car", 3, 4, 40, 50)
    frames = {0: [point, box], 1: [], 3: [Point.create("tail", 8, 9)]}
    path = tmp_path / "annotations.json"
    save_project(path, info, frames)
    loaded_info, loaded_frames = load_project(path, info)
    assert loaded_info == info
    assert loaded_frames == {0: [point, box], 3: frames[3]}
    payload = json.loads(path.read_text())
    assert payload["schema_version"] == 1
    assert [item["index"] for item in payload["frames"]] == [0, 3]
    assert payload["frames"][1]["timestamp_seconds"] == pytest.approx(0.3)


def test_invalid_json_rejected(info):
    data = encode_project(info, {0: [Point.create("a", 1, 2)]})
    data["frames"][0]["annotations"][0]["x"] = 1000
    with pytest.raises(ValueError):
        decode_project(data)
    data["schema_version"] = 2
    with pytest.raises(ValueError):
        decode_project(data)


def test_autosave_history_copy_and_reopen(tmp_path, info):
    path = tmp_path / "clip.avi.annotations.json"
    state = ProjectState(info, path)
    first = Point.create("nose", 5, 6)
    state.add(first)
    assert path.exists()
    state.set_index(1)
    box = BoundingBox.create("car", 1, 2, 20, 30)
    state.add(box)
    state.set_index(2)
    state.copy_previous()
    assert len(state.annotations()) == 1
    assert state.annotations()[0].id != box.id
    assert state.undo()
    assert state.annotations() == []
    assert state.redo()
    assert len(state.annotations()) == 1
    reopened = ProjectState(info, path)
    assert reopened.annotations(0) == [first]
    assert reopened.annotations(1) == [box]
    assert len(reopened.annotations(2)) == 1
    reopened.set_index(1)
    reopened.delete(box.id)
    assert 1 not in reopened.frames
    assert reopened.undo()
    assert reopened.annotations() == [box]
    reopened.clear()
    assert reopened.annotations() == []


def test_import_export_and_atomic_failure(tmp_path, info, monkeypatch):
    state = ProjectState(info, tmp_path / "auto.json")
    state.add(Point.create("a", 1, 2))
    exported = tmp_path / "export.json"
    export_json(state, exported)
    state.clear()
    import_json(state, exported)
    assert len(state.annotations()) == 1
    before = exported.read_bytes()
    def fail_replace(source, target):
        raise OSError("simulated disk failure")
    monkeypatch.setattr("frame_annotator.storage.os.replace", fail_replace)
    with pytest.raises(OSError):
        save_project(exported, info, {})
    assert exported.read_bytes() == before
    assert list(tmp_path.glob(".export.json.*.tmp")) == []
