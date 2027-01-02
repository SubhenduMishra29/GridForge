"""Canonical Area → Editor → Region shell for physical Panel Design."""
from __future__ import annotations

from ui.core.qt import QLabel, QSplitter, QVBoxLayout, QWidget, Qt, Signal
from ui.editors.common.editor_host import EditorRegionFrame


class PanelDesignEditor(QWidget):
    """Presentation shell for the Application-backed physical Panel Design surface."""

    workspace_preferences_changed = Signal()
    region_visibility_changed = Signal(str, bool)
    editor_type = "panel_design"
    DEFAULT_REGION_ID = "canvas"

    def __init__(self, *, surface: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if not isinstance(surface, QWidget):
            raise TypeError("PanelDesignEditor surface must be a QWidget.")
        self._surface = surface
        self._context = None
        self._disposed = False
        self._regions: dict[str, EditorRegionFrame] = {}

        header = self._region("header", "Panel Design Header")
        header.set_widget(QLabel(
            "Physical enclosure layout · millimetres · exact Core equipment identity",
            self,
        ))
        explorer = self._region("explorer", "Panel Design Register")
        explorer.set_widget(QLabel(
            "Project-scoped immutable Panel Design revisions are listed in the main workspace.",
            self,
        ))
        canvas = self._region("canvas", "2D Panel Design")
        canvas.set_widget(surface)
        diagnostics = self._region("diagnostics", "Panel Design Diagnostics")
        diagnostics.set_widget(QLabel(
            "Geometry, equipment identity and lifecycle diagnostics are shown by the Panel Design workspace.",
            self,
        ))
        status = self._region("status", "Panel Design Status")
        status.set_widget(QLabel("Application-owned physical Panel Design", self))

        body = QSplitter(Qt.Orientation.Horizontal, self)
        body.addWidget(explorer)
        body.addWidget(canvas)
        body.setStretchFactor(0, 0)
        body.setStretchFactor(1, 1)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(header)
        root.addWidget(body, 1)
        root.addWidget(diagnostics)
        root.addWidget(status)
        self._splitters = {"body": body}
        self._workspace_preference_callbacks = []
        body.splitterMoved.connect(self._on_splitter_moved)

    def _region(self, region_id: str, title: str) -> EditorRegionFrame:
        frame = EditorRegionFrame(title, parent=self)
        frame.setObjectName(f"PanelDesignRegion_{region_id}")
        self._regions[region_id] = frame
        return frame

    @property
    def is_disposed(self) -> bool:
        return self._disposed

    def region_widget(self, region_id: str) -> QWidget | None:
        return self._regions.get(region_id)

    def apply_editor_definition(self, definition: object) -> None:
        preferred: dict[str, int] = {}
        for region in getattr(definition, "regions", ()) or ():
            region_id = getattr(region, "region_id", "")
            frame = self._regions.get(region_id)
            if frame is None:
                continue
            frame.setVisible(bool(getattr(region, "visible", True)))
            minimum = int(getattr(region, "minimum_size", 0) or 0)
            if region_id in {"explorer", "canvas"}:
                frame.setMinimumWidth(minimum)
            elif region_id in {"header", "diagnostics", "status"}:
                frame.setMinimumHeight(minimum)
            value = getattr(region, "preferred_size", None)
            if value is not None:
                preferred[region_id] = int(value)
        body = self._splitters["body"]
        if body.width() > 0:
            explorer_width = preferred.get("explorer", 220)
            body.setSizes([explorer_width, max(1, body.width() - explorer_width)])

    def workspace_region_visibility(self) -> dict[str, bool]:
        return {key: not value.isHidden() for key, value in self._regions.items()}

    def workspace_splitter_sizes(self) -> dict[str, tuple[int, ...]]:
        return {
            key: tuple(int(value) for value in splitter.sizes())
            for key, splitter in self._splitters.items()
            if sum(int(value) for value in splitter.sizes()) > 0
        }

    def apply_workspace_preferences(self, *, region_visibility: object = None, splitter_sizes: object = None) -> None:
        if region_visibility is not None and not isinstance(region_visibility, dict):
            raise TypeError("region_visibility must be a mapping.")
        if splitter_sizes is not None and not isinstance(splitter_sizes, dict):
            raise TypeError("splitter_sizes must be a mapping.")
        for region_id, visible in (region_visibility or {}).items():
            if type(visible) is not bool or region_id not in self._regions:
                raise ValueError(f"Invalid Panel Design region preference: {region_id!r}.")
            if region_id in {"header", "canvas", "status"} and not visible:
                raise ValueError(f"Structural Panel Design region {region_id!r} cannot be hidden.")
            self._regions[region_id].setVisible(visible)
        for splitter_id, values in (splitter_sizes or {}).items():
            splitter = self._splitters.get(splitter_id)
            if splitter is None or not isinstance(values, (tuple, list)) or len(values) != splitter.count():
                raise ValueError(f"Invalid Panel Design splitter preference: {splitter_id!r}.")
            if any(type(value) is not int or value < 0 for value in values) or sum(values) <= 0:
                raise ValueError("Panel Design splitter dimensions must be non-negative with positive extent.")
            splitter.setSizes(list(values))

    def reset_workspace_preferences(self, definition: object) -> None:
        self.apply_editor_definition(definition)

    def set_editor_context(self, context: object | None) -> None:
        self._context = context
        refresh = getattr(self._surface, "refresh", None)
        if callable(refresh):
            refresh()

    def bind_diagnostics_widget(self, widget: QWidget) -> None:
        if not isinstance(widget, QWidget):
            raise TypeError("diagnostics widget must be a QWidget.")
        self._regions["diagnostics"].set_widget(widget)

    def _on_splitter_moved(self, *_args: object) -> None:
        if not self._disposed:
            self.workspace_preferences_changed.emit()

    def deactivate_workspace(self) -> None:
        return None

    def dispose_editor(self) -> None:
        if self._disposed:
            return
        dispose = getattr(self._surface, "dispose", None)
        if callable(dispose):
            dispose()
        self._context = None
        self._disposed = True


__all__ = ["PanelDesignEditor"]
