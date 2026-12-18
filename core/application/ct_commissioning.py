"""Immutable application-owned evidence for CT commissioning tests.

This record stores observed commissioning evidence; it does not infer test
results, manufacturer limits, or approval from CT nameplate/transient models.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Any, Mapping
from uuid import UUID


CT_COMMISSIONING_TEST_TYPES = frozenset({
    "ratio", "polarity", "secondary_winding_resistance", "burden", "excitation",
})
CT_COMMISSIONING_STATUSES = frozenset({"recorded", "accepted", "rejected"})


@dataclass(frozen=True, slots=True)
class CTCommissioningEvidence:
    """One traceable CT commissioning test observation and its disposition."""

    evidence_id: str
    project_id: str
    ct_id: str
    test_type: str
    observed_value: float
    unit: str
    acceptance_criteria: str
    instrument_id: str
    calibration_reference: str
    performed_at: str
    operator_id: str
    status: str = "recorded"
    reviewer_id: str | None = None
    reviewed_at: str | None = None
    project_revision: int = 0

    def __post_init__(self) -> None:
        for field in ("evidence_id", "project_id", "ct_id", "unit",
                      "acceptance_criteria", "instrument_id",
                      "calibration_reference", "operator_id"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string.")
            object.__setattr__(self, field, value.strip())
        try:
            UUID(self.evidence_id)
        except (ValueError, AttributeError) as exc:
            raise ValueError("evidence_id must be a UUID.") from exc
        if self.test_type not in CT_COMMISSIONING_TEST_TYPES:
            raise ValueError("Unsupported CT commissioning test_type.")
        if isinstance(self.observed_value, bool):
            raise TypeError("observed_value must be a finite number.")
        try:
            observed = float(self.observed_value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("observed_value must be a finite number.") from exc
        if not isfinite(observed):
            raise ValueError("observed_value must be finite.")
        object.__setattr__(self, "observed_value", observed)
        if self.status not in CT_COMMISSIONING_STATUSES:
            raise ValueError("Unsupported CT commissioning status.")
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
        if self.reviewer_id is not None and not self.reviewer_id.strip():
            raise ValueError("reviewer_id must be non-empty when supplied.")
        if isinstance(self.project_revision, bool) or not isinstance(self.project_revision, int) or self.project_revision < 0:
            raise ValueError("project_revision must be a non-negative integer.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "project_id": self.project_id,
            "ct_id": self.ct_id,
            "test_type": self.test_type,
            "observed_value": self.observed_value,
            "unit": self.unit,
            "acceptance_criteria": self.acceptance_criteria,
            "instrument_id": self.instrument_id,
            "calibration_reference": self.calibration_reference,
            "performed_at": self.performed_at,
            "operator_id": self.operator_id,
            "status": self.status,
            "reviewer_id": self.reviewer_id,
            "reviewed_at": self.reviewed_at,
            "project_revision": self.project_revision,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CTCommissioningEvidence":
        if not isinstance(data, Mapping):
            raise TypeError("CT commissioning evidence must be an object.")
        allowed = {
            "evidence_id", "project_id", "ct_id", "test_type", "observed_value",
            "unit", "acceptance_criteria", "instrument_id", "calibration_reference",
            "performed_at", "operator_id", "status", "reviewer_id", "reviewed_at",
            "project_revision",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"Unknown CT commissioning evidence fields: {sorted(unknown)}")
        required = allowed - {"status", "reviewer_id", "reviewed_at", "project_revision"}
        missing = required - set(data)
        if missing:
            raise ValueError(f"Missing CT commissioning evidence fields: {sorted(missing)}")
        return cls(**dict(data))


__all__ = [
    "CT_COMMISSIONING_TEST_TYPES",
    "CT_COMMISSIONING_STATUSES",
    "CTCommissioningEvidence",
]
