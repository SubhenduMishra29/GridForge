from __future__ import annotations

import pytest

from core.solver.dynamics.classical_adapter import ClassicalMachineContractAdapter
from core.solver.dynamics.component_contract import (
    DynamicComponentContractError, DynamicComponentEvaluation,
    DynamicComponentIdentity, DynamicStageContext, DynamicStateDescriptor,
)
from core.solver.dynamics.component_state_layout import DynamicComponentStateLayout
from core.solver.dynamics.machine_models import ClassicalSynchronousMachine


class FourStateComponent:
    identity = DynamicComponentIdentity("MOTOR-1", "test.four_state_motor", "1")
    state_descriptors = (
        DynamicStateDescriptor("flux_d", "pu", 1.0, 0.0, "test"),
        DynamicStateDescriptor("flux_q", "pu", 1.0, 0.0, "test"),
        DynamicStateDescriptor("speed", "pu", 1.0, 1.0, "test"),
        DynamicStateDescriptor("angle", "rad", 1.0, 0.0, "test"),
    )

    def evaluate(self, context, state):
        return DynamicComponentEvaluation(tuple(-float(value) for value in state), ())


def classical():
    machine = ClassicalSynchronousMachine("GEN-1", "BUS-1", H=4.0, Xd_prime=0.3)
    return ClassicalMachineContractAdapter(machine, "GEN-1:T1", 1000.0, 100.0)


def stage_context():
    return DynamicStageContext(0.0, {"BUS-1": 1.0 + 0j}, {"mechanical_power": 0.0}, 1, {})


def test_mixed_two_and_four_state_layout_has_deterministic_input_order():
    layout = DynamicComponentStateLayout((classical(), FourStateComponent()))
    assert layout.component_ids == ("GEN-1", "MOTOR-1")
    assert [(item.start, item.stop) for item in layout.slices] == [(0, 2), (2, 6)]
    assert layout.total_state_size == 6
    assert layout.get_slice("MOTOR-1").size == 4


def test_mixed_state_pack_unpack_round_trip_is_ordered_and_immutable():
    layout = DynamicComponentStateLayout((classical(), FourStateComponent()))
    packed = layout.pack_states({
        "GEN-1": (0.1, 0.2),
        "MOTOR-1": (1.0, 2.0, 3.0, 4.0),
    })
    assert packed == (0.1, 0.2, 1.0, 2.0, 3.0, 4.0)
    unpacked = layout.unpack_states(packed)
    assert unpacked["GEN-1"] == (0.1, 0.2)
    assert unpacked["MOTOR-1"] == (1.0, 2.0, 3.0, 4.0)
    with pytest.raises(TypeError):
        unpacked["GEN-1"] = (0.0, 0.0)


def test_mixed_component_derivative_assembly_uses_each_declared_state_size():
    generator = classical()
    motor = FourStateComponent()
    layout = DynamicComponentStateLayout((generator, motor))
    state = layout.pack_states({
        "GEN-1": (0.0, 0.0),
        "MOTOR-1": (1.0, 2.0, 3.0, 4.0),
    })
    evaluations = {
        "GEN-1": generator.evaluate(stage_context(), (0.0, 0.0)),
        "MOTOR-1": motor.evaluate(stage_context(), (1.0, 2.0, 3.0, 4.0)),
    }
    derivative = layout.assemble_derivatives(state, evaluations)
    assert len(derivative) == 6
    assert derivative[:2] == evaluations["GEN-1"].derivatives
    assert derivative[2:] == (-1.0, -2.0, -3.0, -4.0)


def test_layout_rejects_duplicate_identity_and_mismatched_state_keys():
    generator = classical()
    with pytest.raises(DynamicComponentContractError, match="Duplicate"):
        DynamicComponentStateLayout((generator, generator))
    layout = DynamicComponentStateLayout((generator, FourStateComponent()))
    with pytest.raises(DynamicComponentContractError, match="missing"):
        layout.pack_states({"GEN-1": (0.0, 0.0)})
    with pytest.raises(DynamicComponentContractError, match="requires 4"):
        layout.pack_states({"GEN-1": (0.0, 0.0), "MOTOR-1": (1.0, 2.0)})


def test_layout_rejects_wrong_derivative_dimensions_and_missing_evaluations():
    generator = classical()
    motor = FourStateComponent()
    layout = DynamicComponentStateLayout((generator, motor))
    state = (0.0, 0.0, 1.0, 2.0, 3.0, 4.0)
    with pytest.raises(DynamicComponentContractError, match="identities mismatch"):
        layout.assemble_derivatives(state, {"GEN-1": generator.evaluate(stage_context(), (0.0, 0.0))})
    bad = DynamicComponentEvaluation((1.0,), ())
    with pytest.raises(DynamicComponentContractError, match="derivatives"):
        layout.assemble_derivatives(state, {
            "GEN-1": bad,
            "MOTOR-1": motor.evaluate(stage_context(), (1.0, 2.0, 3.0, 4.0)),
        })


def test_layout_rejects_non_finite_global_state_and_unknown_component():
    layout = DynamicComponentStateLayout((classical(), FourStateComponent()))
    with pytest.raises(DynamicComponentContractError, match="non-finite"):
        layout.unpack_states((0.0, 0.0, 1.0, 2.0, float("nan"), 4.0))
    with pytest.raises(DynamicComponentContractError, match="Unknown"):
        layout.get_slice("MISSING")
