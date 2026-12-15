# ============================================================
# File: ui/controllers/study_case_controller.py
# GridForge V2 — Study Case Interaction Boundary
# Author: Subhendu Mishra
# ============================================================

"""UI interaction boundary for creating and running Application-owned Study Cases."""

from __future__ import annotations

from dataclasses import replace

from collections.abc import Callable, Iterable
import math
from uuid import UUID
from threading import RLock
from typing import Any

from core.analysis.power_flow_configuration import PowerFlowStudyConfiguration
from core.analysis.short_circuit_configuration import ShortCircuitStudyConfiguration
from core.analysis.transient_stability import TransientStabilityStudyConfiguration
from core.application.protection_study import (
    ProtectionCoordinationPairConfiguration,
    ProtectionFaultScenario,
    ProtectionStudyConfiguration,
)
from core.solver.short_circuit.fault_types import FaultType


class StudyCaseController:
    """Translate Study Case UI intent into the Application study boundary."""

    def __init__(self, *, application: Any, error_handler: Callable[[BaseException], object] | None = None) -> None:
        if application is None:
            raise ValueError("application is required.")
        if not callable(getattr(application, "study_case", None)):
            raise TypeError("application must expose study_case().")
        if not callable(getattr(application, "submit_study_case", None)):
            raise TypeError("application must expose submit_study_case().")
        self._application = application
        self._error_handler = error_handler
        self._active_scopes: dict[UUID, tuple[str, int]] = {}
        self._scope_lock = RLock()

    def read_protection_authoring_catalog(self) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
        """Return detached function and measurement-binding choices from Application."""
        read_functions = getattr(self._application, "read_protection_function_configurations", None)
        read_bindings = getattr(self._application, "read_protection_measurement_bindings", None)
        if not callable(read_functions) or not callable(read_bindings):
            raise RuntimeError("Application Protection authoring read models are unavailable.")
        return tuple(read_functions()), tuple(read_bindings())

    def run_study(self, study_id: UUID) -> object | None:
        """Run the selected structured Study Case through Application only."""
        if not isinstance(study_id, UUID):
            try:
                study_id = UUID(str(study_id))
            except (TypeError, ValueError) as exc:
                return self._handle_error(ValueError("Selected Study Case identity is invalid."), cause=exc)
        try:
            case = self._application.study_case(study_id)
            scope = (case.project_id, case.activation_generation)
            with self._scope_lock:
                self._active_scopes[study_id] = scope
            future = self._application.submit_study_case(study_id)

            def _release_scope(_completed: object) -> None:
                with self._scope_lock:
                    if self._active_scopes.get(study_id) == scope:
                        self._active_scopes.pop(study_id, None)

            future.add_done_callback(_release_scope)
            return future
        except Exception as exc:
            with self._scope_lock:
                self._active_scopes.pop(study_id, None)
            return self._handle_error(exc)

    def run_draft_study(self, study_id: UUID) -> object | None:
        """Run Power Flow/Short-Circuit on the active SLD document's detached draft snapshot."""
        if not isinstance(study_id, UUID):
            try:
                study_id = UUID(str(study_id))
            except (TypeError, ValueError) as exc:
                return self._handle_error(ValueError("Selected Study Case identity is invalid."), cause=exc)
        try:
            case = self._application.study_case(study_id)
            if case.study_type not in {"power_flow", "short_circuit"}:
                raise ValueError("Draft studies support Power Flow and Short-Circuit only.")
            submit = getattr(self._application, "submit_draft_study_case", None)
            if not callable(submit):
                raise RuntimeError("Application draft-study execution is not configured.")
            scope = (case.project_id, case.activation_generation)
            with self._scope_lock:
                self._active_scopes[study_id] = scope
            future = submit(study_id)

            def _release_scope(_completed: object) -> None:
                with self._scope_lock:
                    if self._active_scopes.get(study_id) == scope:
                        self._active_scopes.pop(study_id, None)

            future.add_done_callback(_release_scope)
            return future
        except Exception as exc:
            with self._scope_lock:
                self._active_scopes.pop(study_id, None)
            return self._handle_error(exc)

    def cancel_study(self, study_id: UUID) -> bool:
        """Cancel using the exact project activation captured at submission."""
        with self._scope_lock:
            scope = self._active_scopes.get(study_id)
        if scope is None:
            return False
        project_id, activation_generation = scope
        try:
            return bool(self._application.cancel_study(
                study_id, project_id=project_id,
                activation_generation=activation_generation,
            ))
        except Exception as exc:
            self._handle_error(exc)
            return False

    def handle_async_error(self, error: BaseException) -> None:
        """Surface worker failures from the panel's Qt-thread Future poll."""
        if self._error_handler is not None:
            self._error_handler(error)

    def export_study_comparison(
        self, left_source: str, left_record_id: UUID | str,
        right_source: str, right_record_id: UUID | str,
    ) -> str:
        """Request a live/archive Study comparison export through Application."""
        try:
            left_id = left_record_id if isinstance(left_record_id, UUID) else UUID(str(left_record_id))
            right_id = right_record_id if isinstance(right_record_id, UUID) else UUID(str(right_record_id))
        except (TypeError, ValueError) as exc:
            return self._handle_error(ValueError("Selected Study execution identity is invalid."), cause=exc)
        if (
            not isinstance(left_source, str) or left_source not in {"live", "archive"}
            or not isinstance(right_source, str) or right_source not in {"live", "archive"}
        ):
            return self._handle_error(ValueError("Selected Study execution source is invalid."))
        try:
            export = getattr(self._application, "export_study_comparison", None)
            if not callable(export):
                raise RuntimeError("Application unified Study comparison export is unavailable.")
            payload = export(left_source, left_id, right_source, right_id)
            if not isinstance(payload, str) or not payload:
                raise RuntimeError("Application returned an empty Study comparison export.")
            return payload
        except Exception as exc:
            return self._handle_error(exc)

    def available_bus_ids(self) -> tuple[str, ...]:
        """Return canonical Bus identities from the Application read model."""
        read_network = getattr(self._application, "read_network", None)
        if not callable(read_network):
            raise TypeError("application must expose read_network().")
        snapshot = read_network()
        return tuple(sorted(
            str(element.object_id)
            for element in getattr(snapshot, "elements", ())
            if str(getattr(element, "element_type", "")).strip().lower() == "bus"
            and str(getattr(element, "object_id", "")).strip()
        ))

    @staticmethod
    def _positive_finite(value: object, label: str) -> float:
        try:
            parsed = float(str(value).strip())
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label} must be entered as a number.") from exc
        if not math.isfinite(parsed) or parsed <= 0.0:
            raise ValueError(f"{label} must be finite and greater than zero.")
        return parsed

    @staticmethod
    def _nonnegative_finite(value: object, label: str) -> float:
        try:
            parsed = float(str(value).strip())
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label} must be entered as a number.") from exc
        if not math.isfinite(parsed) or parsed < 0.0:
            raise ValueError(f"{label} must be finite and non-negative.")
        return parsed

    def create_study_case(
        self,
        study_type: str,
        display_name: str,
        slack_bus_id: str,
        pv_bus_ids: Iterable[str],
        base_mva_text: str,
        fault_bus_id: str,
        fault_type: str,
        fault_resistance_text: str,
        fault_reactance_text: str,
        end_time_text: str,
        dt_text: str,
        protection_evaluation_time_text: str = "",
        protection_timestep_text: str = "",
        protection_scenario_id_text: str = "",
        protection_fault_bus_id: str = "",
        protection_fault_type: str = "3PH",
        protection_fault_resistance_text: str = "0",
        protection_fault_reactance_text: str = "0",
        protection_downstream_element_id: str = "",
        protection_downstream_binding_id: str = "",
        protection_upstream_element_id: str = "",
        protection_upstream_binding_id: str = "",
        protection_breaker_clearing_time_text: str = "",
        protection_required_cti_text: str = "",
        protection_scenario_rows: Iterable[tuple[str, str, str, str, str]] = (),
        protection_coordination_rows: Iterable[tuple[str, str, str, str, str, str]] = (),
        protection_fault_scenarios: Iterable[ProtectionFaultScenario] = (),
        protection_coordination_pairs: Iterable[ProtectionCoordinationPairConfiguration] = (),
    ) -> object | None:
        """Validate typed configuration and register it through Application."""
        try:
            study_type = str(study_type).strip().lower()
            bus_ids = self.available_bus_ids()
            if not bus_ids:
                raise ValueError("The active network has no Bus objects.")
            bus_set = set(bus_ids)
            if study_type == "power_flow":
                slack_id, pv_ids = self._operating_point(bus_set, slack_bus_id, pv_bus_ids)
                configuration = PowerFlowStudyConfiguration.from_mapping(
                    {bus_id: "SLACK" if bus_id == slack_id else "PV" if bus_id in pv_ids else "PQ" for bus_id in bus_ids},
                    base_mva=self._positive_finite(base_mva_text, "System base MVA"),
                )
            elif study_type == "short_circuit":
                fault_bus = str(fault_bus_id).strip()
                if fault_bus not in bus_set:
                    raise ValueError("Select a valid fault Bus from the active network.")
                try:
                    resistance = float(str(fault_resistance_text).strip())
                    reactance = float(str(fault_reactance_text).strip())
                except (TypeError, ValueError) as exc:
                    raise ValueError("Fault resistance and reactance must be numbers.") from exc
                if not math.isfinite(resistance) or not math.isfinite(reactance):
                    raise ValueError("Fault resistance and reactance must be finite.")
                configuration = ShortCircuitStudyConfiguration(
                    fault_type=FaultType.from_value(fault_type),
                    fault_bus_id=fault_bus,
                    fault_impedance=complex(resistance, reactance),
                    base_mva=self._positive_finite(base_mva_text, "System base MVA"),
                )
            elif study_type == "transient_stability":
                slack_id, pv_ids = self._operating_point(bus_set, slack_bus_id, pv_bus_ids)
                initial_pf = PowerFlowStudyConfiguration.from_mapping(
                    {bus_id: "SLACK" if bus_id == slack_id else "PV" if bus_id in pv_ids else "PQ" for bus_id in bus_ids},
                    base_mva=self._positive_finite(base_mva_text, "Initial Power Flow system base MVA"),
                )
                try:
                    end_time = float(str(end_time_text).strip())
                    dt = float(str(dt_text).strip())
                except (TypeError, ValueError) as exc:
                    raise ValueError("Transient end time and time step must be numbers.") from exc
                configuration = TransientStabilityStudyConfiguration(
                    start_time=0.0,
                    end_time=end_time,
                    dt=dt,
                    power_flow_configuration=initial_pf,
                )
            elif study_type == "protection":
                evaluation_time = self._nonnegative_finite(
                    protection_evaluation_time_text,
                    "Protection evaluation time",
                )
                timestep = (
                    self._nonnegative_finite(
                        protection_timestep_text,
                        "Protection evaluation time step",
                    )
                    if str(protection_timestep_text).strip()
                    else None
                )
                fault_scenarios = tuple(protection_fault_scenarios)
                coordination_pairs = tuple(protection_coordination_pairs)
                scenario_rows = tuple(protection_scenario_rows)
                if scenario_rows and protection_scenario_id_text.strip():
                    raise ValueError("Add the current fault scenario to the scenario list before creating the Study Case.")
                for row in scenario_rows:
                    if not isinstance(row, (tuple, list)) or len(row) != 5:
                        raise TypeError("Each Protection fault scenario row must contain ID, Bus, fault type, resistance and reactance.")
                    row_id, row_bus, row_type, row_r_text, row_x_text = row
                    row_id = str(row_id).strip()
                    row_bus = str(row_bus).strip()
                    if not row_id or row_bus not in bus_set:
                        raise ValueError("Each Protection scenario requires a unique ID and a valid active-network Bus.")
                    try:
                        row_r = float(str(row_r_text).strip())
                        row_x = float(str(row_x_text).strip())
                    except (TypeError, ValueError) as exc:
                        raise ValueError(f"Protection scenario {row_id!r} resistance/reactance must be numeric.") from exc
                    if not math.isfinite(row_r) or not math.isfinite(row_x) or row_r < 0.0:
                        raise ValueError(f"Protection scenario {row_id!r} impedance must be finite with non-negative resistance.")
                    fault_scenarios += (ProtectionFaultScenario(
                        scenario_id=row_id,
                        configuration=ShortCircuitStudyConfiguration(
                            fault_type=FaultType.from_value(row_type),
                            fault_bus_id=row_bus,
                            fault_impedance=complex(row_r, row_x),
                            base_mva=self._positive_finite(base_mva_text, "Protection scenario system base MVA"),
                        ),
                    ),)
                coordination_rows = tuple(protection_coordination_rows)
                for row in coordination_rows:
                    if not isinstance(row, (tuple, list)) or len(row) != 6:
                        raise TypeError("Each Protection coordination row must contain downstream function/binding, upstream function/binding, clearing time and CTI.")
                    down_id, down_binding, up_id, up_binding, clearing_text, cti_text = row
                    coordination_pairs += (ProtectionCoordinationPairConfiguration(
                        downstream_element_id=str(down_id).strip(),
                        upstream_element_id=str(up_id).strip(),
                        downstream_binding_id=str(down_binding).strip(),
                        upstream_binding_id=str(up_binding).strip(),
                        downstream_breaker_clearing_time_s=self._nonnegative_finite(clearing_text, "Downstream breaker clearing time"),
                        required_cti_s=self._nonnegative_finite(cti_text, "Required CTI"),
                    ),)
                scenario_id = str(protection_scenario_id_text).strip()
                pair_values = (
                    protection_downstream_element_id, protection_downstream_binding_id,
                    protection_upstream_element_id, protection_upstream_binding_id,
                    protection_breaker_clearing_time_text, protection_required_cti_text,
                )
                if scenario_id:
                    scenario_bus = str(protection_fault_bus_id).strip()
                    if scenario_bus not in bus_set:
                        raise ValueError("Select a valid Bus for the Protection fault scenario.")
                    try:
                        fault_r = float(str(protection_fault_resistance_text).strip())
                        fault_x = float(str(protection_fault_reactance_text).strip())
                    except (TypeError, ValueError) as exc:
                        raise ValueError("Protection fault resistance and reactance must be numeric.") from exc
                    if not math.isfinite(fault_r) or not math.isfinite(fault_x):
                        raise ValueError("Protection fault resistance and reactance must be finite.")
                    if fault_r < 0.0:
                        raise ValueError("Protection fault resistance must be non-negative.")
                    scenario_base_mva = self._positive_finite(base_mva_text, "Protection scenario system base MVA")
                    scenario_configuration = ShortCircuitStudyConfiguration(
                        fault_type=FaultType.from_value(protection_fault_type),
                        fault_bus_id=scenario_bus,
                        fault_impedance=complex(fault_r, fault_x),
                        base_mva=scenario_base_mva,
                    )
                    if fault_scenarios:
                        raise ValueError("Supply scenario rows through the typed scenario collection or the panel's single-scenario editor, not both.")
                    fault_scenarios = (ProtectionFaultScenario(
                        scenario_id=scenario_id,
                        configuration=scenario_configuration,
                    ),)
                elif any(str(value).strip() for value in pair_values):
                    raise ValueError("A Protection fault scenario ID is required before configuring a coordination pair.")
                if any(str(value).strip() for value in pair_values):
                    if coordination_rows:
                        raise ValueError("Add the current coordination pair to the list or clear its fields before creating the Study Case.")
                    if not all(str(value).strip() for value in pair_values):
                        raise ValueError("Coordination requires both function IDs, both measurement binding IDs, breaker clearing time and required CTI.")
                    coordination_pairs = coordination_pairs + (ProtectionCoordinationPairConfiguration(
                        downstream_element_id=str(protection_downstream_element_id).strip(),
                        upstream_element_id=str(protection_upstream_element_id).strip(),
                        downstream_binding_id=str(protection_downstream_binding_id).strip(),
                        upstream_binding_id=str(protection_upstream_binding_id).strip(),
                        downstream_breaker_clearing_time_s=self._nonnegative_finite(
                            protection_breaker_clearing_time_text, "Downstream breaker clearing time"
                        ),
                        required_cti_s=self._nonnegative_finite(
                            protection_required_cti_text, "Required CTI"
                        ),
                    ),)
                if any(not isinstance(item, ProtectionFaultScenario) for item in fault_scenarios):
                    raise TypeError("Protection fault scenarios must use ProtectionFaultScenario contracts.")
                if any(not isinstance(item, ProtectionCoordinationPairConfiguration) for item in coordination_pairs):
                    raise TypeError("Protection coordination pairs must use typed coordination contracts.")
                if len({item.scenario_id for item in fault_scenarios}) != len(fault_scenarios):
                    raise ValueError("Protection fault scenario IDs must be unique.")
                if fault_scenarios and any(item.configuration.fault_bus_id not in bus_set for item in fault_scenarios):
                    raise ValueError("Every Protection fault scenario must reference a Bus in the active network.")
                build_configuration = getattr(
                    self._application,
                    "build_protection_study_configuration",
                    None,
                )
                if not callable(build_configuration):
                    raise RuntimeError(
                        "Application Protection Study configuration snapshot service is unavailable."
                    )
                configuration = build_configuration(
                    evaluation_time=evaluation_time,
                    timestep=timestep,
                    fault_scenarios=tuple(fault_scenarios),
                    coordination_pairs=tuple(coordination_pairs),
                )
                if not isinstance(configuration, ProtectionStudyConfiguration):
                    raise TypeError(
                        "Application returned an invalid ProtectionStudyConfiguration."
                    )
                protection_data = configuration.protection_configuration
                configured_functions = {
                    str(item.get("element_id", "")).strip()
                    for item in protection_data.get("elements", ())
                    if isinstance(item, dict)
                }
                configured_bindings = {
                    str(item.get("binding_id", "")).strip(): item
                    for item in protection_data.get("measurement_bindings", ())
                    if isinstance(item, dict)
                }
                for pair in coordination_pairs:
                    if pair.downstream_element_id not in configured_functions or pair.upstream_element_id not in configured_functions:
                        raise ValueError("Protection coordination pairs must reference configured Protection functions.")
                    downstream_binding = configured_bindings.get(pair.downstream_binding_id)
                    upstream_binding = configured_bindings.get(pair.upstream_binding_id)
                    if not isinstance(downstream_binding, dict) or str(
                        downstream_binding.get("protection_element_id", "")
                    ).strip() != pair.downstream_element_id:
                        raise ValueError("Downstream coordination binding must belong to its configured Protection function.")
                    if not isinstance(upstream_binding, dict) or str(
                        upstream_binding.get("protection_element_id", "")
                    ).strip() != pair.upstream_element_id:
                        raise ValueError("Upstream coordination binding must belong to its configured Protection function.")
                    for label, binding in (
                        ("Downstream", downstream_binding),
                        ("Upstream", upstream_binding),
                    ):
                        measurement_type = str(binding.get("measurement_type", "")).strip().lower()
                        if measurement_type != "current":
                            raise ValueError(
                                f"{label} coordination binding must be a current measurement; "
                                "Protection coordination grading consumes CT current samples."
                            )
                configuration = replace(
                    configuration,
                    fault_scenarios=fault_scenarios,
                    coordination_pairs=coordination_pairs,
                )
            else:
                raise ValueError(f"Unsupported Study Case type: {study_type!r}.")
            create = getattr(self._application, "create_study_case", None)
            if not callable(create):
                raise TypeError("Application must expose create_study_case().")
            return create(
                study_type=study_type,
                configuration={"configuration": configuration},
                display_name=str(display_name).strip(),
            )
        except Exception as exc:
            return self._handle_error(exc)

    @staticmethod
    def _operating_point(bus_set: set[str], slack_bus_id: str, pv_bus_ids: Iterable[str]) -> tuple[str, set[str]]:
        slack_id = str(slack_bus_id).strip()
        if slack_id not in bus_set:
            raise ValueError("Select a valid Slack Bus from the active network.")
        pv_ids = {str(bus_id).strip() for bus_id in pv_bus_ids if str(bus_id).strip()}
        unknown = sorted(pv_ids - bus_set)
        if unknown:
            raise ValueError("Unknown PV Bus ID(s): " + ", ".join(unknown))
        if slack_id in pv_ids:
            raise ValueError("The Slack Bus cannot also be classified as PV.")
        return slack_id, pv_ids

    def _handle_error(self, error: Exception, *, cause: BaseException | None = None) -> None:
        if self._error_handler is not None:
            self._error_handler(error)
            return None
        if cause is not None:
            raise error from cause
        raise error


__all__ = ["StudyCaseController"]
