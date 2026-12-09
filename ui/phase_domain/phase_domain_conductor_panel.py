"""Properties-inspector projection for the canonical phase-domain graph."""
from __future__ import annotations

from typing import Any

from ui.core.qt import QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget, Qt
from ui.phase_domain.phase_domain_conductor_editor import PhaseDomainConductorEditorSession


class PhaseDomainConductorPanel(QWidget):
    """Inspect and remove explicit physical-conductor graph records."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PhaseDomainConductorInspector")
        self._session: PhaseDomainConductorEditorSession | None = None
        self._status = QLabel("Bind an active project to inspect physical conductors.", self)
        self._status.setWordWrap(True)
        self._records = QListWidget(self)
        self._records.setObjectName("PhaseDomainConductorRecords")
        self._records.currentItemChanged.connect(self._on_selection_changed)
        self._details = QLabel("Select a physical conductor node or segment.", self)
        self._details.setWordWrap(True)
        self._refresh_button = QPushButton("Refresh physical conductors", self)
        self._refresh_button.clicked.connect(self.refresh)
        self._remove_button = QPushButton("Remove selected record", self)
        self._remove_button.setEnabled(False)
        self._remove_button.clicked.connect(self.remove_selected)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.addWidget(QLabel("Phase-domain physical conductors", self))
        layout.addWidget(self._status)
        layout.addWidget(self._records)
        layout.addWidget(self._details)
        layout.addWidget(self._refresh_button)
        layout.addWidget(self._remove_button)

    def bind_application(self, application: Any) -> None:
        self._session = PhaseDomainConductorEditorSession(application)
        self.refresh()

    def clear(self) -> None:
        self._session = None
        self._records.clear()
        self._details.setText("Select a physical conductor node or segment.")
        self._remove_button.setEnabled(False)
        self._status.setText("No active project is available.")

    def refresh(self) -> None:
        session = self._session
        if session is None:
            self._status.setText("Bind an active project to inspect physical conductors.")
            return
        try:
            graph = session.snapshot()
        except (RuntimeError, TypeError, ValueError) as exc:
            self._records.clear()
            self._details.setText("Select a physical conductor node or segment.")
            self._remove_button.setEnabled(False)
            self._status.setText(f"Physical conductor graph unavailable: {exc}")
            return

        selected = self._records.currentItem()
        selected_key = selected.data(Qt.UserRole) if selected is not None else None
        self._records.clear()
        for node in graph.nodes:
            label = (
                f"NODE · {node.node_id} · {node.kind.value} · {node.conductor_role}"
                f" · conductor={node.conductor_id or '—'}"
            )
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, ("node", node.node_id))
            item.setToolTip(
                f"Equipment: {node.equipment_id or '—'} | Terminal: {node.terminal_role or '—'}"
                f" | Bus: {node.bus_id or '—'} | Source: {node.source_reference or '—'}"
            )
            self._records.addItem(item)
        for edge in graph.connections:
            impedance = edge.impedance_ohm
            label = (
                f"SEGMENT · {edge.connection_id} · {edge.kind.value}"
                f" · {edge.from_node_id} → {edge.to_node_id}"
            )
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, ("connection", edge.connection_id))
            item.setToolTip(
                f"Impedance: {impedance.real:g} + j{impedance.imag:g} Ω"
                f" | In service: {edge.in_service}"
                f" | Source: {edge.source_reference or '—'}"
            )
            self._records.addItem(item)
        self._status.setText(
            f"Project {graph.project_id} · {len(graph.nodes)} nodes · "
            f"{len(graph.connections)} segments · topology revision {graph.topology_revision}"
        )
        if self._records.count() == 0:
            self._details.setText("No phase-domain nodes or segments have been authored.")
        if selected_key is not None:
            for index in range(self._records.count()):
                item = self._records.item(index)
                if item.data(Qt.UserRole) == selected_key:
                    self._records.setCurrentItem(item)
                    break
        self._on_selection_changed(self._records.currentItem(), None)

    def _on_selection_changed(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        session = self._session
        if current is None or session is None:
            self._details.setText("Select a physical conductor node or segment.")
            self._remove_button.setEnabled(False)
            return
        record_type, record_id = current.data(Qt.UserRole)
        try:
            graph = session.snapshot()
            if record_type == "node":
                node = next(item for item in graph.nodes if item.node_id == record_id)
                session.select_node(record_id)
                self._details.setText(
                    f"Node {node.node_id}\nKind: {node.kind.value}\nRole: {node.conductor_role}"
                    f"\nConductor: {node.conductor_id or '—'}\nEquipment: {node.equipment_id or '—'}"
                    f"\nTerminal: {node.terminal_role or '—'}\nBus: {node.bus_id or '—'}"
                    f"\nTopology reference: {node.topology_reference or '—'}"
                )
            else:
                edge = next(item for item in graph.connections if item.connection_id == record_id)
                session.select_connection(record_id)
                self._details.setText(
                    f"Segment {edge.connection_id}\nKind: {edge.kind.value}"
                    f"\nFrom: {edge.from_node_id}\nTo: {edge.to_node_id}"
                    f"\nImpedance: {edge.impedance_ohm.real:g} + j{edge.impedance_ohm.imag:g} Ω"
                    f"\nIn service: {edge.in_service}\nSource: {edge.source_reference or '—'}"
                )
            self._remove_button.setEnabled(True)
        except (KeyError, RuntimeError, StopIteration, TypeError, ValueError) as exc:
            self._details.setText(f"Selection is stale or unavailable: {exc}")
            self._remove_button.setEnabled(False)

    def remove_selected(self) -> None:
        session = self._session
        if session is None:
            return
        try:
            result = session.remove_selected()
            self._status.setText(result.message if result.success else f"Removal rejected: {result.message}")
            self.refresh()
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"Removal rejected: {exc}")


__all__ = ["PhaseDomainConductorPanel"]
