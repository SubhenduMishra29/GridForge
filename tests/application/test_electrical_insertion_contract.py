from types import SimpleNamespace

import pytest

from core.application.errors import ValidationError
from core.application.services.electrical_insertion_service import ElectricalInsertionService
from core.application.services.insertion_contract import INSERTION_CONTRACTS
from core.application.transaction import Transaction


@pytest.mark.parametrize("equipment_type", ("potential_transformer", "cvt"))
def test_voltage_transformer_contract_is_shunt_primary(equipment_type):
    contract = INSERTION_CONTRACTS[equipment_type]
    assert contract.insertion_mode == "SHUNT_PRIMARY"


def test_current_transformer_remains_series_primary():
    assert INSERTION_CONTRACTS["current_transformer"].insertion_mode == "SERIES_PRIMARY"


@pytest.mark.parametrize("equipment_type", ("potential_transformer", "cvt"))
def test_series_insertion_service_rejects_voltage_transformer_before_topology_access(equipment_type):
    service = ElectricalInsertionService(command_executor=lambda *_: pytest.fail("No command may execute."))
    command = SimpleNamespace(payload={"equipment_type": equipment_type})
    context = SimpleNamespace(network=object())

    with pytest.raises(ValidationError, match="shunt-connected") as error:
        service.execute(command, context, Transaction())

    assert error.value.code == "SHUNT_INSTRUMENT_REQUIRES_ATTACHMENT"


@pytest.mark.parametrize(
    ("equipment_type", "required_roles"),
    (("line", ("FROM", "TO")), ("cable", ("FROM", "TO"))),
)
def test_line_and_cable_are_explicit_series_insertion_models(equipment_type, required_roles):
    contract = INSERTION_CONTRACTS[equipment_type]
    assert contract.insertion_mode == "SERIES"
    assert contract.terminal_mapping == required_roles


@pytest.mark.parametrize(
    ("equipment_type", "parameters"),
    (
        ("line", {"resistance_ohm": 0.12, "reactance_ohm": 0.38}),
        ("cable", {"length_km": 0.25, "r1_ohm_per_km": 0.08, "x1_ohm_per_km": 0.09}),
    ),
)
def test_line_and_cable_insertion_creation_contract_requires_engineering_data(equipment_type, parameters):
    ElectricalInsertionService._validate_creation_parameters(
        equipment_type=equipment_type,
        equipment_id=f"{equipment_type}-001",
        parameters=parameters,
    )



@pytest.mark.parametrize(
    ("parameters", "message"),
    (
        ({"length_km": 0.0, "r1_ohm_per_km": 0.08, "x1_ohm_per_km": 0.09}, "length_km"),
        ({"length_km": 0.25, "r1_ohm_per_km": 0.08, "x1_ohm_per_km": 0.09, "conductor_count": 0}, "conductor_count"),
    ),
)
def test_cable_insertion_rejects_nonphysical_length_or_conductor_count(parameters, message):
    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._validate_creation_parameters(
            equipment_type="cable",
            equipment_id="CABLE-001",
            parameters=parameters,
        )
    assert message in str(error.value.details)



@pytest.mark.parametrize(
    ("equipment_type", "parameters", "expected_command"),
    (
        ("line", {"resistance_ohm": 0.12, "reactance_ohm": 0.38}, "model.create_line"),
        ("cable", {"length_km": 0.25, "r1_ohm_per_km": 0.08, "x1_ohm_per_km": 0.09}, "model.create_cable"),
    ),
)
def test_line_and_cable_insertion_use_canonical_creation_commands(
    equipment_type, parameters, expected_command
):
    from types import SimpleNamespace

    command = SimpleNamespace(correlation_id=None, command_id=None)
    created = ElectricalInsertionService._creation_command(
        equipment_type=equipment_type,
        equipment_id=f"{equipment_type}-001",
        parameters=parameters,
        command=command,
    )
    assert created.command_type == expected_command


def test_route_endpoint_snapshot_matches_canonical_bus_attachment_identity():
    from core.model import EndpointReference

    endpoint = EndpointReference.bus("BUS-001", "attachment-2")
    assert ElectricalInsertionService._route_endpoint_matches_core(
        {
            "kind": "bus",
            "node_id": "sld-bus-node",
            "bus_id": "BUS-001",
            "attachment_id": "attachment-2",
            "equipment_id": None,
            "terminal_role": None,
        },
        endpoint,
    )


def test_route_endpoint_snapshot_rejects_different_bus_attachment():
    from core.model import EndpointReference

    endpoint = EndpointReference.bus("BUS-001", "attachment-2")
    descriptor = {
        "kind": "bus",
        "node_id": "sld-bus-node",
        "bus_id": "BUS-001",
        "attachment_id": "attachment-3",
        "equipment_id": None,
        "terminal_role": None,
    }
    assert not ElectricalInsertionService._route_endpoint_matches_core(descriptor, endpoint)


def test_route_endpoint_snapshot_matches_terminal_owner_and_role():
    from core.model.endpoint_reference import EndpointReference, EquipmentType

    endpoint = EndpointReference.terminal(
        equipment_type=EquipmentType.BREAKER,
        equipment_id="CB-101",
        terminal_role="from",
    )
    descriptor = {
        "kind": "equipment",
        "node_id": "sld-breaker-node",
        "equipment_id": "CB-101",
        "terminal_role": "from",
        "bus_id": None,
        "attachment_id": None,
    }
    assert ElectricalInsertionService._route_endpoint_matches_core(descriptor, endpoint)


def test_route_endpoint_snapshot_rejects_different_terminal_role():
    from core.model.endpoint_reference import EndpointReference, EquipmentType

    endpoint = EndpointReference.terminal(
        equipment_type=EquipmentType.BREAKER,
        equipment_id="CB-101",
        terminal_role="from",
    )
    descriptor = {
        "kind": "equipment",
        "node_id": "sld-breaker-node",
        "equipment_id": "CB-101",
        "terminal_role": "to",
        "bus_id": None,
        "attachment_id": None,
    }
    assert not ElectricalInsertionService._route_endpoint_matches_core(descriptor, endpoint)

def test_shunt_attachment_command_requires_two_distinct_canonical_endpoints():
    from core.application.commands.insertion_commands import AttachShuntInstrumentCommand
    from core.model import EndpointReference

    endpoint_a = EndpointReference.bus("BUS-001", "attachment-1")
    endpoint_b = EndpointReference.bus("BUS-002", "attachment-1")
    command = AttachShuntInstrumentCommand(
        equipment_type="potential_transformer",
        equipment_id="PT-101",
        endpoint_a=endpoint_a,
        endpoint_b=endpoint_b,
        creation_parameters={"primary_voltage_kv": 11.0},
        presentation_position=(120.0, 80.0),
    )
    assert command.payload["endpoint_a"] is endpoint_a
    assert command.payload["endpoint_b"] is endpoint_b
    assert "connection_id" not in command.payload
    assert command.payload["presentation_position"] == (120.0, 80.0)


def test_shunt_attachment_command_rejects_same_endpoint():
    from core.application.commands.insertion_commands import AttachShuntInstrumentCommand
    from core.model import EndpointReference

    endpoint = EndpointReference.bus("BUS-001", "attachment-1")
    with pytest.raises(ValueError, match="two distinct"):
        AttachShuntInstrumentCommand(
            equipment_type="cvt",
            equipment_id="CVT-101",
            endpoint_a=endpoint,
            endpoint_b=endpoint,
        )


def test_shunt_attachment_command_rejects_series_equipment():
    from core.application.commands.insertion_commands import AttachShuntInstrumentCommand
    from core.model import EndpointReference

    with pytest.raises(ValueError, match="PT or CVT"):
        AttachShuntInstrumentCommand(
            equipment_type="breaker",
            equipment_id="CB-101",
            endpoint_a=EndpointReference.bus("BUS-001", "attachment-1"),
            endpoint_b=EndpointReference.bus("BUS-002", "attachment-1"),
        )



@pytest.mark.parametrize(
    ("catalogue_type", "core_type"),
    (
        ("current_transformer", "ct"),
        ("potential_transformer", "pt"),
        ("cvt", "cvt"),
    ),
)
def test_insertion_terminal_type_uses_canonical_core_equipment_type(
    catalogue_type, core_type
):
    from core.model import EquipmentType

    assert ElectricalInsertionService._core_equipment_type(catalogue_type) is EquipmentType(core_type)
