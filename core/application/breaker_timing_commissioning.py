"""Application-owned immutable breaker timing commissioning evidence.

Measured breaker timing is evidence, not a configured model parameter. Records
are project-scoped, revision-bound and reviewable; this module never derives
measurements, infers acceptance limits or treats a trip request as proof of
breaker operation.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from threading import RLock
from typing import Any, Mapping
from uuid import UUID, uuid4

from .command import Command
from .results import ApplicationResult


BREAKER_TIMING_TEST_TYPES = frozenset({
    "opening_time",
    "closing_time",
    "trip_to_contact_separation",
    "trip_to_full_clearing",
    "pole_synchronism",
})
BREAKER_TIMING_STATUSES = frozenset({"recorded", "accepted", "rejected"})


@dataclass(frozen=True, slots=True)
class BreakerTimingEvidence:
    """One observed breaker timing test and its explicit review disposition."""

    evidence_id: str
    project_id: str
    breaker_id: str
    test_type: str
    measured_time_s: float
    acceptance_min_s: float
    acceptance_max_s: float
    pole: str
    test_instrument_id: str
    calibration_reference: str
    performed_at: str
    operator_id: str
    status: str = "recorded"
    reviewer_id: str | None = None
    reviewed_at: str | None = None
    project_revision: int = 0
    protection_function_id: str | None = None
    trip_circuit_reference: str | None = None

    def __post_init__(self) -> None:
        for field in (
            "evidence_id", "project_id", "breaker_id", "pole",
            "test_instrument_id", "calibration_reference", "operator_id",
        ):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string.")
            object.__setattr__(self, field, value.strip())
        try:
            UUID(self.evidence_id)
        except (ValueError, AttributeError) as exc:
            raise ValueError("evidence_id must be a UUID.") from exc
        if self.test_type not in BREAKER_TIMING_TEST_TYPES:
            raise ValueError("Unsupported breaker timing test_type.")
        for field in ("measured_time_s", "acceptance_min_s", "acceptance_max_s"):
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{field} must be numeric.")
            number = float(value)
            if not isfinite(number) or number <= 0.0:
                raise ValueError(f"{field} must be finite and positive.")
            object.__setattr__(self, field, number)
        if self.acceptance_max_s < self.acceptance_min_s:
            raise ValueError("acceptance_max_s cannot be below acceptance_min_s.")
        if self.status not in BREAKER_TIMING_STATUSES:
            raise ValueError("Unsupported breaker timing status.")
        for field in ("performed_at", "reviewed_at"):
            value = getattr(self, field)
            if value is not None:
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{field} must be an ISO-8601 timestamp.")
                try:
                    datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise ValueError(f"{field} must be an ISO-8601 timestamp.") from exc
        if self.status in {"accepted", "rejected"} and (
            not self.reviewer_id or not self.reviewed_at
        ):
            raise ValueError("A reviewed disposition requires reviewer_id and reviewed_at.")
        for field in ("reviewer_id", "protection_function_id", "trip_circuit_reference"):
            value = getattr(self, field)
            if value is not None:
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"{field} must be non-empty when supplied.")
                object.__setattr__(self, field, value.strip())
        if isinstance(self.project_revision, bool) or not isinstance(self.project_revision, int) or self.project_revision < 0:
            raise ValueError("project_revision must be a non-negative integer.")

    @property
    def within_recorded_acceptance_limits(self) -> bool:
        """Compare the observation to recorded limits; this is not approval."""
        return self.acceptance_min_s <= self.measured_time_s <= self.acceptance_max_s

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "project_id": self.project_id,
            "breaker_id": self.breaker_id,
            "test_type": self.test_type,
            "measured_time_s": self.measured_time_s,
            "acceptance_min_s": self.acceptance_min_s,
            "acceptance_max_s": self.acceptance_max_s,
            "pole": self.pole,
            "test_instrument_id": self.test_instrument_id,
            "calibration_reference": self.calibration_reference,
            "performed_at": self.performed_at,
            "operator_id": self.operator_id,
            "status": self.status,
            "reviewer_id": self.reviewer_id,
            "reviewed_at": self.reviewed_at,
            "project_revision": self.project_revision,
            "protection_function_id": self.protection_function_id,
            "trip_circuit_reference": self.trip_circuit_reference,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "BreakerTimingEvidence":
        if not isinstance(data, Mapping):
            raise TypeError("Breaker timing evidence must be an object.")
        allowed = {
            "evidence_id", "project_id", "breaker_id", "test_type",
            "measured_time_s", "acceptance_min_s", "acceptance_max_s", "pole",
            "test_instrument_id", "calibration_reference", "performed_at",
            "operator_id", "status", "reviewer_id", "reviewed_at",
            "project_revision", "protection_function_id", "trip_circuit_reference",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"Unknown breaker timing evidence fields: {sorted(unknown)}")
        required = allowed - {
            "status", "reviewer_id", "reviewed_at", "project_revision",
            "protection_function_id", "trip_circuit_reference",
        }
        missing = required - set(data)
        if missing:
            raise ValueError(f"Missing breaker timing evidence fields: {sorted(missing)}")
        return cls(**dict(data))


class BreakerTimingEvidenceManager:
    """Project-scoped immutable evidence register with compare-and-swap restore."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._records: dict[str, BreakerTimingEvidence] = {}

    def export_records(self) -> tuple[BreakerTimingEvidence, ...]:
        with self._lock:
            return tuple(self._records[key] for key in sorted(self._records))

    def restore_records(
        self,
        *,
        expected_current: Iterable[BreakerTimingEvidence],
        replacement: Iterable[BreakerTimingEvidence],
    ) -> tuple[BreakerTimingEvidence, ...]:
        expected, candidate = tuple(expected_current), tuple(replacement)
        for label, records in (("expected_current", expected), ("replacement", candidate)):
            if any(not isinstance(item, BreakerTimingEvidence) for item in records):
                raise TypeError(f"{label} must contain BreakerTimingEvidence values.")
            ids = [item.evidence_id for item in records]
            if len(ids) != len(set(ids)):
                raise ValueError(f"{label} contains duplicate evidence identities.")
        expected_map = {item.evidence_id: item for item in expected}
        candidate_map = {item.evidence_id: item for item in candidate}
        with self._lock:
            current = tuple(self._records[key] for key in sorted(self._records))
            if current != tuple(expected_map[key] for key in sorted(expected_map)):
                raise RuntimeError("Breaker timing evidence changed; refusing stale update.")
            self._records = candidate_map
            return self.export_records()


class BreakerTimingEvidenceCommandHandler:
    """Record one evidence identity through the Application transaction journal."""

    COMMAND_TYPE = "protection.record_breaker_timing_evidence"

    def __init__(
        self,
        manager: BreakerTimingEvidenceManager,
        scope_provider: Callable[[], tuple[str, int] | None],
    ) -> None:
        self._manager, self._scope_provider = manager, scope_provider

    def __call__(self, command: Command, _context: object, transaction: object) -> ApplicationResult:
        if command.command_type != self.COMMAND_TYPE:
            raise ValueError("Unsupported breaker timing evidence command.")
        payload = command.payload
        if self._scope_provider() != (
            payload.get("project_id"), payload.get("activation_generation")
        ):
            raise RuntimeError("Breaker timing command belongs to a stale project activation.")
        expected = tuple(payload.get("expected_current", ()))
        replacement = tuple(payload.get("replacement", ()))
        record = payload.get("record")
        if not isinstance(record, BreakerTimingEvidence):
            raise TypeError("Breaker timing command requires typed evidence.")
        if record.project_id != payload.get("project_id"):
            raise ValueError("Breaker timing evidence belongs to a different project.")
        before = {item.evidence_id: item for item in expected}
        after = {item.evidence_id: item for item in replacement}
        if after.get(record.evidence_id) != record:
            raise ValueError("Breaker timing command must include its declared evidence record.")
        changed = {
            identity for identity in set(before) | set(after)
            if before.get(identity) != after.get(identity)
        }
        if changed - {record.evidence_id}:
            raise ValueError("Breaker timing command may change only its declared evidence identity.")
        self._manager.restore_records(expected_current=expected, replacement=replacement)
        transaction.record_undo(lambda: self._manager.restore_records(
            expected_current=replacement, replacement=expected
        ))
        return ApplicationResult.success_result(
            value=record.evidence_id,
            message="Breaker timing evidence recorded.",
            metadata={
                "project_id": record.project_id,
                "breaker_id": record.breaker_id,
                "evidence_id": record.evidence_id,
                "test_type": record.test_type,
                "status": record.status,
            },
        )

    def handlers(self) -> dict[str, Callable]:
        return {self.COMMAND_TYPE: self}


class BreakerTimingEvidenceApplicationService:
    """Command-producing API; all evidence writes enter Application.execute()."""

    def __init__(
        self,
        manager: BreakerTimingEvidenceManager,
        execute: Callable[[Command], ApplicationResult],
        scope_provider: Callable[[], tuple[str, int] | None],
    ) -> None:
        self._manager, self._execute, self._scope_provider = manager, execute, scope_provider

    @property
    def records(self) -> tuple[BreakerTimingEvidence, ...]:
        return self._manager.export_records()

    def record(self, evidence: BreakerTimingEvidence) -> ApplicationResult:
        if not isinstance(evidence, BreakerTimingEvidence):
            raise TypeError("evidence must be BreakerTimingEvidence.")
        scope = self._scope_provider()
        if not isinstance(scope, tuple) or len(scope) != 2 or evidence.project_id != scope[0]:
            raise RuntimeError("Breaker timing evidence requires the active matching project.")
        before = self._manager.export_records()
        existing = next((item for item in before if item.evidence_id == evidence.evidence_id), None)
        if existing is not None and evidence.project_revision < existing.project_revision:
            raise ValueError("Breaker timing evidence cannot move to an older project revision.")
        after = tuple(sorted(
            tuple(item for item in before if item.evidence_id != evidence.evidence_id) + (evidence,),
            key=lambda item: item.evidence_id,
        ))
        command = Command(
            command_type=BreakerTimingEvidenceCommandHandler.COMMAND_TYPE,
            payload={
                "project_id": scope[0],
                "activation_generation": scope[1],
                "record": evidence,
                "expected_current": before,
                "replacement": after,
            },
            command_id=uuid4(),
        )
        return self._execute(command)


__all__ = [
    "BREAKER_TIMING_TEST_TYPES",
    "BREAKER_TIMING_STATUSES",
    "BreakerTimingEvidence",
    "BreakerTimingEvidenceManager",
    "BreakerTimingEvidenceCommandHandler",
    "BreakerTimingEvidenceApplicationService",
]
