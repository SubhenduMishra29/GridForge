from __future__ import annotations

from ui.dialogs.project_merge_sld_comparison import _active_document
from ui.sld.sld_document import SLDDocument


def test_merge_comparison_selects_each_snapshot_active_sld_document():
    baseline = SLDDocument(
        document_id="baseline-sld",
        name="Baseline one-line",
        project_id="merge-project",
    ).to_dict()
    incoming = SLDDocument(
        document_id="incoming-sld",
        name="Incoming one-line",
        project_id="merge-project",
    ).to_dict()

    baseline_document = _active_document(
        {
            "presentations": {
                "active_document_id": "baseline-sld",
                "documents": [baseline],
            }
        },
        None,
    )
    incoming_document = _active_document(
        {
            "presentations": {
                "active_document_id": "incoming-sld",
                "documents": [incoming],
            }
        },
        None,
    )

    assert isinstance(baseline_document, SLDDocument)
    assert isinstance(incoming_document, SLDDocument)
    assert baseline_document.document_id == "baseline-sld"
    assert incoming_document.document_id == "incoming-sld"


def test_merge_comparison_handles_revision_without_an_sld_document():
    assert _active_document({"presentations": {"documents": []}}, None) is None


def test_merge_comparison_highlights_both_independent_viewports(qapp, monkeypatch):
    from ui.core.qt import QWidget
    from ui.dialogs import project_merge_sld_comparison as comparison_module

    class FakeViewport(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.highlighted = ()
            self.disposed = False

        def present_document(self, document):
            self.document_id = document.document_id

        def fit_content(self):
            return None

        def highlight_merge_conflicts(self, entity_ids):
            self.highlighted = tuple(entity_ids)
            return self.highlighted

        def clear_merge_conflicts(self):
            self.highlighted = ()

        def dispose(self):
            self.disposed = True

    monkeypatch.setattr(comparison_module, "ReadOnlySLDViewport", FakeViewport)
    baseline = SLDDocument(
        document_id="baseline-sld",
        project_id="merge-project",
    ).to_dict()
    incoming = SLDDocument(
        document_id="incoming-sld",
        project_id="merge-project",
    ).to_dict()
    snapshot = lambda document: {
        "presentations": {
            "active_document_id": document["document_id"],
            "documents": [document],
        }
    }
    widget = comparison_module.ProjectMergeSLDComparisonWidget(
        baseline_snapshot=snapshot(baseline),
        incoming_snapshot=snapshot(incoming),
        viewport_factory=lambda parent: FakeViewport(parent),
    )

    matched = widget.highlight_merge_conflicts(("NODE-1", "WIRE-1"))

    assert matched == (("NODE-1", "WIRE-1"), ("NODE-1", "WIRE-1"))
    assert [view.document_id for view in widget._viewports] == [
        "baseline-sld", "incoming-sld"
    ]
    widget.dispose()
    assert all(view.disposed for view in widget._viewports)
