from __future__ import annotations

import pytest

from core.application.project_merge import (
    ProjectMergeComparison,
    ProjectMergeResolutionChoice,
)
from ui.dialogs.project_merge_sandbox import ProjectMergeSandboxDialog


def _snapshot(resistance: float) -> dict:
    return {
        "schema": 1,
        "project": {"project_id": "sandbox-project", "name": "Sandbox"},
        "network": {
            "schema": 1,
            "elements": [{
                "type": "LINE",
                "id": "LINE-1",
                "state": {"resistance_ohm": resistance},
            }],
            "connectivity": {"schema": 1, "junctions": [], "simple_wires": []},
        },
        "presentations": {"documents": []},
    }


def test_merge_sandbox_records_explicit_decisions_without_live_mutation(qapp):
    ancestor = _snapshot(0.1)
    baseline = _snapshot(0.2)
    incoming = _snapshot(0.3)
    preview = ProjectMergeComparison.compare(ancestor, baseline, incoming)
    observed = []
    selected_conflicts = []
    dialog = ProjectMergeSandboxDialog(
        preview,
        on_decision=observed.append,
        on_conflict_selected=selected_conflicts.append,
    )

    assert not dialog.is_complete
    assert dialog._blend_button.isEnabled() is False
    assert dialog._conflict_list.count() == 1
    assert dialog._details.isReadOnly()
    assert len(selected_conflicts) == 1

    dialog._choose(ProjectMergeResolutionChoice.INCOMING)

    assert dialog.is_complete
    assert len(dialog.decisions) == 1
    assert dialog.decisions[0].choice is ProjectMergeResolutionChoice.INCOMING
    assert observed == list(dialog.decisions)
    resolved = dialog.resolved_candidate()
    assert resolved.candidate["network"]["elements"][0]["state"]["resistance_ohm"] == 0.3
    assert preview.baseline_snapshot["network"]["elements"][0]["state"]["resistance_ohm"] == 0.2
    dialog.close()


def test_merge_sandbox_refuses_candidate_until_every_conflict_is_decided(qapp):
    preview = ProjectMergeComparison.compare(
        _snapshot(0.1),
        _snapshot(0.2),
        _snapshot(0.3),
    )
    dialog = ProjectMergeSandboxDialog(preview)

    with pytest.raises(ValueError, match="every merge conflict"):
        dialog.resolved_candidate()
    dialog._choose(ProjectMergeResolutionChoice.BASELINE)
    assert dialog.is_complete
    assert dialog.resolved_candidate().candidate["network"]["elements"][0]["state"]["resistance_ohm"] == 0.2
    dialog.close()


def test_merge_sandbox_accepts_conflict_free_preview(qapp):
    snapshot = _snapshot(0.1)
    preview = ProjectMergeComparison.compare(snapshot, snapshot, snapshot)
    dialog = ProjectMergeSandboxDialog(preview)

    assert dialog.is_complete
    assert dialog._conflict_list.isEnabled() is False
    assert dialog.resolved_candidate().candidate["project"]["project_id"] == "sandbox-project"
    dialog.close()


def test_merge_sandbox_embeds_detached_comparison_widget_and_keeps_conflict_callback(qapp):
    from ui.core.qt import QWidget

    preview = ProjectMergeComparison.compare(
        _snapshot(0.1),
        _snapshot(0.2),
        _snapshot(0.3),
    )
    comparison_widget = QWidget()
    selected = []
    dialog = ProjectMergeSandboxDialog(
        preview,
        comparison_widget=comparison_widget,
        on_conflict_selected=selected.append,
    )

    assert comparison_widget.parent() is dialog
    assert len(selected) == 1
    assert selected[0].path == preview.conflicts[0].path
    dialog.close()


def test_merge_sandbox_requires_complete_decisions_before_apply_callback(qapp):
    preview = ProjectMergeComparison.compare(
        _snapshot(0.1),
        _snapshot(0.2),
        _snapshot(0.3),
    )
    applied = []
    dialog = ProjectMergeSandboxDialog(
        preview,
        on_apply_merge=applied.append,
    )

    assert dialog._apply_button.isVisible()
    assert not dialog._apply_button.isEnabled()
    dialog._choose(ProjectMergeResolutionChoice.INCOMING)
    assert dialog._apply_button.isEnabled()

    dialog._apply_merge()

    assert len(applied) == 1
    assert applied[0].baseline_revision_id is None
    assert dialog.result() == dialog.DialogCode.Accepted
    dialog.close()


def test_merge_sandbox_conflict_free_candidate_can_be_applied(qapp):
    snapshot = _snapshot(0.1)
    preview = ProjectMergeComparison.compare(snapshot, snapshot, snapshot)
    applied = []
    dialog = ProjectMergeSandboxDialog(preview, on_apply_merge=applied.append)

    assert dialog._apply_button.isEnabled()
    dialog._apply_merge()

    assert len(applied) == 1
    assert dialog.result() == dialog.DialogCode.Accepted
    dialog.close()
