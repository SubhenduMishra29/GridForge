# ============================================================
# GridForge V2 — Project Hierarchy Projection
# ============================================================
# Author: Subhendu Mishra
# ============================================================

from __future__ import annotations

from core.application.events import ProjectClosed, ProjectLoaded


class ProjectHierarchyProjection:
    """Project Application workspace state into the Project Explorer panel."""

    event_types = (ProjectLoaded, ProjectClosed)

    def __init__(self, *, adapter, panel, application=None) -> None:
        if adapter is None or not callable(getattr(adapter, "subscribe", None)):
            raise TypeError("adapter must provide subscribe().")
        if not callable(getattr(adapter, "unsubscribe", None)):
            raise TypeError("adapter must provide unsubscribe().")
        if panel is None or not callable(getattr(panel, "set_hierarchy", None)):
            raise TypeError("panel must provide set_hierarchy().")
        self._adapter = adapter
        self._panel = panel
        self._application = application
        self._disposed = False
        adapter.subscribe(self._on_workspace_changed)
        self.refresh_from_state()

    def _active_project_scope(self):
        """Return the active Application project identity and activation generation."""
        if self._application is None:
            return None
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

    def _clear_if_unscoped(self) -> None:
        if self._active_project_scope() is None:
            self._panel.clear_hierarchy()

    def refresh(self, event) -> None:
        if self._disposed:
            return
        scope = self._active_project_scope()
        payload = getattr(event, "payload", {})
        if scope is not None and hasattr(payload, "get"):
            event_project_id = payload.get("project_id")
            event_generation = payload.get("activation_generation")
            if event_project_id is not None and str(event_project_id) != scope[0]:
                return
            if event_generation is not None:
                if isinstance(event_generation, bool):
                    return
                try:
                    if int(event_generation) != scope[1]:
                        return
                except (TypeError, ValueError):
                    return
        if isinstance(event, ProjectClosed):
            if scope is not None:
                return
            self._panel.clear_hierarchy()
            return
        self.refresh_from_state()

    def refresh_from_state(self) -> None:
        if self._disposed:
            return
        scope = self._active_project_scope()
        state = self._adapter.state
        if scope is not None and str(getattr(getattr(state, "project", None), "project_id", "")) != scope[0]:
            return
        if self._application is not None and scope is None:
            self._panel.clear_hierarchy()
            return
        hierarchy = self._hierarchy(state, expected_scope=scope)
        if self._disposed:
            return
        if self._application is not None and self._active_project_scope() != scope:
            return
        self._panel.set_hierarchy(hierarchy)

    def _on_workspace_changed(self, change) -> None:
        if self._disposed:
            return
        # Workspace notifications are snapshots. Ignore an older notification
        # if a newer transition has already become authoritative.
        if getattr(change, "state", None) is not self._adapter.state:
            return
        scope = self._active_project_scope()
        if self._application is not None:
            if scope is None:
                self._panel.clear_hierarchy()
                return
            if str(getattr(getattr(change.state, "project", None), "project_id", "")) != scope[0]:
                return
        hierarchy = self._hierarchy(change.state, expected_scope=scope)
        if self._disposed or getattr(change, "state", None) is not self._adapter.state:
            return
        if self._application is not None and self._active_project_scope() != scope:
            return
        self._panel.set_hierarchy(hierarchy)

    def _hierarchy(self, state, *, expected_scope=None):
        project = getattr(state, "project", None)
        document = getattr(state, "document", None)
        if project is None:
            return None
        # Never combine a stale workspace snapshot with the live network from
        # a different Application project.
        lifecycle = getattr(self._application, "project_lifecycle", None)
        context = getattr(lifecycle, "context", None)
        if lifecycle is not None:
            if (
                expected_scope is None
                or context is None
                or str(getattr(context, "project_id", "")) != str(project.project_id)
                or str(getattr(project, "project_id", "")) != expected_scope[0]
                or self._active_project_scope() != expected_scope
            ):
                return None
        documents = () if document is None else ({
            "id": str(document.document_id),
            "name": str(document.name),
            "type": str(document.document_type),
        },)
        network_elements = ()
        if self._application is not None and callable(getattr(self._application, "read_network", None)):
            try:
                network = self._application.read_network()
                network_elements = tuple({
                    "id": str(element.object_id),
                    "name": str(element.labels.get("name") or element.object_id),
                    "type": str(element.element_type),
                } for element in network.elements)
            except RuntimeError:
                network_elements = ()
        if lifecycle is not None and self._active_project_scope() != expected_scope:
            return None
        return {
            "project": {
                "id": str(project.project_id),
                "name": str(project.name),
                "documents": documents,
            },
            "workspace_id": state.workspace_id,
            "view_id": state.view_id,
            "network_elements": network_elements,
        }

    def dispose(self) -> None:
        if self._disposed:
            return
        self._adapter.unsubscribe(self._on_workspace_changed)
        unbind_selection = getattr(self._panel, "unbind_selection_manager", None)
        if callable(unbind_selection):
            unbind_selection()
        self._panel.clear_hierarchy()
        self._disposed = True


__all__ = ["ProjectHierarchyProjection"]
