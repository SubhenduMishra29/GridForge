from __future__ import annotations

import pytest

from core.application.project_merge import (
    ProjectMergeComparison,
    ProjectMergeConflictKind,
)


def _snapshot(elements=None, *, project_id="merge-project", schema=1, extra=None):
    payload = {
        "schema": schema,
        "project": {"project_id": project_id, "name": "Merge Project"},
        "network": {
            "schema": 1,
            "elements": list(elements or []),
            "connectivity": {
                "schema": 1,
                "junctions": [],
                "simple_wires": [],
            },
        },
        "presentations": {"documents": []},
    }
    if extra:
        payload.update(extra)
    return payload


def _element(element_id, model_type="LINE", resistance=0.1):
    return {
        "type": model_type,
        "id": element_id,
        "state": {"resistance_ohm": resistance},
    }


def test_three_way_merge_combines_independent_equipment_additions_read_only():
    ancestor = _snapshot([_element("LINE-1")])
    baseline = _snapshot([_element("LINE-1"), _element("BAT-1", "BATTERY")])
    incoming = _snapshot([_element("LINE-1"), _element("BUS-2", "BUS")])

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert preview.ready
    assert not preview.conflicts
    assert {
        (item["type"], item["id"])
        for item in preview.candidate["network"]["elements"]
    } == {
        ("LINE", "LINE-1"),
        ("BATTERY", "BAT-1"),
        ("BUS", "BUS-2"),
    }
    with pytest.raises(TypeError):
        preview.candidate["project"]["name"] = "mutated"


def test_three_way_merge_classifies_same_parameter_edit_as_conflict():
    ancestor = _snapshot([_element("LINE-1", resistance=0.1)])
    baseline = _snapshot([_element("LINE-1", resistance=0.2)])
    incoming = _snapshot([_element("LINE-1", resistance=0.3)])

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert not preview.ready
    assert preview.candidate is None
    assert len(preview.conflicts) == 1
    assert preview.conflicts[0].kind is ProjectMergeConflictKind.MODIFY_MODIFY
    assert preview.conflicts[0].path.endswith("/state/resistance_ohm")


def test_three_way_merge_classifies_delete_vs_modify_without_guessing():
    ancestor = _snapshot([_element("LINE-1", resistance=0.1)])
    baseline = _snapshot([])
    incoming = _snapshot([_element("LINE-1", resistance=0.2)])

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert not preview.ready
    assert len(preview.conflicts) == 1
    assert preview.conflicts[0].kind is ProjectMergeConflictKind.DELETE_MODIFY


def test_unknown_arrays_changed_on_both_branches_are_not_positionally_merged():
    ancestor = _snapshot(extra={"study_cases": [{"id": "CASE-1", "name": "Base"}]})
    baseline = _snapshot(extra={"study_cases": [
        {"id": "CASE-1", "name": "Baseline"},
    ]})
    incoming = _snapshot(extra={"study_cases": [
        {"id": "CASE-1", "name": "Incoming"},
    ]})

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert not preview.ready
    assert any(
        conflict.kind is ProjectMergeConflictKind.UNSUPPORTED_COLLECTION
        for conflict in preview.conflicts
    )


def test_three_way_merge_rejects_different_project_or_schema():
    ancestor = _snapshot()
    with pytest.raises(ValueError, match="same project_id"):
        ProjectMergeComparison.compare(
            ancestor,
            _snapshot(project_id="other-project"),
            ancestor,
        )
    with pytest.raises(ValueError, match="same migrated project schema"):
        ProjectMergeComparison.compare(
            ancestor,
            _snapshot(schema=2),
            ancestor,
        )

def test_three_way_merge_combines_disjoint_parameter_edits_on_same_element():
    ancestor = _snapshot([{
        "type": "LINE",
        "id": "LINE-1",
        "state": {"resistance_ohm": 0.1, "reactance_ohm": 0.2},
    }])
    baseline = _snapshot([{
        "type": "LINE",
        "id": "LINE-1",
        "state": {"resistance_ohm": 0.15, "reactance_ohm": 0.2},
    }])
    incoming = _snapshot([{
        "type": "LINE",
        "id": "LINE-1",
        "state": {"resistance_ohm": 0.1, "reactance_ohm": 0.25},
    }])

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert preview.ready
    merged = preview.candidate["network"]["elements"][0]["state"]
    assert merged["resistance_ohm"] == 0.15
    assert merged["reactance_ohm"] == 0.25


def test_three_way_merge_combines_independent_entity_deletions():
    ancestor = _snapshot([
        _element("LINE-1"),
        _element("LINE-2"),
        _element("LINE-3"),
    ])
    baseline = _snapshot([
        _element("LINE-2"),
        _element("LINE-3"),
    ])
    incoming = _snapshot([
        _element("LINE-1"),
        _element("LINE-3"),
    ])

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert preview.ready
    assert [item["id"] for item in preview.candidate["network"]["elements"]] == ["LINE-3"]


def test_three_way_merge_rejects_duplicate_identity_in_snapshot():
    ancestor = _snapshot([_element("LINE-1")])
    baseline = _snapshot([_element("LINE-1"), _element("LINE-1")])
    incoming = _snapshot([_element("LINE-1")])

    with pytest.raises(ValueError, match="duplicate identity"):
        ProjectMergeComparison.compare(ancestor, baseline, incoming)
