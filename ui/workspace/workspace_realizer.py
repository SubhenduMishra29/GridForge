# ============================================================
# File: ui/workspace/workspace_realizer.py
# GridForge V2 — Area/Editor/Region Realizer
# Author: Subhendu Mishra
# ============================================================

"""Canonical Workspace → Area → Editor → Region Qt realization boundary.

Dock/panel bindings remain only as an explicit compatibility surface for
legacy utility panels. They are never read from WorkspaceDefinition or
WorkspaceLayout and therefore cannot define workspace policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from ui.core.qt import QDockWidget, Qt

from .workspace_layout import WorkspaceLayout
from .engineering_context import EditorContext, EngineeringContext


class WorkspaceRealizationError(RuntimeError):
    """Raised when a canonical workspace cannot be realized."""


@dataclass(frozen=True, slots=True)
class DockBinding:
    """Legacy panel/dock binding isolated from canonical workspace state."""

    panel_id: str
    dock_widget: QDockWidget


class WorkspaceRealizer:
    """Realize canonical Areas and their Editors through the editor host."""

    def __init__(self, *, main_window=None, editor_host: Any | None = None, context_factory: Callable[[str, Any, Any, str], EditorContext] | None = None) -> None:
        if editor_host is None:
            raise ValueError("WorkspaceRealizer requires an EngineeringEditorHost.")
        self._main_window = main_window
        self._editor_host = editor_host
        self._bindings: dict[str, DockBinding] = {}
        self._realized_layout: WorkspaceLayout | None = None
        self._focused_area_id: str | None = None
        self._context_factory = context_factory
        self._realized_workspace_id: str | None = None

    @property
    def editor_host(self) -> Any:
        return self._editor_host

    @property
    def main_window(self):
        return self._main_window

    @property
    def bindings(self) -> Mapping[str, DockBinding]:
        """Return compatibility bindings; canonical workspace state never uses them."""
        return dict(self._bindings)

    @property
    def realized_layout(self) -> WorkspaceLayout | None:
        return self._realized_layout

    @property
    def realized_workspace_id(self) -> str | None:
        """Workspace identity of the currently realized layout."""
        return self._realized_workspace_id

    @property
    def focused_area_id(self) -> str | None:
        return self._focused_area_id

    # ------------------------------------------------------------------
    # Explicit legacy compatibility API
    # ------------------------------------------------------------------

    def register_dock(self, *, panel_id: str, dock_widget: QDockWidget, replace: bool = False) -> None:
        if not isinstance(panel_id, str) or not panel_id.strip():
            raise ValueError("panel_id must be a non-empty string.")
        if not isinstance(dock_widget, QDockWidget):
            raise TypeError("dock_widget must be a QDockWidget.")
        if panel_id in self._bindings and not replace:
            raise ValueError(f"Dock already registered for panel: {panel_id!r}")
        self._bindings[panel_id] = DockBinding(panel_id, dock_widget)

    def unregister_dock(self, panel_id: str) -> DockBinding | None:
        return self._bindings.pop(panel_id, None)

    def get_dock(self, panel_id: str) -> QDockWidget | None:
        binding = self._bindings.get(panel_id)
        return binding.dock_widget if binding is not None else None

    def detach_all_docks(self) -> tuple[DockBinding, ...]:
        detached = tuple(self._bindings.values())
        self._bindings.clear()
        return detached

    # ------------------------------------------------------------------
    # Canonical realization
    # ------------------------------------------------------------------

    def realize(self, layout: WorkspaceLayout, *, workspace_id: str | None = None) -> None:
        if not isinstance(layout, WorkspaceLayout):
            raise TypeError("layout must be a WorkspaceLayout.")
        if not layout.areas:
            raise WorkspaceRealizationError("Workspace layout contains no Areas.")
        if workspace_id is None or not isinstance(workspace_id, str) or not workspace_id.strip():
            raise WorkspaceRealizationError("Workspace realization requires a non-empty workspace_id.")

        previous = self._realized_layout
        previous_workspace_id = self._realized_workspace_id
        previous_focused_area_id = self._focused_area_id
        previous_maximized_area_id = getattr(self._editor_host, "maximized_area_id", None)
        try:
            self._realize_areas(layout, workspace_id=workspace_id)
        except BaseException:
            if previous is not None and previous_workspace_id is not None:
                try:
                    self._realize_areas(previous, workspace_id=previous_workspace_id)
                    if previous_focused_area_id is not None:
                        self.focus_area(previous_focused_area_id)
                    if previous_maximized_area_id is not None:
                        maximize = getattr(self._editor_host, "set_area_maximized", None)
                        if callable(maximize):
                            maximize(previous_maximized_area_id, True)
                except BaseException as restore_exc:
                    deactivate_error: BaseException | None = None
                    deactivate = getattr(self._editor_host, "deactivate", None)
                    if callable(deactivate):
                        try:
                            deactivate()
                        except BaseException as exc:
                            deactivate_error = exc
                    # The host no longer has a trustworthy realization. Never
                    # advertise the previous layout as active after its restore
                    # operation has failed.
                    self._realized_layout = None
                    self._realized_workspace_id = None
                    self._focused_area_id = None
                    message = (
                        "Workspace realization failed and previous editor state "
                        "could not be restored; realization metadata was cleared."
                    )
                    if deactivate_error is not None:
                        message += " Editor-host deactivation also failed."
                    error = WorkspaceRealizationError(message)
                    add_note = getattr(error, "add_note", None)
                    if callable(add_note):
                        if deactivate_error is not None:
                            add_note(f"Editor-host deactivation failed: {deactivate_error!r}")
                    raise error from restore_exc
            else:
                deactivate_error: BaseException | None = None
                deactivate = getattr(self._editor_host, "deactivate", None)
                if callable(deactivate):
                    try:
                        deactivate()
                    except BaseException as exc:
                        deactivate_error = exc
                self._realized_layout = None
                self._realized_workspace_id = None
                self._focused_area_id = None
                if deactivate_error is not None:
                    error = WorkspaceRealizationError(
                        "Workspace realization failed and editor-host deactivation also failed; "
                        "realization metadata was cleared."
                    )
                    raise error from deactivate_error
            raise

        self._realized_layout = layout
        self._realized_workspace_id = workspace_id

    def _realize_areas(self, layout: WorkspaceLayout, *, workspace_id: str | None = None) -> None:
        main_areas = [
            area for area in layout.areas
            if area.visible and area.metadata.get("role") == "main"
        ]
        if not main_areas:
            raise WorkspaceRealizationError("Workspace must declare a visible main Area.")

        for area in sorted(layout.areas, key=lambda item: item.order):
            if not area.visible:
                continue
            editor = area.editor
            editor_id = editor.editor_id
            if area.metadata.get("role") == "main":
                region_id = self._primary_visible_region_id(editor)
                if region_id is None:
                    raise WorkspaceRealizationError(f"Editor {editor_id!r} has no visible Region.")
                activate = getattr(self._editor_host, "activate", None)
                if not callable(activate):
                    raise WorkspaceRealizationError("Editor host does not expose activate().")
                context = (
                    self._context_factory(workspace_id or "", area, editor, region_id)
                    if self._context_factory is not None
                    else EditorContext(workspace=workspace_id, area=area, editor=editor, region=next(region for region in editor.regions if region.region_id == region_id), engineering=EngineeringContext(discipline=editor.editor_type))
                )
                activate(editor_id, area=area, region_id=region_id, context=context)
                self._focused_area_id = area.area_id

    @staticmethod
    def _primary_visible_region_id(editor: Any) -> str | None:
        """Choose the canonical canvas Region, falling back to the first visible Region."""
        return next(
            (region.region_id for region in editor.regions if region.visible and region.region_id == "canvas"),
            None,
        ) or next(
            (region.region_id for region in editor.regions if region.visible),
            None,
        )

    def focus_area(self, area_id: str) -> None:
        if self._realized_layout is None:
            raise RuntimeError("No workspace is realized.")
        area = self._realized_layout.get_area(area_id)
        if area is None:
            raise KeyError(f"Unknown Area: {area_id!r}")
        if not area.visible:
            raise RuntimeError(f"Area {area_id!r} is not visible.")
        activate = getattr(self._editor_host, "activate", None)
        if not callable(activate):
            raise WorkspaceRealizationError("Editor host does not expose activate().")
        region_id = self._primary_visible_region_id(area.editor)
        if region_id is None:
            raise WorkspaceRealizationError(f"Editor {area.editor.editor_id!r} has no visible Region.")
        context = (
            self._context_factory(self._realized_workspace_id or "", area, area.editor, region_id)
            if self._context_factory is not None
            else EditorContext(workspace=self._realized_workspace_id, area=area, editor=area.editor, region=next(region for region in area.editor.regions if region.region_id == region_id), engineering=EngineeringContext(discipline=area.editor.editor_type))
        )
        activate(area.editor.editor_id, area=area, region_id=region_id, context=context)
        self._focused_area_id = area.area_id

    def focus_region(self, area_id: str, region_id: str) -> None:
        if self._realized_layout is None:
            raise RuntimeError("No workspace is realized.")
        area = self._realized_layout.get_area(area_id)
        if area is None:
            raise KeyError(f"Unknown Area: {area_id!r}")
        region = next((item for item in area.editor.regions if item.region_id == region_id and item.visible), None)
        if region is None:
            raise KeyError(f"Unknown visible Region {region_id!r} in Area {area_id!r}")
        activate = getattr(self._editor_host, "activate", None)
        if not callable(activate):
            raise WorkspaceRealizationError("Editor host does not expose activate().")
        context = (
            self._context_factory(self._realized_workspace_id or "", area, area.editor, region_id)
            if self._context_factory is not None
            else EditorContext(workspace=self._realized_workspace_id, area=area, editor=area.editor, region=region, engineering=EngineeringContext(discipline=area.editor.editor_type))
        )
        activate(area.editor.editor_id, area=area, region_id=region_id, context=context)
        self._focused_area_id = area.area_id

    def maximize_area(self, area_id: str) -> None:
        self.focus_area(area_id)
        maximize = getattr(self._editor_host, "set_area_maximized", None)
        if callable(maximize):
            maximize(area_id, True)

    def restore_area(self) -> None:
        restore = getattr(self._editor_host, "set_area_maximized", None)
        if callable(restore):
            restore(self._focused_area_id, False)

    def clear_realization(self) -> None:
        deactivate = getattr(self._editor_host, "deactivate", None)
        try:
            if callable(deactivate):
                deactivate()
        finally:
            # Host teardown may fail after partially releasing its editor.
            # Do not keep advertising a realization whose state is unknown.
            self._realized_layout = None
            self._realized_workspace_id = None
            self._focused_area_id = None


__all__ = ["DockBinding", "WorkspaceRealizationError", "WorkspaceRealizer"]
