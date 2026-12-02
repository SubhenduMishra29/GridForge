import pytest

from core.model import EndpointReference, EquipmentType
from core.network import (
    TopologyEndpointReference,
    VoltageInstrumentMeasurementAssociation,
)


def _association(*, instrument_type="PT", instrument_id="VT-1"):
    if instrument_type == "PT":
        roles = ("primary_a", "primary_b", "secondary_a", "secondary_b")
        equipment_type = EquipmentType.PT
    else:
        roles = ("H1", "H2", "X1", "X2")
        equipment_type = EquipmentType.CVT
    references = tuple(
        EndpointReference.terminal(
            equipment_type=equipment_type,
            equipment_id=instrument_id,
            terminal_role=role,
        )
        for role in roles
    )
    primary_a = TopologyEndpointReference.from_terminal(references[0])
    primary_b = TopologyEndpointReference.from_terminal(references[1])
    return VoltageInstrumentMeasurementAssociation(
        instrument_id=instrument_id,
        instrument_type=instrument_type,
        primary_a_terminal_reference=references[0],
        primary_a_component=(primary_a,),
        primary_b_terminal_reference=references[1],
        primary_b_component=(primary_b,),
        secondary_a_terminal_reference=references[2],
        secondary_b_terminal_reference=references[3],
        in_service=True,
        topology_revision=7,
    )


@pytest.mark.parametrize("instrument_type", ["PT", "CVT"])
def test_voltage_instrument_association_preserves_all_four_canonical_terminals(instrument_type):
    association = _association(instrument_type=instrument_type)

    assert association.instrument_type == instrument_type
    assert association.primary_a_terminal_reference.terminal_role == (
        "primary_a" if instrument_type == "PT" else "H1"
    )
    assert association.primary_b_terminal_reference.terminal_role == (
        "primary_b" if instrument_type == "PT" else "H2"
    )
    assert association.secondary_a_terminal_reference.terminal_role == (
        "secondary_a" if instrument_type == "PT" else "X1"
    )
    assert association.secondary_b_terminal_reference.terminal_role == (
        "secondary_b" if instrument_type == "PT" else "X2"
    )
    assert association.topology_revision == 7


def test_voltage_instrument_association_rejects_primary_side_component_collapse():
    association = _association()
    with pytest.raises(ValueError, match="distinct"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id,
            instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=association.primary_a_component,
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_a_component,
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=association.secondary_b_terminal_reference,
            in_service=True,
            topology_revision=7,
        )


def test_voltage_instrument_association_rejects_secondary_terminal_identity_mismatch():
    association = _association()
    wrong_secondary = EndpointReference.terminal(
        equipment_type=EquipmentType.PT,
        equipment_id="OTHER-VT",
        terminal_role="secondary_b",
    )
    with pytest.raises(ValueError, match="secondary_b_terminal_reference"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id,
            instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=association.primary_a_component,
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_b_component,
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=wrong_secondary,
            in_service=True,
            topology_revision=7,
        )


def test_voltage_instrument_association_rejects_junction_traversal():
    association = _association()
    junction = TopologyEndpointReference.junction("J-1")
    with pytest.raises(ValueError, match="Junction"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id,
            instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=(association.primary_a_component[0], junction),
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_b_component,
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=association.secondary_b_terminal_reference,
            in_service=True,
            topology_revision=7,
        )
