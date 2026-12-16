# ============================================================
# GridForge V2 — Element List Panel
# Author: Subhendu Mishra
# ============================================================
from __future__ import annotations

from typing import Any, Iterable, Mapping

from ui.core.qt import QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget


class ElementListPanelWidget(QWidget):
    """Read-only element projection synchronized with canonical selection."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgePanel_element_list")
        self._rows: tuple[Mapping[str, Any], ...] = ()
        self._selection_manager: Any | None = None
        self._updating_selection = False

        self._table = QTableWidget(self)
        self._table.setObjectName("ElementListTable")
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(
            ("ID", "Name", "Type", "Nominal Voltage", "Status")
        )
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.itemSelectionChanged.connect(self._on_row_selected)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        title = QLabel("Element List", self)
        title.setProperty("role", "panelTitle")
        layout.addWidget(title)
        layout.addWidget(self._table)

    def bind_selection_manager(self, selection_manager: Any) -> None:
        if selection_manager is None or not callable(
            getattr(selection_manager, "select_single", None)
        ):
            raise TypeError("selection_manager must provide select_single().")
        signal = getattr(selection_manager, "selection_changed", None)
        if signal is None or not callable(getattr(signal, "connect", None)):
            raise TypeError("selection_manager must expose selection_changed.")
        if self._selection_manager is selection_manager:
            self._sync_selection_from_manager()
            return
        self._selection_manager = selection_manager
        signal.connect(self._on_selection_changed)
        self._sync_selection_from_manager()

    def set_rows(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self._rows = tuple(rows)
        self._updating_selection = True
        try:
            self._table.setRowCount(len(self._rows))
            for index, row in enumerate(self._rows):
                values = (
                    row.get("id", row.get("element_id", "")),
                    row.get("name", row.get("type", "Element")),
                    row.get("type", ""),
                    row.get("nominal_voltage", row.get("nominalVoltage", "")),
                    row.get("status", "Normal"),
                )
                for column, value in enumerate(values):
                    self._table.setItem(index, column, QTableWidgetItem(str(value)))
        finally:
            self._updating_selection = False
        # Row replacement can invalidate a previous highlight. Re-resolve the
        # current canonical selection against the new projected row set.
        self._sync_selection_from_manager()

    def _on_selection_changed(self, *_args: Any) -> None:
        self._sync_selection_from_manager()

    def _sync_selection_from_manager(self) -> None:
        manager = self._selection_manager
        if manager is None:
            return
        getter = getattr(manager, "get_selected_ids", None)
        if not callable(getter):
            return
        selected = {str(identity) for identity in getter()}
        matching_row = next(
            (
                index
                for index, row in enumerate(self._rows)
                if str(row.get("id", row.get("element_id", ""))) in selected
            ),
            None,
        )
        self._updating_selection = True
        try:
            self._table.clearSelection()
            if matching_row is not None:
                self._table.selectRow(matching_row)
        finally:
            self._updating_selection = False

    def _on_row_selected(self) -> None:
        if self._updating_selection or self._selection_manager is None:
            return
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return
        row_index = rows[0].row()
        if 0 <= row_index < len(self._rows):
            object_id = self._rows[row_index].get(
                "id", self._rows[row_index].get("element_id")
            )
            if object_id is not None:
                self._selection_manager.select_single(str(object_id))


__all__ = ["ElementListPanelWidget"]
