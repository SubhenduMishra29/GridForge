# ============================================================
# File: core/application/study_preparation.py
# GridForge V2 — Application Study Preparation Boundary
# Author: Subhendu Mishra
# ============================================================
"""Application-owned bridge from active project state to detached study inputs."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable

from core.analysis.dynamic_model_association import (
    DynamicMachineModelRegistry,
    DynamicComponentModelRegistry,
    resolve_dynamic_component_conductor_bindings,
)
from core.analysis.power_flow_preparation import PreparedPowerFlow, PowerFlowPreparation
from core.analysis.power_flow_configuration import PowerFlowStudyConfiguration
from core.analysis.short_circuit_preparation import ShortCircuitPreparation
from core.analysis.short_circuit_configuration import ShortCircuitStudyConfiguration
from core.analysis.transient_network import PreparedTransientStability
from core.solver.dynamics.component_contract import DynamicComponentTerminalBinding
from core.solver.dynamics.dynamic_component_factory import DynamicComponentModelFactoryRegistry
from core.network.electrical_boundary import conduction_state
from core.analysis.transient_stability import TransientStabilityStudyConfiguration
from core.solver.power_flow.result import PowerFlowResult
from core.solver.short_circuit.input import ShortCircuitInput

from .project import ProjectSnapshot
from .study import StudyExecutionContext


class StudyPreparationService:
    """Prepare detached Core study snapshots without exposing live Core objects to handlers."""

    _DRAFT_TOPOLOGY_ONLY_TYPES = frozenset({"breaker", "switch", "disconnector", "fuse"})
    _DRAFT_POWER_FLOW_TYPES = _DRAFT_TOPOLOGY_ONLY_TYPES | frozenset({
        "bus", "grid", "generator", "synchronous_machine", "load", "motor",
        "solar", "battery", "line", "cable", "transformer", "shunt",
        "capacitor", "reactor",
    })
    _DRAFT_SHORT_CIRCUIT_TYPES = _DRAFT_TOPOLOGY_ONLY_TYPES | frozenset({
        "bus", "grid", "generator", "synchronous_machine", "motor",
        "line", "cable", "transformer",
    })

    def __init__(self, execution_context: StudyExecutionContext) -> None:
        if not isinstance(execution_context, StudyExecutionContext):
            raise TypeError("execution_context must be StudyExecutionContext.")
        self._execution_context = execution_context

    def _validate_draft_solver_eligibility(self, study_type: str) -> None:
        if self._execution_context.draft_snapshot_id is None:
            return
        supported = (
            self._DRAFT_POWER_FLOW_TYPES
            if study_type == "power_flow"
            else self._DRAFT_SHORT_CIRCUIT_TYPES
        )
        unsupported = tuple(
            (equipment_type, draft_id)
            for equipment_type, draft_id in self._execution_context.draft_equipment
            if equipment_type not in supported
        )
        if unsupported:
            details = ", ".join(
                f"{equipment_type}:{draft_id}" for equipment_type, draft_id in unsupported
            )
            raise ValueError(
                f"Draft {study_type.replace('_', ' ')} has no supported numerical model for: {details}."
            )

    def _draft_preparation_error(self, study_type: str, exc: Exception) -> ValueError:
        context = self._execution_context
        equipment = ", ".join(
            f"{equipment_type}:{draft_id}"
            for equipment_type, draft_id in context.draft_equipment
        ) or "none"
        return ValueError(
            f"Draft {study_type.replace('_', ' ')} preparation rejected the isolated candidate "
            f"(document={context.draft_document_id}, snapshot={context.draft_snapshot_id}, "
            f"revision={context.draft_revision}; draft equipment={equipment}): "
            f"{type(exc).__name__}: {exc}"
        )

    @property
    def snapshot(self) -> ProjectSnapshot:
        return self._execution_context.project_snapshot

    @property
    def topology(self):
        return self._execution_context.topology_snapshot

    def prepare_power_flow(self, configuration: PowerFlowStudyConfiguration) -> PreparedPowerFlow:
        if not isinstance(configuration, PowerFlowStudyConfiguration):
            raise TypeError("configuration must be PowerFlowStudyConfiguration.")
        try:
            self._validate_draft_solver_eligibility("power_flow")
            prepared = PowerFlowPreparation.prepare(
                self._execution_context.project_snapshot.network,
                configuration,
                topology_snapshot=self.topology,
            )
        except Exception as exc:
            if self._execution_context.draft_snapshot_id is None:
                raise
            raise self._draft_preparation_error("power_flow", exc) from exc
        revision = self._execution_context.source_revision
        return replace(
            prepared,
            source_revision=(
                revision.model_revision,
                revision.topology_revision,
                revision.presentation_revision,
                revision.persisted_revision,
            ),
        )

    def prepare_short_circuit(
        self,
        configuration: ShortCircuitStudyConfiguration,
        *,
        should_cancel: Callable[[], bool] | None = None,
    ) -> ShortCircuitInput:
        if should_cancel is not None and not callable(should_cancel):
            raise TypeError("should_cancel must be callable or None.")
        if not isinstance(configuration, ShortCircuitStudyConfiguration):
            raise TypeError("configuration must be ShortCircuitStudyConfiguration.")
        try:
            self._validate_draft_solver_eligibility("short_circuit")
            preparation = ShortCircuitPreparation(
                self._execution_context.project_snapshot.network,
                base_mva=(configuration.base_mva if configuration.base_mva is not None else configuration.metadata.get("base_mva")),
            )
            return preparation.prepare(
                configuration.fault_type,
                configuration.fault_bus_id,
                configuration.fault_impedance,
                elements=configuration.element_ids or None,
                topology_snapshot=self.topology,
                phase_domain_case=configuration.phase_domain_case,
                phase_domain_sources=configuration.phase_domain_sources or None,
                phase_domain_faults=configuration.phase_domain_faults or None,
                should_cancel=should_cancel,
            )
        except InterruptedError:
            raise
        except Exception as exc:
            if self._execution_context.draft_snapshot_id is None:
                raise
            raise self._draft_preparation_error("short_circuit", exc) from exc

    def prepare_transient_stability(
        self,
        configuration: TransientStabilityStudyConfiguration,
        prepared_power_flow: PreparedPowerFlow,
        power_flow_result: PowerFlowResult,
        dynamic_models: DynamicMachineModelRegistry,
        dynamic_component_models: DynamicComponentModelRegistry | None = None,
        model_factories: DynamicComponentModelFactoryRegistry | None = None,
    ) -> PreparedTransientStability:
        """Prepare a detached transient study from an already-solved PF operating point."""
        if not isinstance(configuration, TransientStabilityStudyConfiguration):
            raise TypeError("configuration must be TransientStabilityStudyConfiguration.")
        if not isinstance(prepared_power_flow, PreparedPowerFlow):
            raise TypeError("prepared_power_flow must be PreparedPowerFlow.")
        if not isinstance(power_flow_result, PowerFlowResult):
            raise TypeError("power_flow_result must be PowerFlowResult.")
        if not isinstance(dynamic_models, DynamicMachineModelRegistry):
            raise TypeError("dynamic_models must be DynamicMachineModelRegistry.")
        if dynamic_component_models is not None and not isinstance(
            dynamic_component_models, DynamicComponentModelRegistry
        ):
            raise TypeError("dynamic_component_models must be DynamicComponentModelRegistry.")
        if model_factories is not None and not isinstance(
            model_factories, DynamicComponentModelFactoryRegistry
        ):
            raise TypeError("model_factories must be DynamicComponentModelFactoryRegistry.")

        component_associations = (
            () if dynamic_component_models is None else dynamic_component_models.all()
        )
        if component_associations and model_factories is None:
            raise ValueError(
                "Transient Stability has persisted dynamic-component associations but no "
                "Application-owned model factory registry; execution is refused."
            )
        for association in component_associations:
            if association.project_id != self._execution_context.project_id:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} belongs to another project."
                )
            if association.activation_generation != self._execution_context.activation_generation:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} belongs to another activation generation."
                )
            try:
                equipment = self._execution_context.project_snapshot.network.get_by_identity(
                    association.equipment_id
                )
            except KeyError as exc:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} references missing Core equipment "
                    f"{association.equipment_id!r}."
                ) from exc
            if str(getattr(equipment, "id", "")) != association.equipment_id:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} did not resolve to its exact Core equipment identity."
                )
            model_factories.validate_association(association)

        revision = self._execution_context.source_revision
        expected_revision = (
            revision.model_revision,
            revision.topology_revision,
            revision.presentation_revision,
            revision.persisted_revision,
        )
        if prepared_power_flow.source_revision is None:
            raise ValueError(
                "Transient stability requires a Power Flow snapshot prepared by the active "
                "Application study context; unversioned operating points are not accepted."
            )
        # Presentation and persistence revisions do not change electrical inputs.
        if prepared_power_flow.source_revision[:2] != expected_revision[:2]:
            raise ValueError(
                "Power Flow operating point model/topology revision does not match the active "
                "StudyExecutionContext; rerun Power Flow before transient stability."
            )
        if prepared_power_flow.project_id != self._execution_context.project_id:
            raise ValueError("Power Flow operating point belongs to a different project.")
        if prepared_power_flow.activation_generation != self._execution_context.activation_generation:
            raise ValueError("Power Flow operating point belongs to a different project activation.")
        if prepared_power_flow.topology_revision != self.topology.topology_revision:
            raise ValueError("Power Flow operating point topology revision is stale.")

        # A transient operating point is valid only when the successful
        # numerical result belongs to this exact detached Power Flow input.
        # Bus ordering alone is insufficient: separate snapshots can share
        # identical Bus IDs while carrying different model parameters.
        if not power_flow_result.success:
            raise ValueError(
                "Transient Stability requires a converged initial Power Flow result."
            )
        if power_flow_result.bus_ids != prepared_power_flow.bus_ids:
            raise ValueError(
                "Initial Power Flow result bus ordering does not match the "
                "prepared Power Flow snapshot."
            )
        expected_snapshot_id = prepared_power_flow.input.snapshot_id
        if power_flow_result.snapshot_id != expected_snapshot_id:
            raise ValueError(
                "Initial Power Flow result snapshot identity does not match "
                "the prepared Power Flow input."
            )

        # Dynamics inherits canonical Bus identity from the same topology
        # snapshot used to prepare Power Flow. Dynamic-model associations
        # contain engineering configuration only; they cannot introduce an
        # alternate electrical attachment.
        canonical_buses = set(self.topology.bus_ids)
        attachment_records: dict[tuple[str, str], list[Any]] = {}
        attachments_by_equipment: dict[str, list[Any]] = {}
        for record in self.topology.equipment_bus_attachments:
            attachment_records.setdefault(
                (record.equipment_id, record.terminal_role), []
            ).append(record)
            attachments_by_equipment.setdefault(record.equipment_id, []).append(record)
        attachments = {
            key: records[0].bus_id
            for key, records in attachment_records.items()
            if len(records) == 1
        }
        component_terminal_bindings: list[DynamicComponentTerminalBinding] = []
        component_equipment: dict[str, tuple[str, str, str]] = {}
        conductor_roles_by_equipment: dict[tuple[str, str], tuple[str, ...]] = {}
        associations = dynamic_models.all()
        machine_equipment_ids = {str(item.machine_id) for item in associations}
        machine_component_ids = set(machine_equipment_ids)
        generic_equipment_ids = {item.equipment_id for item in component_associations}
        generic_component_ids = {item.component_id for item in component_associations}
        if machine_equipment_ids & generic_equipment_ids:
            raise ValueError(
                "One canonical Core equipment identity cannot be registered simultaneously "
                "as a synchronous-machine model and a generic dynamic component."
            )
        if machine_component_ids & generic_component_ids:
            raise ValueError(
                "Synchronous-machine and generic dynamic component IDs must be globally unique "
                "within one transient study."
            )
        machine_connection_paths: dict[str, tuple[str, ...]] = {}
        machine_rotor_policies: dict[str, str] = {}
        machine_base_mva: dict[str, float] = {}
        switch_states: dict[str, bool] = {}
        switch_available_states: dict[str, bool] = {}
        switch_connections: dict[str, tuple[str, str]] = {}
        switching_types = {"breaker", "switch", "disconnector", "fuse"}
        registry = getattr(self._execution_context.project_snapshot.network, "registry", None)
        if registry is None or not callable(getattr(registry, "get_by_identity", None)):
            raise ValueError(
                "Transient stability requires the detached ProjectSnapshot Network registry "
                "to capture canonical switching-device states."
            )
        # Capture every fully bus-attached switching device, not only
        # generator breakers: closed ideal switches contract Bus nodes in
        # the detached numerical network, while open switches leave them
        # separated. Only canonical equipment IDs are used.
        for switch_id, switch_attachments in attachments_by_equipment.items():
            if not switch_attachments:
                continue
            equipment_types = {item.equipment_type for item in switch_attachments}
            if len(equipment_types) != 1 or next(iter(equipment_types)) not in switching_types:
                continue
            if len(switch_attachments) != 2:
                continue
            switch_buses = tuple(item.bus_id for item in switch_attachments)
            if switch_buses[0] == switch_buses[1]:
                continue
            try:
                switch = registry.get_by_identity(switch_id)
            except KeyError as exc:
                raise ValueError(
                    f"Canonical switching equipment '{switch_id}' is missing from the detached ProjectSnapshot Network registry."
                ) from exc
            switch_connections[switch_id] = switch_buses
            switch_states[switch_id] = bool(conduction_state(switch))
            switch_available_states[switch_id] = (
                bool(getattr(switch, "in_service", False))
                and not bool(getattr(switch, "failed", False))
                and not bool(getattr(switch, "blown", False))
            )

        for association in component_associations:
            equipment_id = association.equipment_id
            try:
                equipment = registry.get_by_identity(equipment_id)
            except KeyError as exc:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} references missing "
                    f"Core equipment {equipment_id!r}."
                ) from exc
            if str(getattr(equipment, "id", "")) != equipment_id:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} did not resolve to "
                    "its exact canonical Core equipment identity."
                )
            terminals = tuple(getattr(equipment, "terminals", ()) or ())
            if not terminals:
                terminal = getattr(equipment, "terminal", None)
                terminals = () if terminal is None else (terminal,)
            owned_terminals = tuple(
                terminal for terminal in terminals
                if getattr(terminal, "owner", None) is equipment
                and isinstance(getattr(terminal, "role", None), str)
                and terminal.role.strip()
            )
            if len(owned_terminals) != 1:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} requires exactly "
                    f"one canonical owned Core terminal; found {len(owned_terminals)}."
                )
            terminal_role = owned_terminals[0].role
            matching = attachment_records.get((equipment_id, terminal_role), ())
            if len(matching) != 1 or matching[0].bus_id is None:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} requires exactly "
                    "one canonical Bus attachment for its Core terminal."
                )
            attachment = matching[0]
            if attachment.bus_id not in canonical_buses:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} resolves to a Bus "
                    "outside the captured canonical topology."
                )
            equipment_type = str(getattr(equipment, "TYPE", "")).strip().lower()
            if not equipment_type or attachment.equipment_type != equipment_type:
                raise ValueError(
                    f"Dynamic component {association.component_id!r} equipment type "
                    "does not match its canonical topology attachment."
                )
            component_terminal_bindings.append(
                DynamicComponentTerminalBinding(
                    component_id=association.component_id,
                    equipment_id=equipment_id,
                    equipment_type=equipment_type,
                    terminal_role=terminal_role,
                    bus_id=attachment.bus_id,
                    project_id=self._execution_context.project_id,
                    activation_generation=self._execution_context.activation_generation,
                    topology_revision=self.topology.topology_revision,
                )
            )

        for association in associations:
            machine_id = str(association.machine_id)
            bus_id = str(association.bus_id)
            if association.project_id != self._execution_context.project_id:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' association belongs to project "
                    f"'{association.project_id}', not active project '{self._execution_context.project_id}'."
                )
            if association.activation_generation != self._execution_context.activation_generation:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' association belongs to activation "
                    f"{association.activation_generation}, not active activation "
                    f"{self._execution_context.activation_generation}."
                )
            if bus_id not in canonical_buses:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' references unknown Bus '{bus_id}' "
                    "in the canonical TopologySnapshot."
                )
            matching_attachments = attachment_records.get((machine_id, "terminal"), ())
            if len(matching_attachments) != 1:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' must have exactly one canonical "
                    f"terminal Bus attachment; found {len(matching_attachments)}."
                )
            attached_bus_id = matching_attachments[0].bus_id
            if attached_bus_id is None:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' has no canonical terminal attachment "
                    "in the TopologySnapshot."
                )
            if attached_bus_id != bus_id:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' bus '{bus_id}' does not match "
                    f"canonical topology attachment '{attached_bus_id}'."
                )
            try:
                equipment = registry.get_by_identity(machine_id)
            except KeyError as exc:
                raise ValueError(
                    f"Dynamic component '{machine_id}' is missing from the detached Network registry."
                ) from exc
            if str(getattr(equipment, "id", "")) != machine_id:
                raise ValueError(
                    f"Dynamic component '{machine_id}' did not resolve to its exact canonical equipment identity."
                )
            terminals = tuple(getattr(equipment, "terminals", ()))
            resolved_terminals = tuple(
                terminal for terminal in terminals
                if getattr(terminal, "role", None) == "terminal"
                and getattr(terminal, "owner", None) is equipment
            )
            if len(resolved_terminals) != 1:
                raise ValueError(
                    f"Dynamic component '{machine_id}' must expose exactly one canonical "
                    f"owned 'terminal' Terminal; found {len(resolved_terminals)}."
                )
            attachment = matching_attachments[0]
            component_terminal_bindings.append(
                DynamicComponentTerminalBinding(
                    component_id=machine_id,
                    equipment_id=machine_id,
                    equipment_type=attachment.equipment_type,
                    terminal_role=resolved_terminals[0].role,
                    bus_id=attached_bus_id,
                    project_id=self._execution_context.project_id,
                    activation_generation=self._execution_context.activation_generation,
                    topology_revision=self.topology.topology_revision,
                )
            )
            component_equipment[machine_id] = (
                attachment.equipment_type,
                machine_id,
                attached_bus_id,
            )
            if association.conductor_roles:
                conductor_roles_by_equipment[(attachment.equipment_type, machine_id)] = (
                    association.conductor_roles
                )
            if not association.connection_path:
                raise ValueError(
                    f"Dynamic machine '{machine_id}' on Bus '{bus_id}' has no persisted "
                    "machine-to-network breaker-controlled connection_path; transient preparation "
                    "fails closed rather than inferring a path from names or proximity."
                )

            # The ordered path is a persisted engineering identity, not a
            # display-name heuristic. Resolve each switch from canonical
            # terminal-to-Bus attachments and require a contiguous path.
            current_bus = bus_id
            visited_buses = {current_bus}
            for switch_id in association.connection_path:
                switch_attachments = attachments_by_equipment.get(switch_id, ())
                if len(switch_attachments) != 2:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' connection path target "
                        f"'{switch_id}' must have exactly two canonical terminal attachments; "
                        f"found {len(switch_attachments)}."
                    )
                equipment_types = {item.equipment_type for item in switch_attachments}
                path_buses = {item.bus_id for item in switch_attachments}
                if len(equipment_types) != 1 or next(iter(equipment_types)) not in switching_types:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' path target '{switch_id}' is not "
                        "a canonical breaker/switch/disconnector/fuse."
                    )
                if len(path_buses) != 2:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' path target '{switch_id}' "
                        "does not connect two distinct Buses."
                    )
                if current_bus not in path_buses:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' connection path is discontinuous "
                        f"at switch '{switch_id}': current Bus '{current_bus}' is not one "
                        f"of {sorted(path_buses)!r}."
                    )
                next_bus = next(item for item in path_buses if item != current_bus)
                if next_bus in visited_buses:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' connection path loops at "
                        f"switch '{switch_id}' and Bus '{next_bus}'."
                    )
                if switch_id not in switch_connections:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' path target '{switch_id}' "
                        "does not resolve to a fully attached canonical switching connection."
                    )
                switch = registry.get_by_identity(switch_id)
                if str(getattr(switch, "id", "")) != switch_id:
                    raise ValueError(
                        f"Dynamic machine '{machine_id}' path target '{switch_id}' "
                        "does not resolve to the same canonical object identity."
                    )
                current_bus = next_bus
                visited_buses.add(current_bus)

            machine_connection_paths[machine_id] = tuple(association.connection_path)
            machine_rotor_policies[machine_id] = association.disconnected_rotor_policy
            if association.machine_base_mva is not None:
                machine_base_mva[machine_id] = float(association.machine_base_mva)

        if prepared_power_flow.bus_ids != self.topology.bus_ids:
            raise ValueError(
                "Prepared Power Flow bus ordering does not match the canonical "
                "TopologySnapshot used by this StudyExecutionContext."
            )

        component_conductor_bindings = ()
        if associations and any(item.conductor_roles for item in associations):
            missing_inventories = tuple(
                item.machine_id for item in associations if not item.conductor_roles
            )
            if missing_inventories:
                raise ValueError(
                    "Transient component conductor binding requires an explicit physical "
                    "conductor inventory for every dynamic machine; missing="
                    f"{missing_inventories!r}."
                )
            if set(conductor_roles_by_equipment) != {
                (target[0], target[1]) for target in component_equipment.values()
            }:
                raise ValueError(
                    "Transient physical conductor inventories do not cover the exact "
                    "dynamic equipment identities."
                )
            phase_domain_network = (
                self._execution_context.project_snapshot.network
                .build_phase_domain_conductor_snapshot(
                    single_terminal_conductor_roles_by_equipment=conductor_roles_by_equipment
                )
            )
            component_conductor_bindings = resolve_dynamic_component_conductor_bindings(
                self._execution_context.project_snapshot.network,
                self.topology,
                phase_domain_network,
                component_equipment=component_equipment,
                conductor_roles_by_equipment=conductor_roles_by_equipment,
            )

        return PreparedTransientStability.from_power_flow(
            prepared_power_flow,
            power_flow_result,
            dynamic_models,
            dynamic_component_models=dynamic_component_models,
            model_factories=model_factories,
            project_id=self._execution_context.project_id,
            activation_generation=self._execution_context.activation_generation,
            source_revision=(
                self._execution_context.source_revision.model_revision,
                self._execution_context.source_revision.topology_revision,
                self._execution_context.source_revision.presentation_revision,
                self._execution_context.source_revision.persisted_revision,
            ),
            machine_connection_paths=machine_connection_paths,
            machine_rotor_policies=machine_rotor_policies,
            machine_base_mva=machine_base_mva,
            component_terminal_bindings=tuple(component_terminal_bindings),
            component_conductor_bindings=component_conductor_bindings,
            switch_states=switch_states,
            switch_available_states=switch_available_states,
            switch_connections=switch_connections,
            event_scenario=configuration.event_scenario,
            simulation_window={
                "start_time": configuration.start_time,
                "end_time": configuration.end_time,
                "dt": configuration.dt,
            },
            thermal_environment=configuration.thermal_environment,
        )


__all__ = ["StudyPreparationService"]
