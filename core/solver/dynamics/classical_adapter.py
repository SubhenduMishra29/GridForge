"""Adapter exposing the legacy classical machine through the V1 contract."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .component_contract import (
    DynamicComponentEvaluation, DynamicComponentIdentity,
    DynamicInitializationResult, DynamicStageContext,
    DynamicStateDescriptor, DynamicTerminalIdentity, DynamicTerminalOutput,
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
    phase_sequence: str | None = None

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
        if self.phase_sequence is not None and self.phase_sequence not in {"ABC", "ACB"}:
            raise ValueError("phase_sequence must be explicitly ABC or ACB when supplied.")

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

    def _stage_inputs(
        self, context: DynamicStageContext
    ) -> tuple[complex, float, DynamicTerminalIdentity, float]:
        """Resolve voltage and inputs only from the exact prepared Core terminal."""
        import json

        provenance = context.provenance
        equipment_id = provenance.get("equipment_id", "")
        terminal_role = provenance.get("terminal_role", "")
        if not equipment_id or not terminal_role:
            raise ValueError("Classical-machine stage requires exact Core equipment and terminal-role provenance.")
        identity = DynamicTerminalIdentity(equipment_id, terminal_role)
        terminal_key = json.dumps(
            [identity.equipment_id, identity.terminal_role],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        if context.terminal_bus_ids:
            if set(context.terminal_bus_ids) != {terminal_key}:
                raise ValueError("Classical-machine stage requires exactly one canonical terminal-to-Bus binding.")
            bus_id = context.terminal_bus_ids[terminal_key]
        else:
            # The factory's initial Power Flow context carries the exact Bus
            # identity in provenance; subsequent DAE stages carry the explicit
            # terminal-to-Bus map. Neither path resolves by display label.
            bus_id = provenance.get("bus_id", "")
        if bus_id != provenance.get("bus_id") or bus_id != self.machine.bus_id:
            raise ValueError("Classical-machine terminal Bus does not match its exact prepared equipment binding.")
        if context.terminal_voltage_bases_kv:
            if set(context.terminal_voltage_bases_kv) != {terminal_key}:
                raise ValueError("Classical-machine stage requires exactly one terminal voltage-base binding.")
            voltage_base = context.terminal_voltage_bases_kv[terminal_key]
        else:
            try:
                voltage_base = float(provenance["bus_voltage_base_kv"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("Classical-machine stage lacks its exact Power Flow voltage base.") from exc
        if terminal_key in context.terminal_voltages_pu:
            voltage = context.terminal_voltages_pu[terminal_key]
        elif bus_id in context.terminal_voltages_pu:
            voltage = context.terminal_voltages_pu[bus_id]
        else:
            raise ValueError("Classical-machine stage has no voltage for its exact bound terminal Bus.")
        try:
            captured_base = float(
                provenance.get("bus_voltage_base_kv", provenance["voltage_base_kv"])
                if "bus_voltage_base_kv" not in provenance
                else provenance["bus_voltage_base_kv"]
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Classical-machine stage lacks its captured Power Flow voltage base.") from exc
        if not np.isclose(voltage_base, captured_base, rtol=1e-9, atol=1e-12):
            raise ValueError("Classical-machine terminal voltage base does not match the captured Power Flow provenance.")
        if provenance.get("component_id") != self.machine.machine_id:
            raise ValueError("Classical-machine component identity does not match the prepared stage provenance.")
        try:
            mechanical_power = float(context.external_inputs_pu["mechanical_power"])
        except KeyError as exc:
            raise ValueError("Classical-machine stage requires explicit mechanical_power input.") from exc
        return complex(voltage), float(voltage_base), identity, mechanical_power

    def _phase_sequence(self, context: DynamicStageContext) -> str:
        value = context.provenance.get("phase_sequence", self.phase_sequence)
        if value not in {"ABC", "ACB"}:
            raise ValueError("Classical-machine phase sequence must be explicitly supplied by captured provenance or model configuration.")
        return value

    def initialize(self, context: DynamicStageContext) -> DynamicInitializationResult:
        try:
            voltage, voltage_base, _, mechanical_power = self._stage_inputs(context)
            electrical_power = complex(
                context.external_inputs_pu["electrical_power_p"],
                context.external_inputs_pu["electrical_power_q"],
            )
            phase_sequence = self._phase_sequence(context)
        except KeyError as exc:
            raise ValueError(f"Missing required classical-machine Power Flow input: {exc.args[0]}.") from exc
        if phase_sequence not in {"ABC", "ACB"}:
            raise ValueError("Classical-machine phase sequence must be explicitly declared as ABC or ACB.")
        state = self.machine.initial_state(
            terminal_voltage=voltage,
            electrical_power=electrical_power,
            mechanical_power=mechanical_power,
            time=context.simulation_time,
        )
        output = self.machine.electrical_output(
            state=state, terminal_voltage=voltage, time=context.simulation_time,
        )
        power_residual = abs(complex(output.active_power, output.reactive_power) - electrical_power)
        derivatives = self.machine.derivatives(
            state=state, terminal_voltage=voltage,
            mechanical_power=mechanical_power, electrical_power=output.active_power,
            time=context.simulation_time,
        )
        residual = max(float(np.linalg.norm(derivatives, ord=2)), float(power_residual))
        return DynamicInitializationResult(
            state=tuple(float(value) for value in state),
            equilibrium_residual_norm=residual,
            equilibrium_tolerance=self.equilibrium_tolerance,
            equilibrium_verified=residual <= self.equilibrium_tolerance,
            provenance={
                **dict(context.provenance),
                "initializer": "ClassicalSynchronousMachine.initial_state",
                "residual": "maximum of classical derivative norm and complex Power Flow P/Q residual",
                "component_model_version": self.model_version,
                "terminal_voltage_base_kv": format(voltage_base, ".17g"),
                "phase_sequence": phase_sequence,
            },
        )

    def evaluate(
        self, context: DynamicStageContext, state: Sequence[float]
    ) -> DynamicComponentEvaluation:
        try:
            voltage, voltage_base, terminal_identity, mechanical_power = self._stage_inputs(context)
            phase_sequence = self._phase_sequence(context)
        except KeyError as exc:
            raise ValueError(f"Missing required classical-machine stage input: {exc.args[0]}.") from exc
        if phase_sequence not in {"ABC", "ACB"}:
            raise ValueError("Classical-machine phase sequence must be explicitly declared as ABC or ACB.")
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
                terminal_identity=terminal_identity,
                terminal_voltage_pu=electrical.terminal_voltage,
                current_injection_pu=electrical.current,
                active_power_pu=electrical.active_power,
                reactive_power_pu=electrical.reactive_power,
                current_base_a=self.current_base_a,
                power_base_mva=self.power_base_mva,
                voltage_base_kv=voltage_base,
                base_convention="three_phase_line_to_line_rms",
                phase_sequence=phase_sequence,
            ),),
        )
        validate_component_evaluation(self, local_state, result)
        return result






class ClassicalSynchronousMachineFactory:
    """Exact-version factory for the contract-backed classical machine."""

    model_id = "gridforge.classical_synchronous_machine"
    model_version = "1"
    _required = frozenset({
        "bus_id", "H", "Xd_prime", "D", "Efd", "initial_delta",
        "initial_omega", "mechanical_power_pu", "power_base_mva",
        "phase_sequence", "equilibrium_tolerance",
    })

    def validate_configuration(self, configuration) -> None:
        if set(configuration) != self._required:
            missing = sorted(self._required - set(configuration))
            extra = sorted(set(configuration) - self._required)
            raise ValueError(
                f"Classical machine configuration must contain exactly the declared fields; "
                f"missing={missing!r}, extra={extra!r}."
            )
        if not isinstance(configuration["bus_id"], str) or not configuration["bus_id"].strip():
            raise ValueError("Classical machine bus_id must be an exact non-empty Bus identity.")
        if configuration["phase_sequence"] not in {"ABC", "ACB"}:
            raise ValueError("Classical machine phase_sequence must be explicitly ABC or ACB.")
        for key in self._required - {"bus_id", "phase_sequence"}:
            value = configuration[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value):
                raise ValueError(f"Classical machine configuration {key!r} must be finite numeric.")
        for key in ("H", "Xd_prime", "power_base_mva", "equilibrium_tolerance"):
            if float(configuration[key]) <= 0.0:
                raise ValueError(f"Classical machine configuration {key!r} must be positive.")
        if float(configuration["D"]) < 0.0 or float(configuration["Efd"]) < 0.0:
            raise ValueError("Classical machine D and Efd must be non-negative.")

    def create_component(self, association):
        from core.base.per_unit import PerUnitSystem

        configuration = association.configuration
        self.validate_configuration(configuration)
        machine = ClassicalSynchronousMachine(
            association.component_id,
            configuration["bus_id"],
            H=float(configuration["H"]),
            Xd_prime=float(configuration["Xd_prime"]),
            D=float(configuration["D"]),
            Efd=float(configuration["Efd"]),
            initial_delta=float(configuration["initial_delta"]),
            initial_omega=float(configuration["initial_omega"]),
        )
        power_base = float(configuration["power_base_mva"])
        voltage_base = None
        # The exact Core rated voltage is bound into the initialization context;
        # factory construction itself cannot substitute a guessed voltage base.
        return _ClassicalSynchronousMachineFactoryComponent(
            machine=machine,
            association=association,
            power_base_mva=power_base,
            phase_sequence=configuration["phase_sequence"],
            equilibrium_tolerance=float(configuration["equilibrium_tolerance"]),
        )


@dataclass(frozen=True, slots=True)
class _ClassicalSynchronousMachineFactoryComponent:
    machine: ClassicalSynchronousMachine
    association: object
    power_base_mva: float
    phase_sequence: str
    equilibrium_tolerance: float

    def __post_init__(self) -> None:
        from core.base.per_unit import PerUnitSystem
        if self.phase_sequence not in {"ABC", "ACB"}:
            raise ValueError("Classical machine phase sequence must be explicitly ABC or ACB.")
        if not np.isfinite(self.power_base_mva) or self.power_base_mva <= 0.0:
            raise ValueError("Classical machine power base must be positive and finite.")
        if not np.isfinite(self.equilibrium_tolerance) or self.equilibrium_tolerance <= 0.0:
            raise ValueError("Classical machine equilibrium tolerance must be positive and finite.")

    @property
    def identity(self):
        return ClassicalMachineContractAdapter(
            self.machine, "terminal", 1.0, self.power_base_mva,
            self.equilibrium_tolerance, self.association.model_version,
            self.phase_sequence,
        ).identity

    @property
    def state_descriptors(self):
        return ClassicalMachineContractAdapter(
            self.machine, "terminal", 1.0, self.power_base_mva,
            self.equilibrium_tolerance, self.association.model_version,
            self.phase_sequence,
        ).state_descriptors

    def _adapter(self, context):
        from core.base.per_unit import PerUnitSystem
        voltage_base = float(context.provenance.get("bus_voltage_base_kv", context.provenance.get("voltage_base_kv", "0")))
        if not np.isfinite(voltage_base) or voltage_base <= 0.0:
            raise ValueError("Classical machine factory requires the captured Core terminal voltage base.")
        try:
            equipment_rated_voltage = float(context.provenance["equipment_rated_voltage_kv"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                "Classical machine factory requires exact Core equipment rated-voltage provenance."
            ) from exc
        if not np.isfinite(equipment_rated_voltage) or equipment_rated_voltage <= 0.0:
            raise ValueError("Classical machine Core rated voltage must be positive and finite.")
        if not np.isclose(voltage_base, equipment_rated_voltage, rtol=1e-9, atol=1e-9):
            raise ValueError(
                "Classical machine rated line-to-line voltage base does not match its captured terminal Bus base; "
                "an explicit transformer/base-conversion model is required."
            )
        if context.provenance.get("bus_id") != self.machine.bus_id:
            raise ValueError("Classical machine configured Bus does not match the captured Core terminal binding.")
        if context.provenance.get("phase_sequence") != self.phase_sequence:
            raise ValueError("Classical machine phase sequence does not match its persisted configuration.")
        expected_power_base = float(context.provenance.get("equipment_rated_power_mva", "0"))
        if not np.isclose(self.power_base_mva, expected_power_base, rtol=1e-9, atol=1e-9):
            raise ValueError("Classical machine power base does not match the captured Core nameplate MVA.")
        current_base = PerUnitSystem(self.power_base_mva).i_base(voltage_base) * 1000.0
        return ClassicalMachineContractAdapter(
            self.machine, "terminal", current_base, self.power_base_mva,
            self.equilibrium_tolerance, self.association.model_version,
            self.phase_sequence,
        )

    def initialize(self, context):
        return self._adapter(context).initialize(context)

    def evaluate(self, context, state):
        return self._adapter(context).evaluate(context, state)


__all__ = ["ClassicalMachineContractAdapter", "ClassicalSynchronousMachineFactory"]

