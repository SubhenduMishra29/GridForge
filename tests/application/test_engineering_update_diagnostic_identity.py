from types import SimpleNamespace

import pytest

from core.application import engineering_configuration as configuration
from core.application.errors import ValidationError


class _UpdateBusCommand:
    def __init__(self, bus_id, name=None, voltage_kv=None):
        self.bus_id = bus_id
        self.name = name
        self.voltage_kv = voltage_kv


class _CreationDefinition:
    equipment_type = "bus"
    parameter_definitions = (
        SimpleNamespace(parameter_id="name"),
        SimpleNamespace(parameter_id="voltage_kv"),
    )
    parameter_mapping = {}

    def validate_updates(self, values):
        errors = []
        if values.get("name") == "invalid":
            errors.append("Name: invalid value")
        if values.get("voltage_kv") == -1:
            errors.append("Nominal voltage: must be positive")
        return tuple(errors)


@pytest.fixture
def preparer(monkeypatch):
    monkeypatch.setattr(
        configuration,
        "creation_definition_for",
        lambda _equipment_type: _CreationDefinition(),
    )
    monkeypatch.setitem(
        configuration._UPDATE_COMMANDS,
        "bus",
        (_UpdateBusCommand, "bus_id"),
    )
    return configuration.EngineeringUpdatePreparer


def test_canonical_parameter_rejection_carries_exact_equipment_and_parameter(preparer):
    intent = SimpleNamespace(
        element_type="bus",
        element_id="BUS-17",
        values={"name": "invalid"},
    )

    with pytest.raises(ValidationError) as captured:
        preparer.prepare(intent)

    error = captured.value
    assert error.code == "INVALID_ENGINEERING_UPDATE_PARAMETERS"
    assert error.category == "validation"
    assert error.details["equipment_id"] == "BUS-17"
    assert error.details["object_id"] == "BUS-17"
    assert error.details["equipment_type"] == "bus"
    assert error.details["parameter_ids"] == ("name",)
    assert error.details["parameter_id"] == "name"


def test_multiple_invalid_parameters_do_not_claim_a_single_field(preparer):
    intent = SimpleNamespace(
        element_type="bus",
        element_id="BUS-18",
        values={"name": "invalid", "voltage_kv": -1},
    )

    with pytest.raises(ValidationError) as captured:
        preparer.prepare(intent)

    error = captured.value
    assert error.details["equipment_id"] == "BUS-18"
    assert error.details["parameter_ids"] == ("name", "voltage_kv")
    assert "parameter_id" not in error.details


def test_batch_preparation_preserves_rejected_equipment_and_parameter_identity(preparer):
    intents = (
        SimpleNamespace(element_type="bus", element_id="BUS-19", values={"name": "valid"}),
        SimpleNamespace(element_type="bus", element_id="BUS-20", values={"name": "invalid"}),
    )

    with pytest.raises(ValidationError) as captured:
        preparer.prepare_batch(intents)

    error = captured.value
    assert error.code == "INVALID_ENGINEERING_UPDATE_PARAMETERS"
    assert error.details["equipment_id"] == "BUS-20"
    assert error.details["parameter_id"] == "name"
    assert error.details["parameter_ids"] == ("name",)
    assert error.details["batch_index"] == 1
