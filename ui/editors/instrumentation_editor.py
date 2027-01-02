# ============================================================
# File: ui/editors/instrumentation_editor.py
# GridForge V2 — Instrumentation Editor
# ============================================================

"""Canonical Area → Editor → Region realization for Instrumentation."""

from __future__ import annotations

from ui.core.qt import QLabel, QSplitter, QVBoxLayout, QWidget, Qt, Signal
from ui.editors.common.editor_host import EditorRegionFrame


class InstrumentationEditor(QWidget):
    """Read-only editor shell for the Application-owned instrumentation projection."""

    workspace_preferences_changed = Signal()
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
        header.set_widget(QLabel("Physical temperature sensors, acquisition evidence and commissioning", self))

        explorer = self._region("explorer", "Equipment Explorer")
        explorer.set_widget(QLabel(
            "RTD and Thermocouple inventory is projected from the active Core Network.",
            self,
        ))
        shelf = self._region("tool_shelf", "Tools")
        shelf.set_widget(QLabel("Application-authorized commissioning actions", self))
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
        status.set_widget(QLabel("Application-owned inventory and commissioning", self))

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
        self._splitters = {
            "body": body,
            "left": left,
            "center": center,
            "right": right,
            "bottom": bottom,
        }
        self._workspace_preference_callbacks: list[tuple[object, object]] = []
        self._dispose_requested = False
        self._disposed = False
        for splitter in self._splitters.values():
            callback = self._on_workspace_splitter_moved
            splitter.splitterMoved.connect(callback)
            self._workspace_preference_callbacks.append((splitter.splitterMoved, callback))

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

    def workspace_region_visibility(self) -> dict[str, bool]:
        """Capture persisted visibility for every realized Instrumentation Region."""
        return {region_id: not frame.isHidden() for region_id, frame in self._regions.items()}

    def workspace_splitter_sizes(self) -> dict[str, tuple[int, ...]]:
        """Capture independent splitter proportions for this editor."""
        captured: dict[str, tuple[int, ...]] = {}
        for splitter_id, splitter in self._splitters.items():
            sizes = tuple(int(value) for value in splitter.sizes())
            if sum(sizes) > 0:
                captured[splitter_id] = sizes
        return captured

    def apply_workspace_preferences(
        self,
        *,
        region_visibility: object = None,
        splitter_sizes: object = None,
    ) -> None:
        """Apply persisted region visibility and splitter proportions."""
        if region_visibility is not None and not isinstance(region_visibility, dict):
            raise TypeError("region_visibility must be a mapping.")
        if splitter_sizes is not None and not isinstance(splitter_sizes, dict):
            raise TypeError("splitter_sizes must be a mapping.")
        for region_id, visible in (region_visibility or {}).items():
            if type(visible) is not bool:
                raise TypeError(f"Visibility for {region_id!r} must be bool.")
            frame = self._regions.get(region_id)
            if frame is None:
                raise ValueError(f"Instrumentation region {region_id!r} is not realized.")
            if region_id in {"header", "canvas", "status"} and not visible:
                raise ValueError(f"Structural region {region_id!r} cannot be hidden.")
            frame.setVisible(visible)
        for splitter_id, supplied_sizes in (splitter_sizes or {}).items():
            splitter = self._splitters.get(splitter_id)
            if splitter is None:
                raise ValueError(f"Unsupported Instrumentation splitter {splitter_id!r}.")
            if not isinstance(supplied_sizes, (tuple, list)):
                raise TypeError(f"Splitter {splitter_id!r} sizes must be a sequence.")
            sizes = list(supplied_sizes)
            if len(sizes) != splitter.count():
                raise ValueError(f"Splitter {splitter_id!r} child count is incompatible.")
            if any(type(value) is not int or value < 0 or value > 20000 for value in sizes):
                raise ValueError(f"Splitter {splitter_id!r} contains invalid dimensions.")
            if sum(sizes) <= 0:
                raise ValueError(f"Splitter {splitter_id!r} dimensions have no positive extent.")
            splitter.setSizes(sizes)

    def set_editor_context(self, context: object | None) -> None:
        self._context = context
        refresh = getattr(self._surface, "refresh", None)
        if callable(refresh):
            refresh()

    def deactivate_workspace(self) -> None:
        """No transient editor mutation exists to commit or cancel."""

    @property
    def is_disposed(self) -> bool:
        return self._disposed

    def _on_workspace_splitter_moved(self, *_args: object) -> None:
        if not self._dispose_requested:
            self.workspace_preferences_changed.emit()

    def _disconnect_workspace_preference_callbacks(self) -> None:
        remaining: list[tuple[object, object]] = []
        failures: list[BaseException] = []
        for signal, callback in reversed(self._workspace_preference_callbacks):
            try:
                signal.disconnect(callback)
            except (RuntimeError, TypeError):
                # Qt may already have removed the exact connection during QObject teardown.
                pass
            except BaseException as exc:
                failures.append(exc)
                remaining.append((signal, callback))
        self._workspace_preference_callbacks = list(reversed(remaining))
        if failures:
            raise BaseExceptionGroup(
                "Instrumentation editor callback teardown remains incomplete.",
                failures,
            )

    def dispose_editor(self) -> None:
        """Disconnect exact editor-owned callbacks before disposing the borrowed surface."""
        if self._disposed:
            return
        self._dispose_requested = True
        self._disconnect_workspace_preference_callbacks()
        dispose = getattr(self._surface, "dispose", None)
        if callable(dispose):
            dispose()
        self._disposed = True


__all__ = ["InstrumentationEditor"]
