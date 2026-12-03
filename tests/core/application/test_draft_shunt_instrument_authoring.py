from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.application.commands.draft_commands import CreateDraftShuntInstrumentCommand
from core.application.creation_schema import creation_contracts_from_definitions
from core.application.draft.handlers import DraftCommandHandlers
from core.application.draft.network import DraftConnection, DraftEndpointReference, DraftEquipment, DraftNetwork


CONTRACTS = creation_contracts_from_definitions()


class Transaction:
    def __init__(self):
        self.undo = []

    def record_undo(self, callback):
        self.undo.append(callback)


def _equipment(equipment_type: str, draft_id: str):
    contract = CONTRACTS[equipment_type]
    return {
        "draft_id": draft_id,
        "equipment_type": equipment_type,
        "display_name": equipment_type.replace("_", " ").title(),
        "terminal_contract": tuple(contract["terminal_contract"]),
        "engineering_data": {},
        "endpoints": {},
        "placement": (100.0, 120.0),
        "presentation": {},
        "validation_state": {},
        "command_type": contract["command_type"],
        "id_field": contract["id_field"],
        "parameter_mapping": dict(contract["parameter_mapping"]),
        "endpoint_mapping": dict(contract["endpoint_mapping"]),
        "required_connection_terminals": (("primary_a", "primary_b") if equipment_type == "potential_transformer" else ("H1", "H2")),
        "parameter_contract": tuple(contract["parameter_contract"]),
        "conditional_requirements": tuple(contract["conditional_requirements"]),
        "command_field_dispositions": {
            key: dict(value) for key, value in contract["command_field_dispositions"].items()
        },
    }


def _bus(draft_id: str):
    contract = CONTRACTS["bus"]
    return DraftEquipment(
        draft_id=draft_id,
        equipment_type="bus",
        display_name=draft_id,
        terminal_contract=tuple(contract["terminal_contract"]),
        engineering_data={},
        placement=(0.0, 0.0),
        command_type=contract["command_type"],
        id_field=contract["id_field"],
        parameter_mapping=dict(contract["parameter_mapping"]),
        endpoint_mapping=dict(contract["endpoint_mapping"]),
        parameter_contract=tuple(contract["parameter_contract"]),
        conditional_requirements=tuple(contract["conditional_requirements"]),
        command_field_dispositions={
            key: dict(value) for key, value in contract["command_field_dispositions"].items()
        },
    )


def _payload(equipment_type="potential_transformer"):
    draft_id = "draft-instrument-1"
    roles = ("primary_a", "primary_b") if equipment_type == "potential_transformer" else ("H1", "H2")
    equipment = _equipment(equipment_type, draft_id)
    connections = []
    for index, role in enumerate(roles, start=1):
        connections.append({
            "connection_id": f"draft-primary-{index}",
            "source": DraftEndpointReference.bus(
                bus_id=f"draft-bus-{index}", attachment_id=f"attachment-{index}"
            ).to_dict(),
            "target": DraftEndpointReference.terminal(
                draft_id=draft_id, equipment_type=equipment_type, terminal_role=role
            ).to_dict(),
            "connection_kind": "simple_wire",
            "route": {},
            "validation_state": {},
            "layer_id": "default",
        })
    return equipment, tuple(connections)


@pytest.mark.parametrize("equipment_type", ("potential_transformer", "cvt"))
def test_pt_cvt_draft_symbol_and_both_primary_leads_are_added_atomically(equipment_type):
    draft = DraftNetwork("project-1", 1)
    draft.add_equipment(_bus("draft-bus-1"))
    draft.add_equipment(_bus("draft-bus-2"))
    handler = DraftCommandHandlers(lambda document_id: draft)
    equipment, connections = _payload(equipment_type)
    command = CreateDraftShuntInstrumentCommand(
        equipment=equipment,
        connections=connections,
        document_id="document-1",
    )
    transaction = Transaction()

    result = handler.create_shunt_instrument(command, SimpleNamespace(network=None), transaction)

    assert result.success
    assert result.value["draft_id"] == "draft-instrument-1"
    assert len(draft.equipment) == 3
    assert {item.connection_id for item in draft.connections} == {
        "draft-primary-1", "draft-primary-2"
    }
    assert set(draft.require_equipment("draft-instrument-1").required_connection_terminals) == set(
        ("primary_a", "primary_b") if equipment_type == "potential_transformer" else ("H1", "H2")
    )
    assert len(transaction.undo) == 1
    transaction.undo[0]()
    assert {item.draft_id for item in draft.equipment} == {"draft-bus-1", "draft-bus-2"}
    assert draft.connections == ()


def test_draft_shunt_rejects_missing_primary_lead_without_partial_mutation():
    draft = DraftNetwork("project-1", 1)
    draft.add_equipment(_bus("draft-bus-1"))
    draft.add_equipment(_bus("draft-bus-2"))
    before = draft.to_dict()
    handler = DraftCommandHandlers(lambda _document_id: draft)
    equipment, connections = _payload()
    command = CreateDraftShuntInstrumentCommand(
        equipment=equipment,
        connections=connections[:1],
        document_id="document-1",
    )
    transaction = Transaction()

    with pytest.raises(ValueError, match="exactly two primary connections"):
        handler.create_shunt_instrument(command, SimpleNamespace(network=None), transaction)

    assert draft.to_dict() == before
    assert transaction.undo == []


def test_draft_shunt_rejects_duplicate_primary_terminal_before_mutation():
    draft = DraftNetwork("project-1", 1)
    draft.add_equipment(_bus("draft-bus-1"))
    draft.add_equipment(_bus("draft-bus-2"))
    handler = DraftCommandHandlers(lambda _document_id: draft)
    equipment, connections = _payload()
    duplicate = dict(connections[1])
    duplicate["target"] = connections[0]["target"]
    command = CreateDraftShuntInstrumentCommand(
        equipment=equipment,
        connections=(connections[0], duplicate),
        document_id="document-1",
    )
    before = draft.to_dict()
    transaction = Transaction()

    with pytest.raises(ValueError, match="each of"):
        handler.create_shunt_instrument(command, SimpleNamespace(network=None), transaction)

    assert draft.to_dict() == before
    assert transaction.undo == []
