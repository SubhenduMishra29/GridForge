"""Serializable identity contracts for non-electrical measurement sources.

Physical instrument terminals are deliberately distinct from electrical
Network EndpointReference values. These references identify authored
instrument interfaces and terminals; they do not create equipment, topology,
or physical cable connectivity. Application services must resolve them
against the active project's instrumentation inventory before use.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping


_TOKEN = re.compile(r"[a-z][a-z0-9_.-]*\\Z")
_REFERENCE_KIND = "measurement_source_interface"
_TERMINAL_KIND = "measurement_source_terminal"
_REFERENCE_FIELDS = frozenset({"kind", "source_family", "source_id", "interface_id"})
_TERMINAL_FIELDS = frozenset({
    "kind", "source_family", "source_id", "interface_id", "terminal_id", "terminal_role"
})


def _canonical_identifier(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field} must be a string.")
    if not value or value != value.strip():
        raise ValueError(f"{field} must be a canonical non-empty string.")
    if any(ord(character) < 32 for character in value):
        raise ValueError(f"{field} cannot contain control characters.")
    return value


def _family(value: Any) -> str:
    result = _canonical_identifier(value, "source_family")
    if not _TOKEN.fullmatch(result):
        raise ValueError("source_family must be a lowercase canonical family token.")
    return result


@dataclass(frozen=True, slots=True)
class MeasurementSourceReference:
    """Immutable identity of one named output interface on a physical source.

    source_id is resolved only inside the owning project's authoritative
    instrumentation collection. interface_id distinguishes multiple outputs
    on one instrument. This is not an electrical equipment endpoint.
    """

    source_family: str
    source_id: str
    interface_id: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_family", _family(self.source_family))
        object.__setattr__(self, "source_id", _canonical_identifier(self.source_id, "source_id"))
        object.__setattr__(self, "interface_id", _canonical_identifier(self.interface_id, "interface_id"))

    def to_mapping(self) -> dict[str, str]:
        return {
            "kind": _REFERENCE_KIND,
            "source_family": self.source_family,
            "source_id": self.source_id,
            "interface_id": self.interface_id,
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "MeasurementSourceReference":
        if not isinstance(value, Mapping) or set(value) != _REFERENCE_FIELDS:
            raise ValueError("Measurement source reference fields are not canonical.")
        if value.get("kind") != _REFERENCE_KIND:
            raise ValueError("Measurement source reference kind is not canonical.")
        return cls(
            source_family=value["source_family"],
            source_id=value["source_id"],
            interface_id=value["interface_id"],
        )


@dataclass(frozen=True, slots=True)
class MeasurementSourceTerminalReference:
    """Identity of one physical terminal on a declared source interface.

    terminal_role is an authored instrument-terminal role (for example,
    signal_positive, signal_negative, common, or shield), not a Core Terminal
    role. The reference is intentionally not convertible to EndpointReference.
    """

    source_family: str
    source_id: str
    interface_id: str
    terminal_id: str
    terminal_role: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_family", _family(self.source_family))
        for field in ("source_id", "interface_id", "terminal_id", "terminal_role"):
            object.__setattr__(self, field, _canonical_identifier(getattr(self, field), field))
        if not _TOKEN.fullmatch(self.terminal_role):
            raise ValueError("terminal_role must be a lowercase canonical token.")

    @property
    def interface_reference(self) -> MeasurementSourceReference:
        return MeasurementSourceReference(
            source_family=self.source_family,
            source_id=self.source_id,
            interface_id=self.interface_id,
        )

    def to_mapping(self) -> dict[str, str]:
        return {
            "kind": _TERMINAL_KIND,
            "source_family": self.source_family,
            "source_id": self.source_id,
            "interface_id": self.interface_id,
            "terminal_id": self.terminal_id,
            "terminal_role": self.terminal_role,
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "MeasurementSourceTerminalReference":
        if not isinstance(value, Mapping) or set(value) != _TERMINAL_FIELDS:
            raise ValueError("Measurement source terminal reference fields are not canonical.")
        if value.get("kind") != _TERMINAL_KIND:
            raise ValueError("Measurement source terminal reference kind is not canonical.")
        return cls(
            source_family=value["source_family"],
            source_id=value["source_id"],
            interface_id=value["interface_id"],
            terminal_id=value["terminal_id"],
            terminal_role=value["terminal_role"],
        )


__all__ = [
    "MeasurementSourceReference",
    "MeasurementSourceTerminalReference",
]
