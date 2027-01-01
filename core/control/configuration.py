"""Project-owned Control engineering configuration.

Author: Subhendu Mishra

The configuration is the persistence authority for Control. Runtime engines are
reconstructed from this object and never persist their own database/state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Callable, Mapping
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from .action import ControlActionBinding
from .decision import ControlActionType
from .interlock import (
    ControlInterlock,
    SUPPORTED_INTERLOCK_CONDITIONS,
    SUPPORTED_INTERLOCK_QUALITY_POLICIES,
)
from .logic import LadderProgram
from .fbd import FBDDocument
from .logic.contacts import NormallyClosedContact, NormallyOpenContact
from .logic.comparators import UndervoltageComparator
from .logic.coils import LogicCoil, LogicResetCoil, LogicSetCoil
from .logic.gates.and_gate import ANDGate
from .logic.gates.not_gate import NOTGate
from .logic.gates.or_gate import ORGate
from .logic.gates.xor_gate import XORGate
from .logic.interlocks import LogicInterlock
from .logic.latches import LogicLatch, LogicRSLatch, LogicSRLatch
from .logic.timers import LogicTOFTimer, LogicTONTimer, LogicTPTimer

@dataclass(frozen=True, slots=True)
class InterlockConfiguration:
    """Persistable project definition of an action interlock."""
    interlock_id: str
    required_inputs: tuple[str, ...] = ()
    condition: str = "all_required_inputs_true"
    quality_policy: str = "require_valid_fresh"
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        ident = str(self.interlock_id).strip()
        if not ident:
            raise ValueError("interlock_id must be non-empty.")
        inputs = tuple(str(item).strip() for item in self.required_inputs)
        if any(not item for item in inputs):
            raise ValueError("required_inputs cannot contain empty identities.")
        condition = str(self.condition).strip()
        quality_policy = str(self.quality_policy).strip()
        if condition not in SUPPORTED_INTERLOCK_CONDITIONS:
            raise ValueError(
                f"Unsupported interlock condition {condition!r}; supported values: "
                f"{', '.join(sorted(SUPPORTED_INTERLOCK_CONDITIONS))}."
            )
        if quality_policy not in SUPPORTED_INTERLOCK_QUALITY_POLICIES:
            raise ValueError(
                f"Unsupported interlock quality_policy {quality_policy!r}; supported values: "
                f"{', '.join(sorted(SUPPORTED_INTERLOCK_QUALITY_POLICIES))}."
            )
        object.__setattr__(self, "interlock_id", ident)
        object.__setattr__(self, "required_inputs", inputs)
        object.__setattr__(self, "condition", condition)
        object.__setattr__(self, "quality_policy", quality_policy)
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    def to_dict(self) -> dict[str, Any]:
        return {"interlock_id": self.interlock_id, "required_inputs": list(self.required_inputs), "condition": self.condition, "quality_policy": self.quality_policy, "metadata": dict(self.metadata)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "InterlockConfiguration":
        return cls(interlock_id=str(data["interlock_id"]), required_inputs=tuple(data.get("required_inputs", ())), condition=str(data.get("condition", "all_required_inputs_true")), quality_policy=str(data.get("quality_policy", "require_valid_fresh")), metadata=dict(data.get("metadata") or {}))

    def runtime(self) -> ControlInterlock:
        return ControlInterlock(
            self.interlock_id,
            required_inputs=self.required_inputs,
            condition=self.condition,
            quality_policy=self.quality_policy,
        )

@dataclass(frozen=True, slots=True)
class DynamicControlAssociation:
    """Persistable identifier-only association between a machine and a controller."""
    association_id: str
    machine_id: str
    controller_id: str
    controller_type: str
    plugin_id: str
    plugin_version: str | None = None
    parameters: Mapping[str, Any] = field(default_factory=dict)
    input_mappings: Mapping[str, str] = field(default_factory=dict)
    output_mappings: Mapping[str, str] = field(default_factory=dict)
    initialization_policy: str = "operating_point"
    schema_version: int = 2

    def __post_init__(self) -> None:
        for name in ("association_id", "machine_id", "controller_id", "controller_type", "plugin_id"):
            value = str(getattr(self, name)).strip()
            if not value:
                raise ValueError(f"{name} must be non-empty.")
            object.__setattr__(self, name, value)
        if self.plugin_version is not None:
            object.__setattr__(self, "plugin_version", str(self.plugin_version).strip() or None)
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))
        object.__setattr__(self, "input_mappings", MappingProxyType({str(k): str(v) for k, v in self.input_mappings.items()}))
        object.__setattr__(self, "output_mappings", MappingProxyType({str(k): str(v) for k, v in self.output_mappings.items()}))
        object.__setattr__(self, "initialization_policy", str(self.initialization_policy).strip())
        version = int(self.schema_version)
        if version < 1:
            raise ValueError("schema_version must be positive.")
        object.__setattr__(self, "schema_version", version)

    def to_dict(self) -> dict[str, Any]:
        return {"association_id": self.association_id, "machine_id": self.machine_id, "controller_id": self.controller_id, "controller_type": self.controller_type, "plugin_id": self.plugin_id, "plugin_version": self.plugin_version, "parameters": dict(self.parameters), "input_mappings": dict(self.input_mappings), "output_mappings": dict(self.output_mappings), "initialization_policy": self.initialization_policy, "schema_version": self.schema_version}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "DynamicControlAssociation":
        return cls(association_id=str(data["association_id"]), machine_id=str(data["machine_id"]), controller_id=str(data["controller_id"]), controller_type=str(data["controller_type"]), plugin_id=str(data["plugin_id"]), plugin_version=data.get("plugin_version"), parameters=dict(data.get("parameters") or {}), input_mappings=dict(data.get("input_mappings") or {}), output_mappings=dict(data.get("output_mappings") or {}), initialization_policy=str(data.get("initialization_policy", "operating_point")), schema_version=int(data.get("schema_version", 1)))


@dataclass(frozen=True, slots=True)
class ControlFeedbackBinding:
    """Persisted readback channel and expected postcondition for one action binding."""

    control_id: str
    measurement_channel_id: str
    signal: str = "value"
    expected_state: bool | int | float | str = True
    tolerance: float | None = None

    def __post_init__(self) -> None:
        import math

        for name in ("control_id", "measurement_channel_id", "signal"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"{name} must be a canonical non-empty string.")
        expected = self.expected_state
        if expected is None or not isinstance(expected, (bool, int, float, str)):
            raise TypeError("expected_state must be a Boolean, integer, finite float or string scalar.")
        if isinstance(expected, float) and not math.isfinite(expected):
            raise ValueError("expected_state must be finite.")
        if isinstance(expected, str) and not expected.strip():
            raise ValueError("expected_state string cannot be empty.")
        if self.tolerance is not None:
            if isinstance(self.tolerance, bool) or not isinstance(self.tolerance, (int, float)):
                raise TypeError("tolerance must be a finite non-negative number or None.")
            if not math.isfinite(self.tolerance) or self.tolerance < 0:
                raise ValueError("tolerance must be a finite non-negative number.")
            if not isinstance(expected, (int, float)) or isinstance(expected, bool):
                raise ValueError("tolerance is only valid for numeric expected_state values.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "control_id": self.control_id,
            "measurement_channel_id": self.measurement_channel_id,
            "signal": self.signal,
            "expected_state": self.expected_state,
            "tolerance": self.tolerance,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ControlFeedbackBinding":
        if not isinstance(data, Mapping):
            raise TypeError("Control feedback binding data must be a mapping.")
        return cls(
            control_id=str(data["control_id"]),
            measurement_channel_id=str(data["measurement_channel_id"]),
            signal=str(data.get("signal", "value")),
            expected_state=data.get("expected_state", True),
            tolerance=data.get("tolerance"),
        )


def _component_configuration(component: Any) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for name in ("contact_type", "mode", "preset", "condition_count", "pickup", "pickup_unit"):
        if hasattr(component, name):
            value = getattr(component, name)
            values[name] = getattr(value, "value", value)
    return values

_COMPONENT_FACTORIES: Mapping[str, Callable[..., Any]] = MappingProxyType({
    "normally_open_contact": NormallyOpenContact,
    "normally_closed_contact": NormallyClosedContact,
    "and_gate": ANDGate, "or_gate": ORGate, "not_gate": NOTGate, "xor_gate": XORGate,
    "coil": LogicCoil, "set_coil": LogicSetCoil, "reset_coil": LogicResetCoil,
    "timer": LogicTONTimer, "ton_timer": LogicTONTimer,
    "tof_timer": LogicTOFTimer, "tp_timer": LogicTPTimer,
    "latch": LogicLatch, "sr_latch": LogicSRLatch, "rs_latch": LogicRSLatch,
    "interlock": LogicInterlock, "undervoltage_comparator": UndervoltageComparator,
})
SUPPORTED_CONTROL_COMPONENT_TYPES = tuple(sorted(_COMPONENT_FACTORIES))


def _component_factory(component_type: str) -> Callable[..., Any] | None:
    return _COMPONENT_FACTORIES.get(str(component_type).strip())

def _create_logic_component(component_id: str, component_type: str, configuration: Mapping[str, Any]):
    normalized_type = str(component_type).strip()
    if normalized_type in {"timer", "ton_timer", "tof_timer", "tp_timer"}:
        default_mode = {"tof_timer": "tof", "tp_timer": "tp"}.get(normalized_type, "ton")
        mode = str(configuration.get("mode", default_mode)).lower()
        timer_factory = {"ton": LogicTONTimer, "tof": LogicTOFTimer, "tp": LogicTPTimer}.get(mode)
        if timer_factory is None:
            raise ValueError(f"Unsupported timer mode: {mode!r}.")
        return timer_factory(component_id, preset=float(configuration.get("preset", 1.0)))
    factory = _component_factory(normalized_type)
    if factory is None:
        raise ValueError(f"Unsupported Control component type: {normalized_type!r}.")
    if factory is LogicInterlock:
        return factory(component_id, condition_count=int(configuration.get("condition_count", 1)))
    if factory is UndervoltageComparator:
        if "pickup" not in configuration or not str(configuration.get("pickup_unit", "")).strip():
            raise ValueError("undervoltage_comparator requires explicit pickup and pickup_unit configuration.")
        return factory(component_id, pickup=float(configuration["pickup"]), pickup_unit=str(configuration["pickup_unit"]))
    return factory(component_id)

@dataclass
class ControlConfiguration:
    """Single project-owned Control aggregate."""
    project_id: str
    program: LadderProgram
    action_bindings: tuple[ControlActionBinding, ...] = ()
    interlocks: tuple[InterlockConfiguration, ...] = ()
    dynamic_control_associations: tuple[DynamicControlAssociation, ...] = ()
    schema_version: int = 2
    fbd_document: FBDDocument | None = None
    feedback_bindings: tuple[ControlFeedbackBinding, ...] = ()

    def __post_init__(self) -> None:
        project_id = str(self.project_id).strip()
        if not project_id:
            raise ValueError("project_id must be non-empty.")
        if not isinstance(self.program, LadderProgram):
            raise TypeError("program must be a LadderProgram.")
        self.project_id = project_id
        if self.fbd_document is not None and not isinstance(self.fbd_document, FBDDocument):
            raise TypeError("fbd_document must be an FBDDocument or None.")
        self.action_bindings = tuple(self.action_bindings)
        self.interlocks = tuple(self.interlocks)
        self.dynamic_control_associations = tuple(self.dynamic_control_associations)
        self.feedback_bindings = tuple(self.feedback_bindings)
        self.validate()
        self._fbd_runtime_component_ids: tuple[str, ...] = ()
        self._fbd_runtime_diagnostics: tuple[str, ...] = ()

    @classmethod
    def empty(cls, project_id: str) -> "ControlConfiguration":
        return cls(project_id=project_id, program=LadderProgram("control"))

    @staticmethod
    def fbd_runtime_component_id(document_id: str, node_id: str) -> str:
        return f"__gridforge_fbd__{document_id}__{node_id}"

    @property
    def fbd_runtime_component_ids(self) -> tuple[str, ...]:
        if self.fbd_document is None:
            return ()
        return tuple(
            self.fbd_runtime_component_id(self.fbd_document.document_id, node.node_id)
            for page in self.fbd_document.pages for node in page.nodes
        )

    @property
    def fbd_runtime_diagnostics(self) -> tuple[str, ...]:
        return tuple(self._fbd_runtime_diagnostics)

    def compile_fbd_runtime(self) -> None:
        """Compile the FBD graph into the program's one canonical LogicEngine."""
        engine = self.program.engine
        old_ids = tuple(self._fbd_runtime_component_ids)
        old_connections = tuple(
            connection for connection in engine.connections()
            if connection.source_component in old_ids or connection.target_component in old_ids
        )
        old_records = {}
        for component_id in old_ids:
            if engine.contains(component_id):
                record = next(item for item in engine.records() if item.component_id == component_id)
                old_records[component_id] = (
                    record.component, dict(engine.state(component_id)),
                    engine.component_enabled(component_id),
                )

        for connection in old_connections:
            engine.disconnect(
                connection.source_component, connection.source_output,
                connection.target_component, connection.target_input,
            )
        for component_id in old_ids:
            if engine.contains(component_id):
                engine.unregister(component_id)

        new_ids: list[str] = []
        try:
            document = self.fbd_document
            self._fbd_runtime_diagnostics = ()
            if document is not None:
                nodes = tuple(node for page in document.pages for node in page.nodes)
                components_by_node: dict[str, Any] = {}
                definition_diagnostics: list[str] = []

                def port_types(signals):
                    type_names = {bool: "BOOL", int: "DINT", float: "REAL"}
                    return {
                        signal.name: type_names[signal.value_type]
                        for signal in signals
                        if signal.value_type in type_names
                    }

                for node in nodes:
                    component_id = self.fbd_runtime_component_id(document.document_id, node.node_id)
                    if engine.contains(component_id):
                        raise ValueError(
                            f"FBD runtime identity {component_id!r} collides with an existing Control component."
                        )
                    try:
                        component = _create_logic_component(
                            component_id, node.function_block_type, node.parameters
                        )
                        actual_inputs = port_types(component.input_definition())
                        actual_outputs = port_types(component.output_definition())
                        version = str(getattr(component, "version", "1"))
                        if (
                            version != node.definition_version
                            or actual_inputs != dict(node.input_ports)
                            or actual_outputs != dict(node.output_ports)
                        ):
                            definition_diagnostics.append(
                                f"{node.instance_name}: saved function-block definition is stale; "
                                "refresh the node before execution."
                            )
                            continue
                        components_by_node[node.node_id] = component
                    except Exception as exc:
                        definition_diagnostics.append(
                            f"{node.instance_name}: function-block definition is unavailable: {exc}"
                        )
                if definition_diagnostics:
                    self._fbd_runtime_component_ids = ()
                    self._fbd_runtime_diagnostics = tuple(definition_diagnostics)
                    return

                for node in nodes:
                    component_id = self.fbd_runtime_component_id(document.document_id, node.node_id)
                    component = components_by_node[node.node_id]
                    engine.register(component)
                    new_ids.append(component_id)
                    previous = old_records.get(component_id)
                    if previous is not None and previous[0].component_type == component.component_type:
                        try:
                            engine.set_state(component_id, previous[1])
                        except Exception:
                            # A changed function-block definition may invalidate
                            # prior state; retain its canonical initial state.
                            pass
                        engine.set_component_enabled(component_id, previous[2])

                node_ids = {
                    node.node_id: self.fbd_runtime_component_id(document.document_id, node.node_id)
                    for node in nodes
                }
                for page in document.pages:
                    for connection in page.connections:
                        engine.connect(
                            node_ids[connection.source_node_id], connection.source_port,
                            node_ids[connection.target_node_id], connection.target_port,
                        )

                variable_drivers: dict[str, tuple[str, str]] = {}
                for node in nodes:
                    for port, variable_id in node.output_bindings.items():
                        if variable_id in variable_drivers:
                            raise ValueError(
                                f"FBD variable {variable_id!r} has more than one output driver."
                            )
                        variable_drivers[variable_id] = (node_ids[node.node_id], port)
                for node in nodes:
                    for port, variable_id in node.input_bindings.items():
                        driver = variable_drivers.get(variable_id)
                        if driver is not None:
                            engine.connect(driver[0], driver[1], node_ids[node.node_id], port)
            self._fbd_runtime_component_ids = tuple(new_ids)
        except Exception as exc:
            for connection in tuple(engine.connections()):
                if connection.source_component in new_ids or connection.target_component in new_ids:
                    engine.disconnect(
                        connection.source_component, connection.source_output,
                        connection.target_component, connection.target_input,
                    )
            for component_id in reversed(new_ids):
                if engine.contains(component_id):
                    engine.unregister(component_id)
            # The persisted FBD document remains editable. Do not retain a
            # runtime compiled from a previous document after the candidate
            # graph fails to compile; disable FBD execution and expose a
            # diagnostic while leaving the independent Ladder graph intact.
            self._fbd_runtime_component_ids = ()
            self._fbd_runtime_diagnostics = (
                f"FBD runtime compilation failed: {exc}",
            )

    def fbd_expression_inputs(
        self,
        effective_input_values: Mapping[str, Any] | None = None,
        *,
        retained_values: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Evaluate expression-driven input variables in deterministic dependency order.

        Expressions execute before the LogicEngine scan. Their targets must be
        bound to function-block inputs; references to function-block outputs
        are rejected during FBD document validation because those values do not
        exist until after the current scan.
        """
        document = self.fbd_document
        if document is None or not document.expression_bindings:
            return {}
        from .fbd_expression import (
            compile_fbd_expression_plan,
            evaluate_fbd_expression,
        )

        variables = {item.variable_id: item for item in document.variables}
        values: dict[str, Any] = {}
        retained = dict(retained_values or {})
        for variable in document.variables:
            if variable.retain and not variable.constant and variable.variable_id in retained:
                candidate = retained[variable.variable_id]
            else:
                candidate = variable.initial_value
            if candidate is not None:
                values[variable.variable_id] = variable.validate_value(
                    candidate, field_name=f"expression input for {variable.name}"
                )
        for variable_id, value in dict(effective_input_values or {}).items():
            variable = variables.get(variable_id)
            if variable is None:
                raise ValueError(f"Unknown FBD expression input variable {variable_id!r}.")
            values[variable_id] = variable.validate_value(
                value, field_name=f"expression input for {variable.name}"
            )

        computed: dict[str, Any] = {}
        for planned in compile_fbd_expression_plan(document):
            binding = planned.binding
            missing = set(planned.expression.referenced_variables) - set(values)
            if missing:
                names = [
                    variables[item].name if item in variables else item
                    for item in sorted(missing)
                ]
                raise ValueError(
                    f"FBD expression {binding.expression_id!r} has no current value for: "
                    + ", ".join(names) + "."
                )
            target = variables[binding.target_variable_id]
            result = evaluate_fbd_expression(planned.expression, values)
            validated = target.validate_value(
                result, field_name=f"expression result for {target.name}"
            )
            values[target.variable_id] = validated
            computed[target.variable_id] = validated
        return computed

    def fbd_external_inputs_with_values(
        self,
        variable_values: Mapping[str, Any] | None = None,
        *,
        retained_values: Mapping[str, Any] | None = None,
    ) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        """Resolve FBD inputs and return the effective values used this scan.

        Explicit values take precedence, followed by the current runtime's
        retained values, then the authored initial value. Retained values are
        runtime state and are never written back into the FBD document.
        """
        document = self.fbd_document
        if document is None:
            if variable_values or retained_values:
                raise ValueError("FBD variable values were supplied without an FBD document.")
            return {}, {}
        if self._fbd_runtime_diagnostics:
            if variable_values or retained_values:
                raise RuntimeError(
                    "FBD runtime is unavailable until definition snapshots are refreshed: "
                    + "; ".join(self._fbd_runtime_diagnostics)
                )
            return {}, {}
        supplied = dict(variable_values or {})
        retained = dict(retained_values or {})
        variables = {item.variable_id: item for item in document.variables}
        unknown = set(supplied) - set(variables)
        if unknown:
            raise ValueError(f"Unknown FBD variable input(s): {', '.join(sorted(unknown))}.")
        input_variable_ids = {
            variable_id
            for page in document.pages for node in page.nodes
            for variable_id in node.input_bindings.values()
        }
        unused = set(supplied) - input_variable_ids
        if unused:
            raise ValueError(
                "FBD variable input(s) are not bound to an input port: "
                + ", ".join(sorted(unused)) + "."
            )
        drivers = {
            variable_id
            for page in document.pages for node in page.nodes
            for variable_id in node.output_bindings.values()
        }
        conflicting = set(supplied) & drivers
        if conflicting:
            raise ValueError(
                "Externally supplied FBD variable(s) already have function-block output drivers: "
                + ", ".join(sorted(conflicting)) + "."
            )
        effective_values: dict[str, Any] = {}
        for variable_id in input_variable_ids - drivers:
            variable = variables[variable_id]
            if variable.constant and variable_id in supplied:
                raise ValueError(
                    f"Constant FBD variable {variable.name!r} cannot be overridden at runtime."
                )
            if variable_id in supplied:
                value = supplied[variable_id]
            elif variable.retain and not variable.constant and variable_id in retained:
                value = retained[variable_id]
            else:
                value = variable.initial_value
            if value is not None:
                effective_values[variable_id] = variable.validate_value(
                    value, field_name=f"runtime input for {variable.name}"
                )

        result: dict[str, dict[str, Any]] = {}
        for page in document.pages:
            for node in page.nodes:
                component_id = self.fbd_runtime_component_id(document.document_id, node.node_id)
                for port, variable_id in node.input_bindings.items():
                    if variable_id in drivers:
                        continue
                    value = effective_values.get(variable_id)
                    if value is not None:
                        result.setdefault(component_id, {})[port] = value
        return result, effective_values

    def fbd_external_inputs(
        self,
        variable_values: Mapping[str, Any] | None = None,
        *,
        retained_values: Mapping[str, Any] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Resolve un-driven FBD input variables into LogicEngine inputs."""
        result, _ = self.fbd_external_inputs_with_values(
            variable_values, retained_values=retained_values
        )
        return result

    def fbd_variable_outputs(self, logic_result: Any) -> dict[str, Any]:
        """Project driven FBD variable values from one completed LogicEngine cycle."""
        document = self.fbd_document
        if document is None or self._fbd_runtime_diagnostics:
            return {}
        outputs: dict[str, Any] = {}
        variables = {item.variable_id: item for item in document.variables}
        for page in document.pages:
            for node in page.nodes:
                component_id = self.fbd_runtime_component_id(document.document_id, node.node_id)
                signals = logic_result.signals.get(component_id, {})
                for port, variable_id in node.output_bindings.items():
                    if port not in signals:
                        raise ValueError(
                            f"FBD output {node.instance_name}.{port} was not produced by the LogicEngine."
                        )
                    variable = variables[variable_id]
                    outputs[variable_id] = variable.validate_value(
                        signals[port], field_name=f"runtime output for {variable.name}"
                    )
        return outputs

    def clone_for_project(self, project_id: str) -> "ControlConfiguration":
        """Create a detached project clone while preserving component incarnations."""
        target_project_id = str(project_id).strip()
        if not target_project_id or target_project_id == self.project_id:
            raise ValueError("A cloned Control configuration requires a distinct non-empty project_id.")
        payload = self.to_dict()
        payload["project_id"] = target_project_id
        return type(self).from_dict(payload)

    def fork_for_project(self, project_id: str) -> "ControlConfiguration":
        """Create an independent fork with one atomic UUID remap across all Control references.

        Semantic component IDs, rung IDs, action IDs, and external equipment/channel
        identifiers are deliberately preserved. Only component incarnation UUIDs
        are regenerated, using one mapping for every Control-owned reference.
        """
        target_project_id = str(project_id).strip()
        if not target_project_id or target_project_id == self.project_id:
            raise ValueError("An independent Control fork requires a distinct non-empty project_id.")
        payload = self.to_dict()
        program_data = payload["program"]
        incarnation_map = {
            str(item["component_instance_id"]): str(uuid4())
            for item in program_data["components"]
        }
        source_component_instances = {
            str(item["component_id"]): str(item["component_instance_id"])
            for item in program_data["components"]
        }
        for component in program_data["components"]:
            component["component_instance_id"] = incarnation_map[str(component["component_instance_id"])]
        for rung in program_data["rungs"]:
            for element in rung["elements"]:
                element["component_instance_id"] = incarnation_map[str(element["component_instance_id"])]
        for connection in program_data["connections"]:
            connection["source_component_instance_id"] = incarnation_map[str(connection["source_component_instance_id"])]
            connection["target_component_instance_id"] = incarnation_map[str(connection["target_component_instance_id"])]
        for dependency in program_data["dependencies"]:
            dependency["source_component_instance_id"] = incarnation_map[str(dependency["source_component_instance_id"])]
            dependency["target_component_instance_id"] = incarnation_map[str(dependency["target_component_instance_id"])]
        for binding in payload["action_bindings"]:
            source_instance_id = binding.get("source_component_instance_id")
            if source_instance_id:
                binding["source_component_instance_id"] = incarnation_map[str(source_instance_id)]
        for interlock in payload["interlocks"]:
            metadata = dict(interlock.get("metadata") or {})
            source_component_id = metadata.get("source_component_id")
            source_instance_id = metadata.get("source_component_instance_id")
            if source_component_id is not None or source_instance_id is not None:
                if not source_component_id or not source_instance_id:
                    raise ValueError(
                        "Source-owned Control interlocks require both source component ID and incarnation UUID."
                    )
                expected_source_instance_id = source_component_instances.get(str(source_component_id))
                if expected_source_instance_id is None or str(source_instance_id) != expected_source_instance_id:
                    raise ValueError(
                        "Control interlock metadata references a missing or stale source component incarnation."
                    )
                metadata["source_component_instance_id"] = incarnation_map[str(source_instance_id)]
                interlock["metadata"] = metadata
        payload["project_id"] = target_project_id
        # Rehydrate and validate the detached aggregate before publishing it.
        return type(self).from_dict(payload)

    def validate(self) -> None:
        if self.fbd_document is not None and self.fbd_document.program_id != self.program.program_id:
            raise ValueError("FBD document program_id must match the active Control program.")
        if len({item.control_id for item in self.action_bindings}) != len(self.action_bindings):
            raise ValueError("Control binding IDs must be unique.")
        if len({item.interlock_id for item in self.interlocks}) != len(self.interlocks):
            raise ValueError("Control interlock IDs must be unique.")
        if len({item.association_id for item in self.dynamic_control_associations}) != len(self.dynamic_control_associations):
            raise ValueError("Dynamic Control association IDs must be unique.")
        if len({item.control_id for item in self.feedback_bindings}) != len(self.feedback_bindings):
            raise ValueError("Each Control action may have at most one feedback binding.")
        action_ids = {item.control_id for item in self.action_bindings}
        for item in self.feedback_bindings:
            if item.control_id not in action_ids:
                raise ValueError(f"Feedback binding {item.control_id!r} references no configured Control action.")
        records = tuple(self.program.engine.records())
        component_ids = {record.component_id for record in records}
        instance_ids = {record.component_instance_id for record in records}
        if len(instance_ids) != len(records):
            raise ValueError("Control component_instance_id values must be unique within a program.")
        fbd_nodes = {
            self.fbd_runtime_component_id(self.fbd_document.document_id, node.node_id): node
            for page in self.fbd_document.pages for node in page.nodes
        } if self.fbd_document is not None else {}
        interlock_ids = {item.interlock_id for item in self.interlocks}
        for interlock in self.interlocks:
            metadata = dict(interlock.metadata or {})
            source_component_id = metadata.get("source_component_id")
            source_instance_id = metadata.get("source_component_instance_id")
            if source_component_id is not None or source_instance_id is not None:
                if not source_component_id or not source_instance_id:
                    raise ValueError(
                        f"Interlock {interlock.interlock_id!r} requires both source component ID and incarnation UUID."
                    )
                if source_component_id not in component_ids:
                    raise ValueError(
                        f"Interlock {interlock.interlock_id!r} references a missing source component."
                    )
                if str(source_instance_id) != self.program.engine.component_instance_id(str(source_component_id)):
                    raise ValueError(
                        f"Interlock {interlock.interlock_id!r} references a stale source component incarnation."
                    )
        for binding in self.action_bindings:
            if binding.source_component in fbd_nodes:
                available_outputs = set(fbd_nodes[binding.source_component].output_ports)
            elif binding.source_component in component_ids:
                source_component = self.program.engine.get(binding.source_component)
                available_outputs = set(source_component.output_names)
                if binding.source_component_instance_id != self.program.engine.component_instance_id(binding.source_component):
                    raise ValueError(f"Action binding {binding.control_id!r} references a stale component incarnation.")
            else:
                raise ValueError(f"Action binding {binding.control_id!r} references a missing source component.")
            if binding.source_output not in available_outputs:
                raise ValueError(
                    f"Action binding {binding.control_id!r} references missing output "
                    f"{binding.source_component}.{binding.source_output}."
                )
            if binding.interlock_id is not None and binding.interlock_id not in interlock_ids:
                raise ValueError(f"Action binding {binding.control_id!r} references missing interlock {binding.interlock_id!r}.")
        for dependency in self.program.engine.explicit_dependencies():
            if dependency.source_component not in component_ids or dependency.target_component not in component_ids:
                raise ValueError("Control dependency references a missing component.")
            if (
                dependency.source_component_instance_id != self.program.engine.component_instance_id(dependency.source_component)
                or dependency.target_component_instance_id != self.program.engine.component_instance_id(dependency.target_component)
            ):
                raise ValueError("Control dependency references a stale component incarnation.")
        for connection in self.program.connections():
            if (
                connection.source_component_instance_id != self.program.engine.component_instance_id(connection.source_component)
                or connection.target_component_instance_id != self.program.engine.component_instance_id(connection.target_component)
            ):
                raise ValueError("Control connection references a stale component incarnation.")
        for rung in self.program.rungs():
            for element in rung.elements:
                if element.component_id not in component_ids:
                    raise ValueError(f"Rung {rung.rung_id!r} references missing component {element.component_id!r}.")
                if element.component_instance_id != self.program.engine.component_instance_id(element.component_id):
                    raise ValueError(
                        f"Rung {rung.rung_id!r} contains a stale component incarnation reference for {element.component_id!r}."
                    )

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        fbd_ids = set(self.fbd_runtime_component_ids)
        ladder_ids = {
            element.component_id for rung in self.program.rungs() for element in rung.elements
        }
        components = [
            {
                "component_id": record.component_id,
                "component_instance_id": record.component_instance_id,
                "component_type": record.component_type,
                "order": record.order,
                "configuration": _component_configuration(record.component),
            }
            for record in self.program.engine.records()
            if record.component_id in ladder_ids and record.component_id not in fbd_ids
        ]
        rungs = [
            {
                "rung_id": rung.rung_id,
                "order": rung.order,
                "enabled": rung.enabled,
                "elements": [
                    {
                        "component_id": element.component_id,
                        "component_instance_id": self.program.engine.component_instance_id(element.component_id),
                        "position": element.position,
                    }
                    for element in rung.elements
                ],
            }
            for rung in self.program.rungs()
        ]
        fbd_document_data = self.fbd_document.to_dict() if self.fbd_document is not None else None
        if fbd_document_data is not None:
            # FBD node coordinates are presentation state owned by ControlFBDLayout.
            for page in fbd_document_data.get("pages", ()):
                for node in page.get("nodes", ()):
                    node.pop("x", None)
                    node.pop("y", None)
        return {
            "schema_version": 2,
            "project_id": self.project_id,
            "program": {
                "program_id": self.program.program_id,
                "rungs": rungs,
                "components": components,
                "connections": [
                    {
                        "source_component": item.source_component,
                        "source_output": item.source_output,
                        "target_component": item.target_component,
                        "target_input": item.target_input,
                        "source_component_instance_id": item.source_component_instance_id,
                        "target_component_instance_id": item.target_component_instance_id,
                    }
                    for item in self.program.connections()
                    if item.source_component in ladder_ids and item.target_component in ladder_ids
                ],
                "dependencies": [
                    {
                        "source_component": item.source_component,
                        "target_component": item.target_component,
                        "source_component_instance_id": item.source_component_instance_id,
                        "target_component_instance_id": item.target_component_instance_id,
                    }
                    for item in self.program.engine.explicit_dependencies()
                    if item.source_component in ladder_ids and item.target_component in ladder_ids
                ],
            },
            "action_bindings": [
                {
                    "control_id": item.control_id,
                    "source_component": item.source_component,
                    "source_output": item.source_output,
                    "target_equipment_id": item.target_equipment_id,
                    "action_type": item.action_type.value,
                    "reason": item.reason,
                    "target_equipment_type": item.target_equipment_type,
                    "interlock_id": item.interlock_id,
                    "source_component_instance_id": item.source_component_instance_id,
                }
                for item in self.action_bindings
            ],
            "interlocks": [item.to_dict() for item in self.interlocks],
            "dynamic_control_associations": [item.to_dict() for item in self.dynamic_control_associations],
            "feedback_bindings": [item.to_dict() for item in self.feedback_bindings],
            "fbd_document": fbd_document_data,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ControlConfiguration":
        if not isinstance(data, Mapping):
            raise TypeError("Control configuration data must be a mapping.")
        schema_version = data.get("schema_version", 1)
        if type(schema_version) is not int or schema_version not in (1, 2):
            raise ValueError(
                f"Unsupported Control configuration schema_version {schema_version}; supported versions are 1 and 2."
            )
        project_id = str(data["project_id"]).strip()
        program_data = dict(data.get("program") or {})
        program_id = str(program_data.get("program_id", "control"))
        program = LadderProgram(program_id)
        rung_data = tuple(program_data.get("rungs", ()))
        for rung in sorted(rung_data, key=lambda item: (int(item["order"]), str(item["rung_id"]))):
            program.add_rung(
                str(rung["rung_id"]),
                order=int(rung["order"]),
                enabled=bool(rung.get("enabled", True)),
            )
        for item in sorted(
            program_data.get("components", ()),
            key=lambda item: (int(item.get("order", 0)), str(item["component_id"])),
        ):
            component_id = str(item["component_id"])
            component_type = str(item["component_type"])
            configuration = dict(item.get("configuration") or {})
            if schema_version == 1:
                component_instance_id = str(
                    uuid5(NAMESPACE_URL, f"gridforge:control:v1:{project_id}:{program_id}:{component_id}")
                )
            else:
                try:
                    component_instance_id = str(UUID(str(item["component_instance_id"])))
                except (KeyError, TypeError, ValueError, AttributeError) as exc:
                    raise ValueError(
                        f"Persisted Control component {component_id!r} has an invalid component_instance_id."
                    ) from exc
            component = _create_logic_component(component_id, component_type, configuration)
            rung = next(
                (
                    candidate for candidate in rung_data
                    if any(str(element["component_id"]) == component_id for element in candidate.get("elements", ()))
                ),
                None,
            )
            if rung is None:
                raise ValueError(f"Persisted Control component {component_id!r} is not placed in a rung.")
            element = next(
                element for element in rung.get("elements", ())
                if str(element["component_id"]) == component_id
            )
            if schema_version == 2 and str(element.get("component_instance_id", "")) != component_instance_id:
                raise ValueError(
                    f"Ladder reference for {component_id!r} has a mismatched component_instance_id."
                )
            program.restore_component(
                component,
                rung_id=str(rung["rung_id"]),
                position=int(element["position"]),
                order=int(item.get("order", 0)),
                state=component.initial_state(),
                component_instance_id=component_instance_id,
            )
        for connection in program_data.get("connections", ()):
            connection_data = dict(connection)
            if schema_version == 2 and any(
                not connection_data.get(key)
                for key in ("source_component_instance_id", "target_component_instance_id")
            ):
                raise ValueError("Schema v2 Control connection is missing component incarnation identity.")
            if schema_version == 1:
                connection_data["source_component_instance_id"] = program.engine.component_instance_id(
                    connection_data["source_component"]
                )
                connection_data["target_component_instance_id"] = program.engine.component_instance_id(
                    connection_data["target_component"]
                )
            program.engine.connect(**connection_data)
        for dependency in program_data.get("dependencies", ()):
            dependency_data = dict(dependency)
            if schema_version == 2 and any(
                not dependency_data.get(key)
                for key in ("source_component_instance_id", "target_component_instance_id")
            ):
                raise ValueError("Schema v2 Control dependency is missing component incarnation identity.")
            if schema_version == 1:
                dependency_data["source_component_instance_id"] = program.engine.component_instance_id(
                    dependency_data["source_component"]
                )
                dependency_data["target_component_instance_id"] = program.engine.component_instance_id(
                    dependency_data["target_component"]
                )
            program.engine.add_dependency(**dependency_data)
        binding_data = tuple(data.get("action_bindings", ()))
        if schema_version == 2 and any(
            not item.get("source_component_instance_id") for item in binding_data
        ):
            raise ValueError("Schema v2 Control action binding is missing component incarnation identity.")
        fbd_data = data.get("fbd_document")
        fbd_document = FBDDocument.from_dict(fbd_data) if fbd_data else None
        fbd_runtime_ids = {
            cls.fbd_runtime_component_id(fbd_document.document_id, node.node_id)
            for page in fbd_document.pages for node in page.nodes
        } if fbd_document is not None else set()
        if schema_version == 2 and any(
            not item.get("source_component_instance_id")
            and str(item.get("source_component", "")) not in fbd_runtime_ids
            for item in binding_data
        ):
            raise ValueError("Schema v2 Control action binding is missing component incarnation identity.")
        bindings = tuple(
            ControlActionBinding(
                control_id=str(item["control_id"]),
                source_component=str(item["source_component"]),
                source_output=str(item["source_output"]),
                target_equipment_id=str(item["target_equipment_id"]),
                action_type=ControlActionType(item["action_type"]),
                reason=str(item.get("reason", "Control action")),
                target_equipment_type=str(item.get("target_equipment_type", "breaker")),
                interlock_id=item.get("interlock_id"),
                source_component_instance_id=(
                    program.engine.component_instance_id(str(item["source_component"]))
                    if schema_version == 1 and str(item["source_component"]) in {
                        record.component_id for record in program.engine.records()
                    }
                    else item.get("source_component_instance_id")
                ),
            )
            for item in binding_data
        )
        interlocks = tuple(InterlockConfiguration.from_dict(item) for item in data.get("interlocks", ()))
        associations = tuple(
            DynamicControlAssociation.from_dict(item)
            for item in data.get("dynamic_control_associations", ())
        )
        feedback_bindings = tuple(
            ControlFeedbackBinding.from_dict(item)
            for item in data.get("feedback_bindings", ())
        )
        return cls(
            project_id=project_id,
            program=program,
            fbd_document=fbd_document,
            action_bindings=bindings,
            interlocks=interlocks,
            dynamic_control_associations=associations,
            feedback_bindings=feedback_bindings,
            schema_version=2,
        )

__all__ = ["ControlConfiguration", "InterlockConfiguration", "DynamicControlAssociation", "ControlFeedbackBinding", "SUPPORTED_CONTROL_COMPONENT_TYPES"]