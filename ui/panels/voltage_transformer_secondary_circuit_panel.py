# ============================================================
# GridForge V2 — PT/CVT Physical Secondary Circuit Editor
# ============================================================
"""Application-backed authoring and Properties projection for PT/CVT circuits."""
from __future__ import annotations

from typing import Any

from core.application.events import InstrumentationWiringChanged
from core.model.instrument_wiring import (
    VoltageTransformerKind,
    VoltageTransformerSecondaryCircuit,
    VoltageTransformerSecondaryState,
    WiringTerminalReference,
)
from ui.core.qt import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)


class VoltageTransformerSecondaryCircuitPanel(QGroupBox):
    """Create and update canonical PT/CVT secondary circuits for one selected unit."""

    _FIELDS = (
        ("a_route", "A carrier IDs (ordered, comma-separated)"),
        ("b_route", "B carrier IDs (ordered, comma-separated)"),
        ("a_destination", "A destination terminal-point ID"),
        ("b_destination", "B destination terminal-point ID"),
        ("fuse_accessory", "Fuse-link accessory ID"),
        ("fuse_input", "Fuse input terminal-point ID"),
        ("fuse_output", "Fuse output terminal-point ID"),
        ("earth_accessory", "Earth-link accessory ID"),
        ("earth_secondary", "Earthed secondary terminal-point ID"),
        ("earth_pe", "Protective-earth terminal-point ID"),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("PT/CVT Physical Secondary Circuits", parent)
        self.setObjectName("VoltageTransformerSecondaryCircuitPanel")
        self._application: Any | None = None
        self._target_id: str | None = None
        self._target_kind: str | None = None
        self._event_callback: Any | None = None
        self._records: dict[str, dict[str, Any]] = {}
        self._inventory: Any | None = None
        self._editing_id: str | None = None

        self._content = QVBoxLayout(self)
        self._status = QLabel("Select a committed PT or CVT to inspect its physical secondary circuits.", self)
        self._status.setWordWrap(True)
        self._content.addWidget(self._status)

        self._selector = QComboBox(self)
        self._selector.setObjectName("VoltageTransformerSecondaryCircuitSelector")
        self._selector.currentIndexChanged.connect(self._load_selected)
        self._circuit_id = QLineEdit(self)
        self._circuit_id.setObjectName("VoltageTransformerSecondaryCircuitId")
        self._phase = QLineEdit(self)
        self._phase.setObjectName("VoltageTransformerSecondaryCircuitPhase")
        self._phase.setPlaceholderText("Phase designation, e.g. A")
        self._state = QComboBox(self)
        self._state.setObjectName("VoltageTransformerSecondaryCircuitState")
        self._state.addItem("IN_SERVICE", "IN_SERVICE")
        self._state.addItem("ISOLATED", "ISOLATED")
        self._fused_leg = QComboBox(self)
        self._fused_leg.setObjectName("VoltageTransformerSecondaryFusedLeg")
        self._fused_leg.addItem("A", "A")
        self._fused_leg.addItem("B", "B")
        self._inputs: dict[str, QLineEdit] = {}
        form = QFormLayout()
        form.addRow("Existing circuit", self._selector)
        form.addRow("Circuit ID", self._circuit_id)
        form.addRow("Phase", self._phase)
        form.addRow("Declared state", self._state)
        for key, label in self._FIELDS[:2]:
            field = QLineEdit(self)
            field.setObjectName("VoltageTransformerSecondary" + key.title())
            field.setPlaceholderText("Use registered active carrier IDs in physical order")
            self._inputs[key] = field
            form.addRow(label, field)
        form.addRow("Fused leg", self._fused_leg)
        for key, label in self._FIELDS[2:]:
            field = QLineEdit(self)
            field.setObjectName("VoltageTransformerSecondary" + key.title())
            self._inputs[key] = field
            form.addRow(label, field)
        editor = QWidget(self)
        editor.setLayout(form)
        self._content.addWidget(editor)

        actions = QHBoxLayout()
        self._new_button = QPushButton("New circuit", self)
        self._save_button = QPushButton("Create circuit", self)
        self._delete_button = QPushButton("Delete circuit", self)
        self._new_button.clicked.connect(self._new_record)
        self._save_button.clicked.connect(self._save_record)
        self._delete_button.clicked.connect(self._delete_record)
        self._delete_button.setEnabled(False)
        actions.addWidget(self._new_button)
        actions.addWidget(self._save_button)
        actions.addWidget(self._delete_button)
        self._content.addLayout(actions)

        self._records_widget = QWidget(self)
        self._records_layout = QVBoxLayout(self._records_widget)
        self._records_layout.setContentsMargins(0, 0, 0, 0)
        self._content.addWidget(self._records_widget)
        self.hide()

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(getattr(application, "read_instrumentation_wiring", None)):
            raise TypeError("PT/CVT circuit editor requires Application.read_instrumentation_wiring().")
        if not callable(getattr(application, "add_instrumentation_wiring_record", None)) or not callable(
            getattr(application, "update_instrumentation_wiring_record", None)
        ):
            raise TypeError("Application must expose canonical instrumentation-wiring add/update operations.")
        previous_bus = getattr(self._application, "event_bus", None)
        if previous_bus is not None and self._event_callback is not None:
            previous_bus.unsubscribe(InstrumentationWiringChanged, self._event_callback)
        self._application = application
        self._event_callback = lambda _event: self._refresh()
        application.event_bus.subscribe(InstrumentationWiringChanged, self._event_callback)
        self._refresh()

    def set_target(self, projection: Any | None) -> None:
        target_id = None
        target_kind = None
        if projection is not None and getattr(projection, "identity_kind", None) == "element":
            display_type = str(getattr(projection, "display_type", "")).strip().lower()
            attributes = getattr(projection, "attributes", {}) or {}
            equipment_type = str(attributes.get("equipment_type", "")).strip().lower()
            normalized = display_type.replace(" ", "_").replace("-", "_")
            aliases = {
                "potential_transformer": "PT", "potentialtransformer": "PT",
                "voltage_transformer": "PT", "voltagetransformer": "PT", "pt": "PT",
                "capacitive_voltage_transformer": "CVT",
                "capacitivevoltagetransformer": "CVT", "cvt": "CVT",
            }
            target_kind = aliases.get(normalized) or aliases.get(equipment_type)
            if target_kind in {"PT", "CVT"}:
                target_id = str(getattr(projection, "object_id", "")).strip() or None
        self._target_id = target_id
        self._target_kind = target_kind if target_id else None
        self.setVisible(target_id is not None)
        self.setTitle(f"{self._target_kind} Physical Secondary Circuits" if target_id else "PT/CVT Physical Secondary Circuits")
        self._refresh()

    def _new_record(self) -> None:
        self._editing_id = None
        self._selector.setCurrentIndex(0)
        self._circuit_id.clear()
        self._phase.clear()
        self._state.setCurrentIndex(0)
        self._fused_leg.setCurrentIndex(0)
        for field in self._inputs.values():
            field.clear()
        self._save_button.setText("Create circuit")
        self._status.setText("Enter exact registered carrier, terminal-point and accessory IDs. Core validates the complete topology.")

    def _load_selected(self, _index: int = -1) -> None:
        record_id = self._selector.currentData()
        record = self._records.get(str(record_id)) if record_id else None
        if record is None:
            self._editing_id = None
            self._save_button.setText("Create circuit")
            self._delete_button.setEnabled(False)
            return
        self._editing_id = str(record.get("id", ""))
        self._circuit_id.setText(str(record.get("id", "")))
        self._phase.setText(str(record.get("phase", "")))
        self._state.setCurrentIndex(max(0, self._state.findData(record.get("state"))))
        self._fused_leg.setCurrentIndex(max(0, self._fused_leg.findData(record.get("fused_leg"))))
        mapping = {
            "a_route": "a_carrier_ids", "b_route": "b_carrier_ids",
            "a_destination": "a_destination_terminal_point_id",
            "b_destination": "b_destination_terminal_point_id",
            "fuse_accessory": "fuse_accessory_id",
            "fuse_input": "fuse_input_terminal_point_id",
            "fuse_output": "fuse_output_terminal_point_id",
            "earth_accessory": "earth_accessory_id",
            "earth_secondary": "earth_secondary_terminal_point_id",
            "earth_pe": "earth_pe_terminal_point_id",
        }
        for key, source in mapping.items():
            value = record.get(source, ())
            self._inputs[key].setText(", ".join(value) if isinstance(value, (tuple, list)) else str(value))
        self._save_button.setText("Update circuit")
        self._delete_button.setEnabled(True)

    def _delete_record(self) -> None:
        record_id = self._editing_id
        if self._application is None or not record_id or record_id not in self._records:
            self._status.setText("Select an existing PT/CVT secondary circuit before deleting.")
            return
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setWindowTitle("Delete PT/CVT secondary circuit")
        dialog.setText(
            f"Delete circuit {record_id}? The circuit record will be removed. "
            "Its carrier, terminal and accessory records will not be deleted."
        )
        dialog.setInformativeText(
            "The Application will reject removal if the remaining wiring inventory is invalid."
        )
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        dialog.setDefaultButton(QMessageBox.StandardButton.No)
        if dialog.exec() != QMessageBox.StandardButton.Yes:
            return
        try:
            result = self._application.remove_instrumentation_wiring_record(
                VoltageTransformerSecondaryCircuit, record_id
            )
            if not getattr(result, "success", False):
                raise ValueError(getattr(result, "message", None) or "Application rejected circuit removal.")
        except (KeyError, RuntimeError, TypeError, ValueError, AttributeError) as exc:
            self._status.setText(f"PT/CVT circuit removal rejected: {exc}")
            return
        self._editing_id = None
        self._status.setText(f"Removed PT/CVT secondary circuit {record_id}. Physical carrier and accessory records were retained.")
        self._new_record()
        self._refresh()

    @staticmethod
    def _ids(value: str, label: str) -> tuple[str, ...]:
        result = tuple(part.strip() for part in value.split(",") if part.strip())
        if not result:
            raise ValueError(f"{label} must contain at least one registered ID.")
        if len(result) != len(set(result)):
            raise ValueError(f"{label} cannot repeat an ID.")
        return result

    def _source_terminal(self, carrier_ids: tuple[str, ...], role: str) -> WiringTerminalReference:
        if self._inventory is None or not self._target_id:
            raise RuntimeError("No active wiring inventory or selected transformer.")
        carriers = {
            item["id"]: item for item in (*self._inventory.cores, *self._inventory.panel_wires)
            if item.get("lifecycle_status") in {"PLANNED", "INSTALLED"}
        }
        first_id = carrier_ids[0]
        carrier = carriers.get(first_id)
        if carrier is None:
            raise ValueError(f"Carrier '{first_id}' is not a registered active cable core or panel wire.")
        expected_role = role
        matches = [
            item for item in carrier.get("terminal_path", ())
            if item.get("equipment_id") == self._target_id
            and item.get("terminal_role") == expected_role
        ]
        if len(matches) != 1:
            raise ValueError(
                f"First carrier '{first_id}' must contain exactly one {self._target_kind} winding terminal "
                f"{self._target_id}:{expected_role}; no terminal is inferred."
            )
        item = matches[0]
        return WiringTerminalReference(
            equipment_id=item["equipment_id"],
            terminal_role=item["terminal_role"],
            designation=item["designation"],
            terminal_point_id=item.get("terminal_point_id"),
        )

    def _save_record(self) -> None:
        if self._application is None or not self._target_id or self._target_kind not in {"PT", "CVT"}:
            self._status.setText("Select a committed PT or CVT in an active project first.")
            return
        try:
            circuit_id = self._circuit_id.text().strip()
            phase = self._phase.text().strip()
            if not circuit_id or not phase:
                raise ValueError("Circuit ID and phase are mandatory.")
            a_ids = self._ids(self._inputs["a_route"].text(), "A carrier route")
            b_ids = self._ids(self._inputs["b_route"].text(), "B carrier route")
            role_a, role_b = (("secondary_a", "secondary_b") if self._target_kind == "PT" else ("X1", "X2"))
            record = VoltageTransformerSecondaryCircuit(
                id=circuit_id,
                transformer_kind=VoltageTransformerKind(self._target_kind),
                transformer_id=self._target_id,
                phase=phase,
                secondary_a_terminal=self._source_terminal(a_ids, role_a),
                secondary_b_terminal=self._source_terminal(b_ids, role_b),
                a_carrier_ids=a_ids,
                b_carrier_ids=b_ids,
                a_destination_terminal_point_id=self._inputs["a_destination"].text().strip(),
                b_destination_terminal_point_id=self._inputs["b_destination"].text().strip(),
                fused_leg=str(self._fused_leg.currentData()),
                fuse_accessory_id=self._inputs["fuse_accessory"].text().strip(),
                fuse_input_terminal_point_id=self._inputs["fuse_input"].text().strip(),
                fuse_output_terminal_point_id=self._inputs["fuse_output"].text().strip(),
                earth_accessory_id=self._inputs["earth_accessory"].text().strip(),
                earth_secondary_terminal_point_id=self._inputs["earth_secondary"].text().strip(),
                earth_pe_terminal_point_id=self._inputs["earth_pe"].text().strip(),
                state=VoltageTransformerSecondaryState(str(self._state.currentData())),
            )
            if self._editing_id is not None and circuit_id != self._editing_id:
                raise ValueError("Circuit ID is a stable identity and cannot be changed during update.")
            existing = self._records.get(self._editing_id) if self._editing_id is not None else None
            result = (
                self._application.update_instrumentation_wiring_record(record)
                if existing is not None
                else self._application.add_instrumentation_wiring_record(record)
            )
            if not getattr(result, "success", False):
                raise ValueError(getattr(result, "message", None) or "Application rejected the circuit.")
        except (KeyError, RuntimeError, TypeError, ValueError, AttributeError) as exc:
            self._status.setText(f"PT/CVT circuit change rejected: {exc}")
            return
        self._status.setText(f"Saved PT/CVT secondary circuit {circuit_id} through the Application boundary.")
        self._refresh()

    def _refresh(self) -> None:
        while self._records_layout.count():
            item = self._records_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if self._application is None or self._target_id is None or self._target_kind is None:
            self._status.setText("Select a committed PT or CVT to inspect its physical secondary circuits.")
            self._inventory = None
            self._records = {}
            self._editing_id = None
            self._delete_button.setEnabled(False)
            self._selector.blockSignals(True)
            self._selector.clear()
            self._selector.addItem("New circuit", None)
            self._selector.blockSignals(False)
            return
        try:
            inventory = self._application.read_instrumentation_wiring()
            self._inventory = inventory
            records = tuple(
                item for item in inventory.voltage_transformer_secondary_circuits
                if item.get("transformer_id") == self._target_id
                and item.get("transformer_kind") == self._target_kind
            )
        except (RuntimeError, TypeError, ValueError, AttributeError) as exc:
            self._status.setText(f"Physical wiring inventory unavailable: {exc}")
            self._inventory = None
            self._records = {}
            self._editing_id = None
            self._delete_button.setEnabled(False)
            return
        self._records = {item["id"]: item for item in records}
        selected = self._selector.currentData()
        self._selector.blockSignals(True)
        self._selector.clear()
        self._selector.addItem("New circuit", None)
        for record in records:
            self._selector.addItem(f"{record['id']} · {record.get('phase')} · {record.get('state')}", record["id"])
        index = self._selector.findData(selected)
        self._selector.setCurrentIndex(index if index >= 0 else 0)
        self._selector.blockSignals(False)
        if selected and str(selected) in self._records:
            self._load_selected(self._selector.currentIndex())
        else:
            self._load_selected(0)
        self._status.setText(
            f"{self._target_kind} {self._target_id}: {len(records)} physical secondary circuit(s). "
            "Create/update uses registered records; Core inventory validation rejects incomplete or unsafe topology."
        )
        for record in records:
            a_route = " → ".join(record.get("a_carrier_ids", ()))
            b_route = " → ".join(record.get("b_carrier_ids", ()))
            details = (
                f"{record.get('id')} · Phase {record.get('phase')} · {record.get('state')}\n"
                f"A route: {a_route}\nB route: {b_route}\n"
                f"Fused leg: {record.get('fused_leg')} · Fuse: {record.get('fuse_accessory_id')}\n"
                f"Single-point earth: {record.get('earth_accessory_id')}"
            )
            label = QLabel(details, self._records_widget)
            label.setObjectName("VoltageTransformerSecondaryCircuitRecord")
            label.setWordWrap(True)
            self._records_layout.addWidget(label)


__all__ = ["VoltageTransformerSecondaryCircuitPanel"]
