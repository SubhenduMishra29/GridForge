from __future__ import annotations

from types import SimpleNamespace

from core.application.project_merge import ProjectMergeComparison
from ui.dialogs import project_merge_head_selection as selector_module


def _snapshot() -> dict:
    return {
        "schema": 1,
        "project": {"project_id": "selector-project", "name": "Selector"},
        "network": {
            "schema": 1,
            "elements": [],
            "connectivity": {"schema": 1, "junctions": [], "simple_wires": []},
        },
        "presentations": {"documents": []},
    }


class _Application:
    def __init__(self):
        self.calls = []

    def preview_project_merge(self, baseline_revision_id, incoming_revision_id):
        self.calls.append((baseline_revision_id, incoming_revision_id))
        snapshot = _snapshot()
        comparison = ProjectMergeComparison.compare(snapshot, snapshot, snapshot)
        return SimpleNamespace(
            merge_base_revision_id="root",
            comparison=comparison,
        )


def _records():
    return (
        SimpleNamespace(revision_id="baseline", parent_revision_ids=("root",)),
        SimpleNamespace(revision_id="incoming", parent_revision_ids=("root",)),
    )


def test_revision_selector_compares_the_selected_archived_heads(qapp, monkeypatch):
    application = _Application()
    opened = []
    monkeypatch.setattr(
        selector_module.ProjectMergeSandboxDialog,
        "exec",
        lambda self: opened.append(self),
    )
    dialog = selector_module.ProjectMergeHeadSelectionDialog(
        application=application,
        revision_records=_records(),
    )

    assert dialog._baseline.currentData() == "baseline"
    assert dialog._incoming.currentData() == "incoming"

    dialog._compare()

    assert application.calls == [("baseline", "incoming")]
    assert len(opened) == 1
    assert "Common ancestor: root" in dialog._status.text()
    dialog.close()


def test_revision_selector_rejects_same_head_without_calling_application(qapp):
    application = _Application()
    dialog = selector_module.ProjectMergeHeadSelectionDialog(
        application=application,
        revision_records=_records(),
    )
    dialog._incoming.setCurrentIndex(0)

    dialog._compare()

    assert application.calls == []
    assert "different revisions" in dialog._status.text()
    dialog.close()
