# ============================================================
# GridForge V2 — Validation Projection
# ============================================================
# Author: Subhendu Mishra
# ============================================================
from __future__ import annotations

from typing import Any, Callable

from core.application.events import ProjectClosed, ProjectLoaded, ValidationChanged


# These diagnostics publish SLD node identities in ValidationIssue.element_id.
# Equipment identities are deliberately excluded: no generic equipment->node
# conversion exists in the validation projection contract.
_SLD_NODE_IDENTITY_CODES = frozenset({
    "SLD_NODE_ID_DUPLICATE",
    "SLD_NODE_PROPERTIES_INVALID",
    "SLD_NODE_ORPHANED",
    "SLD_NODE_LIFECYCLE_INVALID",
    "SLD_NODE_EQUIPMENT_REFERENCE_MISSING",
})

# These diagnostics publish SLD connection identities directly. The shared
# SLD_WIRE_WITHOUT_CORE code is deliberately excluded: connection-audit
# diagnostics can attach a Core connection ID under that same code.
_SLD_CONNECTION_IDENTITY_CODES = frozenset({
    "SLD_CONNECTION_PROPERTIES_INVALID",
    "SLD_CONNECTION_ORPHANED",
    "SLD_CONNECTION_LIFECYCLE_INVALID",
    "SLD_ORPHAN_CONNECTION_HAS_ACTIVE_CORE_BINDING",
    "SLD_ORPHAN_CONNECTION_HAS_SEMANTIC_ENDPOINT",
    "SLD_CONNECTION_CORE_KIND_MISMATCH",
    "SLD_CORE_CONNECTION_REFERENCE_UNRESOLVED",
    "SLD_CORE_ENDPOINT_NODE_UNRESOLVED",
    "SLD_CORE_ENDPOINT_MISMATCH",
})


def _diagnostic_navigation_target(issue: Any) -> tuple[str, str] | None:
    """Return a target only for explicitly supported SLD identity contracts.

    ValidationIssue.element_id is not a single namespace: some SLD_NODE
    diagnostics carry Core equipment IDs and connection diagnostics carry
    connection IDs. Unknown or ambiguous diagnostics remain visible without
    a clickable target.
    """
    code = str(getattr(issue, "code", "") or "").strip()
    element_type = str(getattr(issue, "element_type", "") or "").strip().upper()
    identity = getattr(issue, "element_id", None)
    if not isinstance(identity, str) or not identity.strip():
        return None
    identity = identity.strip()

    if code in _SLD_NODE_IDENTITY_CODES and element_type == "SLD_NODE":
        return identity, "node"
    if code in _SLD_CONNECTION_IDENTITY_CODES and element_type == "SLD_CONNECTION":
        return identity, "connection"
    return None


class ValidationProjection:
    """Read-only Application validation projection with fail-closed SLD targets."""

    event_types = (ValidationChanged, ProjectLoaded, ProjectClosed)

    def __init__(
        self,
        *,
        application: Any,
        panel: Any,
        target_resolver: Callable[[str, str], str | None] | None = None,
    ) -> None:
        self._application = application
        self._panel = panel
        self._target_resolver = target_resolver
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
        targets: list[tuple[int, str, str]] = []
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
                target = _diagnostic_navigation_target(issue)
                if target is not None and callable(self._target_resolver):
                    # Resolve SLD model identities through the active document
                    # into the exact object_id used by the scene projection.
                    # Unresolved identities remain visible without navigation.
                    scene_identity = self._target_resolver(*target)
                    if isinstance(scene_identity, str) and scene_identity.strip():
                        targets.append((len(rows) - 1, scene_identity.strip(), target[1]))
            self._messages = tuple(rows)
        self._panel.set_validation_messages(self._messages, targets=tuple(targets))

    def dispose(self) -> None:
        if self._disposed:
            return
        self._panel.set_validation_messages(())
        self._messages = ()
        self._disposed = True


__all__ = ["ValidationProjection"]
