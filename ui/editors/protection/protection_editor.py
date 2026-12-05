# ============================================================
# File: ui/editors/protection/protection_editor.py
# GridForge V2 — Protection Editor
# Author: Subhendu Mishra
# ============================================================
"""Canonical Protection Area editor composed from explicit Regions."""

from __future__ import annotations
import logging
from ui.core.qt import QLabel, QHBoxLayout, QSplitter, QVBoxLayout, QWidget, Qt, Signal
from ui.editors.common.editor_host import EditorRegionFrame
from ui.editors.common.tool_shelf import ToolShelf, ToolSettingsPanel
from ui.tools.tool_definition import contextual_tool_definitions
from ui.editors.common.unavailable_region import UnavailableRegionWidget


class ProtectionEditor(QWidget):
    editor_type = "protection"
    DEFAULT_REGION_ID = "canvas"
    region_recovery_requested = Signal(str)

    def __init__(
        self,
        *,
        surface: QWidget,
        explorer: QWidget | None = None,
        tool_shelf: QWidget | None = None,
        inspector: QWidget | None = None,
        tool_settings: QWidget | None = None,
        diagnostics: QWidget | None = None,
        status: QWidget | None = None,
        overlay: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if not isinstance(surface, QWidget):
            raise TypeError("ProtectionEditor requires a functional Protection scheme canvas surface.")
        missing = tuple(name for name, widget in (("explorer", explorer), ("inspector", inspector), ("diagnostics", diagnostics), ("status", status)) if widget is None)
        self._composition_diagnostics = tuple(f"Required Protection region '{name}' provider was not composed." for name in missing)
        header = EditorRegionFrame("Protection Header", parent=self); header.set_widget(QLabel("Protection Editor", header))
        canvas = EditorRegionFrame("Canvas", parent=self); canvas.set_widget(surface)
        shelf = EditorRegionFrame("Tool Shelf", parent=self)
        shelf_widget = tool_shelf or ToolShelf(definitions=contextual_tool_definitions(("select", "connect_measurement", "inspect", "fit", "diagnostics"), editor_type="protection"), editor_type="protection", parent=self)
        shelf.set_widget(shelf_widget)
        tool_settings_widget = tool_settings or ToolSettingsPanel(parent=self)
        settings = EditorRegionFrame("Tool Settings", parent=self); settings.set_widget(tool_settings_widget); settings.setVisible(False)
        explorer_region = EditorRegionFrame("Explorer", parent=self); explorer_region.set_widget(explorer or UnavailableRegionWidget("explorer", "Protection Explorer", "The relay/device navigator provider was not composed.", parent=self))
        inspector_region = EditorRegionFrame("Inspector", parent=self); inspector_region.set_widget(inspector or UnavailableRegionWidget("inspector", "Protection Inspector", "The contextual relay/device inspector provider was not composed.", parent=self))

        left = QSplitter(Qt.Orientation.Vertical, self)
        left.addWidget(explorer_region)
        left.addWidget(shelf)
        left.setStretchFactor(0, 1)
        left.setStretchFactor(1, 2)

        center = QSplitter(Qt.Orientation.Vertical, self)
        center.addWidget(settings)
        center.addWidget(canvas)
        center.setStretchFactor(0, 0)
        center.setStretchFactor(1, 1)

        sidebar = QSplitter(Qt.Orientation.Vertical, self)
        sidebar.addWidget(inspector_region)
        overlay_region = None
        if overlay is not None:
            overlay_region = EditorRegionFrame("Overlay", parent=self)
            overlay_region.set_widget(overlay)
            sidebar.addWidget(overlay_region)
            sidebar.setStretchFactor(0, 3)
            sidebar.setStretchFactor(1, 1)

        body = QSplitter(Qt.Orientation.Horizontal, self)
        body.addWidget(left)
        body.addWidget(center)
        body.addWidget(sidebar)
        body.setStretchFactor(0, 0)
        body.setStretchFactor(1, 1)
        body.setStretchFactor(2, 0)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(header)
        root.addWidget(body, 1)

        bottom = QSplitter(Qt.Orientation.Vertical, self)
        diagnostics_region = EditorRegionFrame("Diagnostics", parent=self)
        diagnostics_region.set_widget(diagnostics or UnavailableRegionWidget("diagnostics", "Protection Diagnostics", "The workspace diagnostics provider was not composed.", parent=self))
        diagnostics_region.setVisible(True)
        bottom.addWidget(diagnostics_region)
        status_region = EditorRegionFrame("Status", parent=self)
        status_region.set_widget(status or UnavailableRegionWidget("status", "Protection Status", "The workspace status provider was not composed.", parent=self))
        status_region.setVisible(True)
        bottom.addWidget(status_region)
        bottom.setStretchFactor(0, 1)
        bottom.setStretchFactor(1, 0)
        root.addWidget(bottom, 0)

        self.setObjectName("ProtectionEditor")
        self._region_widgets = {"header": header, "explorer": explorer_region, "tool_shelf": shelf, "tool_settings": settings, "canvas": canvas, "sidebar": inspector_region, "overlay": overlay_region, "diagnostics": diagnostics_region, "status": status_region}

        for region_id, frame in self._region_widgets.items():
            contained = getattr(frame, "contained_widget", None)
            if isinstance(contained, UnavailableRegionWidget):
                contained.recovery_requested.connect(self.region_recovery_requested.emit)
        for diagnostic in self._composition_diagnostics:
            logging.getLogger(__name__).warning("WORKSPACE_COMPOSITION_INCOMPLETE: %s", diagnostic)
        resolved_tool_shelf = shelf.contained_widget
        if not isinstance(resolved_tool_shelf, ToolShelf):
            raise TypeError("tool_shelf region must contain a ToolShelf instance.")
        self._tool_shelf = resolved_tool_shelf
        self._tool_settings = tool_settings_widget
        self._editor_context = None
        self._region_splitters = {"body": body, "left": left, "center": center, "sidebar": sidebar, "bottom": bottom}
        self.reconcile_composition()

    def reconcile_composition(self) -> tuple[str, ...]:
        """Recompute required-region readiness after composition-root injection."""
        required = ("canvas", "explorer", "sidebar", "diagnostics", "status")
        missing = []
        for region_id in required:
            frame = self._region_widgets.get(region_id)
            widget = getattr(frame, "contained_widget", None) if frame is not None else None
            if widget is None or isinstance(widget, UnavailableRegionWidget):
                missing.append(
                    f"Required {self.editor_type.upper()} region '{region_id}' has no functional provider."
                )
        self._composition_diagnostics = tuple(missing)
        for diagnostic in self._composition_diagnostics:
            logging.getLogger(__name__).warning(
                "WORKSPACE_COMPOSITION_INCOMPLETE: %s", diagnostic
            )
        return self._composition_diagnostics

    @property
    def composition_diagnostics(self) -> tuple[str, ...]:
        return self._composition_diagnostics

    @property
    def composition_ready(self) -> bool:
        return not self._composition_diagnostics

    def region_widget(self, region_id: str) -> QWidget | None:
        return self._region_widgets.get(region_id)

    def apply_editor_definition(self, definition: object) -> None:
        """Apply canonical RegionDefinition minimum/preferred sizing hints."""
        preferred: dict[str, int] = {}
        for region in getattr(definition, "regions", ()) or ():
            region_id = getattr(region, "region_id", "")
            frame = self._region_widgets.get(region_id)
            minimum = int(getattr(region, "minimum_size", 0) or 0)
            if frame is not None:
                if region_id in {"tool_shelf", "sidebar"}:
                    frame.setMinimumWidth(minimum)
                elif region_id in {"header", "tool_settings", "diagnostics", "status"}:
                    frame.setMinimumHeight(minimum)
            value = getattr(region, "preferred_size", None)
            if value is not None:
                preferred[region_id] = int(value)

        body = self._region_splitters["body"]
        shelf = preferred.get("tool_shelf")
        sidebar = preferred.get("sidebar")
        if body.width() > 0 and shelf is not None and sidebar is not None:
            center_size = max(1, body.width() - shelf - sidebar)
            body.setSizes([shelf, center_size, sidebar])

        left = self._region_splitters["left"]
        shelf_height = preferred.get("tool_shelf")
        if left.height() > 0 and shelf_height is not None:
            left.setSizes([max(1, left.height() - shelf_height), shelf_height])

        center = self._region_splitters["center"]
        settings_height = preferred.get("tool_settings")
        if center.height() > 0 and settings_height is not None:
            center.setSizes([settings_height, max(1, center.height() - settings_height)])

        bottom = self._region_splitters["bottom"]
        diagnostics_height = preferred.get("diagnostics")
        status_height = preferred.get("status")
        if bottom.height() > 0 and diagnostics_height is not None and status_height is not None:
            bottom.setSizes([diagnostics_height, status_height])

    def set_editor_context(self, context: object | None) -> None:
        self._editor_context = context
        self._tool_shelf.refresh_runtime_state()
        settings = getattr(self._tool_settings, "set_context", None)
        if callable(settings): settings(context)
        tool_settings = getattr(context, "tool_settings", None) if context is not None else None
        has_tool_settings = bool(tool_settings is not None and getattr(tool_settings, "values", {}))
        self._region_widgets["tool_settings"].setVisible(has_tool_settings)
        self._tool_shelf.set_active_tool(getattr(context, "active_tool", None) if context is not None else None)


__all__ = ["ProtectionEditor"]
