from __future__ import annotations

import pytest

from core.solver.dynamics.component_contract import (
    DynamicComponentContractError,
    DynamicComponentEvaluation,
    DynamicComponentIdentity,
    DynamicInitializationResult,
    DynamicStageContext,
    DynamicStateDescriptor,
    DynamicTerminalOutput,
    validate_component_evaluation,
    validate_initialization,
)


class _MixedStateFixture:
    identity = DynamicComponentIdentity("G-1", "test.machine", "1.0")
    state_descriptors = (
        DynamicStateDescriptor("delta", "rad", 1.0, 0.0, "power-flow"),
        DynamicStateDescriptor("omega", "pu", 1.0, 0.0, "power-flow"),
        DynamicStateDescriptor("eqp", "pu", 1.0, 1.0, "power-flow"),
        DynamicStateDescriptor("edp", "pu", 1.0, 0.0, "power-flow"),
    )


def _output(terminal_id: str = "BUS-1") -> DynamicTerminalOutput:
    return DynamicTerminalOutput(
        terminal_id=terminal_id,
        terminal_voltage_pu=1.0 + 0.0j,
        current_injection_pu=0.1 - 0.02j,
        active_power_pu=0.1,
        reactive_power_pu=0.02,
        current_base_a=100.0,
        power_base_mva=100.0,
    )


def test_dynamic_state_descriptors_preserve_declared_order_and_metadata():
    component = _MixedStateFixture()

    assert tuple(item.name for item in component.state_descriptors) == (
        "delta", "omega", "eqp", "edp"
    )
    assert tuple(item.unit for item in component.state_descriptors) == (
        "rad", "pu", "pu", "pu"
    )


def test_stage_context_copies_and_freezes_external_inputs_and_voltages():
    voltages = {"BUS-1": 1.0 + 0.0j}
    inputs = {"mechanical_power": 0.8}
    context = DynamicStageContext(0.0, voltages, inputs, 3, {"study": "PF-1"})

    voltages["BUS-1"] = 0j
    inputs["mechanical_power"] = 0.0

    assert context.terminal_voltages_pu["BUS-1"] == 1.0 + 0.0j
    assert context.external_inputs_pu["mechanical_power"] == 0.8
    with pytest.raises(TypeError):
        context.external_inputs_pu["mechanical_power"] = 0.5


def test_evaluation_checks_mixed_state_dimension_and_unique_terminal_identity():
    component = _MixedStateFixture()
    state = (0.0, 0.0, 1.0, 0.0)
    valid = DynamicComponentEvaluation((0.0, 0.0, 0.0, 0.0), (_output(),))

    validate_component_evaluation(component, state, valid)

    duplicate = DynamicComponentEvaluation(
        (0.0, 0.0, 0.0, 0.0), (_output(), _output())
    )
    with pytest.raises(DynamicComponentContractError, match="twice"):
        validate_component_evaluation(component, state, duplicate)


def test_evaluation_rejects_derivative_dimension_mismatch():
    component = _MixedStateFixture()
    evaluation = DynamicComponentEvaluation((0.0, 0.0), (_output(),))

    with pytest.raises(DynamicComponentContractError, match="derivatives"):
        validate_component_evaluation(component, (0.0, 0.0, 1.0, 0.0), evaluation)


def test_terminal_output_rejects_unqualified_sign_convention():
    with pytest.raises(DynamicComponentContractError, match="sign convention"):
        DynamicTerminalOutput(
            terminal_id="BUS-1",
            terminal_voltage_pu=1.0 + 0j,
            current_injection_pu=0.1 + 0j,
            active_power_pu=0.1,
            reactive_power_pu=0.0,
            current_base_a=100.0,
            power_base_mva=100.0,
            sign_convention="unknown",
        )


def test_initialization_requires_explicit_verified_equilibrium():
    component = _MixedStateFixture()
    unverified = DynamicInitializationResult(
        state=(0.0, 0.0, 1.0, 0.0),
        equilibrium_residual_norm=1e-3,
        equilibrium_tolerance=1e-6,
        equilibrium_verified=False,
        provenance={"source": "approximate"},
    )
    with pytest.raises(DynamicComponentContractError, match="not equilibrium-verified"):
        validate_initialization(component, unverified)

    verified = DynamicInitializationResult(
        state=(0.0, 0.0, 1.0, 0.0),
        equilibrium_residual_norm=1e-9,
        equilibrium_tolerance=1e-6,
        equilibrium_verified=True,
        provenance={"source": "power-flow"},
    )
    validate_initialization(component, verified)


def test_state_and_electrical_bases_must_be_finite_and_positive():
    with pytest.raises(DynamicComponentContractError, match="greater than zero"):
        DynamicStateDescriptor("delta", "rad", 0.0, 0.0, "power-flow")
    with pytest.raises(DynamicComponentContractError, match="greater than zero"):
        _ = DynamicTerminalOutput(
            terminal_id="BUS-1",
            terminal_voltage_pu=1.0 + 0j,
            current_injection_pu=0.1 + 0j,
            active_power_pu=0.1,
            reactive_power_pu=0.0,
            current_base_a=0.0,
            power_base_mva=100.0,
        )



def test_component_terminal_binding_preserves_canonical_identity_and_provenance():
    from core.solver.dynamics.component_contract import DynamicComponentTerminalBinding

    binding = DynamicComponentTerminalBinding(
        component_id="GEN-1",
        equipment_id="GEN-1",
        equipment_type="generator",
        terminal_role="terminal",
        bus_id="BUS-1",
        project_id="PROJECT-1",
        activation_generation=2,
        topology_revision=7,
    )

    assert binding.terminal_identity == ("GEN-1", "terminal")
    assert binding.bus_id == "BUS-1"
    assert binding.topology_revision == 7


@pytest.mark.parametrize(
    "changes",
    [
        {"component_id": ""},
        {"equipment_id": ""},
        {"terminal_role": ""},
        {"bus_id": ""},
        {"project_id": ""},
        {"activation_generation": 0},
        {"topology_revision": -1},
    ],
)
def test_component_terminal_binding_rejects_missing_identity_or_stale_provenance(changes):
    from core.solver.dynamics.component_contract import DynamicComponentTerminalBinding

    values = dict(
        component_id="GEN-1",
        equipment_id="GEN-1",
        equipment_type="generator",
        terminal_role="terminal",
        bus_id="BUS-1",
        project_id="PROJECT-1",
        activation_generation=2,
        topology_revision=7,
    )
    values.update(changes)
    with pytest.raises(DynamicComponentContractError):
        DynamicComponentTerminalBinding(**values)



def test_dynamic_terminal_output_accepts_explicit_canonical_core_identity():
    from core.solver.dynamics.component_contract import DynamicTerminalIdentity

    output = DynamicTerminalOutput(
        terminal_id="legacy-display-label",
        terminal_voltage_pu=1.0 + 0j,
        current_injection_pu=0.1 + 0j,
        active_power_pu=0.1,
        reactive_power_pu=0.0,
        current_base_a=100.0,
        power_base_mva=100.0,
        terminal_identity=DynamicTerminalIdentity("GEN-1", "terminal"),
    )

    assert output.terminal_identity.key == ("GEN-1", "terminal")


@pytest.mark.parametrize(
    "equipment_id,terminal_role",
    [("", "terminal"), ("GEN-1", ""), (" ", "terminal")],
)
def test_dynamic_terminal_identity_rejects_incomplete_core_identity(
    equipment_id, terminal_role
):
    from core.solver.dynamics.component_contract import DynamicTerminalIdentity

    with pytest.raises(DynamicComponentContractError):
        DynamicTerminalIdentity(equipment_id, terminal_role)


def test_component_evaluation_rejects_duplicate_typed_core_terminal_identity():
    from core.solver.dynamics.component_contract import DynamicTerminalIdentity

    component = _MixedStateFixture()
    first = _output("display-a")
    second = DynamicTerminalOutput(
        terminal_id="display-b",
        terminal_voltage_pu=1.0 + 0j,
        current_injection_pu=0.2 + 0j,
        active_power_pu=0.2,
        reactive_power_pu=0.0,
        current_base_a=100.0,
        power_base_mva=100.0,
        terminal_identity=DynamicTerminalIdentity("GEN-1", "terminal"),
    )
    # The first output is intentionally legacy: its opaque label must not be
    # treated as the same thing as a canonical Core terminal identity.
    validate_component_evaluation(
        component,
        (0.0, 0.0, 1.0, 0.0),
        DynamicComponentEvaluation((0.0, 0.0, 0.0, 0.0), (first, second)),
    )

    duplicate = DynamicComponentEvaluation(
        (0.0, 0.0, 0.0, 0.0),
        (second, second),
    )
    with pytest.raises(DynamicComponentContractError, match="twice"):
        validate_component_evaluation(
            component, (0.0, 0.0, 1.0, 0.0), duplicate
        )



def _binding(component_id="GEN-1", equipment_id="GEN-1", role="terminal"):
    from core.solver.dynamics.component_contract import DynamicComponentTerminalBinding

    return DynamicComponentTerminalBinding(
        component_id=component_id,
        equipment_id=equipment_id,
        equipment_type="generator",
        terminal_role=role,
        bus_id="BUS-1",
        project_id="PROJECT-1",
        activation_generation=2,
        topology_revision=7,
    )


def test_component_terminal_outputs_resolve_only_by_exact_canonical_binding():
    from core.solver.dynamics.component_contract import (
        DynamicTerminalIdentity,
        resolve_component_terminal_outputs,
    )

    output = DynamicTerminalOutput(
        terminal_id="display-label-is-not-the-identity",
        terminal_voltage_pu=1.0 + 0j,
        current_injection_pu=0.1 + 0j,
        active_power_pu=0.1,
        reactive_power_pu=0.0,
        current_base_a=100.0,
        power_base_mva=100.0,
        terminal_identity=DynamicTerminalIdentity("GEN-1", "terminal"),
    )
    resolved = resolve_component_terminal_outputs("GEN-1", (output,), (_binding(),))
    assert len(resolved) == 1
    assert resolved[0][1].bus_id == "BUS-1"


def test_component_terminal_output_resolution_rejects_legacy_opaque_labels():
    from core.solver.dynamics.component_contract import resolve_component_terminal_outputs

    with pytest.raises(DynamicComponentContractError, match="Legacy terminal_id"):
        resolve_component_terminal_outputs("GEN-1", (_output(),), (_binding(),))


def test_component_terminal_output_resolution_rejects_missing_or_ambiguous_bindings():
    from core.solver.dynamics.component_contract import (
        DynamicTerminalIdentity,
        resolve_component_terminal_outputs,
    )

    output = DynamicTerminalOutput(
        terminal_id="legacy-label",
        terminal_voltage_pu=1.0 + 0j,
        current_injection_pu=0.1 + 0j,
        active_power_pu=0.1,
        reactive_power_pu=0.0,
        current_base_a=100.0,
        power_base_mva=100.0,
        terminal_identity=DynamicTerminalIdentity("GEN-1", "terminal"),
    )
    with pytest.raises(DynamicComponentContractError, match="found 0"):
        resolve_component_terminal_outputs("GEN-1", (output,), ())
    with pytest.raises(DynamicComponentContractError, match="found 2"):
        resolve_component_terminal_outputs(
            "GEN-1", (output,), (_binding(), _binding())
        )
