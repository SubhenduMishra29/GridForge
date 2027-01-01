"""Exact-version Application factory for the canonical PSS/E GGOV1 adapter.

The factory accepts only explicit persisted parameters and six-block initial
states. Initialization is checked against the actual converged Power Flow
operating-point context; no default values or guessed equilibrium are supplied.
"""
from __future__ import annotations

from dataclasses import fields
import json
import math
from collections.abc import Mapping
from typing import Any

from core.analysis.dynamic_model_association import DynamicComponentModelAssociation
from core.solver.dynamics.component_contract import DynamicInitializationResult, DynamicStageContext

from .controllers import GGOV1Parameters
from .ggov1_acceleration import GGOV1AccelerationLimiter
from .ggov1_actuator import GGOV1ValveActuator
from .ggov1_component_contract import GGOV1GeneratorBinding
from .ggov1_dynamic_component import GGOV1DynamicComponent
from .ggov1_execution import GGOV1SampleStates, GGOV1SampledExecutionAdapter
from .ggov1_load_limiter import GGOV1LoadLimiter
from .ggov1_pid import GGOV1PIDGovernor
from .ggov1_temperature import GGOV1TemperatureMeasurement
from .ggov1_turbine import GGOV1TurbineFuelPath


PSS_E_GGOV1_MODEL_ID = "PSS_E_GGOV1"
PSS_E_GGOV1_MODEL_VERSION = "1.0.0"
_STATE_GROUPS = ("pid", "acceleration", "temperature", "load_limiter", "actuator", "turbine")
_INITIAL_INPUTS = (
    "power_reference_pu",
    "supervisory_power_setpoint_pu",
    "sample_interval_s",
    "previous_selected_fuel_command_pu",
    "governor_output_feedback_pu",
)


def _finite_number(value: Any, name: str, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite real number.")
    result = float(value)
    if not math.isfinite(result) or (positive and result <= 0.0):
        raise ValueError(f"{name} must be finite" + (" and positive." if positive else "."))
    return result


class GGOV1DynamicComponentModelFactory:
    """Build one exact PSS/E GGOV1 version from persisted project configuration."""

    model_id = PSS_E_GGOV1_MODEL_ID
    model_version = PSS_E_GGOV1_MODEL_VERSION

    _REQUIRED = frozenset({
        "machine_id", "bus_id", "terminal_role", "power_reference_pu", "supervisory_power_setpoint_pu", "turbine_rating_mw",
        "system_power_base_mva", "power_base_mva", "phase_sequence",
        "parameters", "initial_states", "initial_inputs",
        "pid_tracking_time_constant_s", "load_tracking_time_constant_s",
        "equilibrium_tolerance",
    })

    def validate_configuration(self, configuration: Mapping[str, Any]) -> None:
        if not isinstance(configuration, Mapping):
            raise TypeError("GGOV1 configuration must be a mapping.")
        missing = self._REQUIRED - set(configuration)
        if missing:
            raise ValueError(f"GGOV1 configuration is missing required fields: {sorted(missing)!r}.")
        for name in ("machine_id", "bus_id", "terminal_role"):
            value = configuration[name]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"GGOV1 {name} must be a canonical non-empty identity.")
        for name in ("power_reference_pu", "supervisory_power_setpoint_pu"):
            _finite_number(configuration[name], name)
        for name in ("turbine_rating_mw", "system_power_base_mva", "power_base_mva",
                     "pid_tracking_time_constant_s", "load_tracking_time_constant_s",
                     "equilibrium_tolerance"):
            _finite_number(configuration[name], name, positive=True)
        if configuration["phase_sequence"] not in {"ABC", "ACB"}:
            raise ValueError("GGOV1 phase_sequence must be explicitly ABC or ACB.")
        raw_parameters = configuration["parameters"]
        if not isinstance(raw_parameters, Mapping):
            raise TypeError("GGOV1 parameters must be a mapping.")
        parameter_names = {item.name for item in fields(GGOV1Parameters)}
        if set(raw_parameters) != parameter_names:
            raise ValueError(
                "GGOV1 parameter keys must exactly match the versioned GGOV1Parameters schema; "
                f"missing={sorted(parameter_names-set(raw_parameters))!r}, "
                f"unknown={sorted(set(raw_parameters)-parameter_names)!r}."
            )
        parameters = GGOV1Parameters(**dict(raw_parameters))
        if not math.isclose(parameters.turbine_rating_mw,
                            _finite_number(configuration["turbine_rating_mw"], "turbine_rating_mw"),
                            rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError("GGOV1 parameter turbine_rating_mw differs from its explicit equipment binding.")
        states = configuration["initial_states"]
        if not isinstance(states, Mapping) or set(states) != set(_STATE_GROUPS):
            raise ValueError("GGOV1 initial_states must define exactly pid, acceleration, temperature, load_limiter, actuator and turbine.")
        for group in _STATE_GROUPS:
            values = states[group]
            if not isinstance(values, (tuple, list)) or not values:
                raise ValueError(f"GGOV1 initial_states.{group} must be a non-empty numeric sequence.")
            for index, value in enumerate(values):
                _finite_number(value, f"initial_states.{group}[{index}]")
        inputs = configuration["initial_inputs"]
        if not isinstance(inputs, Mapping):
            raise TypeError("GGOV1 initial_inputs must be a mapping.")
        missing_inputs = set(_INITIAL_INPUTS) - set(inputs)
        if missing_inputs:
            raise ValueError(f"GGOV1 initial_inputs is missing required operating-point inputs: {sorted(missing_inputs)!r}.")
        for name in _INITIAL_INPUTS:
            _finite_number(inputs[name], f"initial_inputs.{name}", positive=(name == "sample_interval_s"))
        if not math.isclose(float(inputs["power_reference_pu"]), float(configuration["power_reference_pu"]), rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError("GGOV1 initial and runtime power_reference_pu values must match.")
        if not math.isclose(float(inputs["supervisory_power_setpoint_pu"]), float(configuration["supervisory_power_setpoint_pu"]), rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError("GGOV1 initial and runtime supervisory setpoints must match.")
        if parameters.engine_transport_time_constant_s > 0.0 and "delayed_fuel_flow_pu" not in inputs:
            raise ValueError(
                "GGOV1 Teng > 0 requires an explicit initial delayed_fuel_flow_pu "
                "consistent with the steady-state actuator fuel-flow signal."
            )
        if "delayed_fuel_flow_pu" in inputs:
            _finite_number(inputs["delayed_fuel_flow_pu"], "initial_inputs.delayed_fuel_flow_pu")

    def create_component(self, association: DynamicComponentModelAssociation) -> GGOV1DynamicComponent:
        if not isinstance(association, DynamicComponentModelAssociation):
            raise TypeError("association must be DynamicComponentModelAssociation.")
        if association.model_id != self.model_id or association.model_version != self.model_version:
            raise ValueError(
                "GGOV1 factory accepts only its exact registered model ID/version; "
                f"received {association.model_id!r} version {association.model_version!r}."
            )
        self.validate_configuration(association.configuration)
        cfg = association.configuration
        if str(cfg["machine_id"]) != association.equipment_id:
            raise ValueError("GGOV1 machine_id must equal the associated exact Core equipment identity.")
        parameters = GGOV1Parameters(**dict(cfg["parameters"]))
        states = GGOV1SampleStates(**{
            group: tuple(float(value) for value in cfg["initial_states"][group])
            for group in _STATE_GROUPS
        })
        pid = GGOV1PIDGovernor(parameters)
        acceleration = GGOV1AccelerationLimiter(parameters)
        temperature = GGOV1TemperatureMeasurement(parameters)
        load_limiter = GGOV1LoadLimiter(parameters)
        actuator = GGOV1ValveActuator(parameters)
        turbine = GGOV1TurbineFuelPath(parameters)
        for group, block, values in (
            ("pid", pid, states.pid), ("acceleration", acceleration, states.acceleration),
            ("temperature", temperature, states.temperature), ("load_limiter", load_limiter, states.load_limiter),
            ("actuator", actuator, states.actuator), ("turbine", turbine, states.turbine),
        ):
            block.validate_state(values)
        execution = GGOV1SampledExecutionAdapter(
            parameters, pid=pid, acceleration=acceleration, temperature=temperature,
            load_limiter=load_limiter, actuator=actuator, turbine=turbine,
            pid_tracking_time_constant_s=float(cfg["pid_tracking_time_constant_s"]),
            load_tracking_time_constant_s=float(cfg["load_tracking_time_constant_s"]),
        )
        terminal_id = json.dumps(
            [str(cfg["machine_id"]), str(cfg["terminal_role"])],
            ensure_ascii=False, separators=(",", ":"),
        )
        binding = GGOV1GeneratorBinding(
            component_id=association.component_id,
            machine_id=str(cfg["machine_id"]),
            bus_id=str(cfg["bus_id"]),
            terminal_id=terminal_id,
            turbine_rating_mw=float(cfg["turbine_rating_mw"]),
            system_base_mva=float(cfg["system_power_base_mva"]),
        )
        source = "converged_power_flow_operating_point"

        def initialize_from_power_flow(context: DynamicStageContext) -> DynamicInitializationResult:
            required_provenance = (
                "power_flow_snapshot_id", "source_revision", "equipment_power_p_mw",
                "equipment_power_convention", "equipment_rated_power_mva",
            )
            missing = tuple(key for key in required_provenance if not context.provenance.get(key))
            if missing:
                raise ValueError("GGOV1 equilibrium requires actual Power Flow evidence: " + ", ".join(missing))
            if context.provenance.get("equipment_power_convention") != "signed_Core_injection_mw_mvar":
                raise ValueError("GGOV1 Power Flow active-power sign convention is not the canonical Core injection convention.")
            power_flow_p_mw = float(context.provenance["equipment_power_p_mw"])
            power_flow_electrical_pu = power_flow_p_mw / binding.turbine_rating_mw
            if not math.isclose(
                float(context.external_inputs_pu.get("electrical_power_pu", float("nan"))),
                power_flow_electrical_pu, rel_tol=1e-9, abs_tol=1e-12,
            ):
                raise ValueError("GGOV1 electrical power input is not the exact signed Power Flow active-power injection on the turbine MW base.")
            if not math.isclose(float(context.provenance["system_power_base_mva"]),
                                binding.system_base_mva, rel_tol=1e-9, abs_tol=1e-12):
                raise ValueError("GGOV1 configured system base differs from the actual Power Flow base.")
            if not math.isclose(float(context.provenance["turbine_rating_mw"]),
                                binding.turbine_rating_mw, rel_tol=1e-9, abs_tol=1e-12):
                raise ValueError("GGOV1 configured turbine rating differs from the actual Power Flow binding.")
            inputs = dict(context.external_inputs_pu)
            for name in _INITIAL_INPUTS:
                inputs[name] = float(cfg["initial_inputs"][name])
            if "delayed_fuel_flow_pu" in cfg["initial_inputs"]:
                inputs["delayed_fuel_flow_pu"] = float(cfg["initial_inputs"]["delayed_fuel_flow_pu"])
            from .ggov1_execution import GGOV1SampleInputs
            if abs(float(inputs["speed_deviation_pu"])) > float(cfg["equilibrium_tolerance"]):
                raise ValueError("GGOV1 Power Flow equilibrium initialization requires nominal machine speed (zero speed deviation).")
            if parameters.engine_transport_time_constant_s > 0.0:
                initial_fuel_flow = execution.actuator.output(states.actuator) * parameters.fuel_speed_multiplier(
                    1.0 + float(inputs["speed_deviation_pu"])
                )
                if not math.isclose(
                    float(inputs["delayed_fuel_flow_pu"]), initial_fuel_flow,
                    rel_tol=1e-9, abs_tol=float(cfg["equilibrium_tolerance"]),
                ):
                    raise ValueError("GGOV1 initial delayed fuel flow must equal the steady-state actuator fuel-flow signal.")
            sample = execution.evaluate_sample(states, GGOV1SampleInputs(
                electrical_power_pu=float(inputs["electrical_power_pu"]),
                speed_deviation_pu=float(inputs["speed_deviation_pu"]),
                power_reference_pu=float(inputs["power_reference_pu"]),
                supervisory_power_setpoint_pu=float(inputs["supervisory_power_setpoint_pu"]),
                sample_interval_s=float(inputs["sample_interval_s"]),
                previous_selected_fuel_command_pu=float(inputs["previous_selected_fuel_command_pu"]),
                governor_output_feedback_pu=float(inputs["governor_output_feedback_pu"]),
                delayed_fuel_flow_pu=inputs.get("delayed_fuel_flow_pu"),
            ))
            derivatives = tuple(
                float(value) for group in _STATE_GROUPS
                for value in getattr(sample.derivatives, group)
            )
            electrical_power_pu = float(inputs["electrical_power_pu"])
            mechanical_power_balance_residual = abs(
                float(sample.mechanical_power_pu) - electrical_power_pu
            )
            fuel_command_balance_residual = abs(
                float(sample.decision.actuator_command_pu)
                - float(sample.actual_valve_position_pu)
            )
            governor_feedback_balance_residual = (
                abs(float(inputs["governor_output_feedback_pu"]) - float(sample.governor_request_pu))
                if parameters.rselect == -2 else 0.0
            )
            residual = max(
                max((abs(value) for value in derivatives), default=0.0),
                mechanical_power_balance_residual,
                fuel_command_balance_residual,
                governor_feedback_balance_residual,
            )
            tolerance = float(cfg["equilibrium_tolerance"])
            evidence = dict(context.provenance)
            evidence.update({
                "source": source,
                "model_id": self.model_id,
                "model_version": self.model_version,
                "equilibrium_method": "maximum_of_six_block_derivatives_mechanical_power_balance_fuel_command_balance_and_selected_governor_feedback_balance",
                "mechanical_power_balance_residual_pu": repr(mechanical_power_balance_residual),
                "fuel_command_balance_residual_pu": repr(fuel_command_balance_residual),
                "governor_feedback_balance_residual_pu": repr(governor_feedback_balance_residual),
                "equilibrium_tolerance": repr(tolerance),
                "selected_fuel_command_pu": repr(sample.decision.actuator_command_pu),
                "mechanical_power_turbine_base_pu": repr(sample.mechanical_power_pu),
            })
            return DynamicInitializationResult(
                state=tuple(value for group in _STATE_GROUPS for value in getattr(states, group)),
                equilibrium_residual_norm=residual,
                equilibrium_tolerance=tolerance,
                equilibrium_verified=residual <= tolerance,
                provenance=evidence,
            )

        return GGOV1DynamicComponent(
            component_id=association.component_id,
            model_version=association.model_version,
            binding=binding,
            execution=execution,
            initial_states=states,
            initialization_provider=initialize_from_power_flow,
            initialization_source=source,
        )


__all__ = [
    "PSS_E_GGOV1_MODEL_ID", "PSS_E_GGOV1_MODEL_VERSION",
    "GGOV1DynamicComponentModelFactory",
]
