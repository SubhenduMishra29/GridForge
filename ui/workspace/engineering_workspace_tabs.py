# ============================================================
# File: ui/workspace/engineering_workspace_tabs.py
# GridForge V2 — Engineering Workspace Tabs
# Author: Subhendu Mishra
# ============================================================

"""Read-only engineering workspace projections sharing Application state.

These views are presentation projections only. They do not own Core,
topology, study, or SLD authority.
"""

from __future__ import annotations

from typing import Any

from ui.core.qt import (
    QLabel,
    QListWidget,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
)


class TopologyWorkspaceView(QWidget):
    """Project the Application NetworkReadModel as a topology inventory."""

    def __init__(self, application: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._application = application
        self._table = QTableWidget(self)
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(("ID", "Type", "Connections", "Status"))
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout = QVBoxLayout(self)
        layout.addWidget(self._table)
        self.refresh()

    def refresh(self) -> None:
        network = self._application.read_network()
        elements = tuple(network.elements)
        self._table.setRowCount(len(elements))
        for row, element in enumerate(elements):
            self._table.setItem(row, 0, QTableWidgetItem(str(element.object_id)))
            self._table.setItem(row, 1, QTableWidgetItem(str(element.element_type)))
            self._table.setItem(row, 2, QTableWidgetItem(", ".join(map(str, element.connectivity_refs))))
            status = element.attributes.get("in_service")
            self._table.setItem(row, 3, QTableWidgetItem(
                "In Service" if status is True else "Out of Service" if status is False else "Unknown"
            ))
        self._table.resizeColumnsToContents()


class MapWorkspaceView(QWidget):
    """Project persisted SLD geometry as a lightweight engineering map inventory."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._document: Any | None = None
        self._list = QListWidget(self)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("SLD Geometry Map", self))
        layout.addWidget(self._list)
        self.set_document(None)

    def set_document(self, document: Any | None) -> None:
        self._document = document
        self.refresh()

    def refresh(self) -> None:
        self._list.clear()
        document = self._document
        if document is None:
            self._list.addItem("No SLD document is currently loaded.")
            return
        for node in document.model.nodes:
            position = getattr(node, "position", None)
            if position is None:
                self._list.addItem(f"{node.node_id} — position unavailable")
            else:
                self._list.addItem(
                    f"{node.equipment_id or node.node_id} — "
                    f"({getattr(position, 'x', 0):.1f}, {getattr(position, 'y', 0):.1f})"
                )


class ReportsWorkspaceView(QWidget):
    """Project published Study Results and selectable live/archive transient runs."""

    def __init__(self, application: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from ui.projection.study_projection import study_result_detail_lines

        self._application = application
        self._study_result_detail_lines = study_result_detail_lines
        self._results_by_id: dict[Any, Any] = {}

        self._results_list = QListWidget(self)
        self._results_list.currentRowChanged.connect(self._show_selected_result)
        self._result_details = QListWidget(self)
        self._bus_results = QTableWidget(self)
        self._bus_results.setColumnCount(4)
        self._bus_results.setHorizontalHeaderLabels(
            ("Bus ID", "Voltage (pu)", "Voltage (kV)", "Angle (deg)")
        )
        self._bus_results.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._bus_results.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._short_circuit_contributions = QTableWidget(self)
        self._short_circuit_contributions.setColumnCount(6)
        self._short_circuit_contributions.setHorizontalHeaderLabels(
            ("Record", "Identity", "From / Bus", "To", "Current Magnitude", "Angle (deg)")
        )
        self._short_circuit_contributions.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._short_circuit_contributions.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        result_detail_panel = QWidget(self)
        result_detail_layout = QVBoxLayout(result_detail_panel)
        result_detail_layout.addWidget(QLabel("Execution Summary and Provenance", result_detail_panel))
        result_detail_layout.addWidget(self._result_details)
        result_detail_layout.addWidget(QLabel("Power Flow Bus Voltages", result_detail_panel))
        result_detail_layout.addWidget(self._bus_results)
        result_detail_layout.addWidget(QLabel("Short-Circuit Contributions", result_detail_panel))
        result_detail_layout.addWidget(self._short_circuit_contributions)
        results_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        results_splitter.addWidget(self._results_list)
        results_splitter.addWidget(result_detail_panel)
        results_splitter.setStretchFactor(0, 1)
        results_splitter.setStretchFactor(1, 3)
        results_page = QWidget(self)
        results_layout = QVBoxLayout(results_page)
        results_layout.addWidget(QLabel(
            "Published Study Results — select an execution to inspect its numerical summary and provenance.",
            results_page,
        ))
        results_layout.addWidget(results_splitter)

        self._transient_runs_list = QListWidget(self)
        self._transient_runs_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        transient_page = QWidget(self)
        transient_layout = QVBoxLayout(transient_page)
        transient_layout.addWidget(QLabel(
            "Transient executions — select any two live/archive runs to export a comparison.",
            transient_page,
        ))
        transient_layout.addWidget(self._transient_runs_list)

        self._tabs = QTabWidget(self)
        self._tabs.addTab(results_page, "Study Results")
        self._tabs.addTab(transient_page, "Transient Runs")
        layout = QVBoxLayout(self)
        layout.addWidget(self._tabs)
        self.refresh()

    def refresh(self) -> None:
        selected_id = None
        current = self._results_list.currentItem()
        if current is not None:
            selected_id = current.data(Qt.ItemDataRole.UserRole)

        results = tuple(self._application.read_study_results())
        self._results_by_id = {
            result.study_id: result
            for result in results
            if getattr(result, "study_id", None) is not None
        }
        blocked = self._results_list.blockSignals(True)
        try:
            self._results_list.clear()
            for result in results:
                study_type = str(result.study_type).replace("_", " ").title()
                freshness = "CURRENT" if bool(result.current) else "STALE"
                source_scope = (
                    f"Draft SLD r{result.draft_revision}"
                    if getattr(result, "draft_snapshot_id", None) is not None
                    else "Committed project"
                )
                self._results_list.addItem(
                    f"{study_type}  |  {str(result.status).upper()}  |  "
                    f"{freshness}  |  {source_scope}"
                )
                self._results_list.item(self._results_list.count() - 1).setData(
                    Qt.ItemDataRole.UserRole, result.study_id
                )
            restored = next(
                (
                    index for index in range(self._results_list.count())
                    if self._results_list.item(index).data(Qt.ItemDataRole.UserRole) == selected_id
                ),
                0 if self._results_list.count() else -1,
            )
            self._results_list.setCurrentRow(restored)
        finally:
            self._results_list.blockSignals(blocked)
        self._show_selected_result(self._results_list.currentRow())

        self._transient_runs_list.clear()
        live = tuple(
            result for result in results
            if str(result.study_type).strip().lower() == "transient_stability"
        )
        for result in live:
            self._transient_runs_list.addItem(
                f"LIVE — generation {result.activation_generation} — "
                f"{result.status} — {result.study_id}"
            )
            item = self._transient_runs_list.item(self._transient_runs_list.count() - 1)
            item.setData(Qt.ItemDataRole.UserRole, ("live", str(result.study_id)))
        archived = tuple(
            self._application.read_archived_study_results(study_type="transient_stability")
        )
        for record in archived:
            self._transient_runs_list.addItem(
                f"ARCHIVE — {record.saved_at} — {record.status} — {record.record_id}"
            )
            item = self._transient_runs_list.item(self._transient_runs_list.count() - 1)
            item.setData(Qt.ItemDataRole.UserRole, ("archive", str(record.record_id)))

    def _show_selected_result(self, row: int) -> None:
        self._result_details.clear()
        self._bus_results.setRowCount(0)
        self._short_circuit_contributions.setRowCount(0)
        if row < 0 or row >= self._results_list.count():
            self._result_details.addItem("No published Study Result is available.")
            return
        item = self._results_list.item(row)
        study_id = item.data(Qt.ItemDataRole.UserRole)
        result = self._results_by_id.get(study_id)
        if result is None:
            self._result_details.addItem("The selected Study Result is no longer available.")
            return
        try:
            lines = self._study_result_detail_lines(result)
        except Exception as exc:
            self._result_details.addItem(f"Study result details could not be formatted: {exc}")
            return
        for line in lines:
            self._result_details.addItem(str(line))

        study_type = str(result.study_type).strip().lower()
        value = getattr(result, "value", None)
        if study_type == "power_flow":
            buses = tuple(getattr(value, "buses", ()) or ())
            self._bus_results.setRowCount(len(buses))
            for index, bus in enumerate(buses):
                values = (
                    getattr(bus, "bus_id", None),
                    getattr(bus, "voltage_pu", None),
                    getattr(bus, "voltage_kv", None),
                    getattr(bus, "angle_deg", None),
                )
                for column, cell_value in enumerate(values):
                    rendered = "—" if cell_value is None else str(cell_value)
                    self._bus_results.setItem(index, column, QTableWidgetItem(rendered))
            self._bus_results.resizeColumnsToContents()
        elif study_type in {"short_circuit", "short-circuit"}:
            rows = []
            for record in (getattr(value, "source_contributions", {}) or {}).values():
                rows.append((
                    "Source",
                    getattr(record, "source_id", "—"),
                    getattr(record, "bus_id", "—"),
                    "—",
                    getattr(record, "magnitude", None),
                    getattr(record, "angle_deg", None),
                ))
            for record in (getattr(value, "branch_currents", {}) or {}).values():
                rows.append((
                    "Branch",
                    getattr(record, "branch_id", "—"),
                    getattr(record, "from_bus_id", "—"),
                    getattr(record, "to_bus_id", "—"),
                    getattr(record, "magnitude", None),
                    getattr(record, "angle_deg", None),
                ))
            self._short_circuit_contributions.setRowCount(len(rows))
            for index, values in enumerate(rows):
                for column, cell_value in enumerate(values):
                    rendered = "—" if cell_value is None else str(cell_value)
                    self._short_circuit_contributions.setItem(
                        index, column, QTableWidgetItem(rendered)
                    )
            self._short_circuit_contributions.resizeColumnsToContents()

    def selected_study_execution_refs(self) -> tuple[tuple[str, str], ...]:
        """Return selected live/archive execution identities in visible row order."""
        selected = []
        for index in range(self._transient_runs_list.count()):
            item = self._transient_runs_list.item(index)
            if item.isSelected():
                value = item.data(Qt.ItemDataRole.UserRole)
                if (
                    isinstance(value, tuple) and len(value) == 2
                    and value[0] in {"live", "archive"}
                    and isinstance(value[1], str) and value[1].strip()
                ):
                    selected.append((value[0], value[1]))
        return tuple(selected)


class EngineeringWorkspaceTabs(QWidget):
    """Canonical presentation host for shared project-state workspace views."""

    def __init__(
        self,
        *,
        application: Any,
        surfaces: dict[str, QWidget],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if not surfaces:
            raise ValueError("At least one engineering surface is required.")
        self._application = application
        self._surfaces = dict(surfaces)
        self._tabs = QTabWidget(self)
        self._tabs.setObjectName("EngineeringWorkspaceTabs")
        self._topology = TopologyWorkspaceView(application, self)
        self._map = MapWorkspaceView(self)
        self._reports = ReportsWorkspaceView(application, self)
        self._surfaces.update({
            "topology": self._topology,
            "map": self._map,
            "reports": self._reports,
        })
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs)
        self._tab_by_id: dict[str, int] = {}
        for surface_id, widget in self._surfaces.items():
            self._tab_by_id[surface_id] = self._tabs.addTab(widget, self._title_for(surface_id))

    @staticmethod
    def _title_for(surface_id: str) -> str:
        return {
            "sld": "SLD",
            "topology": "Topology",
            "map": "Map",
            "reports": "Reports",
            "control": "Control",
            "protection": "Protection",
        }.get(surface_id, surface_id.replace("_", " ").title())

    @property
    def surface_ids(self) -> tuple[str, ...]:
        return tuple(self._surfaces)

    def activate(self, surface_id: str) -> None:
        if surface_id not in self._tab_by_id:
            raise KeyError(f"Unknown workspace surface: {surface_id!r}")
        self._tabs.setCurrentIndex(self._tab_by_id[surface_id])
        if surface_id == "topology":
            self._topology.refresh()
        elif surface_id == "reports":
            self._reports.refresh()
        elif surface_id == "map":
            self._map.refresh()

    def set_sld_document(self, document: Any | None) -> None:
        """Present the active SLD document on the canonical SLD editor surface."""
        sld_surface = self._surfaces.get("sld")
        if sld_surface is None:
            raise RuntimeError("The canonical SLD surface is not registered.")
        if document is None:
            clear = getattr(sld_surface, "clear_document", None)
            if not callable(clear):
                raise RuntimeError("The canonical SLD surface cannot clear its document.")
            clear()
        else:
            present = getattr(sld_surface, "present_document", None)
            if not callable(present):
                raise RuntimeError("The canonical SLD surface cannot present an SLD document.")
            present(document)
        # Map remains a secondary persisted-geometry projection only.
        self._map.set_document(document)


__all__ = [
    "EngineeringWorkspaceTabs",
    "MapWorkspaceView",
    "ReportsWorkspaceView",
    "TopologyWorkspaceView",
]
