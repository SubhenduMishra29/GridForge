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
    QCheckBox, QFormLayout, QGroupBox, QLabel, QLineEdit, QMessageBox,
    QPushButton, QPlainTextEdit, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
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
    """Staged Line/Cable conductor editor with identity-labelled impedance grids.

    The widget edits presentation buffers only. Application preparation creates
    typed Core values; Core remains authoritative for electrical validation.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("BranchConductorConfigurationEditor")
        self._target: ProjectionState | None = None
        self._editor: EngineeringParameterEditor | None = None
        self._controls: dict[str, Any] = {}
        self._matrix_ids: list[str] = []
        self._status = QLabel(
            "Select a committed Line or Cable to configure its physical conductor model.",
            self,
        )
        self._status.setObjectName("BranchConductorConfigurationStatus")
        self._status.setWordWrap(True)
        group = QGroupBox("Physical conductor configuration — Line / Cable", self)
        form = QFormLayout(group)

        self._controls["length_km"] = QLineEdit(self)
        self._controls["length_km"].setObjectName("BranchConductor_length_km")
        self._controls["length_km"].setPlaceholderText("Positive physical route length")
        form.addRow("Physical route length (km)", self._controls["length_km"])

        self._controls["conductors"] = QPlainTextEdit(self)
        self._controls["conductors"].setObjectName("BranchConductor_conductors")
        self._controls["conductors"].setToolTip(
            "JSON array of physical conductor records: conductor_id, role, designation, material, cross_section_mm2, rated_current_a, optional thermal_parameters"
        )
        self._controls["conductors"].setPlaceholderText(
            '[{"conductor_id":"A","role":"A","designation":"Phase A","material":"copper","cross_section_mm2":...,"rated_current_a":...}]'
        )
        self._controls["conductors"].setMinimumHeight(90)
        self._controls["conductors"].setMaximumHeight(150)
        form.addRow("Ordered physical conductor inventory", self._controls["conductors"])

        self._controls["matrix_conductor_ids"] = QPlainTextEdit(self)
        self._controls["matrix_conductor_ids"].setObjectName("BranchConductor_matrix_conductor_ids")
        self._controls["matrix_conductor_ids"].setPlaceholderText('["A","B","C","N"]')
        self._controls["matrix_conductor_ids"].setMaximumHeight(64)
        form.addRow("Impedance matrix conductor order", self._controls["matrix_conductor_ids"])

        self._build_grid = QPushButton("Build / Refresh Identity-Labelled Matrix Grids", self)
        self._build_grid.setObjectName("BuildBranchConductorMatrixGrids")
        self._build_grid.clicked.connect(self._build_matrix_grids)
        form.addRow(self._build_grid)

        self._series_grid = QTableWidget(self)
        self._series_grid.setObjectName("BranchConductorSeriesImpedanceGrid")
        self._series_grid.setMinimumHeight(150)
        self._series_grid.setToolTip("Each cell is a complex impedance in ohm/km. Enter R, X.")
        form.addRow("Series impedance matrix (ohm/km)", self._series_grid)

        self._shunt_enabled = QCheckBox("Shunt-admittance matrix explicitly supplied", self)
        self._shunt_enabled.setObjectName("BranchConductorShuntMatrixEnabled")
        self._shunt_enabled.toggled.connect(self._set_shunt_enabled)
        form.addRow(self._shunt_enabled)
        self._shunt_grid = QTableWidget(self)
        self._shunt_grid.setObjectName("BranchConductorShuntAdmittanceGrid")
        self._shunt_grid.setMinimumHeight(150)
        self._shunt_grid.setToolTip("Each cell is a complex admittance in S/km. Enter G, B.")
        self._shunt_grid.setEnabled(False)
        form.addRow("Optional shunt-admittance matrix (S/km)", self._shunt_grid)

        self._controls["source_reference"] = QLineEdit(self)
        self._controls["source_reference"].setObjectName("BranchConductor_source_reference")
        self._controls["source_reference"].setPlaceholderText(
            "Manufacturer datasheet / test report reference (optional)"
        )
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

    def _set_shunt_enabled(self, enabled: bool) -> None:
        self._shunt_grid.setEnabled(bool(enabled))

    @staticmethod
    def _read_matrix_ids(raw: str) -> list[str]:
        try:
            values = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Matrix conductor order contains invalid JSON at line {exc.lineno}, column {exc.colno}."
            ) from exc
        if not isinstance(values, list) or not values:
            raise ValueError("Matrix conductor order must be a non-empty JSON array.")
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("Every matrix conductor identity must be a non-empty string.")
        identities = [value.strip() for value in values]
        if len(set(identities)) != len(identities):
            raise ValueError("Matrix conductor identities must be unique.")
        return identities

    @staticmethod
    def _cell_text(value: Any) -> str:
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            raise ValueError("Each complex matrix cell must be represented as [real, imaginary].")
        real, imaginary = float(value[0]), float(value[1])
        if not math.isfinite(real) or not math.isfinite(imaginary):
            raise ValueError("Matrix cells must contain finite real and imaginary values.")
        return f"{real:.12g}, {imaginary:.12g}"

    def _populate_grid(self, grid: QTableWidget, matrix: Any, size: int, label: str) -> None:
        grid.setRowCount(size)
        grid.setColumnCount(size)
        grid.setHorizontalHeaderLabels(self._matrix_ids)
        grid.setVerticalHeaderLabels(self._matrix_ids)
        for row in range(size):
            for column in range(size):
                value = matrix[row][column] if matrix is not None else [0.0, 0.0]
                item = QTableWidgetItem(self._cell_text(value))
                item.setToolTip(
                    f"{label}: {self._matrix_ids[row]} × {self._matrix_ids[column]} "
                    "(real, imaginary)"
                )
                grid.setItem(row, column, item)
        grid.resizeColumnsToContents()

    def _build_matrix_grids(self, series: Any = None, shunt: Any = None) -> None:
        try:
            identities = self._read_matrix_ids(
                self._controls["matrix_conductor_ids"].toPlainText().strip()
            )
            conductors_raw = self._controls["conductors"].toPlainText().strip()
            try:
                conductors = json.loads(conductors_raw)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Conductor inventory contains invalid JSON at line {exc.lineno}, column {exc.colno}."
                ) from exc
            if not isinstance(conductors, list) or not conductors:
                raise ValueError("Enter the physical conductor inventory before building the matrix grids.")
            conductor_ids = [
                item.get("conductor_id")
                for item in conductors
                if isinstance(item, Mapping)
            ]
            if len(conductor_ids) != len(conductors) or any(
                not isinstance(value, str) or not value.strip() for value in conductor_ids
            ):
                raise ValueError("Every physical conductor requires a non-empty conductor_id.")
            if len(set(conductor_ids)) != len(conductor_ids):
                raise ValueError("Physical conductor IDs must be unique.")
            missing = [identity for identity in identities if identity not in conductor_ids]
            if missing:
                raise ValueError(
                    "Matrix order references conductor IDs absent from the inventory: "
                    + ", ".join(missing)
                )
            if len(identities) != len(conductor_ids):
                raise ValueError(
                    "Matrix order must include every declared physical conductor exactly once."
                )
            self._matrix_ids = identities
            self._populate_grid(self._series_grid, series, len(identities), "Series impedance")
            if shunt is not None:
                self._populate_grid(self._shunt_grid, shunt, len(identities), "Shunt admittance")
                self._shunt_enabled.setChecked(True)
            else:
                self._populate_grid(self._shunt_grid, None, len(identities), "Shunt admittance")
                self._shunt_enabled.setChecked(False)
            self._status.setText(
                f"Matrix grids built for {len(identities)} conductors in explicit order: "
                + " → ".join(identities)
                + ". Each cell uses real, imaginary values."
            )
        except (TypeError, ValueError, KeyError, IndexError, OverflowError) as exc:
            self._status.setText(f"Matrix grid not built: {exc}")

    @staticmethod
    def _read_grid(grid: QTableWidget, identities: list[str], field: str) -> list[list[list[float]]]:
        size = len(identities)
        if size == 0 or grid.rowCount() != size or grid.columnCount() != size:
            raise ValueError(f"Build the {field} grid using the current conductor order before applying.")
        matrix: list[list[list[float]]] = []
        for row in range(size):
            values: list[list[float]] = []
            for column in range(size):
                item = grid.item(row, column)
                if item is None:
                    raise ValueError(
                        f"{field} cell {identities[row]} × {identities[column]} is empty."
                    )
                parts = [part.strip() for part in item.text().split(",")]
                if len(parts) != 2:
                    raise ValueError(
                        f"{field} cell {identities[row]} × {identities[column]} must be entered as R, X."
                    )
                try:
                    real, imaginary = float(parts[0]), float(parts[1])
                except ValueError as exc:
                    raise ValueError(
                        f"{field} cell {identities[row]} × {identities[column]} is not numeric."
                    ) from exc
                if not math.isfinite(real) or not math.isfinite(imaginary):
                    raise ValueError(
                        f"{field} cell {identities[row]} × {identities[column]} must be finite."
                    )
                values.append([real, imaginary])
            matrix.append(values)
        return matrix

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
            self._controls["length_km"].clear()
            self._controls["conductors"].clear()
            self._controls["matrix_conductor_ids"].clear()
            self._controls["source_reference"].clear()
            self._series_grid.clear()
            self._series_grid.setRowCount(0)
            self._series_grid.setColumnCount(0)
            self._shunt_grid.clear()
            self._shunt_grid.setRowCount(0)
            self._shunt_grid.setColumnCount(0)
            self._shunt_enabled.setChecked(False)
            self._status.setText(
                "No explicit physical conductor model is configured. Enter the complete ordered "
                "inventory and matrix conductor IDs, then build the labelled grids. Do not infer absent shunt data."
            )
            return
        config = _json_safe(configuration)
        self._controls["length_km"].setText(
            "" if config.get("length_km") is None else str(config.get("length_km"))
        )
        self._controls["conductors"].setPlainText(
            json.dumps(config.get("conductors") or [], indent=2)
        )
        self._controls["matrix_conductor_ids"].setPlainText(
            json.dumps(config.get("matrix_conductor_ids") or [], indent=2)
        )
        self._controls["source_reference"].setText(config.get("source_reference") or "")
        self._build_matrix_grids(
            config.get("series_impedance_matrix_ohm_per_km"),
            config.get("shunt_admittance_matrix_siemens_per_km"),
        )
        summary = attributes.get("conductor_system_summary") or {}
        shunt = "available" if config.get("shunt_admittance_matrix_siemens_per_km") is not None else "not supplied"
        self._status.setText(
            f"{kind.title()} {target.object_id}: {len(config.get('conductors') or ())} declared physical "
            f"conductor(s); {config.get('length_km')} km; shunt-admittance matrix {shunt}. "
            f"Matrix order: {', '.join(summary.get('matrix_conductor_ids') or config.get('matrix_conductor_ids') or ())}."
        )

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
            raw_conductors = self._controls["conductors"].toPlainText().strip()
            try:
                conductors = json.loads(raw_conductors)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Conductor inventory contains invalid JSON at line {exc.lineno}, column {exc.colno}."
                ) from exc
            if not isinstance(conductors, list) or not conductors:
                raise ValueError("At least one explicit physical conductor record is required.")
            matrix_ids = self._read_matrix_ids(
                self._controls["matrix_conductor_ids"].toPlainText().strip()
            )
            conductor_ids = [
                item.get("conductor_id") for item in conductors if isinstance(item, Mapping)
            ]
            if len(conductor_ids) != len(conductors) or set(conductor_ids) != set(matrix_ids):
                raise ValueError(
                    "Matrix order must contain every physical conductor ID exactly once."
                )
            series = self._read_grid(self._series_grid, matrix_ids, "Series impedance")
            shunt = (
                self._read_grid(self._shunt_grid, matrix_ids, "Shunt admittance")
                if self._shunt_enabled.isChecked()
                else None
            )
            configuration = {
                "conductors": conductors,
                "length_km": length_km,
                "matrix_conductor_ids": matrix_ids,
                "series_impedance_matrix_ohm_per_km": series,
                "shunt_admittance_matrix_siemens_per_km": shunt,
                "source_reference": self._controls["source_reference"].text().strip() or None,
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
