import pytest

from core.model import EndpointReference, EquipmentType
from core.network import TopologyEndpointReference, VoltageInstrumentMeasurementAssociation


def _association(*, instrument_type="PT", instrument_id="VT-1"):
    roles = (("primary_a", "primary_b", "secondary_a", "secondary_b")
             if instrument_type == "PT" else ("H1", "H2", "X1", "X2"))
    equipment_type = EquipmentType.PT if instrument_type == "PT" else EquipmentType.CVT
    refs = tuple(EndpointReference.terminal(
        equipment_type=equipment_type, equipment_id=instrument_id, terminal_role=role
    ) for role in roles)
    network_a = TopologyEndpointReference.from_bus(EndpointReference.bus("BUS-1", "attachment-0"))
    network_b = TopologyEndpointReference.from_bus(EndpointReference.bus("BUS-2", "attachment-1"))
    return VoltageInstrumentMeasurementAssociation(
        instrument_id=instrument_id, instrument_type=instrument_type,
        primary_a_terminal_reference=refs[0],
        primary_a_component=(TopologyEndpointReference.from_terminal(refs[0]), network_a),
        primary_a_network_endpoint=network_a, primary_a_conductor_role="A",
        primary_b_terminal_reference=refs[1],
        primary_b_component=(TopologyEndpointReference.from_terminal(refs[1]), network_b),
        primary_b_network_endpoint=network_b, primary_b_conductor_role="B",
        primary_connection_arrangement="PHASE_TO_PHASE",
        secondary_a_terminal_reference=refs[2], secondary_b_terminal_reference=refs[3],
        in_service=True, topology_revision=7,
    )


@pytest.mark.parametrize("instrument_type", ["PT", "CVT"])
def test_voltage_instrument_association_preserves_four_terminal_and_primary_mapping(instrument_type):
    association = _association(instrument_type=instrument_type)
    assert association.instrument_type == instrument_type
    assert association.primary_a_terminal_reference.terminal_role == ("primary_a" if instrument_type == "PT" else "H1")
    assert association.primary_b_terminal_reference.terminal_role == ("primary_b" if instrument_type == "PT" else "H2")
    assert association.secondary_a_terminal_reference.terminal_role == ("secondary_a" if instrument_type == "PT" else "X1")
    assert association.secondary_b_terminal_reference.terminal_role == ("secondary_b" if instrument_type == "PT" else "X2")
    assert association.primary_a_conductor_role == "A"
    assert association.primary_b_conductor_role == "B"
    assert association.primary_connection_arrangement == "PHASE_TO_PHASE"
    assert association.topology_revision == 7


def test_voltage_instrument_association_rejects_primary_side_component_collapse():
    association = _association()
    with pytest.raises(ValueError, match="distinct"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id, instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=association.primary_a_component,
            primary_a_network_endpoint=association.primary_a_network_endpoint,
            primary_a_conductor_role=association.primary_a_conductor_role,
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_a_component,
            primary_b_network_endpoint=association.primary_a_network_endpoint,
            primary_b_conductor_role="B", primary_connection_arrangement="PHASE_TO_PHASE",
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=association.secondary_b_terminal_reference,
            in_service=True, topology_revision=7,
        )


def test_voltage_instrument_association_rejects_secondary_terminal_identity_mismatch():
    association = _association()
    wrong = EndpointReference.terminal(
        equipment_type=EquipmentType.PT, equipment_id="OTHER-VT", terminal_role="secondary_b"
    )
    with pytest.raises(ValueError, match="secondary_b_terminal_reference"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id, instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=association.primary_a_component,
            primary_a_network_endpoint=association.primary_a_network_endpoint,
            primary_a_conductor_role=association.primary_a_conductor_role,
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_b_component,
            primary_b_network_endpoint=association.primary_b_network_endpoint,
            primary_b_conductor_role=association.primary_b_conductor_role,
            primary_connection_arrangement=association.primary_connection_arrangement,
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=wrong, in_service=True, topology_revision=7,
        )


def test_voltage_instrument_association_rejects_junction_traversal():
    association = _association()
    junction = TopologyEndpointReference.junction("J-1")
    with pytest.raises(ValueError, match="Junction"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id, instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=(association.primary_a_component[0], junction),
            primary_a_network_endpoint=association.primary_a_network_endpoint,
            primary_a_conductor_role=association.primary_a_conductor_role,
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_b_component,
            primary_b_network_endpoint=association.primary_b_network_endpoint,
            primary_b_conductor_role=association.primary_b_conductor_role,
            primary_connection_arrangement=association.primary_connection_arrangement,
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=association.secondary_b_terminal_reference,
            in_service=True, topology_revision=7,
        )


def test_voltage_instrument_association_rejects_phase_to_neutral_role_mismatch():
    association = _association()
    with pytest.raises(ValueError, match="arrangement"):
        VoltageInstrumentMeasurementAssociation(
            instrument_id=association.instrument_id, instrument_type=association.instrument_type,
            primary_a_terminal_reference=association.primary_a_terminal_reference,
            primary_a_component=association.primary_a_component,
            primary_a_network_endpoint=association.primary_a_network_endpoint,
            primary_a_conductor_role="A",
            primary_b_terminal_reference=association.primary_b_terminal_reference,
            primary_b_component=association.primary_b_component,
            primary_b_network_endpoint=association.primary_b_network_endpoint,
            primary_b_conductor_role="N", primary_connection_arrangement="PHASE_TO_PHASE",
            secondary_a_terminal_reference=association.secondary_a_terminal_reference,
            secondary_b_terminal_reference=association.secondary_b_terminal_reference,
            in_service=True, topology_revision=7,
        )
