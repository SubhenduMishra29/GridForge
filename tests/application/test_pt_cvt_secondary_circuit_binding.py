from types import SimpleNamespace

import pytest

from core.application.services.measurement_channel_service import MeasurementChannelService


def _channel():
    return SimpleNamespace(
        id="VOLT-CH-1",
        source_id="VT-1",
        source=SimpleNamespace(element_type="PT"),
        phase=SimpleNamespace(value="A"),
        source_terminal=SimpleNamespace(
            equipment_id="VT-1", terminal_role="secondary_a"
        ),
        secondary_terminal=SimpleNamespace(
            equipment_id="VT-1", terminal_role="secondary_b"
        ),
    )


def _circuit(*, state="IN_SERVICE", phase="A", transformer_id="VT-1",
             first_role="secondary_a", second_role="secondary_b"):
    return SimpleNamespace(
        id="VT-1-SEC-A",
        transformer_id=transformer_id,
        transformer_kind=SimpleNamespace(value="PT"),
        phase=phase,
        state=SimpleNamespace(value=state),
        secondary_a_terminal=SimpleNamespace(
            equipment_id="VT-1", terminal_role=first_role
        ),
        secondary_b_terminal=SimpleNamespace(
            equipment_id="VT-1", terminal_role=second_role
        ),
    )


def test_voltage_channel_requires_one_matching_in_service_physical_circuit():
    service = MeasurementChannelService()
    channel = _channel()
    circuit = _circuit()
    service.bind_instrumentation_wiring_provider(
        lambda: SimpleNamespace(voltage_transformer_secondary_circuits=(circuit,))
    )

    assert service._require_voltage_secondary_circuit(channel) is circuit


@pytest.mark.parametrize(
    "circuits",
    [
        (),
        (_circuit(state="OUT_OF_SERVICE"),),
        (_circuit(phase="B"),),
        (_circuit(first_role="secondary_a", second_role="secondary_a"),),
        (_circuit(), _circuit()),
    ],
)
def test_voltage_channel_rejects_missing_ambiguous_or_incompatible_physical_circuit(circuits):
    service = MeasurementChannelService()
    service.bind_instrumentation_wiring_provider(
        lambda: SimpleNamespace(voltage_transformer_secondary_circuits=circuits)
    )

    with pytest.raises(ValueError):
        service._require_voltage_secondary_circuit(_channel())


def test_wiring_inventory_cannot_orphan_an_existing_voltage_channel():
    service = MeasurementChannelService()
    channel = _channel()
    service._channels = {channel.id: channel}

    with pytest.raises(ValueError, match="Cannot remove, isolate or change"):
        service.validate_instrumentation_wiring_inventory(
            SimpleNamespace(voltage_transformer_secondary_circuits=())
        )


def test_wiring_inventory_accepts_the_channel_matching_in_service_circuit():
    service = MeasurementChannelService()
    channel = _channel()
    service._channels = {channel.id: channel}

    service.validate_instrumentation_wiring_inventory(
        SimpleNamespace(voltage_transformer_secondary_circuits=(_circuit(),))
    )
