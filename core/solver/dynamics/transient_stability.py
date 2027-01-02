# ============================================================
# File: core/solver/dynamics/transient_stability.py
# GridForge V2 — Transient Stability Solver
# Author: Subhendu Mishra
# ============================================================
"""Solver-level transient-stability simulation over the canonical DAE API."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from types import MappingProxyType
from typing import Callable, Mapping

import numpy as np

from .dae_solver import AlgebraicNetworkSolution, DAESolution, DAESolver
from .events import EventExecution, EventManager, EventSnapshotAcquisitionError, SimulationEvent
from core.model.conductor import ConductorRole, ConductorThermalModel
from core.model.distributed_conductor_thermal import DistributedConductorThermalModel


def _freeze_provenance_value(value: object) -> object:
    """Recursively detach provenance containers before publishing a result."""
    if isinstance(value, Mapping):
        return MappingProxyType({
            key: _freeze_provenance_value(item)
            for key, item in value.items()
        })
    if isinstance(value, (tuple, list)):
        return tuple(_freeze_provenance_value(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze_provenance_value(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class MachineFrequencyReadModel:
    """Immutable per-machine rotor-frequency samples derived from the DAE state."""

    time: np.ndarray
    samples: tuple[Mapping[str, float], ...]
    status: str
    nominal_frequency_hz: float | None
    unavailable_machines: Mapping[str, str] = field(default_factory=dict)
    coi_status: str = "UNAVAILABLE"
    island_samples: tuple[Mapping[str, float], ...] = ()
    island_statuses: tuple[Mapping[str, str], ...] = ()
    island_metadata: tuple[Mapping[str, Mapping[str, object]], ...] = ()
    base_convention: str = "H_i_times_machine_base_mva"
    frequency_unit: str = "Hz"
    speed_deviation_unit: str = "pu"
    machine_base_mva: Mapping[str, float] = field(default_factory=dict)
    machine_inertia_constants: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        time = np.asarray(self.time, dtype=float).copy()
        if time.ndim != 1 or not np.all(np.isfinite(time)):
            raise ValueError("Machine-frequency time must be a finite one-dimensional array.")
        if time.size and np.any(np.diff(time) <= 0.0):
            raise ValueError("Machine-frequency time samples must be strictly increasing.")
        if self.status not in {"AVAILABLE", "PARTIAL", "UNAVAILABLE"}:
            raise ValueError("Unsupported machine-frequency read-model status.")
        nominal = self.nominal_frequency_hz
        if nominal is not None:
            if isinstance(nominal, bool):
                raise TypeError("nominal_frequency_hz must be numeric or None.")
            nominal = float(nominal)
            if not math.isfinite(nominal) or nominal <= 0.0:
                raise ValueError("nominal_frequency_hz must be positive and finite.")
        samples = tuple(self.samples)
        if len(samples) != time.size:
            raise ValueError("Machine-frequency samples must align exactly with the time trajectory.")
        frozen_samples = []
        for index, sample in enumerate(samples):
            if not isinstance(sample, Mapping):
                raise TypeError("Each machine-frequency sample must be a mapping.")
            converted = {}
            for machine_id, raw in sample.items():
                key = str(machine_id).strip()
                value = float(raw)
                if not key or not math.isfinite(value):
                    raise ValueError(f"Machine-frequency sample {index} contains an invalid identity or value.")
                converted[key] = value
            frozen_samples.append(MappingProxyType(converted))
        unavailable = {}
        for machine_id, reason in self.unavailable_machines.items():
            key, message = str(machine_id).strip(), str(reason).strip()
            if not key or not message:
                raise ValueError("Unavailable machine-frequency diagnostics require identity and reason.")
            unavailable[key] = message
        if self.coi_status not in {"AVAILABLE", "PARTIAL", "UNAVAILABLE"}:
            raise ValueError("Unsupported island COI read-model status.")
        island_samples = tuple(self.island_samples) if self.island_samples else tuple({} for _ in range(time.size))
        island_statuses = tuple(self.island_statuses) if self.island_statuses else tuple({} for _ in range(time.size))
        island_metadata = tuple(self.island_metadata) if self.island_metadata else tuple({} for _ in range(time.size))
        if len(island_samples) != time.size or len(island_statuses) != time.size or len(island_metadata) != time.size:
            raise ValueError("Island COI values, statuses and membership metadata must align exactly with transient time samples.")
        frozen_island_samples = []
        frozen_island_statuses = []
        for index, sample in enumerate(island_samples):
            if not isinstance(sample, Mapping):
                raise TypeError("Each island COI sample must be a mapping.")
            converted = {}
            for island_id, raw in sample.items():
                key, value = str(island_id).strip(), float(raw)
                if not key or not math.isfinite(value) or value <= 0.0:
                    raise ValueError(f"Island COI sample {index} contains an invalid identity or non-positive/non-finite value.")
                converted[key] = value
            frozen_island_samples.append(MappingProxyType(converted))
        frozen_island_metadata = []
        for index, sample in enumerate(island_metadata):
            if not isinstance(sample, Mapping):
                raise TypeError("Each island membership sample must be a mapping.")
            converted = {}
            for island_id, raw in sample.items():
                key = str(island_id).strip()
                if not key or not isinstance(raw, Mapping):
                    raise ValueError(f"Island membership sample {index} contains an invalid island record.")
                bus_ids = tuple(str(value).strip() for value in raw.get("bus_ids", ()))
                source_ids = tuple(str(value).strip() for value in raw.get("source_ids", ()))
                revision = raw.get("topology_revision")
                if any(not value for value in (*bus_ids, *source_ids)):
                    raise ValueError(f"Island membership sample {index} contains an empty bus or source identity.")
                if isinstance(revision, bool) or not isinstance(revision, int) or revision < 0:
                    raise ValueError(f"Island membership sample {index} contains an invalid topology revision.")
                converted[key] = MappingProxyType({
                    "bus_ids": bus_ids,
                    "source_ids": source_ids,
                    "topology_revision": revision,
                    "source_classification": str(raw.get("source_classification", "")),
                    "solve_status": str(raw.get("solve_status", "")),
                })
            frozen_island_metadata.append(MappingProxyType(converted))
        for index, sample in enumerate(island_statuses):
            if not isinstance(sample, Mapping):
                raise TypeError("Each island COI status sample must be a mapping.")
            converted = {}
            for island_id, raw in sample.items():
                key, value = str(island_id).strip(), str(raw).strip()
                if not key or not value:
                    raise ValueError(f"Island COI status sample {index} contains an invalid identity or status.")
                converted[key] = value
            frozen_island_statuses.append(MappingProxyType(converted))
        if not isinstance(self.base_convention, str) or not self.base_convention.strip():
            raise ValueError("base_convention must be a non-empty string.")
        if self.frequency_unit != "Hz" or self.speed_deviation_unit != "pu":
            raise ValueError("Machine frequency read model units must be Hz and pu.")
        def freeze_positive_values(values: Mapping[str, float], name: str) -> Mapping[str, float]:
            if not isinstance(values, Mapping):
                raise TypeError(f"{name} must be a mapping.")
            frozen = {}
            for identity, raw in values.items():
                key = str(identity).strip()
                if isinstance(raw, bool):
                    raise TypeError(f"{name}[{key!r}] must be numeric.")
                number = float(raw)
                if not key or not math.isfinite(number) or number <= 0.0:
                    raise ValueError(f"{name} contains an invalid identity or non-positive/non-finite value.")
                frozen[key] = number
            return MappingProxyType(frozen)
        machine_bases = freeze_positive_values(self.machine_base_mva, "machine_base_mva")
        machine_inertias = freeze_positive_values(self.machine_inertia_constants, "machine_inertia_constants")
        time.setflags(write=False)
        object.__setattr__(self, "time", time)
        object.__setattr__(self, "samples", tuple(frozen_samples))
        object.__setattr__(self, "nominal_frequency_hz", nominal)
        object.__setattr__(self, "unavailable_machines", MappingProxyType(unavailable))
        object.__setattr__(self, "island_samples", tuple(frozen_island_samples))
        object.__setattr__(self, "island_statuses", tuple(frozen_island_statuses))
        object.__setattr__(self, "island_metadata", tuple(frozen_island_metadata))
        object.__setattr__(self, "base_convention", self.base_convention.strip())
        object.__setattr__(self, "machine_base_mva", machine_bases)
        object.__setattr__(self, "machine_inertia_constants", machine_inertias)


class TransientStabilityError(RuntimeError):
    """Raised when a transient-stability simulation cannot proceed."""

    def __init__(
        self,
        message: str,
        *,
        partial_result: "TransientStabilityResult | None" = None,
        termination_reason: str = "solver_failure",
        failing_time: float | None = None,
        failing_stage: str = "solver",
        cause_type: str | None = None,
    ) -> None:
        super().__init__(message)
        self.partial_result = partial_result
        self.termination_reason = str(termination_reason)
        self.failing_time = None if failing_time is None else float(failing_time)
        self.failing_stage = str(failing_stage)
        self.cause_type = None if cause_type is None else str(cause_type)
        self.diagnostic_message = str(message)


@dataclass(frozen=True, slots=True)
class TransientDiscontinuity:
    """Immutable pre/post electrical sides of one effective event batch."""

    time: float
    event_ids: tuple[str, ...]
    event_executions: tuple[EventExecution, ...]
    pre_state: np.ndarray
    pre_terminal_voltages: Mapping[str, complex]
    pre_electrical_powers: Mapping[str, tuple[float, float]]
    pre_algebraic_quality: AlgebraicNetworkSolution | None
    pre_topology_revision: int | None
    post_state: np.ndarray | None
    post_terminal_voltages: Mapping[str, complex] | None
    post_electrical_powers: Mapping[str, tuple[float, float]] | None
    post_algebraic_quality: AlgebraicNetworkSolution | None
    post_topology_revision: int | None
    post_status: str

    def __post_init__(self) -> None:
        time = float(self.time)
        if not math.isfinite(time) or time < 0.0:
            raise ValueError("Discontinuity time must be finite and non-negative.")
        executions = tuple(self.event_executions)
        if not executions or any(not isinstance(item, EventExecution) for item in executions):
            raise TypeError("A discontinuity must retain its non-empty canonical event execution batch.")
        ids = tuple(str(value) for value in self.event_ids)
        if ids != tuple(item.event_id for item in executions):
            raise ValueError("Discontinuity event IDs must match ordered event executions.")
        if self.post_status not in {
            "succeeded",
            "dispatch_failed",
            "dispatch_failed_partial_commit",
            "dispatch_failed_rolled_back",
            "dispatch_failed_rollback_failed",
            "post_evaluation_failed",
            "post_evaluation_failed_partial_commit",
            "post_evaluation_failed_rolled_back",
            "post_evaluation_rollback_failed",
        }:
            raise ValueError("Unsupported discontinuity post-state status.")
        pre_state = np.asarray(self.pre_state, dtype=float).copy()
        if pre_state.ndim != 1 or not np.all(np.isfinite(pre_state)):
            raise ValueError("Discontinuity pre-state must be a finite vector.")
        post_state = None if self.post_state is None else np.asarray(self.post_state, dtype=float).copy()
        if post_state is not None and (post_state.ndim != 1 or not np.all(np.isfinite(post_state))):
            raise ValueError("Discontinuity post-state must be a finite vector.")
        pre_quality = self.pre_algebraic_quality
        if pre_quality is not None and not isinstance(pre_quality, AlgebraicNetworkSolution):
            raise TypeError("Pre-event algebraic quality must be canonical.")
        post_quality = self.post_algebraic_quality
        if post_quality is not None and not isinstance(post_quality, AlgebraicNetworkSolution):
            raise TypeError("Post-event algebraic quality must be canonical.")
        if self.post_status == "succeeded":
            if post_state is None or self.post_terminal_voltages is None or self.post_electrical_powers is None or post_quality is None:
                raise ValueError("Successful discontinuities require a complete post-event DAE solution.")
        elif post_state is not None or self.post_terminal_voltages is not None or self.post_electrical_powers is not None or post_quality is not None:
            raise ValueError("Failed discontinuities cannot claim a post-event DAE solution.")
        for value in (pre_state, post_state):
            if value is not None:
                value.setflags(write=False)
        object.__setattr__(self, "time", time)
        object.__setattr__(self, "event_ids", ids)
        object.__setattr__(self, "event_executions", executions)
        object.__setattr__(self, "pre_state", pre_state)
        object.__setattr__(self, "pre_terminal_voltages", MappingProxyType({str(k): complex(v) for k, v in self.pre_terminal_voltages.items()}))
        object.__setattr__(self, "pre_electrical_powers", MappingProxyType({str(k): (float(v[0]), float(v[1])) for k, v in self.pre_electrical_powers.items()}))
        object.__setattr__(self, "post_state", post_state)
        if self.post_terminal_voltages is not None:
            object.__setattr__(self, "post_terminal_voltages", MappingProxyType({str(k): complex(v) for k, v in self.post_terminal_voltages.items()}))
        if self.post_electrical_powers is not None:
            object.__setattr__(self, "post_electrical_powers", MappingProxyType({str(k): (float(v[0]), float(v[1])) for k, v in self.post_electrical_powers.items()}))
        if post_state is not None and post_state.shape != pre_state.shape:
            raise ValueError("Pre/post dynamic states must have identical shapes.")
        if pre_quality is not None and (
            pre_quality.topology_revision != self.pre_topology_revision
            or pre_quality.simulation_time is None
            or not math.isclose(pre_quality.simulation_time, time, rel_tol=0.0, abs_tol=1e-12)
        ):
            raise ValueError("Pre-event algebraic quality must match its boundary time and topology revision.")
        if post_quality is not None and (
            post_quality.topology_revision != self.post_topology_revision
            or post_quality.simulation_time is None
            or not math.isclose(post_quality.simulation_time, time, rel_tol=0.0, abs_tol=1e-12)
        ):
            raise ValueError("Post-event algebraic quality must match its boundary time and topology revision.")
        for name, revision in (("pre", self.pre_topology_revision), ("post", self.post_topology_revision)):
            if revision is not None and (
                isinstance(revision, bool) or not isinstance(revision, int) or revision < 0
            ):
                raise ValueError(f"{name.title()}-event topology revision must be a non-negative integer.")


@dataclass(frozen=True, slots=True)
class TransientStabilityResult:
    """Immutable coherent time/state/output samples.

    Branch currents are complex per-unit values ordered as (from-end, to-end).
    Switch conduction and availability are exact discrete states at each
    accepted sample; conductor temperature is intentionally not represented
    until a physical conductor thermal model is available.
    """

    time: np.ndarray
    states: np.ndarray
    terminal_voltages: tuple[Mapping[str, complex], ...] = ()
    electrical_powers: tuple[Mapping[str, tuple[float, float]], ...] = ()
    events: tuple[EventExecution, ...] = ()
    provenance: Mapping[str, object] = field(default_factory=dict)
    algebraic_quality: tuple[AlgebraicNetworkSolution, ...] = ()
    discontinuities: tuple[TransientDiscontinuity, ...] = ()
    branch_currents: tuple[Mapping[str, tuple[complex, complex]], ...] = ()
    switch_states: tuple[Mapping[str, bool], ...] = ()
    switch_availability_states: tuple[Mapping[str, bool], ...] = ()
    conductor_temperatures: tuple[Mapping[str, float], ...] = ()

    def __post_init__(self) -> None:
        time = np.asarray(self.time, dtype=float).copy()
        states = np.asarray(self.states, dtype=float).copy()
        if time.ndim != 1:
            raise ValueError("Transient result time must be one-dimensional.")
        if states.ndim != 2:
            raise ValueError("Transient result states must be two-dimensional.")
        if states.shape[0] != time.shape[0]:
            raise ValueError("Every recorded time sample must have one state sample.")
        if len(self.terminal_voltages) != time.shape[0]:
            raise ValueError("Every recorded time sample must have one terminal-voltage output sample.")
        if len(self.electrical_powers) != time.shape[0]:
            raise ValueError("Every recorded time sample must have one electrical-power output sample.")
        if self.algebraic_quality and len(self.algebraic_quality) != time.shape[0]:
            raise ValueError("Every recorded time sample must have one algebraic quality record.")
        if self.algebraic_quality:
            if any(not isinstance(item, AlgebraicNetworkSolution) for item in self.algebraic_quality):
                raise TypeError("Transient algebraic quality samples must be canonical AlgebraicNetworkSolution records.")
            for sample_time, quality in zip(time, self.algebraic_quality):
                if quality.simulation_time is None or not np.isclose(
                    quality.simulation_time, sample_time, rtol=0.0, atol=1e-12
                ):
                    raise ValueError("Algebraic quality metadata must match its recorded simulation-time sample.")
        if not np.all(np.isfinite(time)) or not np.all(np.isfinite(states)):
            raise ValueError("Transient result contains non-finite time/state values.")
        if time.size and np.any(np.diff(time) <= 0.0):
            raise ValueError("Transient result time samples must be strictly increasing.")
        if any(not isinstance(sample, Mapping) for sample in self.terminal_voltages):
            raise TypeError("Transient terminal-voltage samples must be mappings.")
        if any(not isinstance(sample, Mapping) for sample in self.electrical_powers):
            raise TypeError("Transient electrical-power samples must be mappings.")
        discontinuities = tuple(self.discontinuities)
        if any(not isinstance(item, TransientDiscontinuity) for item in discontinuities):
            raise TypeError("Transient discontinuities must be canonical TransientDiscontinuity records.")
        if any(any(np.isclose(item.time, sample, rtol=0.0, atol=1e-12) for sample in time) is False for item in discontinuities):
            raise ValueError("Every discontinuity must correspond to a base-trajectory boundary time.")
        events = tuple(self.events)
        if any(not isinstance(event, EventExecution) for event in events):
            raise TypeError("Transient result events must contain canonical EventExecution records.")
        if not isinstance(self.provenance, Mapping):
            raise TypeError("Transient result provenance must be a mapping.")
        immutable_voltages = tuple(
            MappingProxyType({str(bus_id): complex(value) for bus_id, value in sample.items()})
            for sample in self.terminal_voltages
        )
        immutable_powers = tuple(
            MappingProxyType({str(machine_id): (float(values[0]), float(values[1])) for machine_id, values in sample.items()})
            for sample in self.electrical_powers
        )
        def freeze_channel_samples(samples: tuple[Mapping[str, object], ...], name: str) -> tuple[Mapping[str, object], ...]:
            if samples and len(samples) != len(time):
                raise ValueError(f"Every transient time sample must have one {name} sample.")
            if any(not isinstance(sample, Mapping) for sample in samples):
                raise TypeError(f"Transient {name} samples must be mappings.")
            frozen = tuple(MappingProxyType(dict(sample)) for sample in samples)
            if frozen:
                expected = set(frozen[0])
                for index, sample in enumerate(frozen):
                    if set(sample) != expected:
                        raise ValueError(f"Transient {name} identities changed at sample {index}.")
            return frozen
        immutable_currents = []
        for sample in freeze_channel_samples(self.branch_currents, "branch-current"):
            converted = {}
            for branch_id, pair in sample.items():
                if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                    raise ValueError(f"Transient branch current '{branch_id}' must contain two terminal currents.")
                values = (complex(pair[0]), complex(pair[1]))
                if any(not (math.isfinite(value.real) and math.isfinite(value.imag)) for value in values):
                    raise ValueError(f"Transient branch current '{branch_id}' contains non-finite values.")
                converted[str(branch_id)] = values
            immutable_currents.append(MappingProxyType(converted))
        immutable_switches = freeze_channel_samples(self.switch_states, "switch-state")
        immutable_availability = freeze_channel_samples(self.switch_availability_states, "switch-availability")
        for index, sample in enumerate((*immutable_switches, *immutable_availability)):
            if any(type(value) is not bool for value in sample.values()):
                raise TypeError(f"Transient switch sample {index} must contain explicit boolean values.")
        immutable_temperatures = freeze_channel_samples(self.conductor_temperatures, "conductor-temperature")
        for index, sample in enumerate(immutable_temperatures):
            for conductor_id, raw in sample.items():
                value = float(raw)
                if not math.isfinite(value) or value <= -273.15:
                    raise ValueError(f"Transient conductor temperature {conductor_id!r} sample {index} is non-physical.")
        immutable_temperatures = tuple(MappingProxyType({str(key): float(value) for key, value in sample.items()}) for sample in immutable_temperatures)
        if bool(immutable_switches) != bool(immutable_availability):
            raise ValueError("Transient switch conduction and availability trajectories must both be present or both be absent.")
        if immutable_switches and any(set(a) != set(b) for a, b in zip(immutable_switches, immutable_availability)):
            raise ValueError("Transient switch conduction and availability identities must match at every sample.")
        time.setflags(write=False)
        states.setflags(write=False)
        object.__setattr__(self, "time", time)
        object.__setattr__(self, "states", states)
        object.__setattr__(self, "terminal_voltages", immutable_voltages)
        object.__setattr__(self, "electrical_powers", immutable_powers)
        object.__setattr__(self, "branch_currents", tuple(immutable_currents))
        object.__setattr__(self, "switch_states", immutable_switches)
        object.__setattr__(self, "switch_availability_states", immutable_availability)
        object.__setattr__(self, "conductor_temperatures", immutable_temperatures)
        object.__setattr__(self, "algebraic_quality", tuple(self.algebraic_quality))
        object.__setattr__(self, "events", events)
        object.__setattr__(self, "discontinuities", discontinuities)
        object.__setattr__(self, "provenance", _freeze_provenance_value(self.provenance))

    @property
    def machine_connection_states(self) -> tuple[Mapping[str, bool], ...]:
        """Return exact per-sample detached connection state, separate from zero P/Q."""
        samples = []
        for quality in self.algebraic_quality:
            raw = quality.study_provenance.get("machine_connection_states", {})
            if not isinstance(raw, Mapping):
                raw = {}
            sample = {}
            for machine_id, connected in raw.items():
                if type(connected) is not bool:
                    raise ValueError(
                        f"Transient machine connection state for {machine_id!r} must be an explicit bool."
                    )
                sample[str(machine_id)] = connected
            samples.append(MappingProxyType(sample))
        return tuple(samples)

    def _island_coi_samples(
        self,
        machine_samples: tuple[Mapping[str, float], ...],
    ) -> tuple[tuple[Mapping[str, float], ...], tuple[Mapping[str, str], ...], tuple[Mapping[str, Mapping[str, object]], ...], str]:
        """Derive island COI traces and preserve each sample's topology membership."""
        values_by_sample: list[Mapping[str, float]] = []
        statuses_by_sample: list[Mapping[str, str]] = []
        metadata_by_sample: list[Mapping[str, Mapping[str, object]]] = []
        if len(self.algebraic_quality) != self.time.size or not self.algebraic_quality:
            unavailable = tuple(
                MappingProxyType({}) for _ in range(self.time.size)
            )
            reasons = tuple(
                MappingProxyType({"*": "UNAVAILABLE_NO_ALGEBRAIC_ISLAND_PROVENANCE"})
                for _ in range(self.time.size)
            )
            return unavailable, reasons, tuple(MappingProxyType({}) for _ in range(self.time.size)), "UNAVAILABLE"

        first_study = self.algebraic_quality[0].study_provenance
        raw_reference_bases = first_study.get("machine_base_mva", {})
        raw_reference_inertias = first_study.get("machine_inertia_constants", {})
        if not isinstance(raw_reference_bases, Mapping) or not isinstance(raw_reference_inertias, Mapping):
            unavailable = tuple(MappingProxyType({}) for _ in range(self.time.size))
            reasons = tuple(
                MappingProxyType({"*": "UNAVAILABLE_MALFORMED_MACHINE_BASE_PROVENANCE"})
                for _ in range(self.time.size)
            )
            return unavailable, reasons, tuple(MappingProxyType({}) for _ in range(self.time.size)), "UNAVAILABLE"
        reference_bases = dict(raw_reference_bases)
        reference_inertias = dict(raw_reference_inertias)
        if any(
            not isinstance(item.study_provenance.get("machine_base_mva", {}), Mapping)
            or not isinstance(item.study_provenance.get("machine_inertia_constants", {}), Mapping)
            or dict(item.study_provenance.get("machine_base_mva", {})) != reference_bases
            or dict(item.study_provenance.get("machine_inertia_constants", {})) != reference_inertias
            for item in self.algebraic_quality[1:]
        ):
            unavailable = tuple(MappingProxyType({}) for _ in range(self.time.size))
            reasons = tuple(
                MappingProxyType({"*": "UNAVAILABLE_MACHINE_BASE_PROVENANCE_CHANGED_DURING_STUDY"})
                for _ in range(self.time.size)
            )
            return unavailable, reasons, tuple(MappingProxyType({}) for _ in range(self.time.size)), "UNAVAILABLE"

        any_available = False
        any_unavailable = False
        for sample_index, quality in enumerate(self.algebraic_quality):
            study = quality.study_provenance
            partition = study.get("island_partition", {})
            islands = partition.get("islands", ()) if isinstance(partition, Mapping) else ()
            bases = study.get("machine_base_mva", {})
            inertias = study.get("machine_inertia_constants", {})
            sample_values: dict[str, float] = {}
            sample_statuses: dict[str, str] = {}
            sample_metadata: dict[str, Mapping[str, object]] = {}
            if not isinstance(islands, (tuple, list)):
                islands = ()
            if not islands:
                sample_statuses["*"] = "UNAVAILABLE_NO_ISLAND_PARTITION"
            for island in islands:
                if not isinstance(island, Mapping):
                    sample_statuses["*"] = "UNAVAILABLE_INVALID_ISLAND_PARTITION_RECORD"
                    continue
                island_id = str(island.get("island_id", "")).strip()
                if not island_id:
                    sample_statuses["*"] = "UNAVAILABLE_INVALID_ISLAND_ID"
                    continue
                raw_source_ids = island.get("source_ids", ())
                raw_bus_ids = island.get("bus_ids", ())
                if not isinstance(raw_bus_ids, (tuple, list)):
                    sample_statuses[island_id] = "UNAVAILABLE_INVALID_ISLAND_BUS_MEMBERSHIP"
                    continue
                if not isinstance(raw_source_ids, (tuple, list)):
                    sample_statuses[island_id] = "UNAVAILABLE_INVALID_ISLAND_SOURCE_MEMBERSHIP"
                    continue
                source_ids = tuple(str(value).strip() for value in raw_source_ids)
                bus_ids = tuple(str(value).strip() for value in raw_bus_ids)
                if any(not value for value in (*source_ids, *bus_ids)):
                    sample_statuses[island_id] = "UNAVAILABLE_INVALID_ISLAND_MEMBERSHIP"
                    continue
                raw_revision = island.get("topology_revision", study.get("topology_revision", 0))
                if isinstance(raw_revision, bool) or not isinstance(raw_revision, int) or raw_revision < 0:
                    sample_statuses[island_id] = "UNAVAILABLE_INVALID_TOPOLOGY_REVISION"
                    continue
                sample_metadata[island_id] = MappingProxyType({
                    "bus_ids": bus_ids,
                    "source_ids": source_ids,
                    "topology_revision": raw_revision,
                    "source_classification": str(island.get("source_classification", "")),
                    "solve_status": str(island.get("solve_status", "")),
                })
                if not source_ids:
                    sample_statuses[island_id] = "UNAVAILABLE_NO_CONNECTED_SYNCHRONOUS_MACHINE"
                    continue
                if island.get("solve_status") != "ACCEPTED":
                    sample_statuses[island_id] = "UNAVAILABLE_ISLAND_SOLVE_NOT_ACCEPTED"
                    continue
                if not isinstance(bases, Mapping) or not isinstance(inertias, Mapping):
                    sample_statuses[island_id] = "UNAVAILABLE_MISSING_MACHINE_BASE_PROVENANCE"
                    continue
                missing_frequency = tuple(machine_id for machine_id in source_ids if machine_id not in machine_samples[sample_index])
                if missing_frequency:
                    sample_statuses[island_id] = "UNAVAILABLE_MISSING_MACHINE_FREQUENCY"
                    continue
                missing_base = tuple(machine_id for machine_id in source_ids if machine_id not in bases)
                if missing_base:
                    sample_statuses[island_id] = "UNAVAILABLE_MISSING_MACHINE_MVA_BASE"
                    continue
                missing_inertia = tuple(machine_id for machine_id in source_ids if machine_id not in inertias)
                if missing_inertia:
                    sample_statuses[island_id] = "UNAVAILABLE_MISSING_MACHINE_INERTIA"
                    continue
                weights: dict[str, float] = {}
                invalid = False
                for machine_id in source_ids:
                    raw_base, raw_inertia = bases[machine_id], inertias[machine_id]
                    if isinstance(raw_base, bool) or isinstance(raw_inertia, bool):
                        invalid = True
                        break
                    try:
                        base, inertia = float(raw_base), float(raw_inertia)
                    except (TypeError, ValueError, OverflowError):
                        invalid = True
                        break
                    weight = base * inertia
                    if not math.isfinite(base) or base <= 0.0 or not math.isfinite(inertia) or inertia <= 0.0 or not math.isfinite(weight) or weight <= 0.0:
                        invalid = True
                        break
                    weights[machine_id] = weight
                if invalid:
                    sample_statuses[island_id] = "UNAVAILABLE_INVALID_MACHINE_MVA_BASE_OR_INERTIA"
                    continue
                total_weight = sum(weights.values())
                if not math.isfinite(total_weight) or total_weight <= 0.0:
                    sample_statuses[island_id] = "UNAVAILABLE_ZERO_OR_INVALID_AGGREGATE_INERTIA"
                    continue
                coi = sum(
                    weights[machine_id] * float(machine_samples[sample_index][machine_id])
                    for machine_id in source_ids
                ) / total_weight
                if not math.isfinite(coi) or coi <= 0.0:
                    sample_statuses[island_id] = "UNAVAILABLE_INVALID_COI_FREQUENCY"
                    continue
                sample_values[island_id] = float(coi)
                sample_statuses[island_id] = "AVAILABLE"
            if not sample_statuses:
                sample_statuses["*"] = "UNAVAILABLE_INVALID_ISLAND_PARTITION_RECORD"
            if any(value == "AVAILABLE" for value in sample_statuses.values()):
                any_available = True
            if any(value != "AVAILABLE" for value in sample_statuses.values()):
                any_unavailable = True
            values_by_sample.append(MappingProxyType(sample_values))
            statuses_by_sample.append(MappingProxyType(sample_statuses))
            metadata_by_sample.append(MappingProxyType(sample_metadata))
        status = "AVAILABLE" if any_available and not any_unavailable else ("PARTIAL" if any_available else "UNAVAILABLE")
        return tuple(values_by_sample), tuple(statuses_by_sample), tuple(metadata_by_sample), status

    @property
    def machine_frequency_read_model(self) -> MachineFrequencyReadModel:
        """Return rotor-frequency traces without conflating per-machine and COI frequency."""
        metadata = self.provenance.get("machine_frequency")
        if not isinstance(metadata, Mapping):
            return MachineFrequencyReadModel(
                time=self.time, samples=tuple({} for _ in self.time), status="UNAVAILABLE",
                nominal_frequency_hz=None,
                unavailable_machines={"*": "Machine-frequency state layout is absent from result provenance."},
            )
        raw_nominal = metadata.get("nominal_frequency_hz")
        raw_layout = metadata.get("machine_state_slices", {})
        layout = raw_layout if isinstance(raw_layout, Mapping) else {}
        if not layout:
            return MachineFrequencyReadModel(
                time=self.time, samples=tuple({} for _ in self.time), status="UNAVAILABLE",
                nominal_frequency_hz=None,
                unavailable_machines={"*": "No dynamic-machine state slices were recorded."},
            )
        try:
            nominal = float(raw_nominal)
            if isinstance(raw_nominal, bool) or not math.isfinite(nominal) or nominal <= 0.0:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            return MachineFrequencyReadModel(
                time=self.time, samples=tuple({} for _ in self.time), status="UNAVAILABLE",
                nominal_frequency_hz=None,
                unavailable_machines={str(machine_id): "Authoritative nominal frequency is unavailable or invalid." for machine_id in layout},
            )
        if self.time.size == 0:
            return MachineFrequencyReadModel(
                time=self.time, samples=(), status="UNAVAILABLE", nominal_frequency_hz=nominal,
                unavailable_machines={str(machine_id): "Transient trajectory contains no accepted samples." for machine_id in layout},
            )
        columns: dict[str, np.ndarray] = {}
        unavailable: dict[str, str] = {}
        for raw_machine_id, raw_slice in layout.items():
            machine_id = str(raw_machine_id).strip()
            if not machine_id or not isinstance(raw_slice, Mapping):
                unavailable[machine_id or "<invalid>"] = "Machine state-slice metadata is malformed."
                continue
            start, stop = raw_slice.get("start"), raw_slice.get("stop")
            if (
                isinstance(start, bool) or not isinstance(start, int)
                or isinstance(stop, bool) or not isinstance(stop, int)
                or start < 0 or stop > self.states.shape[1] or stop - start != 2
            ):
                unavailable[machine_id] = "The current frequency projection requires the canonical [delta_rad, omega_pu] two-state machine layout."
                continue
            frequency = nominal * (1.0 + self.states[:, start + 1])
            if not np.all(np.isfinite(frequency)):
                unavailable[machine_id] = "Rotor-frequency derivation produced a non-finite value."
                continue
            columns[machine_id] = frequency
        samples = tuple(
            {machine_id: float(values[index]) for machine_id, values in columns.items()}
            for index in range(self.time.size)
        )
        status = "AVAILABLE" if columns and not unavailable else ("PARTIAL" if columns else "UNAVAILABLE")
        island_samples, island_statuses, island_metadata, coi_status = self._island_coi_samples(samples)
        first_quality = self.algebraic_quality[0] if self.algebraic_quality else None
        first_study = first_quality.study_provenance if first_quality is not None else {}
        raw_bases = first_study.get("machine_base_mva", {}) if isinstance(first_study, Mapping) else {}
        raw_inertias = first_study.get("machine_inertia_constants", {}) if isinstance(first_study, Mapping) else {}
        def safe_positive_mapping(raw: object) -> Mapping[str, float]:
            if not isinstance(raw, Mapping):
                return {}
            valid = {}
            for identity, value in raw.items():
                if isinstance(value, bool):
                    continue
                try:
                    number = float(value)
                except (TypeError, ValueError, OverflowError):
                    continue
                key = str(identity).strip()
                if key and math.isfinite(number) and number > 0.0:
                    valid[key] = number
            return valid
        return MachineFrequencyReadModel(
            time=self.time, samples=samples, status=status, nominal_frequency_hz=nominal,
            unavailable_machines=unavailable,
            coi_status=coi_status,
            island_samples=island_samples,
            island_statuses=island_statuses,
            island_metadata=island_metadata,
            base_convention="H_i_times_machine_base_mva",
            frequency_unit="Hz",
            speed_deviation_unit="pu",
            machine_base_mva=safe_positive_mapping(raw_bases),
            machine_inertia_constants=safe_positive_mapping(raw_inertias),
        )

    @property
    def final_time(self) -> float:
        return float(self.time[-1]) if self.time.size else 0.0

    @property
    def final_state(self) -> np.ndarray:
        return self.states[-1].copy() if self.states.size else np.empty(0, dtype=float)

    @property
    def number_of_steps(self) -> int:
        return max(0, self.time.size - 1)

    @property
    def number_of_events(self) -> int:
        return len(self.events)


class TransientStabilitySolver:
    """Coordinate a transient-stability run using one configured DAESolver."""

    def __init__(
        self,
        dae_solver: DAESolver,
        *,
        start_time: float = 0.0,
        end_time: float = 10.0,
        dt: float | None = None,
        event_manager: EventManager | None = None,
        provenance: Mapping[str, object] | None = None,
    ) -> None:
        if not isinstance(dae_solver, DAESolver):
            raise TypeError("dae_solver must be DAESolver instance.")
        self.dae_solver = dae_solver
        self.start_time = float(start_time)
        self.end_time = float(end_time)
        self.dt = float(dt if dt is not None else getattr(dae_solver.integrator, "dt", 0.01))
        self.event_manager = event_manager or EventManager()
        runtime_owner = getattr(dae_solver.network_solver, "__self__", None)
        runtime_provenance = getattr(runtime_owner, "provenance", {})
        self.provenance = dict(provenance if provenance is not None else runtime_provenance)
        if not all(math.isfinite(value) for value in (self.start_time, self.end_time, self.dt)):
            raise ValueError("start_time, end_time, and dt must be finite.")
        if self.start_time < 0.0:
            raise ValueError("start_time cannot be negative.")
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be greater than start_time.")
        if self.dt <= 0.0:
            raise ValueError("dt must be greater than zero.")
        self._state: np.ndarray | None = None
        self._time = self.start_time
        self._last_step_discontinuity: TransientDiscontinuity | None = None
        self._last_due_discontinuity: TransientDiscontinuity | None = None
        self._last_due_post_solution: DAESolution | None = None
        self._last_due_event_executions: tuple[EventExecution, ...] = ()
        self._last_due_pre_solution: DAESolution | None = None
        self._last_step_event_executions: tuple[EventExecution, ...] = ()
        self._last_step_runtime_state_provenance: Mapping[str, object] = (
            self._uncaptured_event_runtime_state_provenance()
        )

    @staticmethod
    def _uncaptured_event_runtime_state_provenance() -> Mapping[str, object]:
        """Return the versioned schema when no failure-boundary capture was required."""
        return MappingProxyType({
            "event_runtime_state_schema_version": 1,
            "final_detached_network_revision": None,
            "final_switch_states": MappingProxyType({}),
            "switch_availability_states": MappingProxyType({}),
            "final_event_runtime_state_status": "NOT_CAPTURED",
            "event_runtime_state_capture_status": "NOT_ATTEMPTED",
            "event_runtime_state_unavailable_reason": (
                "No incremental-step failure boundary has required runtime-state capture."
            ),
        })

    @property
    def initialized(self) -> bool:
        return self._state is not None

    @property
    def time(self) -> float:
        return self._time

    @property
    def last_step_discontinuity(self) -> TransientDiscontinuity | None:
        return self._last_step_discontinuity

    @property
    def last_step_event_executions(self) -> tuple[EventExecution, ...]:
        """Return event execution evidence from the most recent incremental step."""
        return self._last_step_event_executions

    @property
    def last_step_runtime_state_provenance(self) -> Mapping[str, object]:
        """Return detached event-owner state observed when the latest step failed."""
        return self._last_step_runtime_state_provenance

    def initialize(self, state: np.ndarray, *, time: float | None = None) -> np.ndarray:
        """Initialize from one detached dynamic state vector."""
        candidate = self.dae_solver.machine_system.validate_global_state(np.asarray(state, dtype=float)).copy()
        candidate_time = self.start_time if time is None else float(time)
        if not math.isfinite(candidate_time):
            raise ValueError("initial time must be finite.")
        if candidate_time < self.start_time or candidate_time > self.end_time:
            raise ValueError("initial time must lie within [start_time, end_time].")
        # Evaluate and validate all derived coupling data before publishing the
        # new coordinator boundary. A failed re-initialization must leave the
        # previously accepted state/time pair untouched.
        initial_solution = self.dae_solver.evaluate(candidate, candidate_time)
        self._refresh_component_coupling_seed(initial_solution)
        self._state = candidate
        self._time = float(candidate_time)
        self._last_step_discontinuity = None
        self._last_due_discontinuity = None
        self._last_due_post_solution = None
        self._last_due_event_executions = ()
        self._last_due_pre_solution = None
        self._last_step_event_executions = ()
        self._last_step_runtime_state_provenance = self._uncaptured_event_runtime_state_provenance()
        return candidate.copy()

    def run(
        self,
        *,
        record_initial: bool = True,
        should_cancel: Callable[[], bool] | None = None,
    ) -> TransientStabilityResult:
        if self._state is None:
            raise TransientStabilityError("Transient-stability solver must be initialized before run().")

        # A batch run owns its result evidence; do not leave incremental-step
        # evidence from an earlier operation visible as the latest step.
        self._last_step_discontinuity = None
        self._last_step_event_executions = ()
        self._last_step_runtime_state_provenance = self._uncaptured_event_runtime_state_provenance()
        self._last_due_discontinuity = None
        self._last_due_post_solution = None
        self._last_due_event_executions = ()
        self._last_due_pre_solution = None

        times: list[float] = []
        states: list[np.ndarray] = []
        voltages: list[dict[str, complex]] = []
        powers: list[dict[str, tuple[float, float]]] = []
        algebraic_quality: list[AlgebraicNetworkSolution] = []
        executions: list[EventExecution] = []
        discontinuities: list[TransientDiscontinuity] = []

        def failure(
            message: str,
            *,
            stage: str,
            cause: Exception | None = None,
            failing_time: float | None = None,
        ) -> TransientStabilityError:
            diagnostic = str(cause) if cause is not None else str(message)
            failure_provenance = dict(self.provenance)
            failure_provenance.update(self._safe_event_runtime_state_provenance(tuple(discontinuities)))
            partial = self._build_result(
                times, states, voltages, powers, algebraic_quality,
                executions, discontinuities,
                provenance=failure_provenance,
                execution_status="failed",
                termination={
                    "status": "failed",
                    "reason": stage,
                    "stage": stage,
                    "failing_time": failing_time,
                    "exception_type": type(cause).__name__ if cause is not None else None,
                    "diagnostic_message": diagnostic,
                },
            )
            return TransientStabilityError(
                message,
                partial_result=partial,
                termination_reason=stage,
                failing_time=failing_time,
                failing_stage=stage,
                cause_type=type(cause).__name__ if cause is not None else None,
            )

        cancelled_at_entry = should_cancel is not None and should_cancel()
        if not cancelled_at_entry:
            try:
                due_executions = self._process_due_events()
            except TransientStabilityError as exc:
                boundary = self._last_due_discontinuity
                if boundary is not None:
                    discontinuities.append(boundary)
                    executions.extend(boundary.event_executions)
                    self._append_discontinuity_pre_sample(boundary, times, states, voltages, powers, algebraic_quality)
                else:
                    executions.extend(self._last_due_event_executions)
                    accepted = self._last_due_pre_solution
                    if accepted is not None:
                        self._record_boundary_solution(accepted, times, states, voltages, powers, algebraic_quality)
                raise failure(str(exc), stage=exc.failing_stage, cause=exc, failing_time=self._time) from exc
            executions.extend(due_executions)
            if self._last_due_discontinuity is not None:
                discontinuities.append(self._last_due_discontinuity)
            if record_initial or self._last_due_post_solution is not None:
                initial = self._last_due_post_solution or self.dae_solver.evaluate(self._state, self._time)
                self._record_boundary_solution(initial, times, states, voltages, powers, algebraic_quality)
        elif record_initial:
            # Cancellation before dispatch must still return the last accepted
            # initial operating point; pending current-time events remain pending.
            try:
                initial = self.dae_solver.evaluate(self._state, self._time)
                self._refresh_component_coupling_seed(initial)
                self._record_boundary_solution(initial, times, states, voltages, powers, algebraic_quality)
            except Exception as exc:
                raise failure(
                    "Unable to preserve the accepted initial boundary after cancellation.",
                    stage="cancelled_initial_boundary_evaluation",
                    cause=exc,
                    failing_time=self._time,
                ) from exc

        while self._time < self.end_time - self.event_manager.tolerance:
            if should_cancel is not None and should_cancel():
                break
            # Dispatch events due at the current simulation time before asking
            # the scheduler for a strictly-future event boundary. This is
            # independent of whether the caller records an initial sample.
            try:
                due_executions = self._process_due_events()
            except TransientStabilityError as exc:
                boundary = self._last_due_discontinuity
                if boundary is not None:
                    discontinuities.append(boundary)
                    executions.extend(boundary.event_executions)
                    self._append_discontinuity_pre_sample(boundary, times, states, voltages, powers, algebraic_quality)
                else:
                    executions.extend(self._last_due_event_executions)
                    accepted = self._last_due_pre_solution
                    if accepted is not None:
                        self._record_boundary_solution(accepted, times, states, voltages, powers, algebraic_quality)
                raise failure(str(exc), stage=exc.failing_stage, cause=exc, failing_time=self._time) from exc
            executions.extend(due_executions)
            if self._last_due_discontinuity is not None:
                discontinuities.append(self._last_due_discontinuity)
                if self._last_due_post_solution is not None:
                    self._record_boundary_solution(self._last_due_post_solution, times, states, voltages, powers, algebraic_quality)
            previous_time = self._time
            next_event_time = self.event_manager.next_event_time(previous_time)
            target_time = min(previous_time + self.dt, self.end_time)
            event_boundary = (
                next_event_time is not None
                and next_event_time <= target_time + self.event_manager.tolerance
                and next_event_time <= self.end_time + self.event_manager.tolerance
            )
            if event_boundary:
                target_time = min(float(next_event_time), self.end_time)
            step_dt = target_time - previous_time
            if step_dt <= self.event_manager.tolerance:
                raise failure("Simulation failed to advance toward the next event or end time.", stage="time_advance", failing_time=previous_time)

            try:
                solution = self.dae_solver.step(self._state, previous_time, step_dt)
            except Exception as exc:
                # The last accepted boundary remains valid even when the
                # next numerical step fails. Persist that committed prefix;
                # never expose a partially computed integrator candidate.
                raise failure(
                    f"Transient-stability simulation failed during integration at t={previous_time:.12g} s.",
                    stage="dae_step", cause=exc, failing_time=previous_time,
                ) from exc

            if not math.isfinite(float(solution.time)):
                raise failure("Integrator returned a non-finite simulation time.", stage="invalid_integrator_time", failing_time=previous_time)
            if solution.time <= previous_time:
                raise failure("Simulation time failed to advance.", stage="non_advancing_integrator", failing_time=previous_time)
            if solution.time > target_time + self.event_manager.tolerance:
                raise failure("Integrator advanced beyond the requested event or end-time boundary.", stage="integrator_boundary_violation", failing_time=previous_time)
            self._state = solution.state.copy()
            self._time = float(solution.time)

            if event_boundary and next_event_time is not None and abs(self._time - next_event_time) <= self.event_manager.tolerance:
                pre_event_solution = solution
                due_events = tuple(
                    event for event in self.event_manager.pending_events
                    if event.time > previous_time - self.event_manager.tolerance
                    and event.time <= self._time + self.event_manager.tolerance
                )
                event_transaction = self._capture_event_transaction(due_events)
                history_start = len(self.event_manager.history)
                try:
                    event_batch = self.event_manager.process_interval(previous_time, self._time)
                except Exception as exc:
                    # Capture dispatch evidence before attempting seed recovery:
                    # recovery itself may fail, but must not erase the event history.
                    attempted = tuple(self.event_manager.history[history_start:])
                    executions.extend(attempted)
                    dispatch_status = self._dispatch_failure_status(attempted)
                    dispatch_discontinuity = (
                        self._make_discontinuity(pre_event_solution, attempted, None, post_status=dispatch_status)
                        if attempted and any(item.status != "not_attempted" for item in attempted)
                        else None
                    )
                    try:
                        self._refresh_component_coupling_seed(pre_event_solution)
                    except Exception as seed_error:
                        if dispatch_discontinuity is not None:
                            discontinuities.append(dispatch_discontinuity)
                        if not times or not math.isclose(times[-1], pre_event_solution.time, rel_tol=0.0, abs_tol=1e-12):
                            self._record(pre_event_solution, times, states, voltages, powers, algebraic_quality)
                        raise failure(
                            f"Event dispatch failed and the accepted pre-event coupling seed could not be restored at t={self._time:.12g} s.",
                            stage="event_dispatch_seed_restore",
                            cause=seed_error,
                            failing_time=self._time,
                        ) from seed_error
                    if dispatch_discontinuity is not None:
                        discontinuities.append(dispatch_discontinuity)
                    if not times or not math.isclose(times[-1], pre_event_solution.time, rel_tol=0.0, abs_tol=1e-12):
                        self._record(pre_event_solution, times, states, voltages, powers, algebraic_quality)
                    dispatch_stage = "event_snapshot_acquisition" if isinstance(exc, EventSnapshotAcquisitionError) else "event_action"
                    raise failure(
                        f"Event dispatch failed at t={self._time:.12g} s; partial trajectory retained.",
                        stage=dispatch_stage, cause=exc, failing_time=self._time,
                    ) from exc
                try:
                    self._refresh_component_coupling_seed(pre_event_solution)
                    solution = self.dae_solver.evaluate(self._state, self._time)
                    self._refresh_component_coupling_seed(solution)
                except Exception as exc:
                    annotated = self.event_manager.annotate_post_event_re_evaluation(event_batch, succeeded=False, failure=exc)
                    annotated = self._rollback_post_event_transaction(event_transaction, pre_event_solution, annotated)
                    executions.extend(annotated)
                    if event_batch:
                        rollback_status = (
                            "post_evaluation_failed_rolled_back"
                            if event_transaction is not None and annotated[-1].transaction_status == "rolled_back"
                            else (
                                "post_evaluation_rollback_failed"
                                if event_transaction is not None
                                else "post_evaluation_failed_partial_commit"
                            )
                        )
                        discontinuities.append(self._make_discontinuity(pre_event_solution, annotated, None, post_status=rollback_status))
                    if not times or not math.isclose(times[-1], pre_event_solution.time, rel_tol=0.0, abs_tol=1e-12):
                        self._record(pre_event_solution, times, states, voltages, powers, algebraic_quality)
                    raise failure(
                        f"Post-event algebraic re-evaluation failed at t={self._time:.12g} s; partial trajectory retained.",
                        stage="post_event_algebraic_evaluation", cause=exc, failing_time=self._time,
                    ) from exc
                if event_batch:
                    annotated = self.event_manager.annotate_post_event_re_evaluation(event_batch, succeeded=True)
                    executions.extend(annotated)
                    discontinuities.append(self._make_discontinuity(pre_event_solution, annotated, solution, post_status="succeeded"))

            self._record(solution, times, states, voltages, powers, algebraic_quality)

        cancelled = (
            cancelled_at_entry
            or (
                should_cancel is not None
                and should_cancel()
                and self._time < self.end_time - self.event_manager.tolerance
            )
        )
        if not cancelled and self._time < self.end_time - self.event_manager.tolerance:
            raise failure(
                f"Simulation ended at t={self._time:.12g} s before configured end_time={self.end_time:.12g} s.",
                stage="early_termination", failing_time=self._time,
            )

        result_provenance = dict(self.provenance)
        result_provenance.update(self._safe_event_runtime_state_provenance(
            tuple(discontinuities),
            observation_status="OBSERVED_AT_COMPLETION",
        ))

        return self._build_result(
            times, states, voltages, powers, algebraic_quality, executions, discontinuities,
            provenance=result_provenance,
            execution_status="cancelled" if cancelled else "completed",
            termination={
                "status": "cancelled" if cancelled else "completed",
                "reason": "cancellation_requested" if cancelled else "configured_end_time_reached",
                "stage": "cooperative_cancellation" if cancelled else "normal_completion",
                "failing_time": self._time if cancelled else None,
                "exception_type": None,
                "diagnostic_message": "Simulation cancelled at a committed boundary." if cancelled else "",
            },
        )

    def step(self, dt: float | None = None) -> DAESolution:
        if self._state is None:
            raise TransientStabilityError("Transient-stability solver must be initialized before step().")
        # Validate the public step request before clearing prior step evidence
        # or performing event/end-time boundary arithmetic. A non-finite value
        # must not be made to look valid by clipping it to the remaining horizon.
        try:
            requested_dt = self.dt if dt is None else float(dt)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("dt must be a finite number greater than zero.") from exc
        if not math.isfinite(requested_dt) or requested_dt <= 0.0:
            raise ValueError("dt must be a finite number greater than zero.")
        self._last_step_discontinuity = None
        self._last_step_event_executions = ()
        self._last_step_runtime_state_provenance = self._uncaptured_event_runtime_state_provenance()
        if self._time >= self.end_time - self.event_manager.tolerance:
            raise TransientStabilityError("Simulation has reached end_time.")
        # Keep incremental stepping consistent with run(): dispatch events
        # already due (including the current-time tolerance window) first.
        try:
            self._process_due_events()
        except TransientStabilityError:
            self._last_step_discontinuity = self._last_due_discontinuity
            self._last_step_event_executions = self._last_due_event_executions
            self._last_step_runtime_state_provenance = self._safe_event_runtime_state_provenance(() if self._last_step_discontinuity is None else (self._last_step_discontinuity,))
            raise
        self._last_step_discontinuity = self._last_due_discontinuity
        self._last_step_event_executions = self._last_due_event_executions
        previous_time = self._time
        step_end = min(previous_time + requested_dt, self.end_time)
        next_event_time = self.event_manager.next_event_time(previous_time)
        if next_event_time is not None and next_event_time <= step_end + self.event_manager.tolerance:
            step_end = min(float(next_event_time), self.end_time)
        step_dt = step_end - previous_time
        if step_dt <= self.event_manager.tolerance:
            raise TransientStabilityError("Simulation failed to advance toward the next event or end time.")
        solution = self.dae_solver.step(self._state, previous_time, step_dt)
        if not math.isfinite(float(solution.time)):
            raise TransientStabilityError("Integrator returned a non-finite simulation time; the last accepted boundary was preserved.")
        if solution.time <= previous_time:
            raise TransientStabilityError("Simulation time failed to advance; the last accepted boundary was preserved.")
        if solution.time > step_end + self.event_manager.tolerance:
            raise TransientStabilityError("Integrator advanced beyond the requested event or end-time boundary; the last accepted boundary was preserved.")
        self._state = solution.state.copy()
        self._time = float(solution.time)
        if next_event_time is not None and abs(self._time - next_event_time) <= self.event_manager.tolerance:
            pre_event_solution = solution
            due_events = tuple(
                event for event in self.event_manager.pending_events
                if event.time > previous_time - self.event_manager.tolerance
                and event.time <= self._time + self.event_manager.tolerance
            )
            event_transaction = self._capture_event_transaction(due_events)
            history_start = len(self.event_manager.history)
            try:
                event_batch = self.event_manager.process_interval(previous_time, self._time)
            except Exception as exc:
                # Preserve the dispatch record before seed recovery, which can
                # fail independently of the event transaction.
                attempted = tuple(self.event_manager.history[history_start:])
                self._last_step_event_executions = self._last_step_event_executions + attempted
                dispatch_status = self._dispatch_failure_status(attempted)
                dispatch_discontinuity = (
                    self._make_discontinuity(pre_event_solution, attempted, None, post_status=dispatch_status)
                    if attempted and any(item.status != "not_attempted" for item in attempted)
                    else None
                )
                if dispatch_discontinuity is not None:
                    self._last_step_discontinuity = dispatch_discontinuity
                self._last_step_runtime_state_provenance = self._safe_event_runtime_state_provenance(() if dispatch_discontinuity is None else (dispatch_discontinuity,))
                try:
                    self._refresh_component_coupling_seed(pre_event_solution)
                except Exception as seed_error:
                    raise TransientStabilityError(
                        f"Event dispatch failed and the accepted pre-event coupling seed could not be restored at t={self._time:.12g} s.",
                        failing_stage="event_dispatch_seed_restore",
                        cause_type=type(seed_error).__name__,
                    ) from seed_error
                dispatch_stage = "event_snapshot_acquisition" if isinstance(exc, EventSnapshotAcquisitionError) else "event_action"
                raise TransientStabilityError(
                    f"Event dispatch failed at t={self._time:.12g} s; inspect last_step_discontinuity.",
                    failing_stage=dispatch_stage,
                    cause_type=type(exc).__name__,
                ) from exc
            try:
                self._refresh_component_coupling_seed(pre_event_solution)
                solution = self.dae_solver.evaluate(self._state, self._time)
                self._refresh_component_coupling_seed(solution)
            except Exception as exc:
                annotated = self.event_manager.annotate_post_event_re_evaluation(event_batch, succeeded=False, failure=exc)
                annotated = self._rollback_post_event_transaction(event_transaction, pre_event_solution, annotated)
                self._last_step_event_executions = self._last_step_event_executions + tuple(annotated)
                if event_batch:
                    rollback_status = (
                        "post_evaluation_failed_rolled_back"
                        if event_transaction is not None and annotated[-1].transaction_status == "rolled_back"
                        else (
                            "post_evaluation_rollback_failed"
                            if event_transaction is not None
                            else "post_evaluation_failed_partial_commit"
                        )
                    )
                    self._last_step_discontinuity = self._make_discontinuity(pre_event_solution, annotated, None, post_status=rollback_status)
                self._last_step_runtime_state_provenance = self._safe_event_runtime_state_provenance(() if self._last_step_discontinuity is None else (self._last_step_discontinuity,))
                raise TransientStabilityError(f"Post-event algebraic re-evaluation failed at t={self._time:.12g} s.") from exc
            if event_batch:
                annotated = self.event_manager.annotate_post_event_re_evaluation(event_batch, succeeded=True)
                self._last_step_event_executions = self._last_step_event_executions + tuple(annotated)
                self._last_step_discontinuity = self._make_discontinuity(pre_event_solution, annotated, solution, post_status="succeeded")
        return solution

    @staticmethod
    def _dispatch_failure_status(executions: tuple[EventExecution, ...]) -> str:
        """Classify the aggregate outcome when one or more due batches fail."""
        if any(
            item.status == "succeeded"
            and item.transaction_status in {"committed", "not_applicable"}
            for item in executions
        ):
            # Earlier independent batches (or unowned events) may already have
            # committed before a later atomic batch failed.
            return "dispatch_failed_partial_commit"
        if any(item.transaction_status == "rollback_failed" for item in executions):
            return "dispatch_failed_rollback_failed"
        if executions and all(item.transaction_status == "rolled_back" for item in executions):
            return "dispatch_failed_rolled_back"
        return "dispatch_failed"

    def _process_due_events(self) -> tuple[EventExecution, ...]:
        """Dispatch events due at the current time and refresh algebraic state.

        EventManager.process() owns the tolerance policy: events at or before
        current_time + tolerance are due. Calling it before future-boundary
        lookup prevents an event at the initial/current time from being skipped.
        """
        if self._state is None:
            return ()
        self._last_due_discontinuity = None
        self._last_due_post_solution = None
        self._last_due_event_executions = ()
        self._last_due_pre_solution = None
        due = tuple(event for event in self.event_manager.pending_events if event.time <= self._time + self.event_manager.tolerance)
        if not due:
            return ()
        pre_solution = self.dae_solver.evaluate(self._state, self._time)
        self._last_due_pre_solution = pre_solution
        event_transaction = self._capture_event_transaction(due)
        history_start = len(self.event_manager.history)
        try:
            executions = self.event_manager.process(self._time)
        except Exception as exc:
            # Capture immutable dispatch evidence before attempting coupling-seed
            # recovery: recovery can fail independently of the event transaction.
            attempted = tuple(self.event_manager.history[history_start:])
            self._last_due_event_executions = attempted
            action_attempted = tuple(item for item in attempted if item.status != "not_attempted")
            dispatch_status = self._dispatch_failure_status(attempted)
            if action_attempted:
                self._last_due_discontinuity = self._make_discontinuity(
                    pre_solution, attempted, None, post_status=dispatch_status
                )
            try:
                self._refresh_component_coupling_seed(pre_solution)
            except Exception as seed_error:
                raise TransientStabilityError(
                    f"Current-time event dispatch failed and the accepted pre-event coupling seed could not be restored at t={self._time:.12g} s.",
                    failing_stage="event_dispatch_seed_restore",
                    cause_type=type(seed_error).__name__,
                ) from seed_error
            dispatch_stage = "event_snapshot_acquisition" if isinstance(exc, EventSnapshotAcquisitionError) else "event_action"
            raise TransientStabilityError(
                f"Current-time event dispatch failed at t={self._time:.12g} s; inspect retained due-event evidence.",
                failing_stage=dispatch_stage,
                cause_type=type(exc).__name__,
            ) from exc
        try:
            self._refresh_component_coupling_seed(pre_solution)
            post_solution = self.dae_solver.evaluate(self._state, self._time)
            self._refresh_component_coupling_seed(post_solution)
        except Exception as exc:
            annotated = self.event_manager.annotate_post_event_re_evaluation(executions, succeeded=False, failure=exc)
            annotated = self._rollback_post_event_transaction(event_transaction, pre_solution, annotated)
            self._last_due_event_executions = tuple(annotated)
            if annotated:
                rollback_status = (
                    "post_evaluation_failed_rolled_back"
                    if event_transaction is not None and annotated[-1].transaction_status == "rolled_back"
                    else (
                        "post_evaluation_rollback_failed"
                        if event_transaction is not None
                        else "post_evaluation_failed_partial_commit"
                    )
                )
                self._last_due_discontinuity = self._make_discontinuity(pre_solution, annotated, None, post_status=rollback_status)
            raise TransientStabilityError(f"Current-time post-event algebraic re-evaluation failed at t={self._time:.12g} s.") from exc
        annotated = self.event_manager.annotate_post_event_re_evaluation(executions, succeeded=True)
        self._last_due_event_executions = tuple(annotated)
        if annotated:
            self._last_due_discontinuity = self._make_discontinuity(pre_solution, annotated, post_solution, post_status="succeeded")
            self._last_due_post_solution = post_solution
        return annotated

    def reset(self) -> None:
        """Return the coordinator and its detached runtime to the captured study baseline."""
        runtime_owner = getattr(self.dae_solver.network_solver, "__self__", None)
        runtime_event_state = getattr(runtime_owner, "event_state", None)
        reset_runtime = getattr(runtime_event_state, "reset_to_initial_state", None)
        if callable(reset_runtime):
            reset_runtime()
        self.event_manager.reset()
        self._state = None
        self._time = self.start_time
        self._last_step_discontinuity = None
        self._last_due_discontinuity = None
        self._last_due_post_solution = None
        self._last_due_event_executions = ()
        self._last_due_pre_solution = None
        self._last_step_event_executions = ()
        self._last_step_runtime_state_provenance = self._uncaptured_event_runtime_state_provenance()

    def _append_discontinuity_pre_sample(
        self,
        boundary: TransientDiscontinuity,
        times: list[float],
        states: list[np.ndarray],
        voltages: list[dict[str, complex]],
        powers: list[dict[str, tuple[float, float]]],
        algebraic_quality: list[AlgebraicNetworkSolution],
    ) -> None:
        if times and math.isclose(times[-1], boundary.time, rel_tol=0.0, abs_tol=1e-12):
            return
        times.append(boundary.time)
        states.append(boundary.pre_state.copy())
        voltages.append(dict(boundary.pre_terminal_voltages))
        powers.append(dict(boundary.pre_electrical_powers))
        algebraic_quality.append(boundary.pre_algebraic_quality)

    def _record_boundary_solution(
        self,
        solution: DAESolution,
        times: list[float],
        states: list[np.ndarray],
        voltages: list[dict[str, complex]],
        powers: list[dict[str, tuple[float, float]]],
        algebraic_quality: list[AlgebraicNetworkSolution],
    ) -> None:
        if times and math.isclose(times[-1], solution.time, rel_tol=0.0, abs_tol=1e-12):
            states[-1] = np.asarray(solution.state, dtype=float).copy()
            voltages[-1] = dict(solution.terminal_voltages)
            powers[-1] = self._electrical_powers(solution.state, solution.terminal_voltages)
            algebraic_quality[-1] = self._algebraic_quality(solution)
            return
        self._record(solution, times, states, voltages, powers, algebraic_quality)

    @staticmethod
    def _capture_event_transaction(events: tuple[SimulationEvent, ...]) -> tuple[object, object] | None:
        """Capture one owner snapshot when every due event shares that owner."""
        if not events or any(event.transaction_owner is None for event in events):
            return None
        owners = {id(event.transaction_owner) for event in events}
        if len(owners) != 1:
            return None
        owner = events[0].transaction_owner
        snapshotter = getattr(owner, "snapshot_event_state", None)
        restorer = getattr(owner, "restore_event_state", None)
        if not callable(snapshotter) or not callable(restorer):
            raise TransientStabilityError(
                "Study-owned transient events require a complete snapshot/restore transaction contract."
            )
        return owner, snapshotter()

    def _rollback_post_event_transaction(
        self,
        transaction: tuple[object, object] | None,
        pre_event_solution: DAESolution,
        executions: tuple[EventExecution, ...],
    ) -> tuple[EventExecution, ...]:
        """Restore event-owned state and the accepted pre-event coupling seed."""
        if transaction is None or not executions:
            return executions
        owner, snapshot = transaction
        try:
            owner.restore_event_state(snapshot)
            self._refresh_component_coupling_seed(pre_event_solution)
        except Exception as rollback_error:
            return self.event_manager.annotate_post_event_transaction_rollback(
                executions,
                succeeded=False,
                failure=rollback_error,
            )
        return self.event_manager.annotate_post_event_transaction_rollback(
            executions,
            succeeded=True,
        )

    def _safe_event_runtime_state_provenance(
        self,
        discontinuities: tuple[TransientDiscontinuity, ...] = (),
        *,
        observation_status: str = "OBSERVED_AT_FAILURE",
    ) -> Mapping[str, object]:
        """Prevent diagnostic projection failures from masking solver outcomes."""
        try:
            return self._event_runtime_state_provenance(
                discontinuities,
                observation_status=observation_status,
            )
        except Exception as exc:
            statuses = {item.post_status for item in discontinuities}
            if statuses.intersection({
                "dispatch_failed_partial_commit",
                "post_evaluation_failed_partial_commit",
            }):
                runtime_status = "PARTIAL_COMMIT_REQUIRES_REINITIALIZATION"
            elif statuses.intersection({
                "dispatch_failed_rollback_failed",
                "post_evaluation_rollback_failed",
            }):
                runtime_status = "ROLLBACK_FAILED_REQUIRES_REINITIALIZATION"
            else:
                runtime_status = "CAPTURE_FAILED"
            return MappingProxyType({
                "event_runtime_state_schema_version": 1,
                "final_detached_network_revision": None,
                "final_switch_states": MappingProxyType({}),
                "switch_availability_states": MappingProxyType({}),
                "final_event_runtime_state_status": runtime_status,
                "event_runtime_state_capture_status": "FAILED",
                "event_runtime_state_unavailable_reason": (
                    "Runtime-state provenance projection failed: " + type(exc).__name__
                ),
            })

    def _event_runtime_state_provenance(
        self,
        discontinuities: tuple[TransientDiscontinuity, ...] = (),
        *,
        observation_status: str = "OBSERVED_AT_FAILURE",
    ) -> Mapping[str, object]:
        """Return a detached, failure-safe projection of event-owned runtime state."""
        statuses = {item.post_status for item in discontinuities}
        if statuses.intersection({
            "dispatch_failed_partial_commit",
            "post_evaluation_failed_partial_commit",
        }):
            runtime_status = "PARTIAL_COMMIT_REQUIRES_REINITIALIZATION"
        elif statuses.intersection({
            "dispatch_failed_rollback_failed",
            "post_evaluation_rollback_failed",
        }):
            runtime_status = "ROLLBACK_FAILED_REQUIRES_REINITIALIZATION"
        else:
            runtime_status = observation_status

        revision = None
        breaker_states: Mapping[str, bool] = MappingProxyType({})
        availability_states: Mapping[str, bool] = MappingProxyType({})
        failures: list[str] = []
        try:
            owner = getattr(self.dae_solver.network_solver, "__self__", None)
        except Exception as exc:
            owner = None
            failures.append(f"event owner lookup failed: {type(exc).__name__}: {exc}")
        if owner is None:
            capture_status = "UNAVAILABLE" if not failures else "FAILED"
            reason = "Network solver has no bound event-state owner." if not failures else "; ".join(failures)
            if runtime_status == observation_status:
                runtime_status = "OWNER_UNAVAILABLE" if not failures else "CAPTURE_FAILED"
        else:
            try:
                event_state = getattr(owner, "event_state", None)
            except Exception as exc:
                event_state = None
                failures.append(f"event-state lookup failed: {type(exc).__name__}: {exc}")
            if event_state is None:
                capture_status = "UNAVAILABLE" if not failures else "FAILED"
                reason = "Bound network owner does not expose detached event state." if not failures else "; ".join(failures)
                if runtime_status == observation_status:
                    runtime_status = "EVENT_STATE_UNAVAILABLE" if not failures else "CAPTURE_FAILED"
            else:
                def capture_switch_map(raw: object, field_name: str) -> Mapping[str, bool]:
                    if not isinstance(raw, Mapping):
                        raise TypeError(f"{field_name} must be a mapping")
                    converted: dict[str, bool] = {}
                    for key, value in raw.items():
                        identity = str(key).strip()
                        if not identity or not isinstance(value, bool):
                            raise ValueError(f"{field_name} contains an invalid identity or non-boolean state")
                        converted[identity] = value
                    return MappingProxyType(converted)

                try:
                    snapshotter = getattr(event_state, "snapshot_event_state", None)
                    if not callable(snapshotter):
                        raise AttributeError("event state does not provide snapshot_event_state()")
                    runtime_snapshot = snapshotter()
                    raw_revision = runtime_snapshot.topology_revision
                    if raw_revision is not None and (
                        isinstance(raw_revision, bool)
                        or not isinstance(raw_revision, int)
                        or raw_revision < 0
                    ):
                        raise ValueError("topology_revision must be null or a non-negative integer")
                    revision = raw_revision
                    breaker_states = capture_switch_map(
                        runtime_snapshot.breaker_states,
                        "breaker_states",
                    )
                except Exception as exc:
                    failures.append(f"coherent event-state snapshot unavailable: {type(exc).__name__}: {exc}")
                try:
                    snapshot = event_state.snapshot
                    availability_states = capture_switch_map(
                        snapshot.switch_available_states,
                        "switch_available_states",
                    )
                except Exception as exc:
                    failures.append(f"switch availability unavailable: {type(exc).__name__}: {exc}")
                capture_status = "CAPTURED" if not failures else "PARTIAL"
                reason = None if not failures else "; ".join(failures)
        return MappingProxyType({
            "event_runtime_state_schema_version": 1,
            "final_detached_network_revision": revision,
            "final_switch_states": breaker_states,
            "switch_availability_states": availability_states,
            "final_event_runtime_state_status": runtime_status,
            "event_runtime_state_capture_status": capture_status,
            "event_runtime_state_unavailable_reason": reason,
        })

    def _refresh_component_coupling_seed(self, solution: DAESolution) -> None:
        """Carry an accepted pre/post-event voltage solution into the next DAE coupling solve."""
        refresh = getattr(self.dae_solver, "refresh_component_coupling_seed", None)
        if callable(refresh):
            refresh(solution.terminal_voltages)

    def _algebraic_quality(self, solution: DAESolution) -> AlgebraicNetworkSolution:
        quality = solution.algebraic_quality
        if quality is None:
            return AlgebraicNetworkSolution(
                bus_voltages=solution.terminal_voltages,
                status="UNVERIFIED",
                accepted=True,
                quality_verified=False,
                solver_name="legacy-DAESolution",
                bus_ids=tuple(solution.terminal_voltages),
                simulation_time=solution.time,
                diagnostics=("DAESolution did not carry algebraic quality metadata.",),
            )
        return quality

    def _make_discontinuity(
        self,
        pre: DAESolution,
        executions: tuple[EventExecution, ...],
        post: DAESolution | None,
        *,
        post_status: str,
    ) -> TransientDiscontinuity:
        pre_quality = self._algebraic_quality(pre)
        post_quality = self._algebraic_quality(post) if post is not None else None
        return TransientDiscontinuity(
            time=float(pre.time),
            event_ids=tuple(item.event_id for item in executions),
            event_executions=executions,
            pre_state=pre.state,
            pre_terminal_voltages=pre.terminal_voltages,
            pre_electrical_powers=self._electrical_powers(pre.state, pre.terminal_voltages),
            pre_algebraic_quality=pre_quality,
            pre_topology_revision=pre_quality.topology_revision,
            post_state=post.state if post is not None else None,
            post_terminal_voltages=post.terminal_voltages if post is not None else None,
            post_electrical_powers=self._electrical_powers(post.state, post.terminal_voltages) if post is not None else None,
            post_algebraic_quality=post_quality,
            post_topology_revision=(
                post_quality.topology_revision
                if post_quality is not None
                else (
                    pre_quality.topology_revision
                    if post_status in {"post_evaluation_failed_rolled_back", "dispatch_failed_rolled_back"}
                    else (executions[-1].post_event_revision if executions else None)
                )
            ),
            post_status=post_status,
        )

    def _build_result(
        self,
        times: list[float],
        states: list[np.ndarray],
        voltages: list[dict[str, complex]],
        powers: list[dict[str, tuple[float, float]]],
        algebraic_quality: list[AlgebraicNetworkSolution],
        executions: list[EventExecution],
        discontinuities: list[TransientDiscontinuity],
        *,
        provenance: Mapping[str, object] | None = None,
        execution_status: str = "incomplete",
        termination: Mapping[str, object] | None = None,
    ) -> TransientStabilityResult:
        result_provenance = dict(self.provenance if provenance is None else provenance)
        result_provenance["execution_status"] = str(execution_status)

        def coupling_boundary_record(quality: AlgebraicNetworkSolution | None) -> Mapping[str, object] | None:
            if quality is None:
                return None
            injection_result = quality.component_injection_result
            return {
                "topology_revision": quality.topology_revision,
                "coupling_iterations": quality.coupling_iterations,
                "normalized_voltage_residual": quality.coupling_residual,
                "coupling_tolerance": quality.coupling_tolerance,
                "component_injection_input_fingerprint": (
                    None if injection_result is None else injection_result.input_fingerprint
                ),
                "component_injection_status": (
                    None if injection_result is None else injection_result.status
                ),
            }

        result_provenance["event_boundary_component_coupling"] = tuple(
            {
                "time": float(item.time),
                "event_ids": tuple(item.event_ids),
                "post_status": item.post_status,
                "transaction_batch_ids": tuple(dict.fromkeys(
                    execution.transaction_batch_id
                    for execution in item.event_executions
                    if execution.transaction_batch_id is not None
                )),
                "rollback_failures": tuple(
                    {
                        "event_id": execution.event_id,
                        "transaction_batch_id": execution.transaction_batch_id,
                        "failure_type": execution.rollback_failure_type,
                        "failure_message": execution.rollback_failure_message,
                    }
                    for execution in item.event_executions
                    if execution.transaction_status == "rollback_failed"
                ),
                "pre_event": coupling_boundary_record(item.pre_algebraic_quality),
                "post_event": coupling_boundary_record(item.post_algebraic_quality),
            }
            for item in discontinuities
        )
        machine_system = self.dae_solver.machine_system
        if machine_system.component_count:
            missing_coupling = [
                index for index, quality in enumerate(algebraic_quality)
                if quality.coupling_iterations is None
                or quality.coupling_residual is None
                or quality.coupling_tolerance is None
            ]
            if missing_coupling:
                raise ValueError(
                    "A heterogeneous transient trajectory cannot publish accepted samples "
                    f"without coupled DAE convergence evidence; missing sample indices={missing_coupling}."
                )
            coupling_iterations = tuple(int(item.coupling_iterations) for item in algebraic_quality)
            coupling_residuals = tuple(float(item.coupling_residual) for item in algebraic_quality)
            coupling_tolerances = tuple(float(item.coupling_tolerance) for item in algebraic_quality)
            result_provenance["component_coupling"] = {
                "schema_version": 1,
                "status": "CONVERGENCE_VERIFIED" if algebraic_quality else "NO_ACCEPTED_SAMPLES",
                "sampling": "one_record_per_accepted_transient_sample",
                "stage_count": len(algebraic_quality),
                "iterations": coupling_iterations,
                "normalized_voltage_residuals": coupling_residuals,
                "tolerances": coupling_tolerances,
                "maximum_iterations": max(coupling_iterations, default=0),
                "maximum_normalized_voltage_residual": max(coupling_residuals, default=0.0),
                "maximum_declared_tolerance": max(coupling_tolerances, default=0.0),
                "coupling_method": "damped_fixed_point_component_current_bus_voltage_iteration",
            }
        else:
            result_provenance["component_coupling"] = {
                "schema_version": 1,
                "status": "NOT_APPLICABLE_MACHINE_ONLY",
                "sampling": "not_applicable",
                "stage_count": 0,
            }
        result_provenance["machine_frequency"] = {
            "schema_version": 1,
            "model": "nominal_frequency_hz * (1 + omega_pu)",
            "nominal_frequency_hz": result_provenance.get("nominal_frequency_hz"),
            "frequency_unit": "Hz",
            "speed_deviation_unit": "pu",
            "state_order": ("delta_rad", "omega_pu"),
            "machine_state_slices": {
                item.machine_id: {"start": int(item.start), "stop": int(item.stop)}
                for item in machine_system.state_layout
            },
            "coi_status": "UNAVAILABLE_REQUIRES_ISLAND_PARTITION_AND_MACHINE_MVA_BASES",
        }
        result_provenance["electrical_output_channels"] = {
            "branch_current": {"unit": "p.u.", "components": ("from_end_complex", "to_end_complex")},
            "switch_conduction_state": {"unit": "bool", "sampling": "exact_solver_sample"},
            "switch_availability_state": {"unit": "bool", "sampling": "exact_solver_sample"},
        }
        result_provenance["unavailable_physical_channels"] = {}
        result_provenance["trajectory_status"] = (
            "interrupted" if execution_status == "cancelled"
            else ("incomplete" if execution_status in {"failed", "incomplete"} else "completed")
        )
        if termination is not None:
            result_provenance["termination"] = dict(termination)
        result_provenance["last_valid_time"] = float(times[-1]) if times else None
        # Persist only detached event intent; runtime callbacks and closures
        # remain in EventManager and are never serialized.
        execution_by_id = {
            execution.event_id: execution
            for execution in self.event_manager.history
        }
        result_provenance["event_schedule"] = tuple(
            {
                "event_id": event.event_id,
                "event_type": event.event_type,
                "scheduled_time": float(event.time),
                "priority": int(event.priority),
                "description": str(event.description),
                "metadata": {str(key): value for key, value in event.metadata.items()},
                "status": (
                    execution_by_id[event.event_id].status
                    if event.triggered and event.event_id in execution_by_id
                    else (
                        "disabled" if not event.enabled
                        else (
                            "cancelled" if execution_status == "cancelled"
                            else ("skipped" if execution_status == "failed" else "pending")
                        )
                    )
                ),
                "dispatch_time": (
                    execution_by_id[event.event_id].dispatch_time
                    if event.triggered and event.event_id in execution_by_id else None
                ),
            }
            for event in self.event_manager.events
        )
        # The caller captures runtime provenance at the solver boundary. Preserve
        # that exact evidence; only synthesize it for direct builder callers that
        # did not supply a capture record.
        if result_provenance.get("event_runtime_state_schema_version") != 1:
            result_provenance.update(self._safe_event_runtime_state_provenance(
                discontinuities,
                observation_status=(
                    "OBSERVED_AT_COMPLETION" if execution_status != "failed" else "OBSERVED_AT_FAILURE"
                ),
            ))
        conductor_temperatures, thermal_unavailable = self._conductor_temperature_trajectory(times, algebraic_quality, discontinuities)
        if thermal_unavailable:
            result_provenance["unavailable_physical_channels"]["conductor_temperature"] = dict(thermal_unavailable)
        has_distributed_temperature_samples = any(
            ":segment:" in str(channel_id)
            for sample in conductor_temperatures
            for channel_id in sample
        )
        if has_distributed_temperature_samples:
            result_provenance["unavailable_physical_channels"]["spatial_conductor_temperature_gradient"] = (
                "Temperature is resolved only at the explicitly configured finite-volume segments; "
                "no sub-segment interpolation or finer spatial gradient is calculated."
            )
        else:
            result_provenance["unavailable_physical_channels"]["spatial_conductor_temperature_gradient"] = (
                "No distributed segment profile is configured; conductor temperature is lumped and uniform per branch/conductor."
            )
        if conductor_temperatures:
            result_provenance["thermal_output_channel"] = {
                "quantity": "conductor_temperature", "unit": "degC",
                "model": "distributed_finite_volume_when_profile_configured; otherwise_lumped_per_metre_heat_balance",
                "temperature_representation": "segment_resolved_only_for_explicit_distributed_profiles; no_spatial_interpolation",
                "heat_terms": ("joule_heating", "solar_gain", "convection", "thermal_radiation", "axial_fourier_conduction_for_distributed_profiles"),
                "current_basis": "balanced_positive_sequence_rms_phase_current",
                "coupling_mode": "one_way_electrical_current_to_thermal; temperature-adjusted resistance is used in the heat balance, but electrical network impedance is not re-solved as conductor temperature changes",
            }
        return TransientStabilityResult(
            time=np.asarray(times, dtype=float),
            states=np.vstack(states) if states else np.empty((0, self.dae_solver.state_size), dtype=float),
            terminal_voltages=tuple(voltages),
            electrical_powers=tuple(powers),
            events=tuple(executions),
            algebraic_quality=tuple(algebraic_quality),
            discontinuities=tuple(discontinuities),
            branch_currents=tuple(dict(item.branch_currents) for item in algebraic_quality),
            switch_states=tuple(dict(item.switch_states) for item in algebraic_quality),
            switch_availability_states=tuple(dict(item.switch_availability_states) for item in algebraic_quality),
            conductor_temperatures=conductor_temperatures,
            provenance=result_provenance,
        )

    def _conductor_temperature_trajectory(self, times: list[float], algebraic_quality: list[AlgebraicNetworkSolution], discontinuities: list[TransientDiscontinuity]) -> tuple[tuple[Mapping[str, float], ...], Mapping[str, str]]:
        """Integrate temperatures only where conductor data and thermal boundaries are complete."""
        runtime = getattr(self.dae_solver.network_solver, "__self__", None)
        event_state = getattr(runtime, "event_state", None)
        snapshot = getattr(event_state, "snapshot", None)
        environment = getattr(runtime, "thermal_environment", None)
        branches = tuple(getattr(snapshot, "branches", ()))
        transformers = tuple(getattr(snapshot, "transformers", ()))
        if not branches:
            reasons = {"scope": "No prepared line/cable conductor inventories are available."}
            if transformers:
                reasons["transformers"] = "Transformer winding, oil and hotspot thermal models are not implemented by this conductor heat-balance model."
            return (), MappingProxyType(reasons)
        distributed_profiles_present = any(
            conductor.distributed_thermal_profile is not None
            for branch in branches
            for conductor in getattr(getattr(branch, "conductor_system", None), "conductors", ())
        )
        if environment is None and not distributed_profiles_present:
            return (), MappingProxyType({"scope": "Thermal environment is not configured; lumped conductors require ambient temperature, convection and solar boundary conditions."})
        base_mva = getattr(runtime, "base_mva", None)
        voltage_bases = getattr(runtime, "bus_voltage_bases_kv", {})
        if base_mva is None or not voltage_bases:
            return (), MappingProxyType({"scope": "Power base and bus voltage bases are required to convert per-unit current to RMS amperes."})
        if len(times) != len(algebraic_quality):
            raise ValueError("Thermal integration requires exact time/current sample alignment.")
        enabled: dict[str, tuple[object, float, object]] = {}
        unavailable: dict[str, str] = {}
        if transformers:
            unavailable["transformers"] = "Transformer winding, oil and hotspot thermal models are not implemented by this conductor heat-balance model."
        for branch in branches:
            branch_id = str(branch.branch_id)
            system = getattr(branch, "conductor_system", None)
            if system is None:
                unavailable[branch_id] = "No explicit BranchConductorSystem is attached to this line/cable."
                continue
            voltage_base = voltage_bases.get(str(branch.from_bus_id))
            if voltage_base is None:
                unavailable[branch_id] = "FROM-bus voltage base is missing."
                continue
            current_base_a = float(base_mva) * 1.0e6 / (math.sqrt(3.0) * float(voltage_base) * 1.0e3)
            phase_conductors = tuple(item for item in system.conductors if item.role in (ConductorRole.PHASE_A, ConductorRole.PHASE_B, ConductorRole.PHASE_C))
            phase_roles = tuple(item.role for item in phase_conductors)
            if len(phase_conductors) != 3 or set(phase_roles) != {ConductorRole.PHASE_A, ConductorRole.PHASE_B, ConductorRole.PHASE_C}:
                unavailable[branch_id] = "Thermal calculation requires exactly one explicit A, B and C phase conductor; parallel bundles require a conductor-current distribution model."
                continue
            for conductor in system.conductors:
                key = f"{branch_id}:{conductor.conductor_id}"
                if conductor.role not in (ConductorRole.PHASE_A, ConductorRole.PHASE_B, ConductorRole.PHASE_C):
                    unavailable[key] = "Positive-sequence solver does not calculate neutral, PE, screen or pilot currents."
                elif conductor.thermal_parameters is None:
                    unavailable[key] = "Conductor thermal parameters and initial temperature are not configured."
                elif conductor.distributed_thermal_profile is None and environment is None:
                    unavailable[key] = "Lumped conductor thermal environment is not configured; distributed profiles require explicit segment-local environments."
                else:
                    enabled[key] = (branch, current_base_a, conductor)
        if not enabled:
            return (), MappingProxyType(unavailable or {"scope": "No phase conductor has a complete thermal parameter set."})
        if not times:
            return (), MappingProxyType({**unavailable, "scope": "No accepted electrical samples are available."})
        pre_event = {float(item.time): item.pre_algebraic_quality.branch_currents for item in discontinuities if item.pre_algebraic_quality is not None}
        required_branches = {str(branch.branch_id): branch for branch, _, _ in enabled.values()}
        def series_current_pu(quality: AlgebraicNetworkSolution, branch: object) -> float | None:
            branch_id = str(branch.branch_id)
            terminal_pair = quality.branch_currents.get(branch_id)
            if terminal_pair is None:
                return None
            vf = quality.bus_voltages.get(str(branch.from_bus_id))
            vt = quality.bus_voltages.get(str(branch.to_bus_id))
            if vf is None or vt is None:
                return None
            # A zero terminal-current pair is the solver's explicit out-of-service
            # representation. Otherwise use series current only, excluding the
            # nominal-pi charging current from conductor Joule heating.
            if quality.equipment_states:
                if branch_id not in quality.equipment_states:
                    return None
                if not quality.equipment_states[branch_id]:
                    return 0.0
            if not quality.equipment_states and abs(complex(terminal_pair[0])) <= 1e-15 and abs(complex(terminal_pair[1])) <= 1e-15:
                return 0.0
            impedance = complex(branch.r_pu, branch.x_pu)
            return abs((complex(vf) - complex(vt)) / impedance)
        for sample_index, quality in enumerate(algebraic_quality):
            if any(series_current_pu(quality, branch) is None for branch in required_branches.values()):
                return (), MappingProxyType({**unavailable, "scope": f"Required bus-voltage/branch-current data are incomplete at solver sample {sample_index}; no temperature trajectory is published."})
        for event_time, event_currents in pre_event.items():
            if any(math.isclose(event_time, float(sample_time), rel_tol=0.0, abs_tol=1e-12) for sample_time in times):
                boundary = next((item.pre_algebraic_quality for item in discontinuities if item.pre_algebraic_quality is not None and math.isclose(float(item.time), event_time, rel_tol=0.0, abs_tol=1e-12)), None)
                if boundary is None or any(series_current_pu(boundary, branch) is None for branch in required_branches.values()):
                    return (), MappingProxyType({**unavailable, "scope": f"Pre-event bus-voltage/branch-current data are incomplete at {event_time:g} s; no temperature trajectory is published."})
        temperatures = {key: float(conductor.thermal_parameters.initial_temperature_c) for key, (_, _, conductor) in enabled.items()}
        segment_states = {
            key: DistributedConductorThermalModel.initial_state(conductor.distributed_thermal_profile)
            for key, (_, _, conductor) in enabled.items()
            if conductor.distributed_thermal_profile is not None
        }
        def publish_temperature_sample() -> Mapping[str, float]:
            published: dict[str, float] = {}
            for key, (_, _, conductor) in enabled.items():
                if conductor.distributed_thermal_profile is None:
                    published[key] = temperatures[key]
                    continue
                for segment_index, value in enumerate(segment_states[key]):
                    published[f"{key}:segment:{segment_index:04d}"] = float(value)
            return MappingProxyType(published)
        samples: list[Mapping[str, float]] = [publish_temperature_sample()]
        for index in range(1, len(times)):
            duration = float(times[index] - times[index - 1])
            if duration <= 0.0:
                raise ValueError("Thermal integration requires strictly increasing sample times.")
            end_quality = algebraic_quality[index]
            for event_time in pre_event:
                if math.isclose(event_time, float(times[index]), rel_tol=0.0, abs_tol=1e-12):
                    end_quality = next(item.pre_algebraic_quality for item in discontinuities if item.pre_algebraic_quality is not None and math.isclose(float(item.time), event_time, rel_tol=0.0, abs_tol=1e-12))
                    break
            start_quality = algebraic_quality[index - 1]
            for key, (branch, current_base_a, conductor) in enabled.items():
                i0 = float(series_current_pu(start_quality, branch)) * current_base_a
                i1 = float(series_current_pu(end_quality, branch)) * current_base_a
                current_rms = math.sqrt(max(0.0, 0.5 * (i0 * i0 + i1 * i1)))
                parameters = conductor.thermal_parameters
                if conductor.distributed_thermal_profile is not None:
                    segment_states[key] = DistributedConductorThermalModel.advance(
                        parameters,
                        conductor.distributed_thermal_profile,
                        segment_states[key],
                        current_rms,
                        duration,
                    )
                else:
                    temperatures[key] = ConductorThermalModel.advance_temperature(parameters, environment, temperatures[key], current_rms, duration)
            samples.append(publish_temperature_sample())
        return tuple(samples), MappingProxyType(unavailable)

    def _record(
        self,
        solution: DAESolution,
        times: list[float],
        states: list[np.ndarray],
        voltages: list[dict[str, complex]],
        powers: list[dict[str, tuple[float, float]]],
        algebraic_quality: list[AlgebraicNetworkSolution],
    ) -> None:
        times.append(float(solution.time))
        states.append(np.asarray(solution.state, dtype=float).copy())
        voltages.append(dict(solution.terminal_voltages))
        powers.append(self._electrical_powers(solution.state, solution.terminal_voltages))
        quality = solution.algebraic_quality
        if quality is None:
            quality = AlgebraicNetworkSolution(
                bus_voltages=solution.terminal_voltages,
                status="UNVERIFIED",
                accepted=True,
                quality_verified=False,
                solver_name="legacy-DAESolution",
                bus_ids=tuple(solution.terminal_voltages),
                simulation_time=solution.time,
                diagnostics=("DAESolution did not carry algebraic quality metadata.",),
            )
        algebraic_quality.append(quality)

    def _electrical_powers(
        self,
        state: np.ndarray,
        voltages: Mapping[str, complex],
    ) -> dict[str, tuple[float, float]]:
        result: dict[str, tuple[float, float]] = {}
        offset = 0
        for machine in self.dae_solver.machines:
            machine_state = state[offset: offset + machine.state_size]
            offset += machine.state_size
            voltage = voltages.get(str(machine.bus_id))
            if voltage is None:
                continue
            if not self.dae_solver.is_machine_connected(machine.machine_id):
                result[str(machine.machine_id)] = (0.0, 0.0)
                continue
            output = machine.electrical_output(machine_state, voltage)
            result[str(machine.machine_id)] = (float(output.active_power), float(output.reactive_power))
        return result


__all__ = [
    "TransientStabilityError",
    "TransientStabilityResult",
    "TransientDiscontinuity",
    "TransientStabilitySolver",
]
