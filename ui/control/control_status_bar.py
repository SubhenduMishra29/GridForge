"""Control workspace diagnostic/status presentation."""

from __future__ import annotations

from ui.core.qt import QLabel, QHBoxLayout, QWidget


class ControlStatusBar(QWidget):
    def __init__(self, *, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._label = QLabel("Control: Ready", self)
        self._label.setObjectName("ControlOperationStatus")
        self._label.setAccessibleName("Control operation status")
        self._label.setAccessibleDescription("Persistent status for Control execution, validation and operator actions.")
        self._label.setProperty("role", "status")
        self._zoom_label = QLabel("Canvas zoom: 100%", self)
        self._zoom_label.setObjectName("ControlCanvasZoom")
        self._zoom_label.setAccessibleName("Control canvas zoom")
        self._zoom_label.setAccessibleDescription("Current Control canvas zoom percentage.")
        self._project_state = QLabel("Project: Clean", self)
        self._project_state.setObjectName("ControlProjectDirtyState")
        self._project_state.setAccessibleName("Control project save state")
        self._project_state.setAccessibleDescription("Reports whether the active project has unsaved engineering changes.")
        layout = QHBoxLayout(self)
        layout.addWidget(self._label)
        layout.addStretch(1)
        layout.addWidget(self._zoom_label)
        layout.addWidget(self._project_state)

    def set_status(self, text: str) -> None:
        self._label.setText(str(text))
        self._label.setToolTip("")

    def set_failure(self, summary: str, error: BaseException) -> None:
        """Show a concise Control failure and retain technical detail separately."""
        self._label.setText(str(summary))
        self._label.setToolTip(f"{type(error).__name__}: {error}")

    def set_zoom_level(self, level: float) -> None:
        """Project the canonical NavigationController scale as a percentage."""
        self._zoom_label.setText(f"Canvas zoom: {int(round(float(level) * 100.0))}%")

    def set_project_dirty(self, dirty: bool, *, active: bool = True) -> None:
        """Display canonical Application dirty state without inferring persistence."""
        if not active:
            self._project_state.setText("Project: No active project")
        else:
            self._project_state.setText("Project: Modified" if dirty else "Project: Saved")


__all__ = ["ControlStatusBar"]
