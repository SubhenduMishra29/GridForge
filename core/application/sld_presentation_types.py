"""UI-neutral value types for SLD presentation commands and read models.

These types describe presentation identity/configuration only. They do not
own electrical connectivity, equipment state, or rendering behavior.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from uuid import UUID
import math
from typing import Any, ClassVar, Dict, Mapping


@dataclass(frozen=True, slots=True)
class SLDPresentationLayer:
    """Renderer-neutral, document-owned visual layer configuration."""

    layer_id: str
    name: str
    visible: bool = True
    locked: bool = False
    opacity: float = 1.0
    order: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.layer_id, str) or not self.layer_id.strip():
            raise ValueError("layer_id must be a non-empty string")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("layer name must be a non-empty string")
        if not isinstance(self.visible, bool) or not isinstance(self.locked, bool):
            raise TypeError("layer visible and locked must be boolean")
        if isinstance(self.opacity, bool) or not isinstance(self.opacity, (int, float)) or not math.isfinite(float(self.opacity)) or not 0.0 <= float(self.opacity) <= 1.0:
            raise ValueError("layer opacity must be finite and between 0 and 1")
        if isinstance(self.order, bool) or not isinstance(self.order, int) or self.order < 0:
            raise ValueError("layer order must be a non-negative integer")
        object.__setattr__(self, "opacity", float(self.opacity))

    def to_dict(self) -> Dict[str, Any]:
        return {"layer_id": self.layer_id, "name": self.name, "visible": self.visible, "locked": self.locked, "opacity": self.opacity, "order": self.order}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDPresentationLayer":
        if not isinstance(data, Mapping):
            raise TypeError("SLD presentation layer payload must be a mapping")
        allowed = {"layer_id", "name", "visible", "locked", "opacity", "order"}
        unknown = sorted(set(data) - allowed)
        missing = sorted(allowed - set(data))
        if unknown or missing:
            raise ValueError("Invalid SLD presentation layer fields; unknown=" + ", ".join(unknown) + "; missing=" + ", ".join(missing))
        return cls(**{key: data[key] for key in allowed})


class SLDEndpointKind(str, Enum):
    """Presentation-side classification of an authoritative electrical endpoint."""
    EQUIPMENT = "equipment"
    BUS = "bus"


@dataclass(frozen=True, slots=True)
class SLDEndpoint:
    """Immutable SLD endpoint descriptor; never an electrical topology authority."""

    kind: SLDEndpointKind
    node_id: str
    equipment_id: str | None = None
    terminal_role: str | None = None
    bus_id: str | None = None
    attachment_id: str | None = None
    terminal_point_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, SLDEndpointKind):
            raise TypeError("kind must be an SLDEndpointKind")
        if not isinstance(self.node_id, str) or not self.node_id:
            raise ValueError("node_id must be a non-empty string")
        if self.kind is SLDEndpointKind.EQUIPMENT:
            if not isinstance(self.equipment_id, str) or not self.equipment_id:
                raise ValueError("equipment endpoints require equipment_id")
            if not isinstance(self.terminal_role, str) or not self.terminal_role:
                raise ValueError("equipment endpoints require terminal_role")
            if self.bus_id is not None or self.attachment_id is not None:
                raise ValueError("equipment endpoints cannot carry bus attachment identity")
            if self.terminal_point_id is not None and (
                not isinstance(self.terminal_point_id, str) or not self.terminal_point_id
            ):
                raise ValueError("terminal_point_id must be a non-empty string when supplied")
        else:
            if not isinstance(self.bus_id, str) or not self.bus_id:
                raise ValueError("bus endpoints require bus_id")
            if not isinstance(self.attachment_id, str) or not self.attachment_id:
                raise ValueError("bus endpoints require attachment_id")
            if self.equipment_id is not None or self.terminal_role is not None or self.terminal_point_id is not None:
                raise ValueError("bus endpoints cannot carry equipment terminal identity")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind.value,
            "node_id": self.node_id,
            "equipment_id": self.equipment_id,
            "terminal_role": self.terminal_role,
            "bus_id": self.bus_id,
            "attachment_id": self.attachment_id,
            "terminal_point_id": self.terminal_point_id,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDEndpoint":
        if not isinstance(data, Mapping):
            raise TypeError("SLD endpoint payload must be a mapping.")
        allowed = {
            "kind", "node_id", "equipment_id", "terminal_role", "bus_id",
            "attachment_id", "terminal_point_id",
        }
        unknown = sorted(set(data) - allowed)
        if unknown:
            raise ValueError("Unknown canonical SLD endpoint fields: " + ", ".join(unknown))
        try:
            kind = SLDEndpointKind(str(data["kind"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("SLD endpoint kind must be 'equipment' or 'bus'.") from exc
        required = {"kind", "node_id"}
        if kind is SLDEndpointKind.EQUIPMENT:
            required.update({"equipment_id", "terminal_role"})
        else:
            required.update({"bus_id", "attachment_id"})
        missing = sorted(required - set(data))
        if missing:
            raise ValueError("Missing canonical SLD endpoint fields: " + ", ".join(missing))
        return cls(
            kind=kind,
            node_id=str(data["node_id"]),
            equipment_id=data.get("equipment_id"),
            terminal_role=data.get("terminal_role"),
            bus_id=data.get("bus_id"),
            attachment_id=data.get("attachment_id"),
            terminal_point_id=data.get("terminal_point_id"),
        )


# ============================================================
# SLD v5 Authoring and Binding Contracts
# ============================================================

from copy import deepcopy
from types import MappingProxyType
from typing import Literal


def _freeze_sld_json(value: Any, *, path: str = "value") -> Any:
    """Validate and detach JSON-compatible authoring data.

    The returned mappings are read-only and sequences are tuples, preventing
    caller-owned mutable containers from becoming part of a document contract.
    """
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} must contain only finite numbers")
        return float(value)
    if isinstance(value, Mapping):
        frozen: Dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"{path} mapping keys must be strings")
            frozen[key] = _freeze_sld_json(item, path=f"{path}.{key}")
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(
            _freeze_sld_json(item, path=f"{path}[{index}]")
            for index, item in enumerate(value)
        )
    raise TypeError(f"{path} contains a non-JSON value: {type(value).__name__}")


def _thaw_sld_json(value: Any) -> Any:
    """Return a detached JSON-serializable copy of frozen contract data."""
    if isinstance(value, Mapping):
        return {key: _thaw_sld_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_sld_json(item) for item in value]
    return deepcopy(value)


def _require_non_empty_sld_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True, slots=True)
class SLDCoreEquipmentBinding:
    """Typed Core reference with explicit qualification and lifecycle generation."""

    equipment_id: str
    incarnation_id: str | None
    binding_revision: int | None
    qualification: Literal["qualified", "legacy_unqualified"] = "qualified"
    kind: Literal["equipment"] = "equipment"

    def __post_init__(self) -> None:
        if self.kind != "equipment":
            raise ValueError("Core equipment binding kind must be 'equipment'")
        object.__setattr__(self, "equipment_id", _require_non_empty_sld_text(self.equipment_id, "equipment_id"))
        if self.qualification == "qualified":
            if not isinstance(self.incarnation_id, str):
                raise ValueError("Qualified Core binding requires an incarnation UUID.")
            try:
                canonical = str(UUID(self.incarnation_id))
            except (ValueError, AttributeError) as exc:
                raise ValueError("Core binding incarnation_id must be a canonical UUID.") from exc
            if canonical != self.incarnation_id:
                raise ValueError("Core binding incarnation_id must use canonical lowercase UUID form.")
            if isinstance(self.binding_revision, bool) or not isinstance(self.binding_revision, int) or self.binding_revision < 0:
                raise ValueError("Qualified binding_revision must be a non-negative integer.")
        elif self.qualification == "legacy_unqualified":
            if self.incarnation_id is not None or self.binding_revision is not None:
                raise ValueError("Legacy-unqualified Core binding must have null incarnation_id and binding_revision.")
        else:
            raise ValueError("Unsupported Core binding qualification.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "qualification": self.qualification,
            "equipment_id": self.equipment_id,
            "incarnation_id": self.incarnation_id,
            "binding_revision": self.binding_revision,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDCoreEquipmentBinding":
        if not isinstance(data, Mapping):
            raise TypeError("Core equipment binding payload must be a mapping")
        # Earlier in-memory v5 payloads lacked incarnation evidence. They are
        # accepted only as legacy-unqualified; never infer a UUID from the ID.
        legacy_fields = {"kind", "equipment_id", "binding_revision"}
        fields = {"kind", "qualification", "equipment_id", "incarnation_id", "binding_revision"}
        if set(data) == legacy_fields:
            return cls(
                equipment_id=data["equipment_id"],
                incarnation_id=None,
                binding_revision=None,
                qualification="legacy_unqualified",
                kind=data["kind"],
            )
        if set(data) != fields:
            raise ValueError("Invalid Core equipment binding fields; expected " + ", ".join(sorted(fields)))
        return cls(
            equipment_id=data["equipment_id"],
            incarnation_id=data["incarnation_id"],
            binding_revision=data["binding_revision"],
            qualification=data["qualification"],
            kind=data["kind"],
        )


@dataclass(frozen=True, slots=True)
class SLDAuthoringTerminalInterface:
    """Semantic terminal descriptor for an unbound authoring node, not a Core terminal."""

    role: str
    required: bool = True
    phase: str | None = None
    conductor: str | None = None
    terminal_block: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "role", _require_non_empty_sld_text(self.role, "terminal role"))
        if not isinstance(self.required, bool):
            raise TypeError("terminal interface required must be boolean")
        for name in ("phase", "conductor", "terminal_block"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _require_non_empty_sld_text(value, name))

    def to_dict(self) -> Dict[str, Any]:
        return {"role": self.role, "required": self.required, "phase": self.phase, "conductor": self.conductor, "terminal_block": self.terminal_block}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDAuthoringTerminalInterface":
        if not isinstance(data, Mapping):
            raise TypeError("terminal interface payload must be a mapping")
        allowed = {"role", "required", "phase", "conductor", "terminal_block"}
        if set(data) - allowed or "role" not in data:
            raise ValueError("Invalid terminal interface fields")
        return cls(**{key: data[key] for key in allowed if key in data})


@dataclass(frozen=True, slots=True)
class SLDEquipmentAuthoring:
    """Persistent equipment creation intent before or alongside Core binding."""

    kind: Literal["equipment", "presentation_only"]
    equipment_type: str | None = None
    creation_contract_id: str | None = None
    creation_contract_version: str | None = None
    configuration: Mapping[str, Any] = None  # type: ignore[assignment]
    terminal_interfaces: tuple[SLDAuthoringTerminalInterface, ...] = ()
    designation: Mapping[str, Any] = None  # type: ignore[assignment]
    provenance: Mapping[str, Any] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.kind not in {"equipment", "presentation_only"}:
            raise ValueError("authoring kind must be equipment or presentation_only")
        if self.kind == "equipment":
            for name in ("equipment_type", "creation_contract_id", "creation_contract_version"):
                object.__setattr__(self, name, _require_non_empty_sld_text(getattr(self, name), name))
        elif any(getattr(self, name) is not None for name in ("equipment_type", "creation_contract_id", "creation_contract_version")):
            raise ValueError("presentation-only authoring cannot declare an equipment creation contract")
        interfaces = tuple(self.terminal_interfaces)
        if any(not isinstance(item, SLDAuthoringTerminalInterface) for item in interfaces):
            raise TypeError("terminal_interfaces must contain SLDAuthoringTerminalInterface values")
        keys = [(item.role, item.phase, item.conductor, item.terminal_block) for item in interfaces]
        if len(keys) != len(set(keys)):
            raise ValueError("terminal interface descriptors must be unique")
        object.__setattr__(self, "terminal_interfaces", interfaces)
        for name in ("configuration", "designation", "provenance"):
            value = getattr(self, name)
            if value is None:
                value = {}
            if not isinstance(value, Mapping):
                raise TypeError(f"{name} must be a mapping")
            object.__setattr__(self, name, _freeze_sld_json(value, path=name))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "equipment_type": self.equipment_type,
            "creation_contract_id": self.creation_contract_id,
            "creation_contract_version": self.creation_contract_version,
            "configuration": _thaw_sld_json(self.configuration),
            "terminal_interfaces": [item.to_dict() for item in self.terminal_interfaces],
            "designation": _thaw_sld_json(self.designation),
            "provenance": _thaw_sld_json(self.provenance),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDEquipmentAuthoring":
        if not isinstance(data, Mapping):
            raise TypeError("equipment authoring payload must be a mapping")
        allowed = {"kind", "equipment_type", "creation_contract_id", "creation_contract_version", "configuration", "terminal_interfaces", "designation", "provenance"}
        unknown = sorted(set(data) - allowed)
        missing = sorted({"kind", "configuration", "terminal_interfaces", "designation", "provenance"} - set(data))
        if unknown or missing:
            raise ValueError("Invalid equipment authoring fields; unknown=" + ", ".join(unknown) + "; missing=" + ", ".join(missing))
        interfaces = data["terminal_interfaces"]
        if not isinstance(interfaces, (list, tuple)):
            raise TypeError("terminal_interfaces must be an array")
        return cls(
            kind=data["kind"], equipment_type=data.get("equipment_type"),
            creation_contract_id=data.get("creation_contract_id"),
            creation_contract_version=data.get("creation_contract_version"),
            configuration=data["configuration"],
            terminal_interfaces=tuple(SLDAuthoringTerminalInterface.from_dict(item) for item in interfaces),
            designation=data["designation"], provenance=data["provenance"],
        )


_SLD_ENDPOINT_FIELDS = {
    "authoring_terminal": (
        {"node_id", "semantic_role", "phase", "conductor", "terminal_block"},
        {"node_id", "semantic_role"},
    ),
    "core_terminal": (
        {"node_id", "equipment_id", "terminal_id", "semantic_role"},
        {"node_id", "equipment_id", "terminal_id", "semantic_role"},
    ),
    "bus_attachment": (
        {"node_id", "bus_id", "attachment_id", "terminal_point_id"},
        {"node_id", "bus_id", "attachment_id", "terminal_point_id"},
    ),
    "control_pin": ({"node_id", "domain_id", "interface_id"}, {"node_id", "domain_id", "interface_id"}),
    "measurement_channel": ({"node_id", "domain_id", "interface_id"}, {"node_id", "domain_id", "interface_id"}),
    "instrumentation_endpoint": ({"node_id", "domain_id", "interface_id"}, {"node_id", "domain_id", "interface_id"}),
    "protection_endpoint": ({"node_id", "domain_id", "interface_id"}, {"node_id", "domain_id", "interface_id"}),
    "iec61850_endpoint": ({"node_id", "domain_id", "interface_id"}, {"node_id", "domain_id", "interface_id"}),
}


@dataclass(frozen=True, slots=True)
class SLDEndpointReference:
    """Strictly discriminated SLD endpoint reference across engineering domains."""

    kind: str
    node_id: str
    semantic_role: str | None = None
    phase: str | None = None
    conductor: str | None = None
    terminal_block: str | None = None
    equipment_id: str | None = None
    terminal_id: str | None = None
    bus_id: str | None = None
    attachment_id: str | None = None
    terminal_point_id: str | None = None
    domain_id: str | None = None
    interface_id: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in _SLD_ENDPOINT_FIELDS:
            raise ValueError(f"unsupported SLD endpoint discriminator: {self.kind!r}")
        object.__setattr__(self, "node_id", _require_non_empty_sld_text(self.node_id, "node_id"))
        allowed, required_fields = _SLD_ENDPOINT_FIELDS[self.kind]
        values = {name: getattr(self, name) for name in (
            "semantic_role", "phase", "conductor", "terminal_block", "equipment_id",
            "terminal_id", "bus_id", "attachment_id", "terminal_point_id", "domain_id", "interface_id"
        )}
        required = required_fields - {"node_id"}
        for name in values:
            value = values[name]
            if name in required:
                object.__setattr__(self, name, _require_non_empty_sld_text(value, name))
            elif name in allowed and value is not None:
                object.__setattr__(self, name, _require_non_empty_sld_text(value, name))
            elif name not in allowed and value is not None:
                raise ValueError(f"{self.kind} endpoint cannot carry {name}")

    def to_dict(self) -> Dict[str, Any]:
        return {key: value for key, value in {
            "kind": self.kind, "node_id": self.node_id, "semantic_role": self.semantic_role,
            "phase": self.phase, "conductor": self.conductor, "terminal_block": self.terminal_block,
            "equipment_id": self.equipment_id, "terminal_id": self.terminal_id,
            "bus_id": self.bus_id, "attachment_id": self.attachment_id,
            "terminal_point_id": self.terminal_point_id, "domain_id": self.domain_id,
            "interface_id": self.interface_id,
        }.items() if value is not None}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDEndpointReference":
        if not isinstance(data, Mapping):
            raise TypeError("SLD endpoint reference payload must be a mapping")
        kind = data.get("kind")
        if kind not in _SLD_ENDPOINT_FIELDS:
            raise ValueError("SLD endpoint reference requires a supported kind")
        allowed_fields, required_fields = _SLD_ENDPOINT_FIELDS[kind]
        allowed = allowed_fields | {"kind"}
        unknown = sorted(set(data) - allowed)
        missing = sorted((required_fields | {"kind"}) - set(data))
        if unknown or missing:
            raise ValueError("Invalid endpoint reference fields; unknown=" + ", ".join(unknown) + "; missing=" + ", ".join(missing))
        return cls(**dict(data))


@dataclass(frozen=True, slots=True)
class SLDCoreConnectionBinding:
    """Reference to one committed Core topology record and its source revision."""

    record_type: str
    connection_id: str
    source_revision: int
    source_endpoint: SLDEndpointReference
    target_endpoint: SLDEndpointReference

    def __post_init__(self) -> None:
        object.__setattr__(self, "record_type", _require_non_empty_sld_text(self.record_type, "record_type"))
        object.__setattr__(self, "connection_id", _require_non_empty_sld_text(self.connection_id, "connection_id"))
        if isinstance(self.source_revision, bool) or not isinstance(self.source_revision, int) or self.source_revision < 0:
            raise ValueError("source_revision must be a non-negative integer")
        if not isinstance(self.source_endpoint, SLDEndpointReference) or not isinstance(self.target_endpoint, SLDEndpointReference):
            raise TypeError("Core connection binding endpoints must be typed SLD endpoint references")

    def to_dict(self) -> Dict[str, Any]:
        return {"record_type": self.record_type, "connection_id": self.connection_id, "source_revision": self.source_revision,
                "source_endpoint": self.source_endpoint.to_dict(), "target_endpoint": self.target_endpoint.to_dict()}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDCoreConnectionBinding":
        if not isinstance(data, Mapping):
            raise TypeError("Core connection binding payload must be a mapping")
        allowed = {"record_type", "connection_id", "source_revision", "source_endpoint", "target_endpoint"}
        if set(data) != allowed:
            raise ValueError("Invalid Core connection binding fields")
        return cls(data["record_type"], data["connection_id"], data["source_revision"],
                   SLDEndpointReference.from_dict(data["source_endpoint"]),
                   SLDEndpointReference.from_dict(data["target_endpoint"]))


@dataclass(frozen=True, slots=True)
class SLDConnectionIntent:
    """Persistable connection intent; only Application promotion creates Core topology."""

    kind: str
    state: Literal["incomplete", "ready", "invalid", "bound"]
    provenance: Mapping[str, Any]
    validation: Mapping[str, Any]

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _require_non_empty_sld_text(self.kind, "connection intent kind"))
        if self.state not in {"incomplete", "ready", "invalid", "bound"}:
            raise ValueError("connection intent state must be incomplete, ready, invalid or bound")
        for name in ("provenance", "validation"):
            value = getattr(self, name)
            if not isinstance(value, Mapping):
                raise TypeError(f"{name} must be a mapping")
            object.__setattr__(self, name, _freeze_sld_json(value, path=name))

    def to_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "state": self.state,
                "provenance": _thaw_sld_json(self.provenance),
                "validation": _thaw_sld_json(self.validation)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SLDConnectionIntent":
        if not isinstance(data, Mapping):
            raise TypeError("connection intent payload must be a mapping")
        allowed = {"kind", "state", "provenance", "validation"}
        if set(data) != allowed:
            raise ValueError("Invalid connection intent fields")
        return cls(data["kind"], data["state"], data["provenance"], data["validation"])
