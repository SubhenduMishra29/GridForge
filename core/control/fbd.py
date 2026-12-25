"""Headless Function Block Diagram (FBD) engineering contracts.

FBD authoring is a distinct representation from Ladder. These contracts own
stable engineering identities and typed variable references only; graphical
layout remains a UI projection and execution remains owned by LogicEngine.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
from types import MappingProxyType
from typing import Any, Mapping


_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
FBD_DOCUMENT_SCHEMA_VERSION = 2
FBD_EXTERNAL_VARIABLE_INPUTS_KEY = "__fbd_variables__"
_IEC_DATA_TYPES = frozenset({
    "BOOL", "BYTE", "WORD", "DWORD", "LWORD",
    "SINT", "INT", "DINT", "LINT", "USINT", "UINT", "UDINT", "ULINT",
    "REAL", "LREAL", "TIME", "DATE", "TOD", "DT", "STRING", "WSTRING",
})

_IEC_INTEGER_RANGES = {
    "BYTE": (0, 2**8 - 1), "WORD": (0, 2**16 - 1),
    "DWORD": (0, 2**32 - 1), "LWORD": (0, 2**64 - 1),
    "SINT": (-(2**7), 2**7 - 1), "INT": (-(2**15), 2**15 - 1),
    "DINT": (-(2**31), 2**31 - 1), "LINT": (-(2**63), 2**63 - 1),
    "USINT": (0, 2**8 - 1), "UINT": (0, 2**16 - 1),
    "UDINT": (0, 2**32 - 1), "ULINT": (0, 2**64 - 1),
}


def _data_type(value: Any, field_name: str = "data_type") -> str:
    result = _identity(value, field_name).upper()
    if result not in _IEC_DATA_TYPES:
        raise FBDModelError(
            f"{field_name} must be a supported IEC 61131-3 data type."
        )
    return result


class FBDModelError(ValueError):
    """Invalid FBD document, page, node, connection, or variable."""


def _identity(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise FBDModelError(f"{field_name} must be a string.")
    result = value.strip()
    if not result:
        raise FBDModelError(f"{field_name} must be non-empty.")
    return result


def _identifier(value: Any, field_name: str) -> str:
    result = _identity(value, field_name)
    if not _IDENTIFIER.fullmatch(result):
        raise FBDModelError(f"{field_name} must be a valid IEC-style identifier.")
    return result


def _finite(value: Any, field_name: str) -> float:
    if isinstance(value, bool):
        raise FBDModelError(f"{field_name} must be numeric, not Boolean.")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise FBDModelError(f"{field_name} must be numeric.") from exc
    if not math.isfinite(result):
        raise FBDModelError(f"{field_name} must be finite.")
    return result


def _json_scalar(value: Any, field_name: str) -> Any:
    """Validate and preserve one JSON scalar without coercing its type."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise FBDModelError(f"{field_name} must be finite.")
        return value
    raise FBDModelError(f"{field_name} must be a JSON scalar.")


def _freeze_json(value: Any, field_name: str, active: set[int] | None = None) -> Any:
    """Detach and recursively freeze JSON-compatible values."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise FBDModelError(f"{field_name} cannot contain NaN or infinity.")
        return value
    active = active if active is not None else set()
    if isinstance(value, Mapping):
        identity = id(value)
        if identity in active:
            raise FBDModelError(f"{field_name} cannot contain cyclic references.")
        active.add(identity)
        try:
            detached = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise FBDModelError(f"{field_name} object keys must be strings.")
                detached[key] = _freeze_json(item, f"{field_name}.{key}", active)
            return MappingProxyType(detached)
        finally:
            active.remove(identity)
    if isinstance(value, (list, tuple)):
        identity = id(value)
        if identity in active:
            raise FBDModelError(f"{field_name} cannot contain cyclic references.")
        active.add(identity)
        try:
            return tuple(
                _freeze_json(item, f"{field_name}[{index}]", active)
                for index, item in enumerate(value)
            )
        finally:
            active.remove(identity)
    raise FBDModelError(f"{field_name} must contain only JSON-compatible values.")


def _thaw_json(value: Any) -> Any:
    """Return ordinary detached dictionaries/lists for JSON serialization."""
    if isinstance(value, Mapping):
        return {key: _thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class FBDVariable:
    """Typed project/program/page variable declared independently of UI widgets."""

    variable_id: str
    name: str
    data_type: str
    scope: str = "program"
    initial_value: Any = None
    description: str = ""
    unit: str | None = None
    retain: bool = False
    constant: bool = False
    metadata: Mapping[str, Any] = field(default_factory=dict)
    scope_owner_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "variable_id", _identity(self.variable_id, "variable_id"))
        object.__setattr__(self, "name", _identifier(self.name, "variable name"))
        object.__setattr__(self, "data_type", _data_type(self.data_type))
        scope = _identity(self.scope, "scope").lower()
        if scope not in {"global", "program", "page", "local"}:
            raise FBDModelError("scope must be global, program, page, or local.")
        object.__setattr__(self, "scope", scope)
        owner_id = _identity(self.scope_owner_id, "scope_owner_id") if self.scope_owner_id is not None else None
        if scope in {"page", "local"} and owner_id is None:
            raise FBDModelError(f"{scope} scoped variables require scope_owner_id.")
        if scope in {"global", "program"} and owner_id is not None:
            raise FBDModelError(f"{scope} scoped variables cannot specify scope_owner_id.")
        object.__setattr__(self, "scope_owner_id", owner_id)
        initial_value = self.validate_value(self.initial_value, field_name="initial_value")
        object.__setattr__(self, "initial_value", initial_value)
        if not isinstance(self.description, str):
            raise FBDModelError("description must be a string.")
        if self.unit is not None and not isinstance(self.unit, str):
            raise FBDModelError("unit must be a string or None.")
        if not isinstance(self.retain, bool):
            raise FBDModelError("retain must be a Boolean.")
        if not isinstance(self.constant, bool):
            raise FBDModelError("constant must be a Boolean.")
        object.__setattr__(self, "description", self.description)
        object.__setattr__(self, "unit", self.unit.strip() or None if self.unit is not None else None)
        frozen_metadata = _freeze_json(self.metadata, "metadata")
        if not isinstance(frozen_metadata, Mapping):
            raise FBDModelError("metadata must be a JSON object.")
        object.__setattr__(self, "metadata", frozen_metadata)

    def validate_value(self, value: Any, *, field_name: str = "value") -> Any:
        """Validate a runtime or initial value against this variable's IEC type."""
        result = _json_scalar(value, field_name)
        if result is None:
            return None
        if self.data_type == "BOOL":
            if not isinstance(result, bool):
                raise FBDModelError(f"{field_name} for BOOL variable {self.name!r} must be Boolean.")
        elif self.data_type in _IEC_INTEGER_RANGES:
            if not isinstance(result, int) or isinstance(result, bool):
                raise FBDModelError(f"{field_name} for {self.data_type} variable {self.name!r} must be an integer.")
            lower, upper = _IEC_INTEGER_RANGES[self.data_type]
            if not lower <= result <= upper:
                raise FBDModelError(f"{field_name} for {self.data_type} variable {self.name!r} is outside [{lower}, {upper}].")
        elif self.data_type in {"REAL", "LREAL"}:
            if not isinstance(result, (int, float)) or isinstance(result, bool):
                raise FBDModelError(f"{field_name} for {self.data_type} variable {self.name!r} must be numeric.")
            try:
                numeric_value = float(result)
            except OverflowError as exc:
                raise FBDModelError(f"{field_name} for {self.data_type} variable {self.name!r} is outside the numeric range.") from exc
            if not math.isfinite(numeric_value):
                raise FBDModelError(f"{field_name} for {self.data_type} variable {self.name!r} must be finite.")
            if self.data_type == "REAL" and abs(numeric_value) > 3.402823466e38:
                raise FBDModelError(f"{field_name} for REAL variable {self.name!r} exceeds the IEC single-precision range.")
        elif self.data_type in {"STRING", "WSTRING", "TIME", "DATE", "TOD", "DT"}:
            if not isinstance(result, str):
                raise FBDModelError(f"{field_name} for {self.data_type} variable {self.name!r} must be a string.")
        return result

    def to_dict(self) -> dict[str, Any]:
        return {
            "variable_id": self.variable_id, "name": self.name,
            "data_type": self.data_type, "scope": self.scope,
            "scope_owner_id": self.scope_owner_id,
            "initial_value": self.initial_value, "description": self.description,
            "unit": self.unit, "retain": self.retain, "constant": self.constant,
            "metadata": _thaw_json(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FBDVariable":
        return cls(**{key: data[key] for key in (
            "variable_id", "name", "data_type"
        )}, scope=data.get("scope", "program"),
            scope_owner_id=data.get("scope_owner_id"),
            initial_value=data.get("initial_value"),
            description=data.get("description", ""), unit=data.get("unit"),
            retain=data.get("retain", False), constant=data.get("constant", False),
            metadata=dict(data.get("metadata") or {}))


@dataclass(frozen=True, slots=True)
class FBDNode:
    """Function-block instance placed on an FBD page; coordinates are UI layout data."""

    node_id: str
    function_block_type: str
    instance_name: str
    x: float = 0.0
    y: float = 0.0
    parameters: Mapping[str, Any] = field(default_factory=dict)
    input_bindings: Mapping[str, str] = field(default_factory=dict)
    output_bindings: Mapping[str, str] = field(default_factory=dict)
    input_ports: Mapping[str, str] = field(default_factory=dict)
    output_ports: Mapping[str, str] = field(default_factory=dict)
    definition_version: str = "1"

    def __post_init__(self) -> None:
        object.__setattr__(self, "node_id", _identity(self.node_id, "node_id"))
        object.__setattr__(self, "function_block_type", _identity(self.function_block_type, "function_block_type"))
        object.__setattr__(self, "instance_name", _identifier(self.instance_name, "instance_name"))
        object.__setattr__(self, "x", _finite(self.x, "x"))
        object.__setattr__(self, "y", _finite(self.y, "y"))
        frozen_parameters = _freeze_json(self.parameters, "parameters")
        if not isinstance(frozen_parameters, Mapping):
            raise FBDModelError("parameters must be a JSON object.")
        object.__setattr__(self, "parameters", frozen_parameters)
        inputs = {_identity(k, "input port"): _identity(v, "input variable_id") for k, v in self.input_bindings.items()}
        outputs = {_identity(k, "output port"): _identity(v, "output variable_id") for k, v in self.output_bindings.items()}
        if set(inputs) & set(outputs):
            raise FBDModelError("A port cannot be both an input and output binding.")
        input_ports = {
            _identity(k, "input port"): _data_type(v, "input port data_type")
            for k, v in self.input_ports.items()
        }
        output_ports = {
            _identity(k, "output port"): _data_type(v, "output port data_type")
            for k, v in self.output_ports.items()
        }
        if set(input_ports) & set(output_ports):
            raise FBDModelError("A function-block port cannot be both input and output.")
        if set(inputs) - set(input_ports) or set(outputs) - set(output_ports):
            raise FBDModelError("Variable bindings must reference declared ports of the matching direction.")
        object.__setattr__(self, "input_bindings", MappingProxyType(inputs))
        object.__setattr__(self, "output_bindings", MappingProxyType(outputs))
        object.__setattr__(self, "input_ports", MappingProxyType(input_ports))
        object.__setattr__(self, "output_ports", MappingProxyType(output_ports))
        object.__setattr__(self, "definition_version", _identity(self.definition_version, "definition_version"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id, "function_block_type": self.function_block_type,
            "instance_name": self.instance_name, "x": self.x, "y": self.y,
            "parameters": _thaw_json(self.parameters), "input_bindings": dict(self.input_bindings),
            "output_bindings": dict(self.output_bindings),
            "input_ports": dict(self.input_ports), "output_ports": dict(self.output_ports),
            "definition_version": self.definition_version,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FBDNode":
        return cls(node_id=data["node_id"],
            function_block_type=data["function_block_type"],
            instance_name=data["instance_name"], x=data.get("x", 0.0),
            y=data.get("y", 0.0), parameters=dict(data.get("parameters") or {}),
            input_bindings=dict(data.get("input_bindings") or {}),
            output_bindings=dict(data.get("output_bindings") or {}),
            input_ports=dict(data.get("input_ports") or {}),
            output_ports=dict(data.get("output_ports") or {}),
            definition_version=data.get("definition_version", "1"))


@dataclass(frozen=True, slots=True)
class FBDConnection:
    """Typed directed signal connection between two function-block instance ports."""

    source_node_id: str
    source_port: str
    target_node_id: str
    target_port: str
    data_type: str

    def __post_init__(self) -> None:
        for name in ("source_node_id", "source_port", "target_node_id", "target_port"):
            object.__setattr__(self, name, _identity(getattr(self, name), name))
        object.__setattr__(self, "data_type", _data_type(self.data_type))
        if self.source_node_id == self.target_node_id and self.source_port == self.target_port:
            raise FBDModelError("An FBD connection cannot connect a port to itself.")

    def to_dict(self) -> dict[str, str]:
        return {name: getattr(self, name) for name in (
            "source_node_id", "source_port", "target_node_id", "target_port", "data_type"
        )}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FBDConnection":
        return cls(**{name: data[name] for name in (
            "source_node_id", "source_port", "target_node_id", "target_port", "data_type"
        )})


@dataclass(frozen=True, slots=True)
class FBDPage:
    """One independently addressable FBD sheet."""

    page_id: str
    name: str
    order: int = 0
    nodes: tuple[FBDNode, ...] = ()
    connections: tuple[FBDConnection, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "page_id", _identity(self.page_id, "page_id"))
        object.__setattr__(self, "name", _identity(self.name, "page name"))
        if isinstance(self.order, bool) or not isinstance(self.order, int):
            raise FBDModelError("page order must be an integer.")
        order = self.order
        if order < 0:
            raise FBDModelError("page order cannot be negative.")
        object.__setattr__(self, "order", order)
        nodes, connections = tuple(self.nodes), tuple(self.connections)
        if any(not isinstance(item, FBDNode) for item in nodes):
            raise FBDModelError("nodes must contain FBDNode instances.")
        if any(not isinstance(item, FBDConnection) for item in connections):
            raise FBDModelError("connections must contain FBDConnection instances.")
        node_ids = [item.node_id for item in nodes]
        if len(node_ids) != len(set(node_ids)):
            raise FBDModelError("node IDs must be unique within an FBD page.")
        identities = [(c.source_node_id, c.source_port, c.target_node_id, c.target_port) for c in connections]
        if len(identities) != len(set(identities)):
            raise FBDModelError("duplicate FBD signal connections are not allowed.")
        driven_inputs = [(c.target_node_id, c.target_port) for c in connections]
        if len(driven_inputs) != len(set(driven_inputs)):
            raise FBDModelError("An FBD input port may have only one signal connection.")
        known = set(node_ids)
        nodes_by_id = {item.node_id: item for item in nodes}
        for connection in connections:
            if connection.source_node_id not in known or connection.target_node_id not in known:
                raise FBDModelError("FBD connections must reference nodes on the same page.")
            source = nodes_by_id[connection.source_node_id]
            target = nodes_by_id[connection.target_node_id]
            if connection.source_port not in source.output_ports:
                raise FBDModelError(
                    f"Unknown source output port {source.node_id}.{connection.source_port}."
                )
            if connection.target_port not in target.input_ports:
                raise FBDModelError(
                    f"Unknown target input port {target.node_id}.{connection.target_port}."
                )
            source_type = source.output_ports[connection.source_port]
            target_type = target.input_ports[connection.target_port]
            if connection.data_type != source_type or connection.data_type != target_type:
                raise FBDModelError(
                    f"FBD connection {source.node_id}.{connection.source_port} -> "
                    f"{target.node_id}.{connection.target_port} has incompatible types "
                    f"({source_type} -> {target_type}; declared {connection.data_type})."
                )
            if connection.target_port in target.input_bindings:
                raise FBDModelError(
                    f"FBD input {target.node_id}.{connection.target_port} cannot be both "
                    "wire-connected and variable-bound."
                )
        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "connections", connections)

    def to_dict(self) -> dict[str, Any]:
        return {"page_id": self.page_id, "name": self.name, "order": self.order,
            "nodes": [item.to_dict() for item in self.nodes],
            "connections": [item.to_dict() for item in self.connections]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FBDPage":
        return cls(page_id=data["page_id"], name=data["name"],
            order=data.get("order", 0),
            nodes=tuple(FBDNode.from_dict(item) for item in data.get("nodes", ())),
            connections=tuple(FBDConnection.from_dict(item) for item in data.get("connections", ())))


@dataclass(frozen=True, slots=True)
class FBDExpressionBinding:
    """Stable expression assignment from one FBD instance to a typed variable."""

    expression_id: str
    target_variable_id: str
    page_id: str
    node_id: str
    source: str

    def __post_init__(self) -> None:
        for name in ("expression_id", "target_variable_id", "page_id", "node_id"):
            object.__setattr__(self, name, _identity(getattr(self, name), name))
        if not isinstance(self.source, str) or not self.source.strip():
            raise FBDModelError("FBD expression source must be a non-empty string.")
        if len(self.source) > 4096:
            raise FBDModelError("FBD expression source exceeds the 4096-character limit.")
        object.__setattr__(self, "source", self.source.strip())

    def to_dict(self) -> dict[str, str]:
        return {
            "expression_id": self.expression_id,
            "target_variable_id": self.target_variable_id,
            "page_id": self.page_id,
            "node_id": self.node_id,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FBDExpressionBinding":
        return cls(
            expression_id=data["expression_id"],
            target_variable_id=data["target_variable_id"],
            page_id=data["page_id"],
            node_id=data["node_id"],
            source=data["source"],
        )


@dataclass(frozen=True, slots=True)
class FBDDocument:
    """Project-owned FBD program with pages and one canonical variable registry."""

    document_id: str
    program_id: str
    pages: tuple[FBDPage, ...] = ()
    variables: tuple[FBDVariable, ...] = ()
    expression_bindings: tuple[FBDExpressionBinding, ...] = ()
    schema_version: int = FBD_DOCUMENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "document_id", _identity(self.document_id, "document_id"))
        object.__setattr__(self, "program_id", _identity(self.program_id, "program_id"))
        pages, variables = tuple(self.pages), tuple(self.variables)
        expression_bindings = tuple(self.expression_bindings)
        if any(not isinstance(item, FBDPage) for item in pages):
            raise FBDModelError("pages must contain FBDPage instances.")
        if any(not isinstance(item, FBDVariable) for item in variables):
            raise FBDModelError("variables must contain FBDVariable instances.")
        if any(not isinstance(item, FBDExpressionBinding) for item in expression_bindings):
            raise FBDModelError("expression_bindings must contain FBDExpressionBinding instances.")
        page_ids = [item.page_id for item in pages]
        if len(page_ids) != len(set(page_ids)):
            raise FBDModelError("page IDs must be unique within an FBD document.")
        if len({item.order for item in pages}) != len(pages):
            raise FBDModelError("page order values must be unique within an FBD document.")
        variable_ids = [item.variable_id for item in variables]
        if len(variable_ids) != len(set(variable_ids)):
            raise FBDModelError("variable IDs must be unique within an FBD document.")
        scoped_names = [
            (item.scope, item.scope_owner_id, item.name.casefold())
            for item in variables
        ]
        if len(scoped_names) != len(set(scoped_names)):
            raise FBDModelError("variable names must be unique within their scope owner.")
        known_variables = set(variable_ids)
        variables_by_id = {item.variable_id: item for item in variables}
        page_ids = set(page_ids)
        all_node_ids = [node.node_id for page in pages for node in page.nodes]
        if len(all_node_ids) != len(set(all_node_ids)):
            raise FBDModelError("Node IDs must be unique within an FBD document.")
        node_ids = set(all_node_ids)
        for variable in variables:
            if variable.scope == "page" and variable.scope_owner_id not in page_ids:
                raise FBDModelError(
                    f"Page-scoped variable {variable.name!r} references an unknown page."
                )
            if variable.scope == "local" and variable.scope_owner_id not in node_ids:
                raise FBDModelError(
                    f"Local variable {variable.name!r} references an unknown function-block instance."
                )
        instance_names = [
            node.instance_name.casefold()
            for page in pages for node in page.nodes
        ]
        if len(instance_names) != len(set(instance_names)):
            raise FBDModelError("Function-block instance names must be unique within an FBD document.")
        output_drivers: dict[str, tuple[str, str]] = {}
        for page in pages:
            for node in page.nodes:
                for port, variable_id in node.output_bindings.items():
                    variable = variables_by_id.get(variable_id)
                    if variable is not None and variable.constant:
                        raise FBDModelError(
                            f"Constant variable {variable.name!r} cannot be driven by a function-block output."
                        )
                    previous_driver = output_drivers.get(variable_id)
                    if previous_driver is not None:
                        raise FBDModelError(
                            f"Variable {variable_id!r} has multiple output drivers: "
                            f"{previous_driver[0]}.{previous_driver[1]} and {node.instance_name}.{port}."
                        )
                    output_drivers[variable_id] = (node.instance_name, port)
        expression_ids = [item.expression_id for item in expression_bindings]
        if len(expression_ids) != len(set(expression_ids)):
            raise FBDModelError("FBD expression IDs must be unique within a document.")
        expression_targets = [item.target_variable_id for item in expression_bindings]
        if len(expression_targets) != len(set(expression_targets)):
            raise FBDModelError("An FBD variable may have only one expression driver.")
        input_variable_ids = {
            variable_id
            for page in pages for node in page.nodes
            for variable_id in node.input_bindings.values()
        }
        for binding in expression_bindings:
            target = variables_by_id.get(binding.target_variable_id)
            if target is None:
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} targets an undeclared variable."
                )
            if target.constant:
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} cannot drive constant variable {target.name!r}."
                )
            page = next((item for item in pages if item.page_id == binding.page_id), None)
            if page is None or not any(node.node_id == binding.node_id for node in page.nodes):
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} references an unknown page/node pair."
                )
            if binding.target_variable_id in output_drivers:
                raise FBDModelError(
                    f"FBD variable {binding.target_variable_id!r} cannot have both a function-block output and expression driver."
                )
            if binding.target_variable_id not in input_variable_ids:
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} must drive a variable bound to a function-block input."
                )
            if target.scope == "page" and target.scope_owner_id != binding.page_id:
                raise FBDModelError(
                    f"Page-scoped expression target {target.name!r} is assigned outside its owner page."
                )
            if target.scope == "local" and target.scope_owner_id != binding.node_id:
                raise FBDModelError(
                    f"Local expression target {target.name!r} is assigned outside its owner instance."
                )
        for page in pages:
            for node in page.nodes:
                references = (*node.input_bindings.values(), *node.output_bindings.values())
                if any(reference not in known_variables for reference in references):
                    raise FBDModelError(f"FBD node {node.node_id!r} references an undeclared variable.")
                for port, variable_id in node.input_bindings.items():
                    variable = variables_by_id[variable_id]
                    if variable.data_type != node.input_ports[port]:
                        raise FBDModelError(
                            f"Input binding {node.node_id}.{port} does not match variable "
                            f"{variable.name} type."
                        )
                    if variable.scope == "page" and variable.scope_owner_id != page.page_id:
                        raise FBDModelError(
                            f"Page-scoped variable {variable.name!r} is bound outside its owner page."
                        )
                    if variable.scope == "local" and variable.scope_owner_id != node.node_id:
                        raise FBDModelError(
                            f"Local variable {variable.name!r} is bound outside its owner instance."
                        )
                for port, variable_id in node.output_bindings.items():
                    variable = variables_by_id[variable_id]
                    if variable.data_type != node.output_ports[port]:
                        raise FBDModelError(
                            f"Output binding {node.node_id}.{port} does not match variable "
                            f"{variable.name} type."
                        )
                    if variable.scope == "page" and variable.scope_owner_id != page.page_id:
                        raise FBDModelError(
                            f"Page-scoped variable {variable.name!r} is bound outside its owner page."
                        )
                    if variable.scope == "local" and variable.scope_owner_id != node.node_id:
                        raise FBDModelError(
                            f"Local variable {variable.name!r} is bound outside its owner instance."
                        )
        if isinstance(self.schema_version, bool) or not isinstance(self.schema_version, int):
            raise FBDModelError("schema_version must be an integer.")
        version = self.schema_version
        if version not in {1, FBD_DOCUMENT_SCHEMA_VERSION}:
            raise FBDModelError(
                f"Unsupported FBD document schema_version {version}; "
                f"supported versions are 1 and {FBD_DOCUMENT_SCHEMA_VERSION}."
            )
        # Schema 1 documents migrate in memory: expression_bindings defaults empty.
        version = FBD_DOCUMENT_SCHEMA_VERSION
        input_variable_ids = {
            variable_id
            for page in pages for node in page.nodes
            for variable_id in node.input_bindings.values()
        }
        from core.control.fbd_expression import compile_fbd_expression_plan
        for planned in compile_fbd_expression_plan(self):
            binding = planned.binding
            target = variables_by_id[binding.target_variable_id]
            if binding.target_variable_id not in input_variable_ids:
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} must drive a variable "
                    "bound to at least one function-block input."
                )
            unavailable = set(planned.expression.referenced_variables).intersection(output_drivers)
            if unavailable:
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} reads function-block output "
                    "variables before the LogicEngine scan: " + ", ".join(sorted(unavailable)) + "."
                )
            expression_type = planned.expression.root.data_type
            numeric_types = {
                "SINT", "INT", "DINT", "LINT", "USINT", "UINT", "UDINT", "ULINT",
                "BYTE", "WORD", "DWORD", "LWORD", "REAL", "LREAL",
            }
            if expression_type != target.data_type and not (
                expression_type in numeric_types and target.data_type in numeric_types
            ):
                raise FBDModelError(
                    f"FBD expression {binding.expression_id!r} returns "
                    f"{expression_type}, but target {target.name!r} requires "
                    f"{target.data_type}; only numeric-to-numeric assignment is permitted."
                )
        object.__setattr__(self, "pages", tuple(sorted(pages, key=lambda item: (item.order, item.page_id))))
        object.__setattr__(self, "variables", variables)
        object.__setattr__(self, "expression_bindings", expression_bindings)
        object.__setattr__(self, "schema_version", version)

    def resolve_variable_reference(
        self, name: str, *, page_id: str, node_id: str
    ) -> FBDVariable:
        """Resolve an IEC identifier using stable FBD lexical scope.

        Lookup precedence is instance-local, page, program, then global.
        Display names and collection positions are never used as identity.
        """
        identifier = _identifier(name, "variable reference")
        page_key = _identity(page_id, "page_id")
        node_key = _identity(node_id, "node_id")
        page = next((item for item in self.pages if item.page_id == page_key), None)
        if page is None:
            raise FBDModelError(f"Unknown FBD page {page_key!r} for variable resolution.")
        if not any(item.node_id == node_key for item in page.nodes):
            raise FBDModelError(
                f"FBD node {node_key!r} does not belong to page {page_key!r}."
            )
        target_name = identifier.casefold()
        scope_chain = (
            ("local", node_key), ("page", page_key),
            ("program", None), ("global", None),
        )
        for scope, owner_id in scope_chain:
            matches = tuple(
                variable for variable in self.variables
                if variable.name.casefold() == target_name
                and variable.scope == scope
                and variable.scope_owner_id == owner_id
            )
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise FBDModelError(
                    f"Variable reference {identifier!r} is ambiguous in {scope} scope."
                )
        raise FBDModelError(
            f"Unknown FBD variable reference {identifier!r} from "
            f"page {page_key!r}, node {node_key!r}."
        )

    def to_dict(self) -> dict[str, Any]:
        return {"schema_version": self.schema_version, "document_id": self.document_id,
            "program_id": self.program_id, "pages": [item.to_dict() for item in self.pages],
            "variables": [item.to_dict() for item in self.variables],
            "expression_bindings": [item.to_dict() for item in self.expression_bindings]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FBDDocument":
        return cls(document_id=data["document_id"], program_id=data["program_id"],
            pages=tuple(FBDPage.from_dict(item) for item in data.get("pages", ())),
            variables=tuple(FBDVariable.from_dict(item) for item in data.get("variables", ())),
            expression_bindings=tuple(
                FBDExpressionBinding.from_dict(item)
                for item in data.get("expression_bindings", ())
            ),
            schema_version=data.get("schema_version", 1))


__all__ = ["FBDModelError", "FBDVariable", "FBDNode", "FBDConnection", "FBDPage", "FBDExpressionBinding", "FBDDocument", "FBD_EXTERNAL_VARIABLE_INPUTS_KEY"]
