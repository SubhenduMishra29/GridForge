"""Application-backed CT physical secondary circuit authoring.

The panel edits only the canonical instrumentation-wiring inventory through
Application APIs. It does not operate, energize, short, isolate or test hardware.
"""
from __future__ import annotations

from typing import Any

from core.application.events import InstrumentationWiringChanged
from core.model.instrument_wiring import (
    CTSecondaryCircuit, CTSecondaryCircuitState, WiringTerminalReference,
)
from ui.core.qt import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)


class CTSecondaryCircuitPanel(QGroupBox):
    """Author explicit CT S1/S2 carrier routes and shorting/test arrangements."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("CT Physical Secondary Circuits", parent)
        self.setObjectName("CTSecondaryCircuitPanel")
        self._application: Any | None = None
        self._target_id: str | None = None
        self._inventory: Any | None = None
        self._records: dict[str, dict[str, Any]] = {}
        self._editing_id: str | None = None
        self._event_callback: Any | None = None

        root = QVBoxLayout(self)
        self._status = QLabel("Select a committed Current Transformer to inspect its physical S1/S2 circuit.", self)
        self._status.setWordWrap(True)
        root.addWidget(self._status)

        self._selector = QComboBox(self)
        self._selector.setObjectName("CTPhysicalCircuitSelector")
        self._selector.currentIndexChanged.connect(self._load_selected)
        self._circuit_id = QLineEdit(self)
        self._circuit_id.setObjectName("CTPhysicalCircuitId")
        self._phase = QLineEdit(self)
        self._phase.setObjectName("CTPhysicalCircuitPhase")
        self._phase.setPlaceholderText("A, B, C or explicit phase designation")
        self._state = QComboBox(self)
        self._state.setObjectName("CTPhysicalCircuitState")
        for state in CTSecondaryCircuitState:
            self._state.addItem(state.value, state)

        self._routes: dict[str, QLineEdit] = {}
        self._carrier_selectors: dict[str, QComboBox] = {}
        self._refs: dict[str, QComboBox] = {}
        form = QFormLayout()
        form.addRow("Existing circuit", self._selector)
        form.addRow("Circuit ID", self._circuit_id)
        form.addRow("Phase", self._phase)
        form.addRow("Declared physical state", self._state)
        for key, label in (("s1", "S1 carrier route"), ("s2", "S2 carrier route")):
            route = QLineEdit(self)
            route.setObjectName("CT" + key.upper() + "CarrierRoute")
            route.setReadOnly(True)
            route.setPlaceholderText("Append registered carriers in physical order")
            carrier = QComboBox(self)
            carrier.setObjectName("CT" + key.upper() + "CarrierSelector")
            add = QPushButton("Add", self)
            remove = QPushButton("Remove last", self)
            add.clicked.connect(lambda _=False, k=key: self._append_carrier(k))
            remove.clicked.connect(lambda _=False, k=key: self._remove_carrier(k))
            row = QWidget(self)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.addWidget(carrier)
            row_layout.addWidget(add)
            row_layout.addWidget(remove)
            row_layout.addWidget(route)
            self._routes[key] = route
            self._carrier_selectors[key] = carrier
            form.addRow(label, row)

        contracts = (
            ("shorting_accessory", "Shorting-link accessory", "accessory", "SHORTING_LINK"),
            ("shorting_s1", "Shorting link S1 terminal point", "point", None),
            ("shorting_s2", "Shorting link S2 terminal point", "point", None),
            ("test_accessory", "Test-disconnect accessory (optional)", "accessory", "TEST_DISCONNECT"),
            ("test_ct_s1", "Test block CT-side S1 point", "point", None),
            ("test_ct_s2", "Test block CT-side S2 point", "point", None),
            ("test_burden_s1", "Test block burden-side S1 point", "point", None),
            ("test_burden_s2", "Test block burden-side S2 point", "point", None),
        )
        for key, label, _kind, _accessory_kind in contracts:
            selector = QComboBox(self)
            selector.setObjectName("CT" + key.title().replace("_", "") + "Selector")
            self._refs[key] = selector
            form.addRow(label, selector)
        self._refs["shorting_accessory"].currentIndexChanged.connect(self._populate_reference_choices)
        self._refs["test_accessory"].currentIndexChanged.connect(self._populate_reference_choices)
        root.addLayout(form)

        actions = QHBoxLayout()
        self._new = QPushButton("New circuit", self)
        self._save = QPushButton("Create circuit", self)
        self._delete = QPushButton("Delete circuit", self)
        self._new.clicked.connect(self._new_record)
        self._save.clicked.connect(self._save_record)
        self._delete.clicked.connect(self._delete_record)
        self._delete.setEnabled(False)
        actions.addWidget(self._new)
        actions.addWidget(self._save)
        actions.addWidget(self._delete)
        root.addLayout(actions)
        self.hide()

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(getattr(application, "read_instrumentation_wiring", None)):
            raise TypeError("CT circuit editor requires Application.read_instrumentation_wiring().")
        for name in ("add_instrumentation_wiring_record", "update_instrumentation_wiring_record",
                     "remove_instrumentation_wiring_record"):
            if not callable(getattr(application, name, None)):
                raise TypeError(f"Application must expose {name}().")
        previous = getattr(self._application, "event_bus", None)
        if previous is not None and self._event_callback is not None:
            previous.unsubscribe(InstrumentationWiringChanged, self._event_callback)
        self._application = application
        self._event_callback = lambda _event: self._refresh()
        application.event_bus.subscribe(InstrumentationWiringChanged, self._event_callback)
        self._refresh()

    def unbind_application(self) -> None:
        """Detach the Application event subscription before panel/runtime teardown."""
        application = self._application
        callback = self._event_callback
        if application is not None and callback is not None:
            event_bus = getattr(application, "event_bus", None)
            unsubscribe = getattr(event_bus, "unsubscribe", None)
            if callable(unsubscribe):
                unsubscribe(InstrumentationWiringChanged, callback)
        self._application = None
        self._event_callback = None
        self._inventory = None
        self._records = {}
        self._target_id = None
        self._new_record()

    def set_target(self, projection: Any | None) -> None:
        target_id = None
        if projection is not None and getattr(projection, "identity_kind", None) == "element":
            display = str(getattr(projection, "display_type", "")).strip().lower().replace(" ", "_")
            attrs = getattr(projection, "attributes", {}) or {}
            equipment_type = str(attrs.get("equipment_type", "")).strip().lower()
            if display in {"current_transformer", "currenttransformer", "ct"} or equipment_type in {"current_transformer", "currenttransformer", "ct"}:
                target_id = str(getattr(projection, "object_id", "")).strip() or None
        if target_id != self._target_id:
            self._records = {}
            self._new_record()
        self._target_id = target_id
        self.setVisible(target_id is not None)
        self._refresh()

    def _new_record(self) -> None:
        self._editing_id = None
        self._circuit_id.clear()
        self._phase.clear()
        self._state.setCurrentIndex(max(0, self._state.findData(CTSecondaryCircuitState.UNKNOWN)))
        for route in self._routes.values():
            route.clear()
        for selector in self._refs.values():
            selector.setCurrentIndex(0)
        # Rebuild dependent terminal-point choices after clearing accessory selections.
        self._populate_reference_choices()
        self._save.setText("Create circuit")
        self._delete.setEnabled(False)

    @staticmethod
    def _ids(value: str, label: str) -> tuple[str, ...]:
        values = tuple(part.strip() for part in value.split(",") if part.strip())
        if not values or len(values) != len(set(values)):
            raise ValueError(f"{label} must contain unique registered carrier IDs.")
        return values

    def _append_carrier(self, key: str) -> None:
        carrier_id = self._carrier_selectors[key].currentData()
        if not isinstance(carrier_id, str) or not carrier_id:
            self._status.setText("Select a registered active cable core or panel wire first.")
            return
        current = self._ids(self._routes[key].text(), key) if self._routes[key].text().strip() else ()
        if carrier_id in current:
            self._status.setText(f"Carrier {carrier_id} is already in this route.")
            return
        self._routes[key].setText(", ".join((*current, carrier_id)))

    def _remove_carrier(self, key: str) -> None:
        current = tuple(part.strip() for part in self._routes[key].text().split(",") if part.strip())
        self._routes[key].setText(", ".join(current[:-1]))

    def _selected(self, key: str, optional: bool = False) -> str | None:
        value = self._refs[key].currentData()
        if optional and value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Select a registered {key.replace('_', ' ')}.")
        return value

    def _source_terminal(self, carrier_ids: tuple[str, ...], role: str) -> WiringTerminalReference:
        carriers = {item["id"]: item for item in (*self._inventory.cores, *self._inventory.panel_wires)}
        carrier = carriers.get(carrier_ids[0])
        if carrier is None or carrier.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
            raise ValueError(f"First {role} carrier is not registered and active.")
        matches = [item for item in carrier.get("terminal_path", ())
                   if item.get("equipment_id") == self._target_id and item.get("terminal_role") == role]
        if len(matches) != 1:
            raise ValueError(f"First carrier must declare exactly one terminal {self._target_id}:{role}.")
        item = matches[0]
        return WiringTerminalReference(
            equipment_id=item["equipment_id"], terminal_role=item["terminal_role"],
            designation=item["designation"], terminal_point_id=item.get("terminal_point_id"),
        )

    def _populate_reference_choices(self) -> None:
        if self._inventory is None:
            return
        active_points = [p for p in self._inventory.terminal_points
                        if p.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}]
        active_blocks = {b["id"]: b for b in self._inventory.terminal_blocks
                         if b.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}}
        accessories = {a["id"]: a for a in self._inventory.terminal_accessories
                       if a.get("state") != "REMOVED"}
        contracts = {
            "shorting_accessory": ("accessory", "SHORTING_LINK", None),
            "shorting_s1": ("point", None, "shorting_accessory"),
            "shorting_s2": ("point", None, "shorting_accessory"),
            "test_accessory": ("accessory", "TEST_DISCONNECT", None),
            "test_ct_s1": ("point", None, "test_accessory"),
            "test_ct_s2": ("point", None, "test_accessory"),
            "test_burden_s1": ("point", None, "test_accessory"),
            "test_burden_s2": ("point", None, "test_accessory"),
        }
        for key, (kind, accessory_kind, scope) in contracts.items():
            selector = self._refs[key]
            previous = selector.currentData()
            blocked = selector.blockSignals(True)
            selector.clear()
            selector.addItem("Optional — not configured" if key == "test_accessory" else
                             "Select registered accessory" if kind == "accessory" else
                             "Select registered terminal point", None)
            if kind == "accessory":
                for aid, accessory in sorted(accessories.items()):
                    if accessory.get("kind") == accessory_kind:
                        selector.addItem(f"{accessory.get('tag', aid)} · {aid}", aid)
            else:
                accessory_id = self._refs[scope].currentData()
                accessory = accessories.get(str(accessory_id)) if accessory_id else None
                allowed = set(str(x) for x in accessory.get("terminal_point_ids", ())) if accessory else set()
                for point in active_points:
                    pid = str(point.get("id", ""))
                    block = active_blocks.get(str(point.get("terminal_block_id", "")))
                    if pid and block is not None and (scope is None or pid in allowed):
                        selector.addItem(f"{block.get('tag', block['id'])} / {point.get('terminal_number')} · {point.get('designation')}", pid)
            index = selector.findData(previous)
            selector.setCurrentIndex(index if index >= 0 else 0)
            selector.blockSignals(blocked)

    def _refresh(self) -> None:
        if self._application is None or self._target_id is None:
            self._inventory = None
            self._records = {}
            self._selector.clear()
            self._selector.addItem("Select a CT", None)
            self._status.setText("Select a committed Current Transformer to inspect its physical S1/S2 circuit.")
            return
        try:
            self._inventory = self._application.read_instrumentation_wiring()
            self._populate_reference_choices()
            carriers = (*self._inventory.cores, *self._inventory.panel_wires)
            counts: dict[str, int] = {}
            for item in carriers:
                counts[str(item.get("id", ""))] = counts.get(str(item.get("id", "")), 0) + 1
            active = [item for item in carriers if item.get("id") and counts.get(str(item["id"])) == 1
                      and item.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}]
            for selector in self._carrier_selectors.values():
                previous = selector.currentData()
                selector.clear()
                selector.addItem("Select registered active carrier", None)
                for item in sorted(active, key=lambda value: str(value.get("id"))):
                    cid = str(item["id"])
                    selector.addItem(f"{item.get('tag', item.get('core_tag', cid))} · {cid}", cid)
                idx = selector.findData(previous)
                selector.setCurrentIndex(idx if idx >= 0 else 0)
            records = [r for r in self._inventory.ct_secondary_circuits if r.get("ct_id") == self._target_id]
            self._records = {r["id"]: r for r in records}
            selected = self._selector.currentData()
            self._selector.blockSignals(True)
            self._selector.clear()
            self._selector.addItem("New circuit", None)
            for record in records:
                self._selector.addItem(f"{record['id']} · {record.get('phase')} · {record.get('secondary_state')}", record["id"])
            idx = self._selector.findData(selected)
            self._selector.setCurrentIndex(idx if idx >= 0 else 0)
            self._selector.blockSignals(False)
            if selected in self._records:
                self._load_selected()
            else:
                self._new_record()
            self._status.setText(
                f"CT {self._target_id}: {len(records)} physical secondary circuit(s). "
                "OPEN is a declared hazardous circuit condition, not an operating command. "
                "No hardware state is changed by this editor."
            )
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._inventory = None
            self._records = {}
            self._status.setText(f"CT physical wiring inventory unavailable: {exc}")

    def _load_selected(self, _index: int = -1) -> None:
        if self._inventory is None:
            return
        record_id = self._selector.currentData()
        record = self._records.get(str(record_id)) if record_id else None
        if record is None:
            self._new_record()
            return
        self._editing_id = str(record["id"])
        self._circuit_id.setText(self._editing_id)
        self._phase.setText(str(record.get("phase", "")))
        self._state.setCurrentIndex(max(0, self._state.findData(CTSecondaryCircuitState(record.get("secondary_state", "UNKNOWN")))))
        self._routes["s1"].setText(", ".join(record.get("s1_carrier_ids", ())))
        self._routes["s2"].setText(", ".join(record.get("s2_carrier_ids", ())))
        values = {
            "shorting_accessory": record.get("shorting_accessory_id"),
            "shorting_s1": record.get("shorting_s1_terminal_point_id"),
            "shorting_s2": record.get("shorting_s2_terminal_point_id"),
            "test_accessory": record.get("test_disconnect_accessory_id"),
            "test_ct_s1": record.get("test_disconnect_ct_s1_terminal_point_id"),
            "test_ct_s2": record.get("test_disconnect_ct_s2_terminal_point_id"),
            "test_burden_s1": record.get("test_disconnect_burden_s1_terminal_point_id"),
            "test_burden_s2": record.get("test_disconnect_burden_s2_terminal_point_id"),
        }
        for key, value in values.items():
            index = self._refs[key].findData(value)
            self._refs[key].setCurrentIndex(index if index >= 0 else 0)
        self._save.setText("Update circuit")
        self._delete.setEnabled(True)

    def _save_record(self) -> None:
        if self._application is None or self._inventory is None or not self._target_id:
            self._status.setText("Select a committed CT in an active project first.")
            return
        try:
            circuit_id = self._circuit_id.text().strip()
            phase = self._phase.text().strip()
            if not circuit_id or not phase:
                raise ValueError("Circuit ID and phase are mandatory.")
            s1 = self._ids(self._routes["s1"].text(), "S1 route")
            s2 = self._ids(self._routes["s2"].text(), "S2 route")
            test_accessory = self._selected("test_accessory", optional=True)
            record = CTSecondaryCircuit(
                id=circuit_id, ct_id=self._target_id, phase=phase,
                s1_terminal=self._source_terminal(s1, "S1"),
                s2_terminal=self._source_terminal(s2, "S2"),
                s1_carrier_ids=s1, s2_carrier_ids=s2,
                shorting_accessory_id=self._selected("shorting_accessory"),
                shorting_s1_terminal_point_id=self._selected("shorting_s1"),
                shorting_s2_terminal_point_id=self._selected("shorting_s2"),
                secondary_state=self._state.currentData(),
                test_disconnect_accessory_id=test_accessory,
                test_disconnect_ct_s1_terminal_point_id=self._selected("test_ct_s1") if test_accessory else None,
                test_disconnect_ct_s2_terminal_point_id=self._selected("test_ct_s2") if test_accessory else None,
                test_disconnect_burden_s1_terminal_point_id=self._selected("test_burden_s1") if test_accessory else None,
                test_disconnect_burden_s2_terminal_point_id=self._selected("test_burden_s2") if test_accessory else None,
            )
            if self._editing_id and circuit_id != self._editing_id:
                raise ValueError("Circuit ID is a stable identity and cannot change during update.")
            result = (self._application.update_instrumentation_wiring_record(record)
                      if self._editing_id else self._application.add_instrumentation_wiring_record(record))
            if not getattr(result, "success", False):
                raise ValueError(getattr(result, "message", None) or "Application rejected CT circuit.")
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"CT circuit change rejected: {exc}")
            return
        self._status.setText(f"Saved CT physical secondary circuit {circuit_id} through Application.")
        self._refresh()

    def _delete_record(self) -> None:
        record_id = self._editing_id
        if self._application is None or not record_id or record_id not in self._records:
            self._status.setText("Select an existing CT secondary circuit before deleting.")
            return
        answer = QMessageBox.question(
            self, "Delete CT secondary circuit",
            f"Delete circuit {record_id}? Physical carriers and terminal accessories remain unchanged.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            result = self._application.remove_instrumentation_wiring_record(CTSecondaryCircuit, record_id)
            if not getattr(result, "success", False):
                raise ValueError(getattr(result, "message", None) or "Application rejected CT circuit removal.")
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"CT circuit removal rejected: {exc}")
            return
        self._editing_id = None
        self._new_record()
        self._refresh()


__all__ = ["CTSecondaryCircuitPanel"]
