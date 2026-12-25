"""Adapter exposing the legacy classical machine through the V1 contract."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .component_contract import (
    DynamicComponentEvaluation, DynamicComponentIdentity,
    DynamicInitializationResult, DynamicStageContext,
    DynamicStateDescriptor, DynamicTerminalOutput,
    validate_component_evaluation,
)
from .machine_models import ClassicalSynchronousMachine


@dataclass(frozen=True, slots=True)
class ClassicalMachineContractAdapter:
    """Contract view over one existing classical synchronous machine."""

    machine: ClassicalSynchronousMachine
    terminal_id: str
    current_base_a: float
    power_base_mva: float
    equilibrium_tolerance: float = 1e-8
    model_version: str = "1"

    def __post_init__(self) -> None:
        if not self.terminal_id.strip():
            raise ValueError("terminal_id cannot be empty.")
        for name, value in (
            ("current_base_a", self.current_base_a),
            ("power_base_mva", self.power_base_mva),
            ("equilibrium_tolerance", self.equilibrium_tolerance),
        ):
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and greater than zero.")
        if not self.model_version.strip():
            raise ValueError("model_version cannot be empty.")

    @property
    def identity(self) -> DynamicComponentIdentity:
        return DynamicComponentIdentity(
            component_id=self.machine.machine_id,
            model_id="gridforge.classical_synchronous_machine",
            model_version=self.model_version,
        )

    @property
    def state_descriptors(self) -> tuple[DynamicStateDescriptor, ...]:
        parameters = self.machine.parameters
        return (
            DynamicStateDescriptor(
                name="delta", unit="rad", base=1.0,
                initial_value=parameters.initial_delta,
                initial_value_provenance="ClassicalMachineParameters.initial_delta",
            ),
            DynamicStateDescriptor(
                name="omega", unit="pu", base=1.0,
                initial_value=parameters.initial_omega,
                initial_value_provenance="ClassicalMachineParameters.initial_omega",
            ),
        )

    def initialize(self, context: DynamicStageContext) -> DynamicInitializationResult:
        try:
            voltage = context.terminal_voltages_pu[self.machine.bus_id]
            mechanical_power = context.external_inputs_pu["mechanical_power"]
        except KeyError as exc:
            raise ValueError(f"Missing required initialization input: {exc.args[0]}.") from exc
        state = self.machine.initial_state(
            terminal_voltage=voltage, mechanical_power=mechanical_power,
            time=context.simulation_time,
        )
        output = self.machine.electrical_output(
            state=state, terminal_voltage=voltage, time=context.simulation_time,
        )
        derivatives = self.machine.derivatives(
            state=state, terminal_voltage=voltage,
            mechanical_power=mechanical_power, electrical_power=output.active_power,
            time=context.simulation_time,
        )
        residual = float(np.linalg.norm(derivatives, ord=2))
        return DynamicInitializationResult(
            state=tuple(float(value) for value in state),
            equilibrium_residual_norm=residual,
            equilibrium_tolerance=self.equilibrium_tolerance,
            equilibrium_verified=residual <= self.equilibrium_tolerance,
            provenance={
                "initializer": "ClassicalSynchronousMachine.initial_state",
                "residual": "Euclidean norm of classical derivative vector",
                "topology_revision": str(context.topology_revision),
            },
        )

    def evaluate(
        self, context: DynamicStageContext, state: Sequence[float]
    ) -> DynamicComponentEvaluation:
        try:
            voltage = context.terminal_voltages_pu[self.machine.bus_id]
            mechanical_power = context.external_inputs_pu["mechanical_power"]
        except KeyError as exc:
            raise ValueError(f"Missing required stage input: {exc.args[0]}.") from exc
        local_state = np.asarray(tuple(state), dtype=float)
        electrical = self.machine.electrical_output(
            state=local_state, terminal_voltage=voltage, time=context.simulation_time,
        )
        derivative = self.machine.derivatives(
            state=local_state, terminal_voltage=voltage,
            mechanical_power=mechanical_power, electrical_power=electrical.active_power,
            time=context.simulation_time,
        )
        result = DynamicComponentEvaluation(
            derivatives=tuple(float(value) for value in derivative),
            terminal_outputs=(DynamicTerminalOutput(
                terminal_id=self.terminal_id,
                terminal_voltage_pu=electrical.terminal_voltage,
                current_injection_pu=electrical.current,
                active_power_pu=electrical.active_power,
                reactive_power_pu=electrical.reactive_power,
                current_base_a=self.current_base_a,
                power_base_mva=self.power_base_mva,
            ),),
        )
        validate_component_evaluation(self, local_state, result)
        return result


__all__ = ["ClassicalMachineContractAdapter"]
