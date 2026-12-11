import pytest

from core.model.instrument_wiring import (
    VoltageTransformerKind,
    VoltageTransformerSecondaryCircuit,
    VoltageTransformerSecondaryState,
    WiringTerminalReference,
)


def _circuit(*, phase="A"):
    return VoltageTransformerSecondaryCircuit(
        id="CVT-1-SEC-A",
        transformer_kind=VoltageTransformerKind.CVT,
        transformer_id="CVT-1",
        phase=phase,
        secondary_a_terminal=WiringTerminalReference("CVT-1", "X1", "X1"),
        secondary_b_terminal=WiringTerminalReference("CVT-1", "X2", "X2"),
        a_carrier_ids=("CORE-A",),
        b_carrier_ids=("CORE-B",),
        a_destination_terminal_point_id="TB-A-01",
        b_destination_terminal_point_id="TB-B-01",
        fused_leg="A",
        fuse_accessory_id="FUSE-1",
        fuse_input_terminal_point_id="TB-A-02",
        fuse_output_terminal_point_id="TB-A-03",
        earth_accessory_id="EARTH-1",
        earth_secondary_terminal_point_id="TB-A-01",
        earth_pe_terminal_point_id="TB-PE-01",
        state=VoltageTransformerSecondaryState.UNKNOWN,
    )


@pytest.mark.parametrize("phase", ["a", " A ", "a "])
def test_voltage_transformer_secondary_phase_is_normalized_at_domain_boundary(phase):
    assert _circuit(phase=phase).phase == "A"


def test_voltage_transformer_secondary_phase_rejects_blank_identity():
    with pytest.raises(ValueError, match="phase"):
        _circuit(phase="   ")
