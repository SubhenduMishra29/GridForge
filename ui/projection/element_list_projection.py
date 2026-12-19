# ============================================================
# GridForge V2 — Element List Projection
# ============================================================
# Author: Subhendu Mishra
# ============================================================

from __future__ import annotations

from typing import Any

from core.application.events import (
    ElementCreated,
    ElementRemoved,
    ElementUpdated,
    NetworkChanged,
    ProjectClosed,
    ProjectLoaded,
    TopologyChanged,
)


class ElementListProjection:
    """Project the Application network read model into the Element List panel."""

    event_types = (
        ElementCreated,
        ElementUpdated,
        ElementRemoved,
        NetworkChanged,
        TopologyChanged,
        ProjectLoaded,
        ProjectClosed,
    )

    def __init__(self, *, application: Any, panel: Any) -> None:
        if application is None or not callable(getattr(application, "read_network", None)):
            raise TypeError("application must provide read_network().")
        if panel is None or not callable(getattr(panel, "set_rows", None)):
            raise TypeError("panel must provide set_rows().")
        self._application = application
        self._panel = panel
        self._disposed = False
        self._rows: tuple[dict[str, str], ...] = ()

    @property
    def rows(self) -> tuple[dict[str, str], ...]:
        return self._rows

    def _active_project_scope(self) -> tuple[str, int] | None:
        """Capture the active project identity before projecting live inventory."""
        try:
            lifecycle = self._application.project_lifecycle
            context = lifecycle.context
            generation = lifecycle.activation_generation
            if (
                lifecycle.state != "ACTIVE"
                or not lifecycle.has_project
                or context is None
                or isinstance(generation, bool)
                or not isinstance(generation, int)
                or generation < 1
            ):
                return None
            return str(context.project_id), generation
        except (AttributeError, RuntimeError, TypeError, ValueError):
            return None

    def refresh(self, event: Any) -> None:
        if self._disposed:
            return
        project_scope = self._active_project_scope()
        payload = getattr(event, "payload", {})
        if hasattr(payload, "get") and project_scope is not None:
            event_project_id = payload.get("project_id")
            event_generation = payload.get("activation_generation")
            if event_project_id is not None and str(event_project_id) != project_scope[0]:
                return
            if event_generation is not None:
                if isinstance(event_generation, bool):
                    return
                try:
                    if int(event_generation) != project_scope[1]:
                        return
                except (TypeError, ValueError):
                    return

        # A delayed close event must not clear the inventory of a newly
        # activated project. Conversely, no live inventory survives a close.
        if isinstance(event, ProjectClosed):
            if project_scope is not None:
                return
            self._rows = ()
            self._panel.set_rows(self._rows)
            return
        if project_scope is None:
            self._rows = ()
            self._panel.set_rows(self._rows)
            return

        network = self._application.read_network()
        rows = tuple(self._row(element) for element in getattr(network, "elements", ()))
        if self._disposed or self._active_project_scope() != project_scope:
            return
        self._rows = rows
        self._panel.set_rows(self._rows)

    @staticmethod
    def _row(element: Any) -> dict[str, str]:
        labels = getattr(element, "labels", {})
        name = labels.get("name") if hasattr(labels, "get") else None
        if name is None or not str(name).strip():
            name = labels.get("type") if hasattr(labels, "get") else None
        if name is None or not str(name).strip():
            name = getattr(element, "element_type", "element")
        attributes = getattr(element, "attributes", {})
        nominal_voltage = None
        status = None
        in_service = None
        if hasattr(attributes, "get"):
            nominal_voltage = attributes.get("nominal_voltage", attributes.get("nominalVoltage"))
            status = attributes.get("status")
            in_service = attributes.get("in_service")
        if nominal_voltage is None and hasattr(labels, "get"):
            nominal_voltage = labels.get("nominal_voltage", labels.get("nominalVoltage"))
        if status is None and hasattr(labels, "get"):
            status = labels.get("status")
        if status is None and in_service is not None:
            status = "In Service" if bool(in_service) else "Out of Service"
        return {
            "id": str(element.object_id),
            "type": str(element.element_type),
            "name": str(name),
            "nominal_voltage": "" if nominal_voltage is None else str(nominal_voltage),
            "status": "Unknown" if status is None else str(status),
        }

    def dispose(self) -> None:
        if self._disposed:
            return
        self._panel.set_rows(())
        self._rows = ()
        self._disposed = True


__all__ = ["ElementListProjection"]
