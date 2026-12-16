# ============================================================
# GridForge V2 — Validation Projection
# ============================================================
# Author: Subhendu Mishra
# ============================================================
from __future__ import annotations

from typing import Any

from core.application.events import ProjectClosed, ProjectLoaded, ValidationChanged


class ValidationProjection:
    """Read-only Application validation projection with actionable SLD targets."""

    event_types = (ValidationChanged, ProjectLoaded, ProjectClosed)

    def __init__(self, *, application: Any, panel: Any) -> None:
        self._application = application
        self._panel = panel
        self._messages: tuple[str, ...] = ()
        self._disposed = False
        self.refresh_from_application()

    @property
    def messages(self) -> tuple[str, ...]:
        return self._messages

    def refresh(self, event: Any) -> None:
        if self._disposed:
            return
        if isinstance(event, (ProjectLoaded, ProjectClosed)):
            self._messages = ()
            self._panel.set_validation_messages(())
            return
        self.refresh_from_application()

    def refresh_from_application(self) -> None:
        if self._disposed:
            return
        result = self._application.read_validation()
        targets: list[tuple[int, Any, str]] = []
        if result is None:
            self._messages = ()
        else:
            summary = result.summary
            rows = [
                f"Validation - errors: {summary.errors}, warnings: {summary.warnings}, info: {summary.infos}"
            ]
            for issue in result.issues:
                rows.append(
                    f"{issue.severity.value.upper()} {issue.code}"
                    f" [{issue.element_type or 'element'}:{issue.element_id}]"
                    f": {issue.message}"
                )
                identity = getattr(issue, "element_id", None)
                if isinstance(identity, str) and identity.strip():
                    # ValidationIssue.element_id is the canonical equipment
                    # identity. The existing scene locator fails closed when
                    # the active document no longer contains that identity.
                    targets.append((len(rows) - 1, identity.strip(), "node"))
            self._messages = tuple(rows)
        self._panel.set_validation_messages(self._messages, targets=tuple(targets))

    def dispose(self) -> None:
        if self._disposed:
            return
        self._panel.set_validation_messages(())
        self._messages = ()
        self._disposed = True


__all__ = ["ValidationProjection"]
