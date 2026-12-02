# ============================================================
# GridForge V2 — Shared Line / Cable Physical Conductor Editor
# ============================================================

"""Presentation adapter for the canonical Core BranchConductorSystem."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

from ui.core.qt import (
    QFormLayout, QGroupBox, QLabel, QLineEdit, QPushButton,
    QPlainTextEdit, QVBoxLayout, QWidget,
)
from ui.projection.projection_state import ProjectionState
from .engineering_parameter_editor import (
    EngineeringConfigurationIntent,
    EngineeringParameterEditor,
)


def _json_safe(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, complex):
        return [value.real, value.imag]
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_safe(item) for item in value]
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: _json_safe(getattr(value, item.name)) for item in fields(value)}
    return value


class BranchConductorConfigurationEditor(QWidget):
    """Shared staged editor for Line and Cable BranchConductorSystem data.

    This widget edits only presentation buffers. The Application preparer
    constructs the typed Core value object; Core validates matrix dimensions,
    reciprocity, resistance passivity, identities and physical conductor data.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("BranchConductorConfigurationEditor")
        self._target: ProjectionState | None = None
        self._editor: EngineeringParameterEditor | None = None
        self._controls: dict[str, Any] = {}
        self._status = QLabel(
            "Select a committed Line or Cable to configure its physical conductor model.",
            self,
        )
        self._status.setObjectName("BranchConductorConfigurationStatus")
        self._status.setWordWrap(True)
        group = QGroupBox("Physical conductor configuration — Line / Cable", self)
        form = QFormLayout(group)
        specifications = (
            ("length_km", "Physical route length (km)", "Positive physical length"),
            ("conductors", "Ordered physical conductor inventory", "JSON array: conductor_id, role, designation, material, cross_section_mm2, rated_current_a, optional thermal_parameters"),
            ("matrix_conductor_ids", "Impedance matrix conductor order", 'JSON array, e.g. ["A","B","C","N"]'),
            ("series_impedance_matrix_ohm_per_km", "Series impedance matrix (ohm/km)", "JSON square matrix; each complex cell is [R, X]"),
            ("shunt_admittance_matrix_siemens_per_km", "Shunt admittance matrix (S/km)", "Optional JSON square matrix; each complex cell is [G, B]. Leave blank only when unavailable."),
        )
        for field, label, hint in specifications:
            control = QLineEdit(self) if field == "length_km" else QPlainTextEdit(self)
            control.setObjectName("BranchConductor_" + field)
            control.setToolTip(hint)
            control.setPlaceholderText(hint)
            if isinstance(control, QPlainTextEdit):
                control.setMinimumHeight(72 if field == "conductors" else 96)
                control.setMaximumHeight(150)
            self._controls[field] = control
            form.addRow(label, control)
        self._controls["source_reference"] = QLineEdit(self)
        self._controls["source_reference"].setObjectName("BranchConductor_source_reference")
        self._controls["source_reference"].setPlaceholderText("Manufacturer datasheet / test report reference (optional)")
        form.addRow("Source reference", self._controls["source_reference"])
        self._apply = QPushButton("Apply Physical Conductor Model", self)
        self._apply.setObjectName("ApplyBranchConductorConfiguration")
        self._apply.clicked.connect(self._apply_configuration)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.addWidget(group)
        layout.addWidget(self._apply)
        layout.addWidget(self._status)
        self.hide()

    def bind_application(self, application: Any) -> None:
        self._editor = EngineeringParameterEditor(application)

    def set_target(self, target: ProjectionState | None) -> None:
        self._target = target
        kind = str(getattr(target, "display_type", "")).strip().lower() if target is not None else ""
        supported = target is not None and target.identity_kind == "element" and kind in {
            "line", "lines", "cable", "cables",
        }
        self.setVisible(bool(supported))
        self._apply.setEnabled(bool(supported and self._editor is not None))
        if not supported:
            return
        attributes = dict(target.attributes or {})
        configuration = attributes.get("conductor_system_configuration")
        if configuration is None:
            for field, control in self._controls.items():
                control.clear()
            self._status.setText(
                "No explicit physical conductor model is configured. Enter the complete ordered "
                "inventory and series matrix; absent shunt data must remain blank."
            )
        else:
            config = _json_safe(configuration)
            for field, control in self._controls.items():
                value = config.get(field)
                if field == "length_km":
                    control.setText("" if value is None else str(value))
                elif field == "source_reference":
                    control.setText("" if value is None else str(value))
                else:
                    control.setPlainText("" if value is None else json.dumps(value, indent=2))
            summary = attributes.get("conductor_system_summary") or {}
            count = len(config.get("conductors") or ())
            shunt = "available" if config.get("shunt_admittance_matrix_siemens_per_km") is not None else "not supplied"
            self._status.setText(
                f"{kind.title()} {target.object_id}: {count} declared physical conductor(s); "
                f"{config.get('length_km')} km; shunt-admittance matrix {shunt}. "
                f"Matrix order: {', '.join(summary.get('matrix_conductor_ids') or config.get('matrix_conductor_ids') or ())}."
            )
        self._apply.setEnabled(self._editor is not None)

    def _apply_configuration(self) -> None:
        target = self._target
        if target is None or self._editor is None:
            self._status.setText("The Application engineering editor is not bound to a selected Line/Cable.")
            return
        try:
            raw_length = self._controls["length_km"].text().strip()
            length_km = float(raw_length)
            if not math.isfinite(length_km) or length_km <= 0:
                raise ValueError("Physical route length must be a finite positive number.")
            def parse_array(field: str, *, optional: bool = False) -> Any:
                raw = self._controls[field].toPlainText().strip()
                if not raw and optional:
                    return None
                if not raw:
                    raise ValueError(f"{field} is required.")
                try:
                    return json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{field} contains invalid JSON at line {exc.lineno}, column {exc.colno}.") from exc
            conductors = parse_array("conductors")
            matrix_ids = parse_array("matrix_conductor_ids")
            series = parse_array("series_impedance_matrix_ohm_per_km")
            shunt = parse_array("shunt_admittance_matrix_siemens_per_km", optional=True)
            if not isinstance(conductors, list) or not conductors:
                raise ValueError("At least one explicit physical conductor record is required.")
            if not isinstance(matrix_ids, list):
                raise ValueError("Matrix conductor order must be an explicit JSON array.")
            source_reference = self._controls["source_reference"].text().strip() or None
            configuration = {
                "conductors": conductors,
                "length_km": length_km,
                "matrix_conductor_ids": matrix_ids,
                "series_impedance_matrix_ohm_per_km": series,
                "shunt_admittance_matrix_siemens_per_km": shunt,
                "source_reference": source_reference,
            }
            intent = EngineeringConfigurationIntent(
                element_type=target.display_type,
                element_id=target.object_id,
                values={"conductor_system": configuration},
                identity_kind="element",
            )
            result = self._editor.submit(intent)
        except (RuntimeError, TypeError, ValueError, KeyError, OverflowError) as exc:
            self._status.setText(f"Conductor configuration rejected; no changes committed: {exc}")
            return
        if not getattr(result, "success", False):
            self._status.setText(
                "Conductor configuration rejected; no changes committed: "
                + str(getattr(result, "message", "Application command failed."))
            )
            return
        self._status.setText(
            f"Accepted: physical conductor model updated for {target.object_id}. "
            "The Application command path owns undo and study invalidation."
        )


__all__ = ["BranchConductorConfigurationEditor"]
