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


def _sld_document(document_id, nodes, connections=None):
    return {
        "document_id": document_id,
        "project_id": "merge-project",
        "document_type": "SLD",
        "name": "Substation SLD",
        "metadata": {},
        "model": {
            "nodes": list(nodes),
            "connections": list(connections or []),
        },
        "annotation_blocks": [],
        "layers": [],
    }


def _sld_node(node_id, *, x=0.0, y=0.0, label=""):
    return {
        "node_id": node_id,
        "equipment_id": node_id,
        "x": x,
        "y": y,
        "presentation": None,
        "properties": {"label": label},
        "layer_id": "default",
    }


def test_three_way_merge_merges_sld_nodes_by_identity_not_list_position():
    ancestor = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [_sld_node("BUS-1")]),
            ],
        },
    })
    baseline = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [
                    _sld_node("BUS-1", x=100.0),
                    _sld_node("CB-1", x=200.0),
                ]),
            ],
        },
    })
    incoming = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [
                    _sld_node("BUS-1", y=50.0),
                    _sld_node("TR-1", x=300.0),
                ]),
            ],
        },
    })

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert preview.ready
    nodes = {
        node["node_id"]: node
        for node in preview.candidate["presentations"]["documents"][0]["model"]["nodes"]
    }
    assert set(nodes) == {"BUS-1", "CB-1", "TR-1"}
    assert nodes["BUS-1"]["x"] == 100.0
    assert nodes["BUS-1"]["y"] == 50.0


def test_three_way_merge_classifies_same_sld_node_field_as_conflict():
    ancestor = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [_sld_node("BUS-1", x=0.0)]),
            ],
        },
    })
    baseline = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [_sld_node("BUS-1", x=100.0)]),
            ],
        },
    })
    incoming = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [_sld_node("BUS-1", x=200.0)]),
            ],
        },
    })

    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)

    assert len(preview.conflicts) == 1
    conflict = preview.conflicts[0]
    assert conflict.kind is ProjectMergeConflictKind.MODIFY_MODIFY
    assert "/@node_id=BUS-1/" in conflict.path
    assert conflict.path.endswith("/x")


def test_three_way_merge_merges_sld_connections_and_annotations_by_identity():
    ancestor = _snapshot(extra={
        "presentations": {
            "documents": [
                _sld_document("SUB-1", [_sld_node("BUS-1"), _sld_node("CB-1")]),
            ],
        },
    })
    base_doc = _sld_document("SUB-1", [_sld_node("BUS-1"), _sld_node("CB-1")])
    baseline_doc = {
        **base_doc,
        "model": {
            **base_doc["model"],
            "connections": [{
                "connection_id": "WIRE-1",
                "source_node_id": "BUS-1",
                "target_node_id": "CB-1",
                "properties": {"route": "baseline"},
            }],
        },
        "annotation_blocks": [{
            "block_id": "ANN-1",
            "node_id": "BUS-1",
            "fields": ["identity"],
        }],
    }
    incoming_doc = {
        **base_doc,
        "model": {
            **base_doc["model"],
            "connections": [{
                "connection_id": "WIRE-2",
                "source_node_id": "BUS-1",
                "target_node_id": "CB-1",
                "properties": {"route": "incoming"},
            }],
        },
        "annotation_blocks": [{
            "block_id": "ANN-2",
            "node_id": "CB-1",
            "fields": ["type"],
        }],
    }

    preview = ProjectMergeComparison.compare(
        ancestor,
        _snapshot(extra={"presentations": {"documents": [baseline_doc]}}),
        _snapshot(extra={"presentations": {"documents": [incoming_doc]}}),
    )

    assert preview.ready
    merged_doc = preview.candidate["presentations"]["documents"][0]
    assert {item["connection_id"] for item in merged_doc["model"]["connections"]} == {
        "WIRE-1", "WIRE-2"
    }
    assert {item["block_id"] for item in merged_doc["annotation_blocks"]} == {
        "ANN-1", "ANN-2"
    }


def test_merge_preview_exposes_conflicting_sld_node_and_connection_identities():
    ancestor_doc = _sld_document(
        "SUB-1",
        [_sld_node("BUS-1"), _sld_node("CB-1")],
        [{
            "connection_id": "WIRE-1",
            "source_node_id": "BUS-1",
            "target_node_id": "CB-1",
            "properties": {"route": "base"},
        }],
    )
    baseline_doc = {
        **ancestor_doc,
        "model": {
            **ancestor_doc["model"],
            "nodes": [_sld_node("BUS-1", x=10.0), _sld_node("CB-1")],
            "connections": [{
                "connection_id": "WIRE-1",
                "source_node_id": "BUS-1",
                "target_node_id": "CB-1",
                "properties": {"route": "baseline"},
            }],
        },
    }
    incoming_doc = {
        **ancestor_doc,
        "model": {
            **ancestor_doc["model"],
            "nodes": [_sld_node("BUS-1", x=20.0), _sld_node("CB-1")],
            "connections": [{
                "connection_id": "WIRE-1",
                "source_node_id": "BUS-1",
                "target_node_id": "CB-1",
                "properties": {"route": "incoming"},
            }],
        },
    }
    preview = ProjectMergeComparison.compare(
        _snapshot(extra={"presentations": {"documents": [ancestor_doc]}}),
        _snapshot(extra={"presentations": {"documents": [baseline_doc]}}),
        _snapshot(extra={"presentations": {"documents": [incoming_doc]}}),
    )

    assert preview.sld_conflict_entity_ids == frozenset({"BUS-1", "WIRE-1"})
    node_conflict = next(
        item for item in preview.conflicts if "@node_id=BUS-1" in item.path
    )
    assert preview.sld_entity_ids_for_conflict(node_conflict.path) == frozenset({"BUS-1"})
