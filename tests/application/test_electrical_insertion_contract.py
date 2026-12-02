from types import SimpleNamespace

import pytest

from core.application.errors import ValidationError
from core.application.services.electrical_insertion_service import ElectricalInsertionService
from core.application.services.insertion_contract import INSERTION_CONTRACTS
from core.application.transaction import Transaction
from core.application.commands.insertion_commands import AttachVoltageInstrumentShuntCommand, PrimaryConnectionArrangement
from core.model.endpoint_reference import EndpointReference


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



def _shunt_command(**overrides):
    values = dict(
        equipment_type="potential_transformer",
        primary_endpoint_a=EndpointReference.bus("BUS-1", "attachment-0"),
        primary_endpoint_b=EndpointReference.bus("BUS-2", "attachment-0"),
        insertion_position=(10.0, 20.0),
        creation_parameters={"primary_voltage_kv": 11.0, "secondary_voltage_v": 110.0},
        primary_connection_arrangement=PrimaryConnectionArrangement.PHASE_TO_PHASE,
        primary_conductor_role_a="A",
        primary_conductor_role_b="B",
    )
    values.update(overrides)
    return AttachVoltageInstrumentShuntCommand(**values)


def test_pt_cvt_shunt_command_carries_explicit_primary_arrangement_and_roles():
    command = _shunt_command()
    assert command.payload["primary_connection_arrangement"] == "PHASE_TO_PHASE"
    assert command.payload["primary_conductor_role_a"] == "A"
    assert command.payload["primary_conductor_role_b"] == "B"


def test_pt_cvt_shunt_command_rejects_arrangement_without_both_conductor_roles():
    with pytest.raises(ValueError, match="supplied together"):
        _shunt_command(primary_conductor_role_b=None)


def test_pt_cvt_shunt_command_rejects_duplicate_or_unsupported_conductor_roles():
    with pytest.raises(ValueError, match="distinct"):
        _shunt_command(primary_conductor_role_b="A")
    with pytest.raises(ValueError, match="A, B, C or N"):
        _shunt_command(primary_conductor_role_b="PE")


def test_pt_cvt_shunt_command_rejects_partial_roles_without_arrangement():
    with pytest.raises(ValueError, match="supplied together"):
        _shunt_command(
            primary_connection_arrangement=None,
            primary_conductor_role_a="A",
            primary_conductor_role_b=None,
        )
