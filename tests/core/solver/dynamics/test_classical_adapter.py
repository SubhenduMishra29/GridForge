from __future__ import annotations

import numpy as np
import pytest

from core.solver.dynamics.classical_adapter import ClassicalMachineContractAdapter
from core.solver.dynamics.component_contract import DynamicStageContext, validate_initialization
from core.solver.dynamics.machine_models import ClassicalSynchronousMachine


def make_adapter(omega=0.0):
    machine = ClassicalSynchronousMachine(
        "GEN-1", "BUS-1", H=4.0, Xd_prime=0.3, D=0.2,
        Efd=1.0, initial_omega=omega,
    )
    return ClassicalMachineContractAdapter(machine, "GEN-1:TERMINAL-A", 1000.0, 100.0)


def context(pm=0.0):
    return DynamicStageContext(
        0.25, {"BUS-1": 1.0 + 0j}, {"mechanical_power": pm},
        7, {"study_id": "TRANSIENT-1"},
    )


def test_classical_adapter_preserves_ordered_two_state_identity():
    adapter = make_adapter()
    assert adapter.identity.component_id == "GEN-1"
    assert adapter.identity.model_id == "gridforge.classical_synchronous_machine"
    assert tuple(x.name for x in adapter.state_descriptors) == ("delta", "omega")
    assert tuple(x.unit for x in adapter.state_descriptors) == ("rad", "pu")


def test_classical_adapter_derivatives_and_terminal_output_equal_legacy_model():
    adapter = make_adapter()
    state = np.asarray([0.12, 0.03])
    ctx = context(0.65)
    voltage = ctx.terminal_voltages_pu["BUS-1"]
    legacy_output = adapter.machine.electrical_output(state, voltage)
    legacy_derivative = adapter.machine.derivatives(
        state, voltage, mechanical_power=0.65,
        electrical_power=legacy_output.active_power, time=ctx.simulation_time,
    )
    result = adapter.evaluate(ctx, state)
    assert np.array_equal(np.asarray(result.derivatives), legacy_derivative)
    output = result.terminal_outputs[0]
    assert output.terminal_id == "GEN-1:TERMINAL-A"
    assert output.terminal_voltage_pu == legacy_output.terminal_voltage
    assert output.current_injection_pu == legacy_output.current
    assert output.active_power_pu == legacy_output.active_power
    assert output.reactive_power_pu == legacy_output.reactive_power
    assert output.current_base_a == 1000.0
    assert output.power_base_mva == 100.0
    assert output.sign_convention == "positive_into_network"


def test_initialization_verifies_only_measured_equilibrium():
    adapter = make_adapter()
    result = adapter.initialize(context())
    assert result.equilibrium_verified
    assert result.equilibrium_residual_norm == 0.0
    validate_initialization(adapter, result)

    moving = make_adapter(omega=0.02)
    unverified = moving.initialize(context())
    assert not unverified.equilibrium_verified
    assert unverified.equilibrium_residual_norm > unverified.equilibrium_tolerance
    with pytest.raises(ValueError, match="not equilibrium-verified"):
        validate_initialization(moving, unverified)


def test_adapter_fails_closed_for_missing_bus_or_mechanical_input():
    adapter = make_adapter()
    with pytest.raises(ValueError, match="BUS-1"):
        adapter.evaluate(DynamicStageContext(0.0, {}, {"mechanical_power": 0.0}, 0, {}), (0, 0))
    with pytest.raises(ValueError, match="mechanical_power"):
        adapter.evaluate(DynamicStageContext(0.0, {"BUS-1": 1+0j}, {}, 0, {}), (0, 0))


def test_adapter_requires_explicit_terminal_identity_and_positive_bases():
    machine = ClassicalSynchronousMachine("G", "B", H=4.0, Xd_prime=0.3)
    with pytest.raises(ValueError, match="terminal_id"):
        ClassicalMachineContractAdapter(machine, "", 100.0, 100.0)
    with pytest.raises(ValueError, match="current_base_a"):
        ClassicalMachineContractAdapter(machine, "T", 0.0, 100.0)
