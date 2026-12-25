"""FBD canvas and variable inventory projection inside the Control workspace."""

from __future__ import annotations

from typing import Any

from ui.core.qt import (
    QComboBox, QGraphicsView, QHBoxLayout, QLabel, QSplitter,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Qt,
)
from .fbd_canvas import FBDCanvas


class FBDWorkspaceView(QWidget):
    """Page selector, FBD drawing projection and typed Variables pane."""

    def __init__(self, *, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FBDWorkspaceView")
        self._read_model = None
        self._pages: tuple[Any, ...] = ()
        self._page_selector = QComboBox(self)
        self._page_selector.setObjectName("FBDPageSelector")
        self._canvas = FBDCanvas()
        self._view = QGraphicsView(self._canvas, self)
        self._view.setObjectName("FBDCanvasView")
        self._view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self._variables = QTableWidget(0, 6, self)
        self._variables.setObjectName("FBDVariablesTable")
        self._variables.setHorizontalHeaderLabels(
            ("Name", "Type", "Scope", "Owner", "Initial value", "Flags")
        )
        self._variables.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._variables.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._variables_label = QLabel("Variables", self)
        self._status = QLabel("No FBD document is attached to this Control program.", self)

        header = QHBoxLayout()
        header.addWidget(QLabel("FBD page", self))
        header.addWidget(self._page_selector, 1)
        root = QVBoxLayout(self)
        root.addLayout(header)

        side = QWidget(self)
        side_layout = QVBoxLayout(side)
        side_layout.addWidget(self._variables_label)
        side_layout.addWidget(self._variables, 1)
        split = QSplitter(Qt.Orientation.Horizontal, self)
        split.addWidget(self._view)
        split.addWidget(side)
        split.setStretchFactor(0, 4)
        split.setStretchFactor(1, 1)
        root.addWidget(split, 1)
        root.addWidget(self._status)

        self._page_selector.currentIndexChanged.connect(self._page_changed)

    @property
    def canvas(self) -> FBDCanvas:
        return self._canvas

    @property
    def variables_table(self) -> QTableWidget:
        return self._variables

    def project(self, read_model: Any | None) -> None:
        """Project an immutable FBD read model; never mutate Application state."""
        self._read_model = read_model
        self._page_selector.blockSignals(True)
        self._page_selector.clear()
        self._pages = tuple(read_model.pages) if read_model is not None else ()
        for page in self._pages:
            self._page_selector.addItem(page.name, page.page_id)
        self._page_selector.setEnabled(bool(self._pages))
        self._page_selector.blockSignals(False)
        self._project_variables(read_model)
        if not self._pages:
            self._canvas.project(read_model, None)
            self._status.setText(
                "No FBD document is attached to this Control program."
                if read_model is None else "FBD document has no pages. Add a page to begin authoring."
            )
            return
        self._project_page(0)
        self._status.setText(
            f"FBD: {len(self._pages)} page(s), "
            f"{sum(len(page.nodes) for page in self._pages)} function block(s), "
            f"{sum(len(page.connections) for page in self._pages)} connection(s)."
        )

    def _project_variables(self, read_model: Any | None) -> None:
        variables = tuple(read_model.variables) if read_model is not None else ()
        self._variables.setRowCount(len(variables))
        for row, variable in enumerate(variables):
            flags = ", ".join(
                name for name, enabled in (("RETAIN", variable.retain), ("CONSTANT", variable.constant))
                if enabled
            )
            values = (
                variable.name, variable.data_type, variable.scope,
                variable.scope_owner_id or "—",
                "" if variable.initial_value is None else str(variable.initial_value),
                flags or "—",
            )
            for column, value in enumerate(values):
                self._variables.setItem(row, column, QTableWidgetItem(str(value)))
        self._variables.resizeColumnsToContents()

    def _page_changed(self, index: int) -> None:
        if 0 <= index < len(self._pages):
            self._project_page(index)

    def _project_page(self, index: int) -> None:
        page = self._pages[index]
        self._canvas.project(self._read_model, page.page_id)
        self._view.fitInView(
            self._canvas.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio
        )


__all__ = ["FBDWorkspaceView"]
