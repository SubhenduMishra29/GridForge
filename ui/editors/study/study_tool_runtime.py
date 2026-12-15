# ============================================================
# File: ui/editors/study/study_tool_runtime.py
# GridForge V2 — Study Tool Runtime
# Author: Subhendu Mishra
# ============================================================

"""Lightweight Study editor actions over Application-owned study boundaries."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from ui.tools.tool_definition import ToolDefinition


class StudyToolRuntime:
    """Route Study presentation actions without becoming a second study authority."""

    TOOL_DEFINITIONS = (
        ToolDefinition("run_study", "Run Study", "Run the selected Study Case through StudyCaseController.", icon_id=None, editor_types=("study",), capabilities=("study", "execute"), supported_modes=("select",), default_mode="select", category="study"),
        ToolDefinition("export", "Export", "Export the selected live/archive Study comparison through Application.", icon_id="export", editor_types=("study",), capabilities=("result", "export"), supported_modes=("select",), default_mode="select", category="results"),
    )

    def __init__(self, *, application: Any, study_case_controller: Any | None = None) -> None:
        if application is None:
            raise ValueError("application is required.")
        self._application = application
        self._study_case_controller = study_case_controller
        self._study_case_id_provider: Callable[[], object | None] | None = None
        self._active_tool_id = "run_study"

    @property
    def active_tool_id(self) -> str:
        return self._active_tool_id

    @property
    def definitions(self) -> tuple[ToolDefinition, ...]:
        return self.TOOL_DEFINITIONS

    def bind_study_case_controller(self, controller: Any) -> None:
        if (controller is None
                or not callable(getattr(controller, "run_study", None))
                or not callable(getattr(controller, "cancel_study", None))):
            raise TypeError("controller must expose run_study() and cancel_study().")
        self._study_case_controller = controller

    def bind_study_case_selection_provider(
        self, provider: Callable[[], object | None]
    ) -> None:
        if not callable(provider):
            raise TypeError("Study Case selection provider must be callable.")
        self._study_case_id_provider = provider

    def activate(self, tool_id: str) -> object:
        """Activate and dispatch a concrete Study workflow through its owning boundary."""
        normalized = str(tool_id).strip()
        if normalized not in {item.tool_id for item in self.TOOL_DEFINITIONS}:
            raise KeyError(f"Unknown or deferred Study tool: {tool_id!r}")
        self._active_tool_id = normalized

        if normalized == "run_study":
            if self._study_case_controller is None:
                raise RuntimeError("StudyCaseController is not bound.")
            if self._study_case_id_provider is None:
                raise RuntimeError("Study Case selection is not bound.")
            study_id = self._study_case_id_provider()
            if study_id is None:
                raise RuntimeError("Select a Study Case before running a study.")
            return self.run_selected(study_id)

        # Result inspection, archive comparison, plotting and filtering are
        # presented by the concrete Study Cases/results panels. Until each has
        # an implemented and composition-root-bound ToolShelf action, keep it
        # out of this runtime rather than dispatching through an absent view.
        # Export is dispatched by the composition root to the host's existing
        # atomic-file export workflow, not through a second runtime path.
        return normalized

    def run_selected(self, study_id: object) -> object:
        if self._study_case_controller is None:
            raise RuntimeError("StudyCaseController is not bound.")
        return self._study_case_controller.run_study(study_id)

    def export_selected_result(self) -> str:
        """Export the selected contingency Study Case through its controller."""
        if self._study_case_controller is None:
            raise RuntimeError("StudyCaseController is not bound.")
        if self._study_case_id_provider is None:
            raise RuntimeError("Study Case selection is not bound.")
        study_id = self._study_case_id_provider()
        if study_id is None:
            raise RuntimeError("Select a Study Case before exporting its result.")
        export = getattr(self._study_case_controller, "export_contingency_result", None)
        if not callable(export):
            raise RuntimeError("StudyCaseController does not expose contingency result export.")
        payload = export(study_id)
        if not isinstance(payload, str) or not payload:
            raise RuntimeError("The selected Contingency Study Result could not be exported.")
        return payload

    def export_selected_comparison(
        self, left_source: str, left_record_id: object,
        right_source: str, right_record_id: object,
    ) -> str:
        """Export selected live/archive runs through StudyCaseController/Application."""
        if self._study_case_controller is None:
            raise RuntimeError("StudyCaseController is not bound.")
        export = getattr(self._study_case_controller, "export_study_comparison", None)
        if not callable(export):
            raise RuntimeError("StudyCaseController does not expose unified comparison export.")
        return export(left_source, left_record_id, right_source, right_record_id)

    def active_tool(self) -> ToolDefinition:
        return next(item for item in self.TOOL_DEFINITIONS if item.tool_id == self._active_tool_id)


__all__ = ["StudyToolRuntime"]
