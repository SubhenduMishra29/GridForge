"""Application acceptance and compensation tests for verified DWG publication."""
from __future__ import annotations

from pathlib import Path

import pytest

from core.application.bootstrap import create_application
from core.network import Network
from plugins.dwg_export import (
    ApplicationDrawingRegisterAdapter,
    DrawingDocumentMetadata,
    ExportResult,
)


def _metadata(project_id: str, drawing_type: str = "sld", *, status: str = "For Review"):
    return DrawingDocumentMetadata(
        project_name="GridForge test project",
        project_id=project_id,
        drawing_number=f"GF-{drawing_type.upper()}-001",
        title=f"{drawing_type.upper()} drawing",
        discipline="Electrical",
        revision="A",
        status=status,
        sheet_size="A3",
        scale="NTS",
    )


def _result(path: Path, project_id: str, revision: str, *, kind: str = "sld", export_id: str = "export-001"):
    path.write_bytes(b"verified DWG fixture")
    return ExportResult(
        destination=path,
        format="dwg",
        entity_count=3,
        backend_id="test-backend",
        project_id=project_id,
        source_revision=revision,
        source_kind="sld_export_snapshot" if kind == "sld" else "control_program_read_model",
        source_id="SLD-MAIN" if kind == "sld" else "CONTROL-MAIN",
        source_document_id="SLD-MAIN" if kind == "sld" else None,
        export_id=export_id,
    )


def test_export_acceptance_is_one_application_command_and_idempotent(tmp_path):
    application = create_application(Network())
    project_id = application.project_lifecycle.context.project_id
    result = _result(tmp_path / "main.dwg", project_id, str(application.revision))
    adapter = ApplicationDrawingRegisterAdapter(
        application, document_metadata=_metadata(project_id)
    )

    committed = adapter.commit((result,))
    assert len(committed.entries) == 1
    assert committed.entries[0].record_id == "export-001:sld"
    assert committed.entries[0].output_location == str(result.destination.resolve())

    # Recovery may replay the callback after a crash between command commit
    # and journal-state persistence. Exact existing records make replay a no-op.
    replayed = adapter.commit((result,))
    assert replayed == committed
    assert len(application.drawing_register_service.register.entries) == 1

    compensated = adapter.compensate((result,))
    assert compensated.entries == ()
    assert application.drawing_register_service.register.entries == ()


def test_combined_sld_control_export_accepts_two_distinct_records(tmp_path):
    application = create_application(Network())
    project_id = application.project_lifecycle.context.project_id
    revision = str(application.revision)
    sld = _result(tmp_path / "main_sld.dwg", project_id, revision, kind="sld")
    control = _result(tmp_path / "main_control.dwg", project_id, revision, kind="control")
    adapter = ApplicationDrawingRegisterAdapter(
        application,
        document_metadata={
            "sld": _metadata(project_id, "sld"),
            "control": _metadata(project_id, "control"),
        },
    )

    register = adapter.commit((sld, control))
    assert {item.drawing_type for item in register.entries} == {"sld", "control"}
    assert {item.record_id for item in register.entries} == {
        "export-001:sld", "export-001:control",
    }


def test_stale_export_cannot_be_accepted(tmp_path):
    application = create_application(Network())
    project_id = application.project_lifecycle.context.project_id
    result = _result(tmp_path / "stale.dwg", project_id, "stale-revision")
    adapter = ApplicationDrawingRegisterAdapter(
        application, document_metadata=_metadata(project_id)
    )

    with pytest.raises(RuntimeError, match="revision changed"):
        adapter.commit((result,))
    assert application.drawing_register_service.register.entries == ()


def test_export_cannot_assign_approval_or_as_built_status(tmp_path):
    application = create_application(Network())
    project_id = application.project_lifecycle.context.project_id
    result = _result(tmp_path / "approved.dwg", project_id, str(application.revision))
    adapter = ApplicationDrawingRegisterAdapter(
        application, document_metadata=_metadata(project_id, status="Approved")
    )

    with pytest.raises(ValueError, match="cannot assign Approved"):
        adapter.commit((result,))
    assert application.drawing_register_service.register.entries == ()
