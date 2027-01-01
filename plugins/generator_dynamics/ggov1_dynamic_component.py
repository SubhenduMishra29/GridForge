"""Canonical Core DAE adapter for the GGOV1 governor plugin blocks.

The plugin block composition remains solver-neutral. This adapter presents its
continuous state and same-stage mechanical-power output through GridForge's
canonical DynamicComponent protocol; it owns no clock, integrator, network
injection, Core machine state, or accepted-step checkpoint.
"""
from __future__ import annotations

from math import isclose, isfinite
import json
from typing import Callable, Sequence

from core.solver.dynamics.component_contract import (
    DynamicComponentEvaluation,
    DynamicComponentIdentity,
    DynamicInitializationResult,
    DynamicMechanicalPowerOutput,
    DynamicStageContext,
    DynamicStateDescriptor,
)

from .ggov1_component_contract import GGOV1GeneratorBinding
from .ggov1_execution import (
    GGOV1SampleInputs,
    GGOV1SampleStates,
    GGOV1SampledExecutionAdapter,
)


_STATE_GROUPS = ("pid", "acceleration", "temperature", "load_limiter", "actuator", "turbine")
_REQUIRED_CONTEXT_PROVENANCE = (
    "project_id",
    "activation_generation",
    "equipment_id",
    "terminal_role",
    "bus_id",
    "system_power_base_mva",
    "turbine_rating_mw",
)


class GGOV1DynamicComponentError(ValueError):
    """Raised when the GGOV1 adapter cannot prove an exact DAE-stage binding."""


class GGOV1DynamicComponent:
    control_only_stage = True
    """Expose one stateless GGOV1 block composition as a Core DynamicComponent.

    The caller supplies an already reconciled initial state and explicit
    equilibrium evidence. The DAE context supplies all operating signals,
    including the previous *accepted* FSR checkpoint; no stage evaluation
    advances that checkpoint.
    """

    def __init__(
        self,
        *,
        component_id: str,
        model_version: str,
        binding: GGOV1GeneratorBinding,
        execution: GGOV1SampledExecutionAdapter,
        initial_states: GGOV1SampleStates,
        initialization_provider: Callable[[DynamicStageContext], DynamicInitializationResult],
        initialization_source: str,
    ) -> None:
        if not isinstance(binding, GGOV1GeneratorBinding):
            raise TypeError("binding must be GGOV1GeneratorBinding")
        if not isinstance(execution, GGOV1SampledExecutionAdapter):
            raise TypeError("execution must be GGOV1SampledExecutionAdapter")
        if not isinstance(initial_states, GGOV1SampleStates):
            raise TypeError("initial_states must be GGOV1SampleStates")
        if not callable(initialization_provider):
            raise TypeError("initialization_provider must be callable")
        if not isinstance(initialization_source, str) or not initialization_source.strip():
            raise ValueError("initialization_source is required")
        if not isinstance(component_id, str) or not component_id.strip():
            raise ValueError("component_id is required")
        if not isinstance(model_version, str) or not model_version.strip():
            raise ValueError("model_version is required")
        self._identity = DynamicComponentIdentity(
            component_id=component_id.strip(),
            model_id="PSS_E_GGOV1",
            model_version=model_version.strip(),
        )
        if binding.component_id != self._identity.component_id:
            raise GGOV1DynamicComponentError("GGOV1 binding component_id differs from the canonical component identity.")
        self.binding = binding
        self.execution = execution
        self.initial_states = initial_states
        self._initialization_provider = initialization_provider
        self._initialization_source = initialization_source.strip()
        self._initialization: DynamicInitializationResult | None = None
        self._state_lengths = {
            "pid": len(execution.pid.state_names),
            "acceleration": len(execution.acceleration.state_names),
            "temperature": len(execution.temperature.state_names),
            "load_limiter": len(execution.load_limiter.state_names),
            "actuator": len(execution.actuator.state_names),
            "turbine": len(execution.turbine.state_names),
        }
        initial_values = self._flatten_states(initial_states)
        self._initial_values = initial_values
        self._state_descriptors = tuple(
            DynamicStateDescriptor(
                name=f"{group}.{state_name}",
                unit="pu",
                base=1.0,
                initial_value=value,
                initial_value_provenance=self._initialization_source,
            )
            for group in _STATE_GROUPS
            for state_name, value in zip(
                getattr(execution, group).state_names,
                getattr(initial_states, group),
                strict=True,
            )
        )

    @property
    def identity(self) -> DynamicComponentIdentity:
        return self._identity

    @property
    def state_descriptors(self) -> Sequence[DynamicStateDescriptor]:
        return self._state_descriptors

    def initialize(self, context: DynamicStageContext) -> DynamicInitializationResult:
        self._validate_binding_context(context)
        result = self._initialization_provider(context)
        if not isinstance(result, DynamicInitializationResult):
            raise TypeError("GGOV1 initialization provider must return DynamicInitializationResult.")
        if tuple(result.state) != self._initial_values:
            raise GGOV1DynamicComponentError("GGOV1 initialization result differs from the declared six-block initial state.")
        if not result.equilibrium_verified:
            raise GGOV1DynamicComponentError("GGOV1 initialization must carry verified equilibrium evidence.")
        if result.provenance.get("source") != self._initialization_source:
            raise GGOV1DynamicComponentError("GGOV1 initialization source does not match its configured evidence provider.")
        missing_provenance = tuple(
            key for key, value in context.provenance.items()
            if result.provenance.get(key) != value
        )
        if missing_provenance:
            raise GGOV1DynamicComponentError(
                "GGOV1 equilibrium evidence does not echo exact Power Flow provenance: "
                + ", ".join(sorted(missing_provenance))
            )
        self._initialization = result
        return result

    def transport_delay_input_from_state(
        self, state: Sequence[float], speed_deviation_pu: float
    ) -> float:
        """Return the un-delayed actuator fuel-flow signal for accepted history."""
        values = tuple(float(value) for value in state)
        if len(values) != len(self._state_descriptors) or not all(isfinite(value) for value in values):
            raise GGOV1DynamicComponentError("GGOV1 delay-history state does not match its finite local state layout.")
        cursor = 0
        groups = {}
        for group in _STATE_GROUPS:
            size = self._state_lengths[group]
            groups[group] = values[cursor:cursor + size]
            cursor += size
        states = GGOV1SampleStates(**groups)
        speed = float(speed_deviation_pu)
        if not isfinite(speed) or 1.0 + speed <= 0.0:
            raise GGOV1DynamicComponentError("GGOV1 delay-history shaft speed must be finite and positive.")
        valve = self.execution.actuator.output(states.actuator)
        return valve * self.execution.parameters.fuel_speed_multiplier(1.0 + speed)

    def evaluate(
        self,
        context: DynamicStageContext,
        state: Sequence[float],
    ) -> DynamicComponentEvaluation:
        self._validate_binding_context(context)
        values = tuple(float(value) for value in state)
        if len(values) != len(self._state_descriptors) or not all(isfinite(value) for value in values):
            raise GGOV1DynamicComponentError("GGOV1 local state does not match its declared finite state layout.")
        cursor = 0
        groups: dict[str, tuple[float, ...]] = {}
        for group in _STATE_GROUPS:
            size = self._state_lengths[group]
            groups[group] = values[cursor:cursor + size]
            cursor += size
        states = GGOV1SampleStates(**groups)

        inputs = context.external_inputs_pu
        required = (
            "electrical_power_pu",
            "speed_deviation_pu",
            "power_reference_pu",
            "supervisory_power_setpoint_pu",
            "sample_interval_s",
            "previous_selected_fuel_command_pu",
            "governor_output_feedback_pu",
        )
        missing = tuple(key for key in required if key not in inputs)
        if missing:
            raise GGOV1DynamicComponentError(
                "GGOV1 stage is missing required external inputs: " + ", ".join(missing)
            )
        sample_inputs = GGOV1SampleInputs(
            electrical_power_pu=inputs["electrical_power_pu"],
            speed_deviation_pu=inputs["speed_deviation_pu"],
            power_reference_pu=inputs["power_reference_pu"],
            supervisory_power_setpoint_pu=inputs["supervisory_power_setpoint_pu"],
            sample_interval_s=inputs["sample_interval_s"],
            previous_selected_fuel_command_pu=inputs["previous_selected_fuel_command_pu"],
            governor_output_feedback_pu=inputs["governor_output_feedback_pu"],
            delayed_fuel_flow_pu=inputs.get("delayed_fuel_flow_pu"),
        )
        result = self.execution.evaluate_sample(states, sample_inputs)
        system_power = (
            result.mechanical_power_pu
            * float(self.binding.turbine_rating_mw)
            / float(self.binding.system_base_mva)
        )
        output = DynamicMechanicalPowerOutput(
            component_id=self.identity.component_id,
            machine_id=self.binding.machine_id,
            mechanical_power_pu=system_power,
            system_power_base_mva=float(self.binding.system_base_mva),
            project_id=context.provenance["project_id"],
            activation_generation=int(context.provenance["activation_generation"]),
            topology_revision=context.topology_revision,
            simulation_time=context.simulation_time,
            sign_convention="positive_into_machine",
        )
        derivatives = tuple(
            value
            for group in _STATE_GROUPS
            for value in getattr(result.derivatives, group)
        )
        return DynamicComponentEvaluation(
            derivatives=derivatives,
            terminal_outputs=(),
            mechanical_power_outputs=(output,),
            sampled_outputs={
                "selected_fuel_command_pu": result.decision.actuator_command_pu,
                "governor_output_feedback_pu": result.governor_request_pu,
            },
        )

    def _flatten_states(self, states: GGOV1SampleStates) -> tuple[float, ...]:
        return tuple(
            float(value)
            for group in _STATE_GROUPS
            for value in getattr(states, group)
        )

    def _validate_binding_context(self, context: DynamicStageContext) -> None:
        if not isinstance(context, DynamicStageContext):
            raise TypeError("context must be DynamicStageContext")
        provenance = context.provenance
        missing = tuple(key for key in _REQUIRED_CONTEXT_PROVENANCE if not provenance.get(key))
        if missing:
            raise GGOV1DynamicComponentError(
                "GGOV1 stage lacks exact binding provenance: " + ", ".join(missing)
            )
        expected_terminal_id = json.dumps(
            [self.binding.machine_id, str(provenance["terminal_role"])],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        expected = {
            "equipment_id": self.binding.machine_id,
            "bus_id": self.binding.bus_id,
        }
        mismatched = tuple(
            key for key, value in expected.items() if provenance.get(key) != value
        )
        if mismatched or self.binding.terminal_id != expected_terminal_id:
            raise GGOV1DynamicComponentError(
                "GGOV1 stage binding differs from the exact Core equipment/terminal/Bus identity."
            )
        if not isclose(
            float(provenance.get("system_power_base_mva", "nan")),
            float(self.binding.system_base_mva),
            rel_tol=1e-9,
            abs_tol=1e-12,
        ):
            raise GGOV1DynamicComponentError("GGOV1 context system MVA base differs from its explicit generator binding.")
        if not isclose(
            float(provenance.get("turbine_rating_mw", "nan")),
            float(self.binding.turbine_rating_mw),
            rel_tol=1e-9,
            abs_tol=1e-12,
        ):
            raise GGOV1DynamicComponentError("GGOV1 context turbine MW rating differs from its explicit generator binding.")


__all__ = ["GGOV1DynamicComponent", "GGOV1DynamicComponentError"]
