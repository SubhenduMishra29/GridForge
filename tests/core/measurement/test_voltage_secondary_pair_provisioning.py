import pytest

from core.measurement.measurement_channel import MeasurementSignalType
from core.measurement.measurement_provisioning import MeasurementProvisioning
from core.model import CVT, PT, EndpointReference, EquipmentType


def _reference(equipment_type, equipment_id, role):
    return EndpointReference.terminal(
        equipment_type=equipment_type,
        equipment_id=equipment_id,
        terminal_role=role,
    )


@pytest.mark.parametrize(
    ("source", "equipment_type", "positive_role", "return_role"),
    [
        (PT("PT-1"), EquipmentType.PT, "secondary_a", "secondary_b"),
        (CVT("CVT-1"), EquipmentType.CVT, "X1", "X2"),
    ],
)
def test_voltage_provisioning_retains_complete_complementary_secondary_pair(
    source, equipment_type, positive_role, return_role
):
    positive = _reference(equipment_type, source.id, positive_role)
    return_terminal = _reference(equipment_type, source.id, return_role)

    channel = MeasurementProvisioning.provision_channel(
        source=source,
        source_terminal=getattr(source, "secondary_a_terminal", None)
        or getattr(source, "x1_terminal", None),
        source_terminal_reference=positive,
        secondary_terminal=getattr(source, "secondary_b_terminal", None)
        or getattr(source, "x2_terminal", None),
        secondary_terminal_reference=return_terminal,
        channel_id="VOLTAGE-1",
        signal_type=MeasurementSignalType.VOLTAGE,
        phase=__import__("core.measurement.measurement_channel", fromlist=["MeasurementPhase"]).MeasurementPhase.A,
        unit="V",
        nominal_value=110.0,
    )

    assert channel.source_terminal == positive
    assert channel.secondary_terminal == return_terminal


def test_voltage_provisioning_rejects_incomplete_pair():
    source = PT("PT-INCOMPLETE")
    positive = _reference(EquipmentType.PT, source.id, "secondary_a")

    with pytest.raises(ValueError, match="supplied together"):
        MeasurementProvisioning.provision_channel(
            source=source,
            source_terminal=source.secondary_a_terminal,
            source_terminal_reference=positive,
            channel_id="VOLTAGE-INCOMPLETE",
            signal_type=MeasurementSignalType.VOLTAGE,
        )


def test_voltage_provisioning_rejects_wrong_return_terminal_role():
    source = PT("PT-WRONG-RETURN")
    positive = _reference(EquipmentType.PT, source.id, "secondary_a")
    wrong_return = _reference(EquipmentType.PT, source.id, "secondary_a")

    with pytest.raises(ValueError, match="distinct"):
        MeasurementProvisioning.provision_channel(
            source=source,
            source_terminal=source.secondary_a_terminal,
            source_terminal_reference=positive,
            secondary_terminal=source.secondary_a_terminal,
            secondary_terminal_reference=wrong_return,
            channel_id="VOLTAGE-WRONG",
            signal_type=MeasurementSignalType.VOLTAGE,
        )


def test_voltage_provisioning_rejects_mixed_equipment_pair():
    source = PT("PT-MIXED")
    positive = _reference(EquipmentType.PT, source.id, "secondary_a")
    foreign_return = _reference(EquipmentType.PT, "PT-OTHER", "secondary_b")

    with pytest.raises(ValueError, match="same source"):
        MeasurementProvisioning.provision_channel(
            source=source,
            source_terminal=source.secondary_a_terminal,
            source_terminal_reference=positive,
            secondary_terminal=source.secondary_b_terminal,
            secondary_terminal_reference=foreign_return,
            channel_id="VOLTAGE-MIXED",
            signal_type=MeasurementSignalType.VOLTAGE,
        )
