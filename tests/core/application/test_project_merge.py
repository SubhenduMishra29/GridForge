from __future__ import annotations

import pytest

from core.application.project_merge import (
    ProjectMergeComparison,
    ProjectMergeConflictKind,
    ProjectMergeResolutionChoice,
    ProjectMergeResolutionDecision,
)
from core.persistence.project_history import ProjectHistoryArchive
from core.application.project_merge_history import (
    ProjectMergeRevisionGraph,
    ProjectMergeRevisionNode,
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


def _revision(revision_id, parent_ids, payload):
    return ProjectMergeRevisionNode(
        revision_id=revision_id,
        parent_revision_ids=tuple(parent_ids),
        payload=payload,
    )


def test_revision_graph_resolves_unique_common_ancestor_and_compares_heads():
    ancestor = _snapshot([_element("LINE-1")])
    baseline = _snapshot([_element("LINE-1"), _element("BAT-1", "BATTERY")])
    incoming = _snapshot([_element("LINE-1"), _element("BUS-2", "BUS")])
    graph = ProjectMergeRevisionGraph((
        _revision("root", (), ancestor),
        _revision("baseline-1", ("root",), baseline),
        _revision("incoming-1", ("root",), incoming),
    ))

    preview = graph.compare_heads("baseline-1", "incoming-1")

    assert preview.merge_base_revision_id == "root"
    assert preview.comparison.ready
    assert len(preview.comparison.candidate["network"]["elements"]) == 3


def test_revision_graph_rejects_missing_parent_and_cycle():
    payload = _snapshot()
    with pytest.raises(ValueError, match="incomplete"):
        ProjectMergeRevisionGraph((
            _revision("head", ("missing",), payload),
        ))
    with pytest.raises(ValueError, match="cycle"):
        ProjectMergeRevisionGraph((
            _revision("a", ("b",), payload),
            _revision("b", ("a",), payload),
        ))


def test_revision_graph_rejects_unrelated_heads():
    payload = _snapshot()
    graph = ProjectMergeRevisionGraph((
        _revision("root-a", (), payload),
        _revision("root-b", (), payload),
    ))

    with pytest.raises(ValueError, match="no common ancestor"):
        graph.compare_heads("root-a", "root-b")


def test_revision_graph_rejects_criss_cross_ambiguous_merge_base():
    payload = _snapshot()
    graph = ProjectMergeRevisionGraph((
        _revision("root", (), payload),
        _revision("left", ("root",), payload),
        _revision("right", ("root",), payload),
        _revision("left-merge", ("left", "right"), payload),
        _revision("right-merge", ("right", "left"), payload),
        _revision("baseline", ("left-merge",), payload),
        _revision("incoming", ("right-merge",), payload),
    ))

    with pytest.raises(ValueError, match="multiple best common ancestors"):
        graph.compare_heads("baseline", "incoming")


def test_explicit_resolution_accepts_incoming_parameter_without_blending():
    ancestor = _snapshot([_element("LINE-1", resistance=0.1)])
    baseline = _snapshot([_element("LINE-1", resistance=0.2)])
    incoming = _snapshot([_element("LINE-1", resistance=0.3)])
    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)
    conflict_path = preview.conflicts[0].path

    resolved = ProjectMergeComparison.resolve(
        preview,
        (ProjectMergeResolutionDecision(
            path=conflict_path,
            choice=ProjectMergeResolutionChoice.INCOMING,
        ),),
    )

    assert resolved.candidate["network"]["elements"][0]["state"]["resistance_ohm"] == 0.3
    assert resolved.decisions[0].choice is ProjectMergeResolutionChoice.INCOMING


def test_explicit_resolution_requires_a_decision_for_every_conflict():
    ancestor = _snapshot([_element("LINE-1", resistance=0.1)])
    baseline = _snapshot([_element("LINE-1", resistance=0.2)])
    incoming = _snapshot([_element("LINE-1", resistance=0.3)])
    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    with pytest.raises(ValueError, match="missing decisions"):
        ProjectMergeComparison.resolve(preview, ())


def test_explicit_resolution_rejects_duplicate_or_unrelated_decisions():
    ancestor = _snapshot([_element("LINE-1", resistance=0.1)])
    baseline = _snapshot([_element("LINE-1", resistance=0.2)])
    incoming = _snapshot([_element("LINE-1", resistance=0.3)])
    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)
    path = preview.conflicts[0].path
    decision = ProjectMergeResolutionDecision(path, ProjectMergeResolutionChoice.BASELINE)

    with pytest.raises(ValueError, match="Duplicate resolution"):
        ProjectMergeComparison.resolve(preview, (decision, decision))
    with pytest.raises(ValueError, match="do not match conflicts"):
        ProjectMergeComparison.resolve(
            preview,
            (ProjectMergeResolutionDecision("/not/a/conflict", ProjectMergeResolutionChoice.BASELINE),),
        )


def test_explicit_resolution_can_select_collection_order_as_a_whole():
    ancestor = _snapshot([_element("LINE-1"), _element("LINE-2"), _element("LINE-3")])
    baseline = _snapshot([_element("LINE-2"), _element("LINE-1"), _element("LINE-3")])
    incoming = _snapshot([_element("LINE-1"), _element("LINE-3"), _element("LINE-2")])
    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert any(item.kind is ProjectMergeConflictKind.COLLECTION_ORDER for item in preview.conflicts)
    resolved = ProjectMergeComparison.resolve(
        preview,
        tuple(
            ProjectMergeResolutionDecision(
                item.path,
                ProjectMergeResolutionChoice.BASELINE
            )
            for item in preview.conflicts
        ),
    )

    assert [item["id"] for item in resolved.candidate["network"]["elements"]] == [
        "LINE-2", "LINE-1", "LINE-3"
    ]


def test_persisted_history_archive_reconstructs_mergeable_branch_graph():
    ancestor = _snapshot([_element("LINE-1")])
    archive = ProjectHistoryArchive.create_root(ancestor)

    baseline = _snapshot([_element("LINE-1"), _element("BAT-1", "BATTERY")])
    archive = archive.append(baseline, (archive.head_revision_id,))
    baseline_revision_id = archive.head_revision_id

    incoming = _snapshot([_element("LINE-1"), _element("BUS-2", "BUS")])
    archive = archive.append(incoming, (archive.revisions[0].record.revision_id,))
    incoming_revision_id = archive.head_revision_id

    graph = ProjectMergeRevisionGraph.from_archive(
        ProjectHistoryArchive.from_dict(archive.to_dict())
    )
    preview = graph.compare_heads(baseline_revision_id, incoming_revision_id)

    assert preview.merge_base_revision_id == archive.revisions[0].record.revision_id
    assert preview.comparison.ready
    assert len(preview.comparison.candidate["network"]["elements"]) == 3



def test_resolved_candidate_retains_exact_revision_dag_provenance():
    ancestor = _snapshot([_element("LINE-1")])
    archive = ProjectHistoryArchive.create_root(ancestor)
    root_id = archive.head_revision_id
    baseline = _snapshot([_element("LINE-1"), _element("BAT-1", "BATTERY")])
    archive = archive.append(baseline, (root_id,))
    baseline_id = archive.head_revision_id
    incoming = _snapshot([_element("LINE-1"), _element("BUS-2", "BUS")])
    archive = archive.append(incoming, (root_id,))
    incoming_id = archive.head_revision_id

    graph = ProjectMergeRevisionGraph.from_archive(archive)
    head_preview = graph.compare_heads(baseline_id, incoming_id)
    resolved = ProjectMergeComparison.resolve(head_preview.comparison, ())

    assert resolved.merge_base_revision_id == root_id
    assert resolved.baseline_revision_id == baseline_id
    assert resolved.incoming_revision_id == incoming_id


def test_direct_snapshot_comparison_does_not_forge_revision_provenance():
    ancestor = _snapshot([_element("LINE-1")])
    baseline = _snapshot([_element("LINE-1"), _element("BAT-1", "BATTERY")])
    incoming = _snapshot([_element("LINE-1"), _element("BUS-2", "BUS")])
    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)
    resolved = ProjectMergeComparison.resolve(preview, ())

    assert resolved.merge_base_revision_id is None
    assert resolved.baseline_revision_id is None
    assert resolved.incoming_revision_id is None
