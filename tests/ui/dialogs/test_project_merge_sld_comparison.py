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
