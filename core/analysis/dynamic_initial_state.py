# ============================================================
# File: core/analysis/dynamic_initial_state.py
# GridForge V2 — Power Flow to Dynamics Initial State
# Author: Subhendu Mishra
# ============================================================
"""Canonical immutable Power Flow -> Dynamics initialization boundary."""

from __future__ import annotations

from dataclasses import dataclass
import cmath
import math
from typing import Any, Mapping

from core.solver.dynamics.machine_models import ClassicalMachineParameters
from core.solver.power_flow.input import PowerFlowInput
from core.solver.power_flow.result import PowerFlowResult


CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE = "classical_synchronous_machine"


@dataclass(frozen=True, slots=True)
class DynamicMachineModelDefinition:
    """Immutable dynamic model definition associated with one machine identity."""

    machine_id: str
    bus_id: str
    parameters: ClassicalMachineParameters
    mechanical_power: float
    model_type: str = "classical_synchronous_machine"

    def __post_init__(self) -> None:
        if not isinstance(self.machine_id, str) or not self.machine_id.strip():
            raise ValueError("machine_id must be a non-empty string.")
        if not isinstance(self.bus_id, str) or not self.bus_id.strip():
            raise ValueError("bus_id must be a non-empty string.")
        if not isinstance(self.parameters, ClassicalMachineParameters):
            raise TypeError("parameters must be ClassicalMachineParameters.")
        value = float(self.mechanical_power)
        if not math.isfinite(value):
            raise ValueError("mechanical_power must be finite.")
        if not isinstance(self.model_type, str) or not self.model_type.strip():
            raise ValueError("model_type must be a non-empty persisted engineering model identity.")
        normalized_model_type = self.model_type.strip()
        if normalized_model_type != CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE:
            raise ValueError(
                f"Dynamic machine {self.machine_id!r} declares unsupported model identity "
                f"{normalized_model_type!r}; supported identity is "
                f"{CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE!r}."
            )
        object.__setattr__(self, "machine_id", self.machine_id.strip())
        object.__setattr__(self, "bus_id", self.bus_id.strip())
        object.__setattr__(self, "mechanical_power", value)
        object.__setattr__(self, "model_type", normalized_model_type)


@dataclass(frozen=True, slots=True)
class DynamicInitialState:
    """Immutable dynamic operating point derived from a solved Power Flow."""

    machine_id: str
    bus_id: str
    terminal_voltage: complex
    electrical_power: complex
    mechanical_power: float
    rotor_angle: float
    speed_deviation: float
    internal_emf: complex
    state_vector: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.state_vector) != 2:
            raise ValueError("Classical dynamic state vector must contain [delta, omega].")
        if not all(math.isfinite(float(value)) for value in self.state_vector):
            raise ValueError("Dynamic state vector must contain finite values.")
        numeric_values = (
            self.terminal_voltage.real,
            self.terminal_voltage.imag,
            self.electrical_power.real,
            self.electrical_power.imag,
            self.internal_emf.real,
            self.internal_emf.imag,
            self.mechanical_power,
            self.rotor_angle,
            self.speed_deviation,
        )
        if not all(math.isfinite(float(value)) for value in numeric_values):
            raise ValueError("Dynamic initial state contains non-finite values.")
        object.__setattr__(self, "state_vector", tuple(float(value) for value in self.state_vector))


class DynamicInitialStatePreparation:
    """Prepare detached dynamic initial states from immutable study inputs."""

    @staticmethod
    def prepare(
        power_flow_result: PowerFlowResult,
        power_flow_input: PowerFlowInput,
        machine: DynamicMachineModelDefinition,
    ) -> DynamicInitialState:
        if not isinstance(power_flow_result, PowerFlowResult):
            raise TypeError("power_flow_result must be PowerFlowResult.")
        if not isinstance(power_flow_input, PowerFlowInput):
            raise TypeError("power_flow_input must be PowerFlowInput.")
        if not isinstance(machine, DynamicMachineModelDefinition):
            raise TypeError("machine must be DynamicMachineModelDefinition.")
        if not power_flow_result.success:
            raise ValueError("Power Flow must be successfully solved before Dynamics initialization.")
        if not power_flow_result.bus_ids:
            raise ValueError("Power Flow result must identify its bus ordering before Dynamics initialization.")
        if power_flow_result.bus_ids != power_flow_input.bus_ids:
            raise ValueError("Power Flow result bus ordering must match the prepared Power Flow input.")
        if power_flow_result.snapshot_id is None or power_flow_result.snapshot_id != power_flow_input.snapshot_id:
            raise ValueError("Power Flow result must originate from the exact input snapshot used for Dynamics initialization.")
        bus_count = len(power_flow_input.bus_ids)
        if len(power_flow_result.voltage_magnitudes) != bus_count:
            raise ValueError("Power Flow result voltage dimensions do not match the prepared input.")
        if len(power_flow_result.voltage_angles) != bus_count:
            raise ValueError("Power Flow result angle dimensions do not match the prepared input.")
        if len(power_flow_input.p_spec) != bus_count or len(power_flow_input.q_spec) != bus_count:
            raise ValueError("Power Flow input power dimensions do not match its bus ordering.")
        try:
            bus_index = power_flow_input.bus_ids.index(machine.bus_id)
        except ValueError as exc:
            raise ValueError(
                f"Dynamic machine bus '{machine.bus_id}' is absent from the Power Flow input."
            ) from exc

        magnitude = float(power_flow_result.voltage_magnitudes[bus_index])
        angle = float(power_flow_result.voltage_angles[bus_index])
        if not math.isfinite(magnitude) or magnitude <= 0.0:
            raise ValueError(f"Power Flow voltage magnitude for Bus '{machine.bus_id}' must be finite and positive.")
        if not math.isfinite(angle):
            raise ValueError(f"Power Flow voltage angle for Bus '{machine.bus_id}' must be finite.")
        terminal_voltage = cmath.rect(magnitude, angle)
        electrical_power = complex(
            power_flow_input.p_spec[bus_index],
            power_flow_input.q_spec[bus_index],
        )

        params = machine.parameters
        current = (
            electrical_power.conjugate() / terminal_voltage
            if abs(terminal_voltage) > 1e-12
            else 0.0j
        )
        internal_emf = terminal_voltage + 1j * params.Xd_prime * current
        rotor_angle = (
            float(cmath.phase(internal_emf))
            if abs(internal_emf) > 1e-12
            else params.initial_delta
        )
        speed_deviation = float(params.initial_omega)

        return DynamicInitialState(
            machine_id=machine.machine_id,
            bus_id=machine.bus_id,
            terminal_voltage=terminal_voltage,
            electrical_power=electrical_power,
            mechanical_power=machine.mechanical_power,
            rotor_angle=rotor_angle,
            speed_deviation=speed_deviation,
            internal_emf=internal_emf,
            state_vector=(rotor_angle, speed_deviation),
        )



    @staticmethod
    def prepare_equipment_operating_point(
        power_flow_result: PowerFlowResult,
        power_flow_input: PowerFlowInput,
        machine: DynamicMachineModelDefinition,
        operating_point: Mapping[str, Any],
        *,
        machine_base_mva: float,
        machine_rated_voltage_kv: float,
        system_base_mva: float,
        mechanical_power_basis: str,
        equilibrium_tolerance_pu: float = 1e-6,
    ) -> DynamicInitialState:
        """Prepare a classical-machine equilibrium from exact equipment P/Q and declared bases."""
        if not isinstance(power_flow_result, PowerFlowResult) or not isinstance(power_flow_input, PowerFlowInput):
            raise TypeError("Exact Power Flow result and input records are required.")
        if not isinstance(machine, DynamicMachineModelDefinition) or not isinstance(operating_point, Mapping):
            raise TypeError("A dynamic machine definition and equipment operating-point mapping are required.")
        if not power_flow_result.success or power_flow_result.snapshot_id != power_flow_input.snapshot_id:
            raise ValueError("Dynamic initialization requires the successful result from the exact Power Flow input snapshot.")
        if operating_point.get("power_flow_snapshot_id") != power_flow_input.snapshot_id:
            raise ValueError("Equipment operating point must belong to the exact Power Flow snapshot.")
        if operating_point.get("equipment_id") != machine.machine_id or operating_point.get("bus_id") != machine.bus_id:
            raise ValueError("Equipment operating-point identity and Bus must match the persisted dynamic-machine association.")
        if mechanical_power_basis != "machine_per_unit":
            raise ValueError("Mechanical power must explicitly declare machine_per_unit basis; legacy unspecified values are not accepted.")
        numeric = (machine_base_mva, machine_rated_voltage_kv, equilibrium_tolerance_pu)
        if any(isinstance(value, bool) or not math.isfinite(float(value)) or float(value) <= 0.0 for value in numeric):
            raise ValueError("Machine MVA base, rated kV base and equilibrium tolerance must be positive and finite.")
        if machine.model_type != CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE:
            raise ValueError("Equipment operating-point initialization supports only the classical synchronous-machine model.")
        if operating_point.get("equipment_type") not in {"SYNCHRONOUS_MACHINE", "SynchronousMachine"}:
            raise ValueError("Dynamic machine identity must resolve to a Core SynchronousMachine injection record.")
        rated_mva, rated_kv = operating_point.get("rated_power_mva"), operating_point.get("rated_voltage_kv")
        if rated_mva is None or rated_kv is None:
            raise ValueError("Core synchronous-machine rated MVA and rated line-to-line kV are required.")
        if not math.isclose(float(rated_mva), float(machine_base_mva), rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("Dynamic machine MVA base must match captured Core nameplate rated_power_mva.")
        if not math.isclose(float(rated_kv), float(machine_rated_voltage_kv), rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("Dynamic machine voltage base must match captured Core nameplate rated_voltage_kv.")
        p_mw, q_mvar = float(operating_point["p_mw"]), float(operating_point["q_mvar"])
        system_base, bus_base_kv = float(operating_point["system_base_mva"]), float(operating_point["terminal_voltage_base_kv"])
        vm_pu, va_rad = float(operating_point["terminal_voltage_magnitude_pu"]), float(operating_point["terminal_voltage_angle_rad"])
        if any(not math.isfinite(v) for v in (p_mw, q_mvar, system_base, bus_base_kv, vm_pu, va_rad)):
            raise ValueError("Equipment P/Q and Power Flow voltage/base evidence must be finite.")
        if system_base <= 0.0 or bus_base_kv <= 0.0 or vm_pu <= 0.0:
            raise ValueError("Power Flow system MVA, Bus kV and solved voltage magnitude must be positive.")
        if not math.isfinite(float(system_base_mva)) or float(system_base_mva) <= 0.0 or not math.isclose(system_base, float(system_base_mva), rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("Equipment operating-point system base differs from the prepared Power Flow study base.")
        bus_index = power_flow_input.bus_ids.index(machine.bus_id)
        if not math.isclose(vm_pu, float(power_flow_result.voltage_magnitudes[bus_index]), rel_tol=1e-9, abs_tol=1e-9) or not math.isclose(va_rad, float(power_flow_result.voltage_angles[bus_index]), rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("Equipment terminal voltage does not match the exact solved Power Flow Bus phasor.")
        # Core P/Q is positive into the network. Convert MW/MVAr to machine pu
        # and Bus pu voltage to the machine's rated line-to-line kV base.
        electrical_power = complex(p_mw, q_mvar) / float(machine_base_mva)
        terminal_voltage = cmath.rect(vm_pu * bus_base_kv / float(machine_rated_voltage_kv), va_rad)
        if abs(terminal_voltage) <= 1e-12:
            raise ValueError("Machine-base terminal voltage is too small for current reconstruction.")
        current = electrical_power.conjugate() / terminal_voltage
        params = machine.parameters
        internal_emf = terminal_voltage + 1j * params.Xd_prime * current
        if abs(internal_emf) <= 1e-12:
            raise ValueError("Derived internal EMF is too small for rotor-angle initialization.")
        rotor_angle, speed_deviation = float(cmath.phase(internal_emf)), float(params.initial_omega)

        # The classical solver model uses Efd as the fixed internal-EMF
        # magnitude. A Power Flow-derived rotor angle is not an equilibrium
        # for that model unless its authored Efd reproduces the same internal
        # EMF and terminal P/Q on the declared machine base.
        internal_emf_magnitude_residual = abs(float(params.Efd) - abs(internal_emf))
        if internal_emf_magnitude_residual > float(equilibrium_tolerance_pu):
            raise ValueError(
                "Classical-machine Efd does not reproduce the Power Flow-derived "
                f"internal-EMF magnitude on machine base: residual={internal_emf_magnitude_residual:.9g} pu."
            )
        model_internal_emf = complex(params.Efd) * cmath.exp(1j * rotor_angle)
        model_current = (model_internal_emf - terminal_voltage) / (1j * params.Xd_prime)
        model_electrical_power = terminal_voltage * model_current.conjugate()
        electrical_power_residual = abs(model_electrical_power - electrical_power)
        if electrical_power_residual > float(equilibrium_tolerance_pu):
            raise ValueError(
                "Classical-machine electrical output does not reproduce the exact "
                "Power Flow equipment P/Q on machine base: "
                f"complex-power residual={electrical_power_residual:.9g} pu."
            )

        mechanical_power = float(machine.mechanical_power)
        residual = mechanical_power - electrical_power.real - params.D * speed_deviation
        if abs(residual) > float(equilibrium_tolerance_pu):
            raise ValueError(f"Classical-machine initial state is not an equilibrium on machine base: mechanical/electrical residual={residual:.9g} pu.")
        return DynamicInitialState(
            machine_id=machine.machine_id, bus_id=machine.bus_id, terminal_voltage=terminal_voltage,
            electrical_power=electrical_power, mechanical_power=mechanical_power, rotor_angle=rotor_angle,
            speed_deviation=speed_deviation, internal_emf=internal_emf, state_vector=(rotor_angle, speed_deviation),
        )

__all__ = [
    "CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE",
    "DynamicMachineModelDefinition",
    "DynamicInitialState",
    "DynamicInitialStatePreparation",
]
