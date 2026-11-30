# ============================================================
# GridForge V2 — PT/CVT Physical Secondary Circuit Projection
# ============================================================
"""Read-only Properties projection for canonical PT/CVT secondary circuits.

Physical circuit mutation remains on the Application command path. This
projection intentionally does not edit carrier routes, fuse links or earth
links until a dedicated validated circuit editor is available.
"""
from __future__ import annotations

from typing import Any

from core.application.events import InstrumentationWiringChanged
from ui.core.qt import QLabel, QGroupBox, QVBoxLayout, QWidget


class VoltageTransformerSecondaryCircuitPanel(QGroupBox):
    """Show persisted physical PT/CVT secondary circuits for the selected unit."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("PT/CVT Physical Secondary Circuits", parent)
        self.setObjectName("VoltageTransformerSecondaryCircuitPanel")
        self._application: Any | None = None
        self._target_id: str | None = None
        self._target_kind: str | None = None
        self._event_callback: Any | None = None
        self._content = QVBoxLayout(self)
        self._status = QLabel("Select a committed PT or CVT to inspect its physical secondary circuits.", self)
        self._status.setWordWrap(True)
        self._content.addWidget(self._status)
        self.hide()

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(getattr(application, "read_instrumentation_wiring", None)):
            raise TypeError("PT/CVT circuit panel requires Application.read_instrumentation_wiring().")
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

    def _clear_rows(self) -> None:
        while self._content.count() > 1:
            item = self._content.takeAt(1)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _refresh(self) -> None:
        self._clear_rows()
        if self._application is None or self._target_id is None or self._target_kind is None:
            self._status.setText("Select a committed PT or CVT to inspect its physical secondary circuits.")
            return
        try:
            inventory = self._application.read_instrumentation_wiring()
            records = tuple(
                item for item in inventory.voltage_transformer_secondary_circuits
                if item.get("transformer_id") == self._target_id
                and item.get("transformer_kind") == self._target_kind
            )
        except (RuntimeError, TypeError, ValueError, AttributeError) as exc:
            self._status.setText(f"Physical wiring inventory unavailable: {exc}")
            return
        if not records:
            self._status.setText(
                f"{self._target_kind} {self._target_id}: no physical secondary circuit is registered. "
                "This panel is a read-only projection; circuit authoring controls are not yet implemented."
            )
            return
        self._status.setText(
            f"{self._target_kind} {self._target_id}: {len(records)} physical secondary circuit(s). "
            "Core inventory validation remains authoritative."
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
            label = QLabel(details, self)
            label.setObjectName("VoltageTransformerSecondaryCircuitRecord")
            label.setWordWrap(True)
            self._content.addWidget(label)


__all__ = ["VoltageTransformerSecondaryCircuitPanel"]
