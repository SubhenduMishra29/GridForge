from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.application.errors import ValidationError
from core.application.services.electrical_insertion_service import (
    ElectricalInsertionService,
)
from core.model import Bus
from core.model.endpoint_reference import EndpointReference, EquipmentType


def _ct_reference(role: str = "P1") -> EndpointReference:
    return EndpointReference.terminal(
        equipment_type=EquipmentType.CURRENTTRANSFORMER,
        equipment_id="CT-1",
        terminal_role=role,
    )


@pytest.mark.parametrize("role", ("P1", "P2"))
@pytest.mark.parametrize("endpoint", (None, Bus("BUS-1")))
def test_stacked_ct_target_accepts_only_explicit_primary_terminal_and_bus_or_unbound(endpoint, role):
    reference = _ct_reference(role)
    terminal = SimpleNamespace(role=role, endpoint=endpoint)
    equipment = SimpleNamespace(id="CT-1", terminals=(terminal,))
    network = SimpleNamespace(get_by_identity=lambda identity: equipment if identity == "CT-1" else None)

    resolved = ElectricalInsertionService._resolve_series_ct_targets(network, (reference,))

    assert resolved == {reference: terminal}


@pytest.mark.parametrize(
    "equipment_type,role",
    (
        (EquipmentType.PT, "primary_a"),
        (EquipmentType.CVT, "H1"),
        (EquipmentType.CURRENTTRANSFORMER, "S1"),
    ),
)
def test_stacked_series_insertion_rejects_shunt_or_secondary_terminal_targets(equipment_type, role):
    reference = EndpointReference.terminal(
        equipment_type=equipment_type,
        equipment_id="INSTRUMENT-1",
        terminal_role=role,
    )
    network = SimpleNamespace(get_by_identity=lambda _identity: pytest.fail("Unsupported target must fail before lookup."))

    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._resolve_series_ct_targets(network, (reference,))

    assert error.value.code == "INSERTION_TERMINAL_ENDPOINT_UNSUPPORTED"


def test_stacked_ct_target_rejects_non_bus_terminal_endpoint():
    reference = _ct_reference("P1")
    terminal = SimpleNamespace(role="P1", endpoint=object())
    network = SimpleNamespace(
        get_by_identity=lambda _identity: SimpleNamespace(id="CT-1", terminals=(terminal,))
    )

    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._resolve_series_ct_targets(network, (reference,))

    assert error.value.code == "INSERTION_CT_PRIMARY_TARGET_ENDPOINT_UNSUPPORTED"


def test_stacked_ct_target_rejects_missing_terminal_identity():
    reference = _ct_reference("P2")
    network = SimpleNamespace(
        get_by_identity=lambda _identity: SimpleNamespace(id="CT-1", terminals=())
    )

    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._resolve_series_ct_targets(network, (reference,))

    assert error.value.code == "INSERTION_CT_PRIMARY_TARGET_INVALID"
