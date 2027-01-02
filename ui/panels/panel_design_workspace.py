"""Application-backed 2D physical Panel Design authoring workspace."""
from __future__ import annotations

from dataclasses import replace
from uuid import uuid4
from typing import Any

from core.model.panel_design import (
    PanelDesign,
    PanelDimensions,
    PanelEquipmentReference,
    PanelPlacement,
)
from ui.core.qt import (
    QBrush,
    QColor,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QPen,
    QFont,
    Qt,
)


class _PanelCreateDialog(QDialog):
    def __init__(self, default_panel_id: str, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create Physical Panel")
        self.setAccessibleName("Create physical Panel Design")
        self.panel_id = QLineEdit(default_panel_id, self)
        self.panel_id.setAccessibleName("Panel identity")
        self.panel_id.setAccessibleDescription("Unique project-scoped physical Panel Design identity.")
        self.width = self._dimension("Enclosure width (mm)", 800.0)
        self.height = self._dimension("Enclosure height (mm)", 2000.0)
        self.depth = self._dimension("Enclosure depth (mm)", 600.0)
        form = QFormLayout()
        form.addRow("Panel ID", self.panel_id)
        form.addRow("Width (mm)", self.width)
        form.addRow("Height (mm)", self.height)
        form.addRow("Depth (mm)", self.depth)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    @staticmethod
    def _dimension(label: str, value: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(1.0, 100000.0)
        spin.setDecimals(2)
        spin.setSingleStep(10.0)
        spin.setValue(value)
        spin.setAccessibleName(label)
        spin.setSuffix(" mm")
        return spin


class _EquipmentPlacementDialog(QDialog):
    def __init__(self, equipment: tuple[Any, ...], parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Place Existing Core Equipment")
        self.setAccessibleName("Place existing Core equipment on Panel Design")
        self.equipment = QComboBox(self)
        self.equipment.setAccessibleName("Existing Core equipment")
        for item in equipment:
            name = item.labels.get("name", item.object_id)
            incarnation = item.attributes.get("equipment_incarnation_id")
            label = f"{name} — {item.element_type} [{item.object_id}]"
            self.equipment.addItem(label, (item.object_id, str(incarnation)))
        self.x = self._number("X origin (mm)", 20.0)
        self.y = self._number("Y origin (mm)", 20.0)
        self.width = self._number("Footprint width (mm)", 100.0)
        self.height = self._number("Footprint height (mm)", 100.0)
        self.rotation = self._number("Rotation (degrees)", 0.0, minimum=-360.0, maximum=360.0)
        form = QFormLayout()
        form.addRow("Core equipment", self.equipment)
        form.addRow("X (mm)", self.x)
        form.addRow("Y (mm)", self.y)
        form.addRow("Width (mm)", self.width)
        form.addRow("Height (mm)", self.height)
        form.addRow("Rotation", self.rotation)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    @staticmethod
    def _number(label: str, value: float, *, minimum: float = 0.0, maximum: float = 100000.0) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(2)
        spin.setSingleStep(5.0)
        spin.setValue(value)
        spin.setAccessibleName(label)
        spin.setSuffix(" mm" if "(mm)" in label or label.startswith(("X ", "Y ", "Footprint")) else "")
        return spin

    def selected_equipment(self) -> tuple[str, str] | None:
        value = self.equipment.currentData(Qt.ItemDataRole.UserRole)
        return value if isinstance(value, tuple) and len(value) == 2 else None


class PanelDesignWorkspaceView(QWidget):
    """2D front-elevation editor over immutable Application Panel Design records.

    Core equipment is never created or modified here. A placement is a physical
    reference to an existing equipment identity and exact incarnation.
    """

    def __init__(self, application: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if application is None:
            raise ValueError("Panel Design workspace requires the Application facade.")
        self._application = application
        self._disposed = False
        self._read_model = None
        self._network = None
        self._panels_by_id: dict[str, PanelDesign] = {}
        self._selected_panel_id: str | None = None
        self._placements_by_row: dict[int, PanelPlacement] = {}
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self._new_panel = QPushButton("New Panel", self)
        self._add_equipment = QPushButton("Add Equipment", self)
        self._remove_placement = QPushButton("Remove Placement", self)
        self._revise_panel = QPushButton("Reopen for Revision", self)
        self._submit_review = QPushButton("Submit for Review", self)
        self._retire_panel = QPushButton("Retire Panel", self)
        for button, name, description in (
            (self._new_panel, "Create physical panel", "Create a project-scoped enclosure with explicit millimetre dimensions."),
            (self._add_equipment, "Add existing Core equipment placement", "Place an existing Core equipment identity and incarnation on the 2D panel face."),
            (self._remove_placement, "Remove selected physical placement", "Create a new Panel Design revision without the selected placement; Core equipment is not deleted."),
            (self._revise_panel, "Reopen Panel Design for revision", "Create a new draft revision from an in-review or approved physical panel."),
            (self._submit_review, "Submit Panel Design for review", "Advance a draft Panel Design revision to in-review."),
            (self._retire_panel, "Retire Panel Design", "Create a retained retirement revision; the Panel Design record is not physically deleted."),
        ):
            button.setAccessibleName(name)
            button.setAccessibleDescription(description)
        self._new_panel.clicked.connect(self._create_panel)
        self._add_equipment.clicked.connect(self._add_equipment_placement)
        self._remove_placement.clicked.connect(self._remove_selected_placement)
        self._revise_panel.clicked.connect(self._reopen_for_revision)
        self._submit_review.clicked.connect(self._submit_for_review)
        self._retire_panel.clicked.connect(self._retire_selected_panel)

        actions = QHBoxLayout()
        for button in (
            self._new_panel, self._add_equipment, self._remove_placement,
            self._revise_panel, self._submit_review, self._retire_panel,
        ):
            actions.addWidget(button)

        self._panel_table = QTableWidget(0, 4, self)
        self._panel_table.setHorizontalHeaderLabels(("Panel", "Revision", "Enclosure (W × H × D mm)", "Lifecycle"))
        self._panel_table.setAccessibleName("Project Panel Design register")
        self._panel_table.setAccessibleDescription("Immutable physical Panel Design records in the active project.")
        self._panel_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._panel_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._panel_table.currentCellChanged.connect(self._on_panel_selection_changed)

        self._placement_table = QTableWidget(0, 7, self)
        self._placement_table.setHorizontalHeaderLabels(("Placement", "Core equipment", "X (mm)", "Y (mm)", "Width (mm)", "Height (mm)", "Rotation"))
        self._placement_table.setAccessibleName("Physical panel placements")
        self._placement_table.setAccessibleDescription("Exact Core equipment references and their front-elevation dimensions.")
        self._placement_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._placement_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._placement_table.currentCellChanged.connect(lambda *_args: self._sync_actions())

        self._scene = QGraphicsScene(self)
        self._canvas = QGraphicsView(self._scene, self)
        self._canvas.setAccessibleName("Panel Design 2D front elevation")
        self._canvas.setAccessibleDescription("Physical enclosure outline and placed equipment footprints, drawn in millimetres.")
        self._canvas.setBackgroundBrush(QBrush(QColor("#ffffff")))

        self._panel_detail = QLabel("Select a Panel Design.", self)
        self._panel_detail.setWordWrap(True)
        self._panel_detail.setAccessibleName("Selected Panel Design details")
        self._status = QLabel("Ready", self)
        self._status.setWordWrap(True)
        self._status.setAccessibleName("Panel Design operation status")
        self._status.setAccessibleDescription("Persistent result of the latest Panel Design operation.")
        self._status.setProperty("statusRole", "status")

        left = QWidget(self)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("Project Panel Register", left))
        left_layout.addWidget(self._panel_table, 1)

        right = QWidget(self)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self._panel_detail)
        right_layout.addWidget(self._canvas, 3)
        right_layout.addWidget(QLabel("Equipment Placements", right))
        right_layout.addWidget(self._placement_table, 2)

        split = QSplitter(Qt.Orientation.Horizontal, self)
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(actions)
        layout.addWidget(split, 1)
        layout.addWidget(self._status)

    def _set_status(self, message: str, *, detail: str = "") -> None:
        self._status.setText(str(message))
        self._status.setToolTip(str(detail) if detail else "")

    def _selected_panel(self) -> PanelDesign | None:
        if self._selected_panel_id is None:
            return None
        return self._panels_by_id.get(self._selected_panel_id)

    def _sync_actions(self) -> None:
        panel = self._selected_panel()
        active = panel is not None and panel.lifecycle_status != "RETIRED"
        draft = active and panel.lifecycle_status == "DRAFT"
        self._add_equipment.setEnabled(bool(draft))
        self._remove_placement.setEnabled(bool(draft and self._placement_table.currentRow() >= 0))
        self._revise_panel.setEnabled(bool(active and panel.lifecycle_status in {"IN_REVIEW", "APPROVED"}))
        self._submit_review.setEnabled(bool(draft))
        self._retire_panel.setEnabled(bool(active))

    def refresh(self) -> None:
        if self._disposed:
            return
        previous = self._selected_panel_id
        try:
            read_model = self._application.read_panel_designs()
            network = self._application.read_network() if read_model.project_id is not None else None
        except Exception as exc:
            self._read_model = None
            self._network = None
            self._panels_by_id.clear()
            self._panel_table.setRowCount(0)
            self._placement_table.setRowCount(0)
            self._scene.clear()
            self._panel_detail.setText("Panel Design data is unavailable for the active project.")
            self._set_status("Panel Design refresh failed; no stale panel data is shown.", detail=f"{type(exc).__name__}: {exc}")
            self._sync_actions()
            return
        self._read_model = read_model
        self._network = network
        self._panels_by_id = {item.panel_id: item for item in read_model.designs}
        self._panel_table.setRowCount(0)
        for panel in read_model.designs:
            row = self._panel_table.rowCount()
            self._panel_table.insertRow(row)
            enclosure = panel.enclosure
            values = (
                panel.panel_id,
                str(panel.revision),
                f"{enclosure.width_mm:g} × {enclosure.height_mm:g} × {enclosure.depth_mm:g}",
                panel.lifecycle_status,
            )
            for column, value in enumerate(values):
                self._panel_table.setItem(row, column, QTableWidgetItem(value))
        self._selected_panel_id = previous if previous in self._panels_by_id else (
            read_model.designs[0].panel_id if read_model.designs else None
        )
        if self._selected_panel_id is not None:
            row = next(
                index for index in range(self._panel_table.rowCount())
                if self._panel_table.item(index, 0).text() == self._selected_panel_id
            )
            self._panel_table.selectRow(row)
            self._panel_table.setCurrentCell(row, 0)
        else:
            self._panel_table.clearSelection()
        self._refresh_selected_panel()
        self._set_status(
            f"{len(read_model.designs)} Panel Design record(s) loaded for project {read_model.project_id or '—'}."
            if read_model.project_id is not None else
            "Open or create a project to author physical Panel Designs."
        )
        self._sync_actions()

    def _on_panel_selection_changed(self, current_row: int, *_args: object) -> None:
        if current_row < 0:
            self._selected_panel_id = None
        else:
            item = self._panel_table.item(current_row, 0)
            self._selected_panel_id = item.text() if item is not None else None
        self._refresh_selected_panel()
        self._sync_actions()

    def _refresh_selected_panel(self) -> None:
        panel = self._selected_panel()
        self._placement_table.setRowCount(0)
        self._placements_by_row.clear()
        self._scene.clear()
        if panel is None:
            self._panel_detail.setText("Select a Panel Design.")
            return
        enclosure = panel.enclosure
        self._panel_detail.setText(
            f"{panel.panel_id} · Revision {panel.revision} · {panel.lifecycle_status} · "
            f"{enclosure.width_mm:g} × {enclosure.height_mm:g} × {enclosure.depth_mm:g} mm"
        )
        self._scene.addRect(
            0.0, 0.0, enclosure.width_mm, enclosure.height_mm,
            QPen(QColor("#263746"), 2.0), QBrush(QColor("#f7f9fb")),
        )
        for row, placement in enumerate(panel.placements):
            self._placements_by_row[row] = placement
            equipment_id = placement.equipment.equipment_id if placement.equipment else placement.accessory_identity or "Accessory"
            values = (
                placement.placement_id, equipment_id,
                f"{placement.x_mm:g}", f"{placement.y_mm:g}",
                f"{placement.width_mm:g}", f"{placement.height_mm:g}",
                f"{placement.rotation_deg:g}°",
            )
            self._placement_table.insertRow(row)
            for column, value in enumerate(values):
                self._placement_table.setItem(row, column, QTableWidgetItem(value))
            item = self._scene.addRect(
                placement.x_mm, placement.y_mm,
                placement.width_mm, placement.height_mm,
                QPen(QColor("#1f5a83"), 1.5), QBrush(QColor("#dceaf4")),
            )
            item.setTransformOriginPoint(
                placement.x_mm + placement.width_mm / 2.0,
                placement.y_mm + placement.height_mm / 2.0,
            )
            item.setRotation(placement.rotation_deg)
            label = self._scene.addText(equipment_id, QFont("Arial", 8))
            label.setPos(placement.x_mm + 2.0, placement.y_mm + 2.0)
        self._scene.setSceneRect(
            -20.0, -20.0, enclosure.width_mm + 40.0, enclosure.height_mm + 40.0
        )
        self._canvas.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def _execute(self, command: object, success_message: str) -> bool:
        try:
            result = self._application.execute(command)
        except Exception as exc:
            self._set_status(
                "Panel Design change failed; no partial change was accepted.",
                detail=f"{type(exc).__name__}: {exc}",
            )
            return False
        if not getattr(result, "success", False):
            self._set_status(
                "Panel Design change was rejected; the previous revision is retained.",
                detail=str(getattr(result, "message", "Application rejected the command.")),
            )
            return False
        self.refresh()
        self._set_status(success_message)
        return True

    def _create_panel(self) -> None:
        if self._read_model is None or self._read_model.project_id is None:
            self._set_status("Create or open a project before adding a Panel Design.")
            return
        index = 1
        while f"PANEL-{index:03d}" in self._panels_by_id:
            index += 1
        dialog = _PanelCreateDialog(f"PANEL-{index:03d}", self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._set_status("Panel creation cancelled; no project data changed.")
            return
        try:
            design = PanelDesign(
                project_id=self._read_model.project_id,
                panel_id=dialog.panel_id.text().strip(),
                revision=1,
                enclosure=PanelDimensions(
                    dialog.width.value(), dialog.height.value(), dialog.depth.value()
                ),
                placements=(),
            )
            command = self._application.prepare_panel_design_create(design)
        except Exception as exc:
            self._set_status("Panel Design could not be prepared.", detail=f"{type(exc).__name__}: {exc}")
            return
        self._execute(command, f"Panel Design {design.panel_id} created as revision 1.")

    def _add_equipment_placement(self) -> None:
        panel = self._selected_panel()
        if panel is None or panel.lifecycle_status != "DRAFT":
            self._set_status("Equipment placement is available only in a draft Panel Design.")
            return
        network = self._network
        equipment = tuple(
            item for item in getattr(network, "elements", ())
            if isinstance(item.attributes.get("equipment_incarnation_id"), str)
            and item.attributes.get("equipment_incarnation_id")
        )
        if not equipment:
            self._set_status("No eligible Core equipment with exact incarnation identity is available.")
            return
        dialog = _EquipmentPlacementDialog(equipment, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._set_status("Equipment placement cancelled; no project data changed.")
            return
        selected = dialog.selected_equipment()
        if selected is None:
            self._set_status("Select an existing Core equipment item.")
            return
        equipment_id, incarnation_id = selected
        try:
            placement = PanelPlacement(
                placement_id=f"PLACE-{uuid4().hex[:12].upper()}",
                placement_kind="EQUIPMENT",
                x_mm=dialog.x.value(),
                y_mm=dialog.y.value(),
                width_mm=dialog.width.value(),
                height_mm=dialog.height.value(),
                rotation_deg=dialog.rotation.value(),
                equipment=PanelEquipmentReference(
                    equipment_id=equipment_id,
                    equipment_incarnation_id=incarnation_id,
                ),
            )
            revised = replace(
                panel,
                revision=panel.revision + 1,
                placements=panel.placements + (placement,),
            )
            command = self._application.prepare_panel_design_revision(revised)
        except Exception as exc:
            self._set_status("Physical placement could not be prepared.", detail=f"{type(exc).__name__}: {exc}")
            return
        self._execute(command, f"Equipment {equipment_id} placed in {panel.panel_id}.")

    def _remove_selected_placement(self) -> None:
        panel = self._selected_panel()
        row = self._placement_table.currentRow()
        placement = self._placements_by_row.get(row)
        if panel is None or panel.lifecycle_status != "DRAFT" or placement is None:
            self._set_status("Select a placement in a draft Panel Design before removing it.")
            return
        revised = replace(
            panel,
            revision=panel.revision + 1,
            placements=tuple(item for item in panel.placements if item.placement_id != placement.placement_id),
        )
        try:
            command = self._application.prepare_panel_design_revision(revised)
        except Exception as exc:
            self._set_status("Placement removal could not be prepared.", detail=f"{type(exc).__name__}: {exc}")
            return
        self._execute(command, f"Placement {placement.placement_id} removed from the panel revision.")

    def _reopen_for_revision(self) -> None:
        panel = self._selected_panel()
        if panel is None or panel.lifecycle_status not in {"IN_REVIEW", "APPROVED"}:
            self._set_status("Only an in-review or approved Panel Design can be reopened for revision.")
            return
        revised = replace(panel, revision=panel.revision + 1, lifecycle_status="DRAFT")
        try:
            command = self._application.prepare_panel_design_revision(revised)
        except Exception as exc:
            self._set_status("Panel revision could not be prepared.", detail=f"{type(exc).__name__}: {exc}")
            return
        self._execute(command, f"{panel.panel_id} reopened as draft revision {revised.revision}.")

    def _submit_for_review(self) -> None:
        panel = self._selected_panel()
        if panel is None or panel.lifecycle_status != "DRAFT":
            self._set_status("Only a draft Panel Design can be submitted for review.")
            return
        revised = replace(panel, revision=panel.revision + 1, lifecycle_status="IN_REVIEW")
        try:
            command = self._application.prepare_panel_design_revision(revised)
        except Exception as exc:
            self._set_status("Panel review submission could not be prepared.", detail=f"{type(exc).__name__}: {exc}")
            return
        self._execute(command, f"{panel.panel_id} submitted as revision {revised.revision}; approval remains a governed workflow.")

    def _retire_selected_panel(self) -> None:
        panel = self._selected_panel()
        if panel is None or panel.lifecycle_status == "RETIRED":
            self._set_status("Select an active Panel Design to retire.")
            return
        answer = QMessageBox.question(
            self,
            "Retire Panel Design",
            f"Retire {panel.panel_id}? Its revision history is retained; the project record is not deleted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self._set_status("Panel retirement cancelled.")
            return
        try:
            command = self._application.prepare_panel_design_retirement(panel.panel_id)
        except Exception as exc:
            self._set_status("Panel retirement could not be prepared.", detail=f"{type(exc).__name__}: {exc}")
            return
        self._execute(command, f"{panel.panel_id} retired; its physical design record remains in the project.")

    def set_editor_context(self, _context: object | None) -> None:
        self.refresh()

    def deactivate_workspace(self) -> None:
        return None

    def dispose(self) -> None:
        self._disposed = True

    def dispose_editor(self) -> None:
        self.dispose()


__all__ = ["PanelDesignWorkspaceView"]
