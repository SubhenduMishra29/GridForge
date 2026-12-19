# ============================================================
# File: ui/workspace/workspace_controller.py
# GridForge V2 — Presentation Workspace Controller
# Author: Subhendu Mishra
# ============================================================

"""Presentation-level orchestration for Workspace realization.

The controller coordinates WorkspaceManager and WorkspaceRealizer.
It does not own logical workspace state or Qt realization state.
"""

from __future__ import annotations

from .workspace_layout import WorkspaceLayout
from .workspace_manager import WorkspaceManager
from .workspace_realizer import WorkspaceRealizer
from .workspace_state import WorkspaceState


class WorkspaceController:
    """Coordinate logical Workspace state with UI realization."""

    def __init__(self, *, manager: WorkspaceManager, realizer: WorkspaceRealizer) -> None:
        if not isinstance(manager, WorkspaceManager):
            raise TypeError("manager must be a WorkspaceManager.")
        if not isinstance(realizer, WorkspaceRealizer):
            raise TypeError("realizer must be a WorkspaceRealizer.")
        self._manager = manager
        self._realizer = realizer
        self._closed = False

    @property
    def manager(self) -> WorkspaceManager:
        return self._manager

    @property
    def realizer(self) -> WorkspaceRealizer:
        return self._realizer

    @property
    def state(self) -> WorkspaceState | None:
        return self._manager.state

    @property
    def active_workspace_id(self) -> str | None:
        return self._manager.active_workspace_id

    @property
    def realized_layout(self) -> WorkspaceLayout | None:
        return self._realizer.realized_layout

    @property
    def realized_workspace_id(self) -> str | None:
        return self._realizer.realized_workspace_id

    @property
    def closed(self) -> bool:
        return self._closed

    def activate(self, workspace_id: str) -> WorkspaceState:
        self._ensure_open()
        candidate = self._manager.prepare_activate(workspace_id)
        return self._realize_and_commit(candidate)

    def activate_default(self) -> WorkspaceState:
        """Realize and activate the canonical project workspace."""
        self._ensure_open()
        candidate = self._manager.prepare_activate_default()
        return self._realize_and_commit(candidate)

    def apply_layout(self, layout: WorkspaceLayout) -> WorkspaceState:
        self._ensure_open()
        candidate = self._manager.prepare_layout(layout)
        return self._realize_and_commit(candidate)

    def reset(self) -> WorkspaceState:
        self._ensure_open()
        candidate = self._manager.prepare_reset_active()
        return self._realize_and_commit(candidate)

    def _realize_and_commit(self, candidate: WorkspaceState) -> WorkspaceState:
        """Publish manager state only after realization, rolling presentation back if commit fails."""
        previous_layout = self._realizer.realized_layout
        previous_workspace_id = self._realizer.realized_workspace_id
        previous_focused_area_id = self._realizer.focused_area_id
        previous_maximized_area_id = getattr(self._realizer.editor_host, "maximized_area_id", None)

        self._realizer.realize(candidate.layout, workspace_id=candidate.workspace_id)
        try:
            return self._manager.commit(candidate)
        except BaseException as commit_error:
            try:
                if previous_layout is None or previous_workspace_id is None:
                    self._realizer.clear_realization()
                else:
                    self._realizer.realize(previous_layout, workspace_id=previous_workspace_id)
                    if previous_focused_area_id is not None:
                        self._realizer.focus_area(previous_focused_area_id)
                    if previous_maximized_area_id is not None:
                        maximize = getattr(self._realizer.editor_host, "set_area_maximized", None)
                        if callable(maximize):
                            maximize(previous_maximized_area_id, True)
            except BaseException as rollback_error:
                try:
                    self._realizer.clear_realization()
                except BaseException as teardown_error:
                    add_note = getattr(commit_error, "add_note", None)
                    if callable(add_note):
                        add_note(f"Presentation cleanup after commit failure also failed: {teardown_error!r}")
                add_note = getattr(commit_error, "add_note", None)
                if callable(add_note):
                    add_note(f"Workspace presentation rollback failed: {rollback_error!r}")
            raise

    def deactivate(self) -> None:
        """Clear the active project workspace while keeping the controller reusable."""
        self._ensure_open()
        self._realizer.clear_realization()
        self._manager.clear_active()

    def close(self) -> None:
        """Release the realized workspace and detach composition bindings."""
        if self._closed:
            return
        failures: list[BaseException] = []
        try:
            self.deactivate()
        except BaseException as exc:
            failures.append(exc)
        finally:
            try:
                self._realizer.detach_all_docks()
            except BaseException as exc:
                failures.append(exc)
        self._closed = not failures
        if failures:
            raise ExceptionGroup("Workspace teardown failed.", failures)

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("WorkspaceController is closed.")


__all__ = ["WorkspaceController"]
