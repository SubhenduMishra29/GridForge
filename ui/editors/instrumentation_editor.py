# ============================================================
# File: ui/editors/instrumentation_editor.py
# GridForge V2 — Instrumentation Editor
# ============================================================

"""Canonical Area → Editor → Region realization for Instrumentation."""

from __future__ import annotations

from ui.core.qt import QLabel, QHBoxLayout, QSplitter, QVBoxLayout, QWidget, Qt
from ui.editors.common.editor_host import EditorRegionFrame


class InstrumentationEditor(QWidget):
    """Read-only editor shell for the Application-owned instrumentation projection."""

    editor_type = "instrumentation"
    DEFAULT_REGION_ID = "canvas"

    def __init__(self, *, surface: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if not isinstance(surface, QWidget):
            raise TypeError("InstrumentationEditor surface must be a QWidget.")
        self._surface = surface
        self._context = None
        self._regions: dict[str, EditorRegionFrame] = {}

        header = self._region("header", "Instrumentation")
        header.set_widget(QLabel("Physical temperature sensors and Core terminal identities", self))

        explorer = self._region("explorer", "Equipment Explorer")
        explorer.set_widget(QLabel(
            "RTD and Thermocouple inventory is projected from the active Core Network.",
            self,
        ))
        shelf = self._region("tool_shelf", "Tools")
        shelf.set_widget(QLabel("Read-only projection", self))
        settings = self._region("tool_settings", "Tool Settings")
        settings.set_widget(QLabel("No placement or wiring mutation tools are active in this projection.", self))
        canvas = self._region("canvas", "Instrumentation Equipment")
        canvas.set_widget(surface)
        sidebar = self._region("sidebar", "Terminal Identity")
        sidebar.set_widget(QLabel(
            "Terminal roles and identities are sourced from existing Core Terminal objects. "
            "Physical wiring remains owned by InstrumentationWiringService.",
            self,
        ))
        overlay = self._region("overlay", "Overlay")
        overlay.set_widget(QLabel("No overlay", self))
        diagnostics = self._region("diagnostics", "Diagnostics")
        diagnostics.set_widget(QLabel("Diagnostics are provided by the shared Messages workspace.", self))
        status = self._region("status", "Status")
        status.set_widget(QLabel("Application read-only projection", self))

        left = QSplitter(Qt.Orientation.Vertical, self)
        left.addWidget(explorer)
        left.addWidget(shelf)
        left.setStretchFactor(0, 1)
        left.setStretchFactor(1, 1)

        center = QSplitter(Qt.Orientation.Vertical, self)
        center.addWidget(settings)
        center.addWidget(canvas)
        center.setStretchFactor(1, 1)

        right = QSplitter(Qt.Orientation.Vertical, self)
        right.addWidget(sidebar)
        right.addWidget(overlay)
        right.setStretchFactor(0, 1)

        body = QSplitter(Qt.Orientation.Horizontal, self)
        body.addWidget(left)
        body.addWidget(center)
        body.addWidget(right)
        body.setStretchFactor(1, 1)

        bottom = QSplitter(Qt.Orientation.Vertical, self)
        bottom.addWidget(diagnostics)
        bottom.addWidget(status)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(header)
        layout.addWidget(body, 1)
        layout.addWidget(bottom)

    def _region(self, region_id: str, title: str) -> EditorRegionFrame:
        frame = EditorRegionFrame(title, parent=self)
        frame.setObjectName(f"InstrumentationRegion_{region_id}")
        self._regions[region_id] = frame
        return frame

    def region_widget(self, region_id: str) -> QWidget | None:
        return self._regions.get(region_id)

    def apply_editor_definition(self, definition: object) -> None:
        for region in getattr(definition, "regions", ()) or ():
            frame = self._regions.get(getattr(region, "region_id", ""))
            if frame is not None:
                frame.setVisible(bool(getattr(region, "visible", True)))

    def set_editor_context(self, context: object | None) -> None:
        self._context = context
        refresh = getattr(self._surface, "refresh", None)
        if callable(refresh):
            refresh()

    def deactivate_workspace(self) -> None:
        """No transient editor mutation exists to commit or cancel."""

    def dispose_editor(self) -> None:
        dispose = getattr(self._surface, "dispose", None)
        if callable(dispose):
            dispose()


__all__ = ["InstrumentationEditor"]
