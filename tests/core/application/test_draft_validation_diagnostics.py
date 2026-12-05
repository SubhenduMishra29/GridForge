"""Structured DraftNetwork commit validation diagnostics remain identity-bearing."""

from core.application.errors import ValidationError
from core.application.draft.diagnostics import DraftValidationDiagnostic
from core.application.draft.handlers import _raise_draft_validation
from core.application.draft.network import (
    DraftConnection,
    DraftEndpointReference,
    DraftEquipment,
    DraftNetwork,
)


def _equipment(*, placement=(10.0, 20.0), required=("A",)):
    return DraftEquipment(
        draft_id="draft-breaker-17",
        equipment_type="breaker",
        display_name="Breaker 17",
        terminal_contract=("A", "B"),
        placement=placement,
        command_type="model.create_breaker",
        id_field="breaker_id",
        required_connection_terminals=required,
    )


def test_required_terminal_diagnostic_retains_exact_draft_marker_identity():
    draft = DraftNetwork("project-1", 1)
    draft.add_equipment(_equipment())

    diagnostics = draft.validate_required_connection_diagnostics()

    assert len(diagnostics) == 1
    diagnostic = diagnostics[0]
    assert diagnostic.code == "DRAFT_REQUIRED_TERMINAL_MISSING"
    assert diagnostic.object_id == ("draft-breaker-17", "DRAFT_TERMINAL", "A")
    assert diagnostic.domain == "terminal"
    assert diagnostic.equipment_id == "draft-breaker-17"
    assert diagnostic.terminal_role == "A"
    assert diagnostic.to_dict()["corrective_action"]


def test_invalid_draft_endpoint_diagnostic_retains_connection_and_endpoint_side():
    draft = DraftNetwork("project-1", 1)
    invalid = DraftEndpointReference.terminal(
        draft_id="missing-breaker",
        equipment_type="breaker",
        terminal_role="A",
    )
    junction = DraftEndpointReference("junction", "junction-1", scope="core")
    # Simulate a stale serialized snapshot: normal add_connection preflight
    # prevents this state, but commit validation must still diagnose it.
    draft._connections["wire-17"] = DraftConnection(
        connection_id="wire-17",
        source=invalid,
        target=junction,
    )

    diagnostics = draft.validate_diagnostics()

    assert len(diagnostics) == 1
    diagnostic = diagnostics[0]
    assert diagnostic.code == "DRAFT_ENDPOINT_INVALID"
    assert diagnostic.object_id == ("missing-breaker", "DRAFT_TERMINAL", "A")
    assert diagnostic.domain == "terminal"
    assert diagnostic.connection_id == "wire-17"
    assert diagnostic.endpoint_side == "source"


def test_draft_validation_reports_duplicate_connection_with_connection_navigation():
    draft = DraftNetwork("project-1", 1)
    first = DraftEndpointReference("junction", "junction-1", scope="core")
    second = DraftEndpointReference("junction", "junction-2", scope="core")
    draft._connections["wire-a"] = DraftConnection("wire-a", first, second)
    draft._connections["wire-b"] = DraftConnection("wire-b", second, first)

    diagnostics = draft.validate_diagnostics()

    duplicate = next(item for item in diagnostics if item.code == "DRAFT_DUPLICATE_CONNECTION_PAIR")
    assert duplicate.object_id == "wire-b"
    assert duplicate.domain == "connection"
    assert duplicate.connection_id == "wire-b"


def test_commit_preflight_raises_structured_application_validation_error():
    diagnostic = DraftValidationDiagnostic(
        code="DRAFT_REQUIRED_TERMINAL_MISSING",
        message="Breaker 17 terminal A is not connected.",
        object_id=("draft-breaker-17", "DRAFT_TERMINAL", "A"),
        domain="terminal",
        equipment_id="draft-breaker-17",
        terminal_role="A",
    )

    try:
        _raise_draft_validation(
            (diagnostic,),
            document_id="sld-1",
            project_id="project-1",
            activation_generation=3,
        )
    except ValidationError as exc:
        assert exc.code == "DRAFT_VALIDATION_FAILED"
        assert exc.details["document_id"] == "sld-1"
        assert exc.details["diagnostics"][0]["code"] == "DRAFT_REQUIRED_TERMINAL_MISSING"
        assert exc.details["diagnostics"][0]["object_id"] == (
            "draft-breaker-17", "DRAFT_TERMINAL", "A"
        )
    else:
        raise AssertionError("structured DraftNetwork preflight must raise ValidationError")
