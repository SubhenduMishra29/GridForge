"""Application-side Control feedback and acknowledgement contract.

This module separates command lifecycle from observed physical state. It
accepts detached evidence only; it never reaches Core objects or dispatches
commands. Provenance fields identify a source but do not authenticate it.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from types import MappingProxyType
from typing import Any, Mapping


class ControlFeedbackStatus(str, Enum):
    COMMAND_GENERATED = "command_generated"
    COMMAND_ACCEPTED = "command_accepted"
    COMMAND_EXECUTED = "command_executed"
    OBSERVED = "observed"
    INVALID = "invalid"
    STALE = "stale"
    UNAVAILABLE = "unavailable"
    MISMATCH = "mismatch"
    TIMEOUT = "timeout"
    ACKNOWLEDGED = "acknowledged"


_PHYSICAL_FEEDBACK_STATUSES = frozenset({
    ControlFeedbackStatus.OBSERVED,
    ControlFeedbackStatus.STALE,
    ControlFeedbackStatus.UNAVAILABLE,
    ControlFeedbackStatus.MISMATCH,
    ControlFeedbackStatus.TIMEOUT,
    ControlFeedbackStatus.ACKNOWLEDGED,
})


def _freeze_feedback_value(value: Any, active: set[int] | None = None) -> Any:
    """Detach and freeze supported containers, rejecting cyclic values."""
    if not isinstance(value, (Mapping, list, tuple, set, frozenset)):
        return value
    seen = set() if active is None else active
    identity = id(value)
    if identity in seen:
        raise ValueError("Control feedback values cannot be cyclic.")
    seen.add(identity)
    try:
        if isinstance(value, Mapping):
            return MappingProxyType({
                key: _freeze_feedback_value(item, seen) for key, item in value.items()
            })
        if isinstance(value, (list, tuple)):
            return tuple(_freeze_feedback_value(item, seen) for item in value)
        return frozenset(_freeze_feedback_value(item, seen) for item in value)
    finally:
        seen.remove(identity)


def _require_identity(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name} must be a canonical non-empty string.")
    return value


@dataclass(frozen=True, slots=True)
class ControlFeedback:
    """Immutable, project-scoped feedback evidence for one Control decision.

    The producer/source identifiers, project activation, source timestamp,
    clock domain and sequence support correlation and freshness checks. The
    Application ingress must still authenticate the producer and enforce
    active-project, generation, ordering and freshness constraints.
    """

    control_id: str
    target_id: str
    action: str
    status: ControlFeedbackStatus
    observed_state: Any = None
    expected_state: Any = None
    simulation_time: float | None = None
    diagnostic: str | None = None
    metadata: Mapping[str, Any] | None = None
    project_id: str | None = None
    activation_generation: int | None = None
    producer_id: str | None = None
    source_id: str | None = None
    observed_at: float | None = None
    timestamp_domain: str | None = None
    sample_sequence: int | None = None

    def __post_init__(self) -> None:
        _require_identity("control_id", self.control_id)
        _require_identity("target_id", self.target_id)
        _require_identity("action", self.action)
        if not isinstance(self.status, ControlFeedbackStatus):
            raise TypeError("status must be a ControlFeedbackStatus.")

        for name in ("simulation_time", "observed_at"):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(f"{name} must be finite or None.")

        if self.activation_generation is not None and (
            isinstance(self.activation_generation, bool)
            or not isinstance(self.activation_generation, int)
            or self.activation_generation < 1
        ):
            raise ValueError("activation_generation must be a positive integer or None.")
        if self.sample_sequence is not None and (
            isinstance(self.sample_sequence, bool)
            or not isinstance(self.sample_sequence, int)
            or self.sample_sequence < 0
        ):
            raise ValueError("sample_sequence must be a non-negative integer or None.")

        provenance = (
            self.project_id, self.activation_generation, self.producer_id,
            self.source_id, self.observed_at, self.timestamp_domain,
            self.sample_sequence,
        )
        if self.status in _PHYSICAL_FEEDBACK_STATUSES and any(
            value is None for value in provenance
        ):
            raise ValueError(
                f"{self.status.value} feedback requires complete project, "
                "activation, producer, source, timestamp-domain and sequence provenance."
            )
        for name in ("project_id", "producer_id", "source_id", "timestamp_domain"):
            value = getattr(self, name)
            if value is not None:
                _require_identity(name, value)

        if self.status == ControlFeedbackStatus.ACKNOWLEDGED:
            if self.observed_state is None or self.expected_state is None:
                raise ValueError("Acknowledged feedback requires observed and expected states.")
            if self.observed_state != self.expected_state:
                raise ValueError("Acknowledged feedback must match its expected state.")
        if self.status == ControlFeedbackStatus.MISMATCH:
            if self.observed_state is None or self.expected_state is None:
                raise ValueError("Mismatched feedback requires observed and expected states.")
            if self.observed_state == self.expected_state:
                raise ValueError("Mismatched feedback must differ from its expected state.")

        if self.diagnostic is not None and (
            not isinstance(self.diagnostic, str) or not self.diagnostic.strip()
        ):
            raise ValueError("diagnostic must be a non-empty string or None.")
        if self.metadata is not None and not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping or None.")

        object.__setattr__(self, "observed_state", _freeze_feedback_value(self.observed_state))
        object.__setattr__(self, "expected_state", _freeze_feedback_value(self.expected_state))
        object.__setattr__(
            self, "metadata",
            _freeze_feedback_value(self.metadata if self.metadata is not None else {}),
        )


__all__ = ["ControlFeedbackStatus", "ControlFeedback"]
