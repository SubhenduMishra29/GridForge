from __future__ import annotations

from types import SimpleNamespace

import pytest

from ui.tools.branch_replacement_tool import BranchReplacementTool


class FakeItem:
    def __init__(self, target):
        self.target = target

    def insertion_target(self, position):
        return dict(self.target)


class FakeApplication:
    def __init__(self):
        self.presentation = SimpleNamespace(document_id="sld-doc")
        self.snapshot = {
            "document_id": "sld-doc",
            "snapshot_id": "snapshot-1",
            "revision": 4,
            "draft_network": {"equipment": [], "connections": []},
        }

    def read_draft_network_snapshot(self, document_id):
        assert document_id == "sld-doc"
        return self.snapshot


def make_tool(application=None):
    return BranchReplacementTool(
        controller=object(),
        application=application or FakeApplication(),
        selection_manager=object(),
        snap_system=object(),
    )


def test_branch_replacement_hit_testing_uses_draft_connection_identity():
    tool = make_tool()
    item = FakeItem({
        "connection_id": None,
        "draft_connection_id": "draft-wire-7",
        "route": (),
        "closest_point": (10.0, 0.0),
        "segment_index": 0,
        "source": (0.0, 0.0),
        "target": (20.0, 0.0),
        "route_geometry": {
            "source": (0.0, 0.0),
            "target": (20.0, 0.0),
        },
    })

    target = tool._target_for_item(item, (10.0, 0.0))

    assert target is not None
    assert target["draft_connection_id"] == "draft-wire-7"
    # This alias is only the geometric resolver's unique semantic key; the
    # command still consumes draft_connection_id and never a Core ID.
    assert target["connection_id"] == "draft-wire-7"


def test_branch_replacement_requires_complete_line_engineering_configuration():
    tool = make_tool()

    with pytest.raises(ValueError, match="engineering configuration is incomplete"):
        tool.begin("line", creation_parameters={})


def test_branch_replacement_captures_document_and_draft_version_before_preview():
    tool = make_tool()
    tool.begin(
        "line",
        creation_parameters={
            "resistance_ohm": 0.1,
            "reactance_ohm": 0.2,
            "rate_mva": 100.0,
            "shunt_susceptance_siemens": 0.0,
        },
    )

    assert tool._captured_document_id == "sld-doc"
    assert tool._captured_snapshot_id == "snapshot-1"
    assert tool._captured_revision == 4
    assert tool._captured_draft_snapshot == tool.application.snapshot["draft_network"]
