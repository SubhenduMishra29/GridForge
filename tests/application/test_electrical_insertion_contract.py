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
