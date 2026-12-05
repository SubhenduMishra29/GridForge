"""Structured, UI-independent diagnostics for DraftNetwork commit preflight."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class DraftValidationDiagnostic:
    """One stable DraftNetwork validation finding with an optional navigation identity."""

    code: str
    message: str
    severity: str = "error"
    object_id: Any = None
    domain: str = "default"
    equipment_id: str | None = None
    connection_id: str | None = None
    endpoint_side: str | None = None
    terminal_role: str | None = None
    corrective_action: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("Draft validation diagnostic code is required.")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("Draft validation diagnostic message is required.")
        if self.severity not in {"error", "warning", "info"}:
            raise ValueError("Draft validation diagnostic severity is invalid.")
        if self.domain not in {"default", "node", "connection", "terminal"}:
            raise ValueError("Draft validation diagnostic navigation domain is invalid.")
        if self.endpoint_side not in {None, "source", "target"}:
            raise ValueError("Draft validation diagnostic endpoint side is invalid.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "object_id": self.object_id,
            "domain": self.domain,
            "equipment_id": self.equipment_id,
            "connection_id": self.connection_id,
            "endpoint_side": self.endpoint_side,
            "terminal_role": self.terminal_role,
            "corrective_action": self.corrective_action,
        }


__all__ = ["DraftValidationDiagnostic"]
