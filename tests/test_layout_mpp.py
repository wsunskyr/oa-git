import json
from pathlib import Path

import pytest

from oa_git.layout_backend import (
    raw_layout_capture_to_snapshot,
    render_restore_layout_request_skill,
    verify_layout_roundtrip,
)
from oa_git.layout_diff import diff_layouts
from oa_git.layout_merge import merge_layouts
from oa_git.layout_model import CellViewRef, RoundtripMismatchError, SchemaValidationError
from oa_git.layout_snapshot import read_layout_snapshot, write_layout_snapshot


@pytest.fixture
def capture() -> dict:
    return json.loads("""
    {
      "ok": true, "cellview": {"library": "work", "cell": "route", "view": "layout"},
      "modified_but_not_saved": false, "metadata": {}, "properties": {}, "omissions": [],
      "objects": [
        {"type": "path", "layer": "M1", "points": [[4,0],[0,0]], "width": 0.6,
         "mpp": {"name": "bus", "choppable": false, "holes": [[[2,0],[1,0]]], "parts": [
           {"kind": "enclosure", "layer": "M3", "purpose": "drawing", "net": null,
            "choppable": false, "begin_offset": 0, "end_offset": 0, "enclosure": 0.1},
           {"kind": "offset", "layer": "M2", "purpose": "drawing", "net": "VSS",
            "choppable": false, "begin_offset": 0, "end_offset": 0,
            "width": 0.2, "justification": "left", "sep": 0.4000001},
           {"kind": "rect", "layer": "CUT", "purpose": "drawing", "choppable": true,
            "begin_offset": 0, "end_offset": 0, "begin_seg_offset": 0, "end_seg_offset": 0,
            "width": 0.2, "length": 0.2, "space": 0.3, "gap": "distribute",
            "justification": "center", "sep": 0, "diagonal": false}
         ]}},
        {"type": "path", "layer": "M2", "points": [[4,-0.8],[0,-0.8]], "width": 0.2,
         "net": "VSS", "mpp_owner": "bus"},
        {"type": "path", "layer": "M3", "points": [[4,0],[0,0]], "width": 0.4,
         "mpp_owner": "bus"},
        {"type": "rect", "layer": "CUT", "bbox": [[3,-0.1],[3.2,0.1]], "mpp_owner": "bus"},
        {"type": "rect", "layer": "CUT", "bbox": [[3,-0.1],[3.2,0.1]]},
        {"type": "net", "name": "VSS"}
      ]
    }
    """)


def test_mpp_capture_disk_and_restore(capture: dict, tmp_path: Path) -> None:
    snap = raw_layout_capture_to_snapshot(capture)
    capture["objects"].reverse()
    assert raw_layout_capture_to_snapshot(capture) == snap
    dest = write_layout_snapshot(snap, tmp_path / "snap")
    loaded = read_layout_snapshot(dest, verify=True)
    assert loaded == snap
    assert verify_layout_roundtrip(snap, loaded).ok

    rows = [json.loads(line) for line in (dest / "objects.jsonl").read_bytes().splitlines()]
    paths = {row["layer"]: row for row in rows if row["type"] == "path"}
    assert paths["M1"]["points"] == [[4, 0], [0, 0]]
    assert paths["M2"]["points"] == [[4, -0.8], [0, -0.8]]
    mpp = paths["M1"]["mpp"]
    assert mpp["holes"] == [[[2, 0], [1, 0]]]
    assert [p["kind"] for p in mpp["parts"]] == ["enclosure", "offset", "rect"]
    assert mpp["parts"][1]["sep"] == 0.4
    assert mpp["parts"][1]["net"] == "VSS"
    rects = [row for row in rows if row["type"] == "rect"]
    assert len(rects) == 2
    assert sum("mpp_owner" in row for row in rects) == 1

    wire = render_restore_layout_request_skill(
        loaded, CellViewRef("work", "copy", "layout"), draft_cell="copy_draft",
        overwrite=False, allow_libraries=("work",), output_path=tmp_path / "response.json",
    )
    assert "mpp (nil " in wire and "parts ((nil " in wire
    assert 'name "bus"' in wire and "holes (((2.0 0.0) (1.0 0.0)))" in wire
    assert wire.index('kind "enclosure"') < wire.index('kind "offset"') < wire.index('kind "rect"')
    assert 'gap "distribute"' in wire and "diagonal nil" in wire
    assert wire.count('mpp_owner "bus"') == 3
    assert wire.count('type "rect"') == 2


@pytest.mark.parametrize("change", ["flatten", "chop", "spacing", "detach", "direction"])
def test_editability_is_part_of_diff_and_roundtrip(capture: dict, change: str) -> None:
    expected = raw_layout_capture_to_snapshot(capture)
    objects = capture["objects"]
    parts = objects[0]["mpp"]["parts"]
    if change == "flatten":
        for obj in objects:
            obj.pop("mpp", None)
            obj.pop("mpp_owner", None)
    elif change == "chop":
        objects[0]["mpp"]["holes"] = []
    elif change == "spacing":
        parts[2]["space"] = 0.35
    elif change == "detach":
        del objects[3]["mpp_owner"]
    else:
        objects[1]["points"].reverse()
    actual = raw_layout_capture_to_snapshot(capture)
    assert expected.manifest.content_sha256 != actual.manifest.content_sha256
    assert diff_layouts(expected, actual).has_changes
    with pytest.raises(RoundtripMismatchError):
        verify_layout_roundtrip(expected, actual)


@pytest.mark.parametrize("invalid", [
    "orphan", "duplicate", "self", "unknown", "bad_flag", "order", "choppable", "member_prop",
])
def test_invalid_mpp_capture_fails_closed(capture: dict, invalid: str) -> None:
    objects = capture["objects"]
    if invalid == "orphan":
        objects[3]["mpp_owner"] = "missing"
    elif invalid == "duplicate":
        objects.append(dict(objects[0]))
    elif invalid == "self":
        objects[0]["mpp_owner"] = "bus"
    elif invalid == "order":
        objects[0]["mpp"]["parts"].reverse()
    elif invalid == "choppable":
        objects[0]["mpp"]["choppable"] = True
    elif invalid == "member_prop":
        objects[1]["props"] = {"custom": 1}
    elif invalid == "unknown":
        objects[0]["mpp"]["parts"][0]["dbId"] = 42
    else:
        objects[0]["mpp"]["parts"][2]["diagonal"] = "false"
    with pytest.raises(SchemaValidationError):
        raw_layout_capture_to_snapshot(capture)


def test_mpp_master_and_member_edits_conflict(capture: dict) -> None:
    base = raw_layout_capture_to_snapshot(capture)
    part = capture["objects"][0]["mpp"]["parts"][1]
    part["sep"] = 0.5
    ours = raw_layout_capture_to_snapshot(capture)
    part["sep"] = 0.4
    capture["objects"][1]["width"] = 0.25
    theirs = raw_layout_capture_to_snapshot(capture)
    result = merge_layouts(base, ours, theirs, check_spatial_overlap=False)
    assert not result.ok
    assert result.snapshot is None
