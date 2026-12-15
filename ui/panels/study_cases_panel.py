# ============================================================
# File: ui/panels/study_cases_panel.py
# GridForge V2 — Study Cases and Results Panel
# Author: Subhendu Mishra
# ============================================================

from __future__ import annotations

from typing import Callable, Iterable
from uuid import UUID

from ui.panels.transient_result_view import TransientResultViewWidget
from core.application.read_models import TransientResultPresentationReadModel

from ui.core.qt import (
    QComboBox, QDoubleValidator, QFormLayout, QLabel, QLineEdit, QListWidget,
    QPushButton, QTableWidget, QTableWidgetItem, QTimer, QVBoxLayout, QWidget,
)


class StudyCasesPanelWidget(QWidget):
    """Presentation surface for Application-managed Study Cases and results."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgePanel_study_cases")
        self._list = QListWidget(self)
        self._run_handler: Callable[[UUID], object] | None = None
        self._run_draft_handler: Callable[[UUID], object] | None = None
        self._active_run_button: QPushButton | None = None
        self._cancel_handler: Callable[[UUID], bool] | None = None
        self._run_error_handler: Callable[[BaseException], object] | None = None
        self._active_study_id: UUID | None = None
        self._create_handler: Callable[..., object] | None = None
        self._protection_catalog_handler: Callable[[], tuple[tuple[object, ...], tuple[object, ...]]] | None = None
        self._protection_functions: tuple[object, ...] = ()
        self._protection_bindings: tuple[object, ...] = ()
        self._result_selection_handler: Callable[[UUID | None], object] | None = None
        self._case_rows: tuple[object, ...] = ()
        self._run_future = None
        self._run_timer = QTimer(self)
        self._run_timer.setInterval(100)
        self._run_timer.timeout.connect(self._poll_run_future)

        self._case_name = QLineEdit(self)
        self._case_name.setPlaceholderText("Optional Study Case name")
        self._study_type = QComboBox(self)
        self._study_type.addItem("Power Flow", "power_flow")
        self._study_type.addItem("Short-Circuit", "short_circuit")
        self._study_type.addItem("Transient Stability", "transient_stability")
        self._study_type.addItem("Protection", "protection")
        self._slack_bus = QComboBox(self)
        self._fault_bus = QComboBox(self)
        self._pv_buses = QLineEdit(self)
        self._pv_buses.setPlaceholderText("Optional PV Bus IDs, comma-separated")
        self._base_mva = QLineEdit(self)
        self._base_mva.setPlaceholderText("System base MVA")
        self._fault_type = QComboBox(self)
        for label, value in (("Three-phase (3PH)", "3PH"), ("Single-line-to-ground (LG)", "LG"),
                             ("Line-to-line (LL)", "LL"), ("Double-line-to-ground (LLG)", "LLG")):
            self._fault_type.addItem(label, value)
        self._fault_r = QLineEdit(self)
        self._fault_r.setPlaceholderText("Fault resistance in ohms (default 0)")
        self._fault_x = QLineEdit(self)
        self._fault_x.setPlaceholderText("Fault reactance in ohms (default 0)")
        self._end_time = QLineEdit(self)
        self._end_time.setText("10.0")
        self._dt = QLineEdit(self)
        self._dt.setText("0.01")

        self._protection_time = QLineEdit(self)
        self._protection_time.setText("0.0")
        self._protection_dt = QLineEdit(self)
        self._protection_dt.setPlaceholderText("Optional evaluation step (s)")
        self._protection_scenario_id = QLineEdit(self)
        self._protection_scenario_id.setPlaceholderText("Optional scenario ID")
        self._protection_fault_bus = QComboBox(self)
        self._protection_fault_type = QComboBox(self)
        for label, value in (("Three-phase (3PH)", "3PH"), ("Single-line-to-ground (LG)", "LG"),
                             ("Line-to-line (LL)", "LL"), ("Double-line-to-ground (LLG)", "LLG")):
            self._protection_fault_type.addItem(label, value)
        self._protection_fault_r = QLineEdit(self)
        self._protection_fault_r.setText("0")
        self._protection_fault_x = QLineEdit(self)
        self._protection_fault_x.setText("0")
        self._protection_downstream = QComboBox(self)
        self._protection_downstream.addItem("Select…", None)
        self._protection_downstream.setPlaceholderText("Downstream Protection function ID")
        self._protection_downstream_binding = QComboBox(self)
        self._protection_downstream_binding.addItem("Select…", None)
        self._protection_downstream_binding.setPlaceholderText("Downstream measurement binding ID")
        self._protection_upstream = QComboBox(self)
        self._protection_upstream.addItem("Select…", None)
        self._protection_upstream.setPlaceholderText("Upstream Protection function ID")
        self._protection_upstream_binding = QComboBox(self)
        self._protection_upstream_binding.addItem("Select…", None)
        self._protection_upstream_binding.setPlaceholderText("Upstream measurement binding ID")
        self._protection_breaker_time = QLineEdit(self)
        self._protection_breaker_time.setPlaceholderText("Downstream breaker clearing time (s)")
        self._protection_cti = QLineEdit(self)
        self._protection_cti.setPlaceholderText("Required CTI (s)")
        self._study_type.currentIndexChanged.connect(self._refresh_protection_catalog)
        self._protection_downstream.currentIndexChanged.connect(self._refresh_binding_choices)
        self._protection_upstream.currentIndexChanged.connect(self._refresh_binding_choices)
        self._protection_scenario_rows: list[tuple[str, str, str, str, str]] = []
        self._protection_scenario_list = QListWidget(self)
        self._protection_scenario_list.setMaximumHeight(100)
        self._add_protection_scenario = QPushButton("Add Fault Scenario", self)
        self._remove_protection_scenario = QPushButton("Remove Selected Scenario", self)
        self._add_protection_scenario.clicked.connect(self._add_protection_fault_scenario)
        self._remove_protection_scenario.clicked.connect(self._remove_protection_fault_scenario)
        self._protection_coordination_rows: list[tuple[str, str, str, str, str, str]] = []
        self._protection_coordination_list = QListWidget(self)
        self._protection_coordination_list.setMaximumHeight(100)
        self._add_protection_pair = QPushButton("Add Coordination Pair", self)
        self._remove_protection_pair = QPushButton("Remove Selected Pair", self)
        self._add_protection_pair.clicked.connect(self._add_protection_coordination_pair)
        self._remove_protection_pair.clicked.connect(self._remove_protection_coordination_pair)

        # Keep numeric study inputs editable as text while rejecting non-numeric
        # keystrokes early. Application/StudyService validation remains authoritative.
        for control, minimum, maximum, decimals, hint in (
            (self._base_mva, 1e-9, 1e9, 8, "Positive system base in MVA."),
            (self._fault_r, 0.0, 1e9, 8, "Non-negative fault resistance in ohms."),
            (self._fault_x, 0.0, 1e9, 8, "Non-negative fault reactance in ohms."),
            (self._end_time, 1e-9, 1e9, 8, "Positive transient simulation end time in seconds."),
            (self._dt, 1e-9, 1e9, 10, "Positive transient integration time step in seconds."),
        ):
            control.setValidator(QDoubleValidator(minimum, maximum, decimals, control))
            control.setMinimumWidth(150)
            control.setToolTip(hint)
        self._case_name.setMinimumWidth(150)
        self._pv_buses.setMinimumWidth(150)
        self._case_name.setToolTip("Optional descriptive name for this study case.")
        self._pv_buses.setToolTip(
            "Optional comma-separated Bus IDs for PV bus definitions; use IDs from the current network."
        )

        form = QFormLayout()
        form.addRow("Case name", self._case_name)
        form.addRow("Study type", self._study_type)
        form.addRow("Slack Bus (PF / transient init.)", self._slack_bus)
        form.addRow("PV Bus IDs (comma-separated)", self._pv_buses)
        form.addRow("System base MVA", self._base_mva)
        form.addRow("Fault Bus (short-circuit)", self._fault_bus)
        form.addRow("Fault type", self._fault_type)
        form.addRow("Fault resistance (Ω)", self._fault_r)
        form.addRow("Fault reactance (Ω)", self._fault_x)
        form.addRow("Transient end time (s)", self._end_time)
        form.addRow("Transient step (s)", self._dt)
        form.addRow("Protection evaluation time (s)", self._protection_time)
        form.addRow("Protection evaluation step (s)", self._protection_dt)
        form.addRow("Protection scenario ID", self._protection_scenario_id)
        form.addRow("Protection fault Bus", self._protection_fault_bus)
        form.addRow("Protection fault type", self._protection_fault_type)
        form.addRow("Protection fault resistance (Ω)", self._protection_fault_r)
        form.addRow("Protection fault reactance (Ω)", self._protection_fault_x)
        form.addRow("Configured fault scenarios", self._protection_scenario_list)
        form.addRow(self._add_protection_scenario, self._remove_protection_scenario)

        form.addRow("Downstream function ID", self._protection_downstream)
        form.addRow("Downstream measurement binding ID", self._protection_downstream_binding)
        form.addRow("Upstream function ID", self._protection_upstream)
        form.addRow("Upstream measurement binding ID", self._protection_upstream_binding)
        form.addRow("Downstream breaker clearing time (s)", self._protection_breaker_time)
        form.addRow("Required CTI (s)", self._protection_cti)
        form.addRow("Configured coordination pairs", self._protection_coordination_list)
        form.addRow(self._add_protection_pair, self._remove_protection_pair)
        self._create = QPushButton("Create Study Case", self)
        self._create.clicked.connect(self._create_study_case)

        self._result_heading = QLabel("Study Results", self)
        self._result_list = QListWidget(self)
        self._comparison_table = QTableWidget(self)
        self._comparison_table.setColumnCount(5)
        self._comparison_table.setHorizontalHeaderLabels(("Electrical Quantity", "Left", "Right", "Delta (R-L)", "Unit / Base"))
        self._comparison_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._comparison_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._comparison_table.setVisible(False)
        self._transient_result_view = TransientResultViewWidget(self)
        self._archive_heading = QLabel("Archived Executions", self)
        self._archive_search = QLineEdit(self)
        self._archive_search.setPlaceholderText("Search archived Study Case, type, status or record ID…")
        self._archive_search_handler: Callable[[str], object] | None = None
        self._archive_list = QListWidget(self)
        self._archive_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self._archive_selection_handler: Callable[[UUID | None], object] | None = None
        self._archive_comparison_handler: Callable[[tuple[UUID, ...]], object] | None = None
        self._archive_rows: tuple[object, ...] = ()
        self._compare_archive = QPushButton("Compare Selected Executions", self)
        self._compare_archive.clicked.connect(self._compare_selected_archives)
        self._compare_archive.setEnabled(False)
        self._run = QPushButton("Run Study", self)
        self._run.clicked.connect(self._run_selected)
        self._run_draft = QPushButton("Run Draft Study", self)
        self._run_draft.setToolTip(
            "Run Power Flow or Short-Circuit on an isolated snapshot of the active SLD document draft."
        )
        self._run_draft.setEnabled(False)
        self._run_draft.clicked.connect(self._run_selected_draft)
        self._cancel = QPushButton("Cancel Study", self)
        self._cancel.setEnabled(False)
        self._cancel.clicked.connect(self._cancel_active_study)
        self._list.currentRowChanged.connect(self._on_case_selected)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Create Study Case", self))
        layout.addLayout(form)
        layout.addWidget(self._create)
        layout.addWidget(self._list)
        layout.addWidget(self._run)
        layout.addWidget(self._run_draft)
        layout.addWidget(self._cancel)
        layout.addWidget(self._result_heading)
        layout.addWidget(self._result_list)
        layout.addWidget(self._comparison_table)
        layout.addWidget(self._transient_result_view)
        layout.addWidget(self._archive_heading)
        layout.addWidget(self._archive_search)
        layout.addWidget(self._archive_list)
        layout.addWidget(self._compare_archive)
        self._archive_list.currentRowChanged.connect(self._on_archive_selected)
        self._archive_list.itemSelectionChanged.connect(self._update_archive_comparison_enabled)
        self._archive_search.textChanged.connect(self._on_archive_search_changed)
        self.set_result_details("Select a completed study to inspect its results.", ())

    def set_available_buses(self, bus_ids: Iterable[str]) -> None:
        """Refresh Bus choices from the Application network read model."""
        normalized = tuple(sorted({str(bus_id).strip() for bus_id in bus_ids if str(bus_id).strip()}))
        for combo in (self._slack_bus, self._fault_bus, self._protection_fault_bus):
            previous = combo.currentText()
            existing = tuple(combo.itemText(index) for index in range(1, combo.count()))
            if existing == normalized:
                continue
            combo.clear()
            combo.addItem("Select Bus")
            combo.addItems(normalized)
            if previous in normalized:
                combo.setCurrentText(previous)

    def set_cases(self, cases: Iterable[object]) -> None:
        previous_id = self.selected_case_id()
        self._case_rows = tuple(cases)
        previous_signal_state = self._list.blockSignals(True)
        try:
            self._list.clear()
            labels = []
            for row in self._case_rows:
                study_type = str(getattr(row, "study_type", "study"))
                status = str(getattr(row, "status", "unknown"))
                status_label = {"started": "running", "ready": "ready"}.get(status, status)
                freshness = "" if bool(getattr(row, "current", True)) else " [STALE]"
                display_name = str(getattr(row, "display_name", study_type))
                message = str(getattr(row, "message", "") or "")
                suffix = f" — {message}" if message else ""
                labels.append(f"{display_name} [{status_label}]{freshness}{suffix}")
            self._list.addItems(tuple(labels))
            for index, row in enumerate(self._case_rows):
                details = tuple(getattr(row, "details", ()) or ())
                message = str(getattr(row, "message", "") or "")
                tooltip_lines = [
                    f"Study Case: {getattr(row, 'display_name', 'Study')}",
                    f"Type: {getattr(row, 'study_type', 'unknown')}",
                    f"Status: { {'started': 'running', 'ready': 'ready'}.get(str(getattr(row, 'status', 'unknown')), str(getattr(row, 'status', 'unknown'))) }",
                    f"Revision freshness: {'CURRENT' if bool(getattr(row, 'current', True)) else 'STALE'}",
                ]
                if message:
                    tooltip_lines.append(f"Status detail: {message}")
                tooltip_lines.extend(details)
                self._list.item(index).setToolTip("\n".join(tooltip_lines))
            restored_index = next((i for i, row in enumerate(self._case_rows)
                                   if getattr(row, "study_id", None) == previous_id), -1)
            if restored_index >= 0:
                self._list.setCurrentRow(restored_index)
            elif self._case_rows:
                self._list.setCurrentRow(0)
        finally:
            self._list.blockSignals(previous_signal_state)
        self._on_case_selected(self._list.currentRow())
        if not self._case_rows:
            self.set_result_details("No study results are available.", ())

    def set_create_handler(self, handler: Callable[..., object] | None) -> None:
        self._create_handler = handler
        owner = getattr(handler, "__self__", None) if handler is not None else None
        catalog_provider = getattr(owner, "read_protection_authoring_catalog", None)
        if callable(catalog_provider):
            self.set_protection_catalog_handler(catalog_provider)

    def set_protection_catalog_handler(
        self,
        handler: Callable[[], tuple[tuple[object, ...], tuple[object, ...]]] | None,
    ) -> None:
        """Connect the Application-backed Protection read-model provider."""
        self._protection_catalog_handler = handler
        self._refresh_protection_catalog()

    def _refresh_protection_catalog(self, *_args: object) -> None:
        if str(self._study_type.currentData()) != "protection":
            return
        if self._protection_catalog_handler is None:
            return
        try:
            functions, bindings = self._protection_catalog_handler()
        except Exception:
            functions, bindings = (), ()
        self._protection_functions = tuple(functions)
        self._protection_bindings = tuple(bindings)
        for control in (self._protection_downstream, self._protection_upstream):
            control.clear()
            control.addItem("Select Protection function…", None)
            for item in self._protection_functions:
                element_id = str(getattr(item, "element_id", "")).strip()
                if not element_id:
                    continue
                label = (
                    f"{getattr(item, 'name', '')} "
                    f"({getattr(item, 'function_code', '')}) — Relay {getattr(item, 'relay_id', '')} "
                    f"[{element_id}]"
                )
                control.addItem(label, element_id)
        self._refresh_binding_choices()

    def _refresh_binding_choices(self, *_args: object) -> None:
        for control, function_control in (
            (self._protection_downstream_binding, self._protection_downstream),
            (self._protection_upstream_binding, self._protection_upstream),
        ):
            selected_function = function_control.currentData()
            control.clear()
            control.addItem("Select measurement binding…", None)
            for item in self._protection_bindings:
                if str(getattr(item, "protection_element_id", "")) != str(selected_function or ""):
                    continue
                binding_id = str(getattr(item, "binding_id", "")).strip()
                if not binding_id:
                    continue
                endpoint = getattr(item, "source_endpoint_reference", {})
                endpoint_label = str(dict(endpoint)) if hasattr(endpoint, "items") else str(endpoint)
                label = (
                    f"{getattr(item, 'measurement_type', '')} "
                    f"{getattr(item, 'phase_or_sequence', '')} / {getattr(item, 'electrical_side', '')} — "
                    f"Instrument {getattr(item, 'instrument_id', '')} "
                    f"({getattr(item, 'instrument_ratio', '')}) — "
                    f"Channel {getattr(item, 'channel_id', '')} / RelayInput {getattr(item, 'relay_input_id', '')} — "
                    f"Source {getattr(item, 'source_equipment_id', '')} {endpoint_label} [{binding_id}]"
                )
                control.addItem(label, binding_id)


    def set_run_handler(self, handler: Callable[[UUID], object] | None) -> None:
        self._run_handler = handler

    def set_run_draft_handler(self, handler: Callable[[UUID], object] | None) -> None:
        self._run_draft_handler = handler
        self._update_draft_run_enabled()

    def set_cancel_handler(self, handler: Callable[[UUID], bool] | None) -> None:
        self._cancel_handler = handler

    def set_run_error_handler(self, handler: Callable[[BaseException], object] | None) -> None:
        self._run_error_handler = handler

    def set_result_selection_handler(self, handler: Callable[[UUID | None], object] | None) -> None:
        self._result_selection_handler = handler
        if handler is not None:
            self._apply_selected_result(handler(self.selected_case_id()))

    def _apply_selected_result(self, selected_result: object) -> None:
        """Render an Application StudyResultReadModel when returned by the host."""
        if selected_result is None:
            return
        value = getattr(selected_result, "value", selected_result)
        if getattr(selected_result, "study_type", None) == "protection" or hasattr(value, "fault_scenarios"):
            self.set_protection_study_result(value)

    def set_archive_search_handler(
        self, handler: Callable[[str], object] | None
    ) -> None:
        self._archive_search_handler = handler
        if handler is not None:
            handler(self._archive_search.text())

    def _on_archive_search_changed(self, value: str) -> None:
        if self._archive_search_handler is not None:
            self._archive_search_handler(str(value))

    def set_archived_results(self, records: Iterable[object]) -> None:
        """Render durable execution history independently from active Study Cases."""
        previous_id = self.selected_archived_record_id()
        self._archive_rows = tuple(records)
        blocked = self._archive_list.blockSignals(True)
        try:
            self._archive_list.clear()
            for row in self._archive_rows:
                label = (
                    f"{getattr(row, 'study_type', 'study')} "
                    f"[{getattr(row, 'status', 'unknown')}] — "
                    f"{getattr(row, 'saved_at', '')} — "
                    f"{str(getattr(row, 'record_id', ''))[:8]}"
                )
                self._archive_list.addItem(label)
                item = self._archive_list.item(self._archive_list.count() - 1)
                item.setData(32, getattr(row, "record_id", None))
                tooltip = [
                    f"Archive record: {getattr(row, 'record_id', 'unknown')}",
                    f"Saved at (UTC): {getattr(row, 'saved_at', 'unknown')}",
                    f"Study Case: {getattr(row, 'study_id', 'unknown')}",
                    f"Project: {getattr(row, 'project_id', 'unknown')}",
                    f"Activation generation: {getattr(row, 'activation_generation', 'unknown')}",
                    f"Source revision: {getattr(row, 'source_revision', 'unknown')}",
                    f"Study type/status: {getattr(row, 'study_type', 'unknown')} / {getattr(row, 'status', 'unknown')}",
                ]
                message = str(getattr(row, "message", "") or "").strip()
                if message:
                    tooltip.append(f"Message: {message}")
                item.setToolTip("\n".join(tooltip))
            restored = next((
                index for index, row in enumerate(self._archive_rows)
                if getattr(row, "record_id", None) == previous_id
            ), -1)
            if restored >= 0:
                self._archive_list.setCurrentRow(restored)
        finally:
            self._archive_list.blockSignals(blocked)
        self._update_archive_comparison_enabled()

    def set_archive_selection_handler(
        self, handler: Callable[[UUID | None], object] | None
    ) -> None:
        self._archive_selection_handler = handler
        if handler is not None:
            handler(self.selected_archived_record_id())

    def set_archive_comparison_handler(
        self, handler: Callable[[tuple[UUID, ...]], object] | None
    ) -> None:
        self._archive_comparison_handler = handler
        self._update_archive_comparison_enabled()

    def _update_archive_comparison_enabled(self) -> None:
        selected_count = len(self.selected_archived_record_ids())
        self._compare_archive.setEnabled(
            self._archive_comparison_handler is not None and selected_count == 2
        )
        self._compare_archive.setToolTip(
            "Select exactly two archived executions to compare their provenance and compatible numerical values."
            if selected_count == 2
            else "Select exactly two archived executions to enable comparison."
        )

    def selected_archived_record_ids(self) -> tuple[UUID, ...]:
        values = []
        for item in self._archive_list.selectedItems():
            value = item.data(32)
            if isinstance(value, UUID):
                values.append(value)
        return tuple(values)

    def _compare_selected_archives(self) -> None:
        if self._archive_comparison_handler is not None:
            self._archive_comparison_handler(self.selected_archived_record_ids())

    def selected_archived_record_id(self) -> UUID | None:
        item = self._archive_list.currentItem()
        value = item.data(32) if item is not None else None
        return value if isinstance(value, UUID) else None

    def _on_archive_selected(self, _index: int) -> None:
        self._update_archive_comparison_enabled()
        if self._archive_selection_handler is not None:
            self._archive_selection_handler(self.selected_archived_record_id())

    def set_transient_playback_frame_handler(self, handler) -> None:
        """Bind a read-only consumer for exact transient playback frames."""
        self._transient_result_view.set_playback_frame_handler(handler)

    def set_transient_result(self, result: TransientResultPresentationReadModel) -> None:
        """Display complete aligned transient samples and their event timeline."""
        self._comparison_table.setRowCount(0)
        self._comparison_table.setVisible(False)
        self._result_heading.setText(
            "Archived Transient Stability Result"
            if result.historical
            else "Transient Stability Result"
        )
        self._result_list.clear()
        self._result_list.addItem(
            "Complete engineering series and event history are shown below."
        )
        self._transient_result_view.set_result(result)
        self._transient_result_view.setVisible(True)


    def set_archive_comparison_result(self, result: object) -> None:
        """Render the Application comparison read model without recalculating values."""
        self._transient_result_view.clear_result()
        self._result_heading.setText("Archived Study Execution Comparison")
        self._result_list.clear()
        left = getattr(result, "left", None)
        right = getattr(result, "right", None)
        summary = (
            f"Compatibility: {'COMPATIBLE' if getattr(result, 'compatible', False) else 'INCOMPATIBLE'}",
            str(getattr(result, "compatibility_message", "")),
            f"Same source revision: {getattr(result, 'same_source_revision', 'unknown')}",
            f"Same activation generation: {getattr(result, 'same_activation_generation', 'unknown')}",
            f"Numerical comparison: {getattr(result, 'numeric_comparison_status', 'unknown')}",
        )
        for line in summary:
            self._result_list.addItem(line)
        for label, record in (("LEFT", left), ("RIGHT", right)):
            if record is None:
                continue
            for line in (
                f"{label} — Study Case: {getattr(record, 'study_id', 'unknown')}",
                f"{label} — Project: {getattr(record, 'project_id', 'unknown')}",
                f"{label} — Record / saved: {getattr(record, 'record_id', 'unknown')} / {getattr(record, 'saved_at', 'unknown')}",
                f"{label} — Type / status: {getattr(record, 'study_type', 'unknown')} / {getattr(record, 'status', 'unknown')}",
                f"{label} — Activation / source revision: {getattr(record, 'activation_generation', 'unknown')} / {getattr(record, 'source_revision', 'unknown')}",
            ):
                self._result_list.addItem(line)
        deltas = tuple(getattr(result, "numeric_deltas", ()) or ())
        self._comparison_table.setRowCount(len(deltas))
        for row_index, delta in enumerate(deltas):
            values = (
                getattr(delta, "path", "—"),
                getattr(delta, "left_value", "—"),
                getattr(delta, "right_value", "—"),
                getattr(delta, "delta", "—"),
                " / ".join(str(value) for value in (getattr(delta, "unit", None), getattr(delta, "base", None)) if value not in (None, "")) or "—",
            )
            for column, value in enumerate(values):
                self._comparison_table.setItem(row_index, column, QTableWidgetItem(str(value)))
        self._comparison_table.setVisible(bool(deltas))
        self._comparison_table.resizeColumnsToContents()

    def set_result_details(self, title: str, lines: Iterable[str]) -> None:
        self._comparison_table.setRowCount(0)
        self._comparison_table.setVisible(False)
        self._transient_result_view.clear_result()
        self._result_heading.setText(str(title))
        self._result_list.clear()
        values = tuple(str(line) for line in lines)
        self._result_list.addItems(values if values else ("No numerical result payload is available.",))

    def set_protection_study_result(self, result: object) -> None:
        """Render each Protection fault scenario as an independently traceable result group.

        The supplied value is the canonical ProtectionStudyResult carried by
        the Application StudyResultReadModel; this widget formats it but does
        not recalculate or reinterpret engineering values.
        """
        scenarios = tuple(getattr(result, "fault_scenarios", ()) or ())
        if not scenarios:
            self.set_result_details(
                "Protection Study Result",
                (
                    f"Status: {getattr(result, 'status', 'unknown')}",
                    "No detached fault-scenario results are present; inspect the live measurement-snapshot execution.",
                    *tuple(str(item) for item in (getattr(result, "diagnostics", ()) or ())),
                ),
            )
            return

        lines = [
            f"Study: {getattr(result, 'study_id', 'unknown')}",
            f"Project: {getattr(result, 'project_id', 'unknown')}",
            f"Overall status: {getattr(result, 'status', 'unknown')}",
            f"Fault scenarios: {len(scenarios)}",
            "",
        ]
        for index, scenario in enumerate(scenarios, start=1):
            configuration = getattr(scenario, "configuration", None)
            short_circuit = getattr(scenario, "short_circuit_result", None)
            execution = getattr(scenario, "execution", None)
            scenario_id = str(getattr(scenario, "scenario_id", "unknown"))
            fault_type = getattr(configuration, "fault_type", "unknown")
            fault_type = getattr(fault_type, "value", fault_type)
            impedance = getattr(configuration, "fault_impedance", None)
            lines.extend((
                f"SCENARIO {index}: {scenario_id}",
                f"  Fault: {fault_type} at Bus {getattr(configuration, 'fault_bus_id', 'unknown')}",
                f"  Fault impedance: {impedance!s}",
                f"  Calculation: {getattr(getattr(short_circuit, 'status', 'unknown'), 'value', getattr(short_circuit, 'status', 'unknown'))}",
                f"  Short-circuit successful: {bool(getattr(short_circuit, 'success', False))}",
                f"  Measurement contributions complete: {bool(getattr(scenario, 'measurement_contributions_complete', False))}",
                f"  Relay evaluation completed: {bool(getattr(scenario, 'relay_evaluation_completed', False))}",
            ))
            decisions = tuple(getattr(execution, "decisions", ()) or ())
            lines.append(f"  Relay decisions: {len(decisions)}")
            for decision in decisions:
                lines.append(
                    "    "
                    f"Function {getattr(decision, 'element_id', 'unknown')} "
                    f"(Relay {getattr(decision, 'relay_id', 'unknown')}): "
                    f"{getattr(decision, 'operation', getattr(decision, 'status', 'decision recorded'))}; "
                    f"actionable={bool(getattr(decision, 'actionable', False))}"
                )
            execution_diagnostics = tuple(getattr(execution, "diagnostics", ()) or ())
            for diagnostic in execution_diagnostics:
                lines.append(f"    Relay diagnostic: {diagnostic}")

            coordination = getattr(scenario, "coordination_report", None)
            grades = tuple(getattr(coordination, "grades", ()) or ())
            lines.append(f"  Coordination grades: {len(grades)}")
            for grade in grades:
                lines.append(
                    "    "
                    f"{getattr(grade, 'downstream_function_id', 'unknown')} → "
                    f"{getattr(grade, 'upstream_function_id', 'unknown')}: "
                    f"{getattr(grade, 'status', 'unknown')}; "
                    f"available CTI={getattr(grade, 'available_cti_s', None)!s} s; "
                    f"required CTI={getattr(grade, 'required_cti_s', None)!s} s"
                )
            for diagnostic in tuple(getattr(scenario, "coordination_diagnostics", ()) or ()):
                lines.append(f"    Coordination diagnostic: {diagnostic}")
            for diagnostic in tuple(getattr(scenario, "transient_coordination_diagnostics", ()) or ()):
                lines.append(f"    Transient coordination diagnostic: {diagnostic}")
            lines.extend(f"  Scenario diagnostic: {item}" for item in tuple(getattr(scenario, "diagnostics", ()) or ()))
            lines.append("")

        self.set_result_details("Protection Study — Scenario Results", lines)

    def select_case(self, study_id: UUID) -> None:
        index = next((i for i, row in enumerate(self._case_rows)
                      if getattr(row, "study_id", None) == study_id), -1)
        if index >= 0:
            self._list.setCurrentRow(index)

    def selected_case(self) -> object | None:
        index = self._list.currentRow()
        return self._case_rows[index] if 0 <= index < len(self._case_rows) else None

    def selected_case_id(self) -> UUID | None:
        row = self.selected_case()
        study_id = getattr(row, "study_id", None) if row is not None else None
        return study_id if isinstance(study_id, UUID) else None

    def _on_case_selected(self, _index: int) -> None:
        self._update_draft_run_enabled()
        if self._result_selection_handler is not None:
            self._apply_selected_result(self._result_selection_handler(self.selected_case_id()))

    def _update_draft_run_enabled(self) -> None:
        row = self.selected_case()
        supported = getattr(row, "study_type", None) in {"power_flow", "short_circuit"}
        self._run_draft.setEnabled(
            self._run_future is None
            and self._run_draft_handler is not None
            and supported
        )

    def _add_protection_fault_scenario(self) -> None:
        scenario_id = self._protection_scenario_id.text().strip()
        bus_id = self._protection_fault_bus.currentText().strip()
        if not scenario_id or not bus_id:
            return
        row = (
            scenario_id,
            bus_id,
            str(self._protection_fault_type.currentData()),
            self._protection_fault_r.text().strip() or "0",
            self._protection_fault_x.text().strip() or "0",
        )
        if any(existing[0] == scenario_id for existing in self._protection_scenario_rows):
            return
        self._protection_scenario_rows.append(row)
        self._protection_scenario_list.addItem(
            f"{scenario_id} | {bus_id} | {row[2]} | R={row[3]} Ω | X={row[4]} Ω"
        )
        self._protection_scenario_id.clear()

    def _remove_protection_fault_scenario(self) -> None:
        index = self._protection_scenario_list.currentRow()
        if index < 0 or index >= len(self._protection_scenario_rows):
            return
        self._protection_scenario_rows.pop(index)
        self._protection_scenario_list.takeItem(index)

    def _add_protection_coordination_pair(self) -> None:
        values = (
            str(self._protection_downstream.currentData() or "").strip(),
            str(self._protection_downstream_binding.currentData() or "").strip(),
            str(self._protection_upstream.currentData() or "").strip(),
            str(self._protection_upstream_binding.currentData() or "").strip(),
            self._protection_breaker_time.text().strip(),
            self._protection_cti.text().strip(),
        )
        if not all(values):
            return
        self._protection_coordination_rows.append(values)
        self._protection_coordination_list.addItem(
            f"{values[0]} [{values[1]}] → {values[2]} [{values[3]}] | clearing={values[4]} s | CTI={values[5]} s"
        )
        for control in (
            self._protection_downstream, self._protection_downstream_binding,
            self._protection_upstream, self._protection_upstream_binding,
        ):
            control.setCurrentIndex(0)
        self._protection_breaker_time.clear()
        self._protection_cti.clear()

    def _remove_protection_coordination_pair(self) -> None:
        index = self._protection_coordination_list.currentRow()
        if index < 0 or index >= len(self._protection_coordination_rows):
            return
        self._protection_coordination_rows.pop(index)
        self._protection_coordination_list.takeItem(index)

    def _create_study_case(self) -> None:
        if self._create_handler is None:
            return
        created = self._create_handler(
            str(self._study_type.currentData()),
            self._case_name.text(),
            self._slack_bus.currentText(),
            tuple(v.strip() for v in self._pv_buses.text().split(",") if v.strip()),
            self._base_mva.text(),
            self._fault_bus.currentText(),
            str(self._fault_type.currentData()),
            self._fault_r.text().strip() or "0",
            self._fault_x.text().strip() or "0",
            self._end_time.text(),
            self._dt.text(),
            self._protection_time.text(),
            self._protection_dt.text(),
            self._protection_scenario_id.text(),
            self._protection_fault_bus.currentText(),
            str(self._protection_fault_type.currentData()),
            self._protection_fault_r.text().strip() or "0",
            self._protection_fault_x.text().strip() or "0",
            str(self._protection_downstream.currentData() or ""),
            str(self._protection_downstream_binding.currentData() or ""),
            str(self._protection_upstream.currentData() or ""),
            str(self._protection_upstream_binding.currentData() or ""),
            self._protection_breaker_time.text(),
            self._protection_cti.text(),
            tuple(self._protection_scenario_rows),
            tuple(self._protection_coordination_rows),
        )
        if created is not None:
            self._case_name.clear()
            self._pv_buses.clear()
            self._protection_scenario_rows.clear()
            self._protection_scenario_list.clear()
            self._protection_coordination_rows.clear()
            self._protection_coordination_list.clear()

    def _start_run(
        self,
        study_id: UUID | None,
        handler: Callable[[UUID], object] | None,
        button: QPushButton,
    ) -> None:
        if study_id is None or handler is None or self._run_future is not None:
            return
        submitted = handler(study_id)
        if not callable(getattr(submitted, "done", None)):
            return
        self._run_future = submitted
        self._active_study_id = study_id
        self._active_run_button = button
        self._run.setEnabled(False)
        self._run_draft.setEnabled(False)
        button.setText("Study queued…")
        self._cancel.setEnabled(True)
        self._run_timer.start()

    def _run_selected(self) -> None:
        self._start_run(self.selected_case_id(), self._run_handler, self._run)

    def _run_selected_draft(self) -> None:
        self._start_run(self.selected_case_id(), self._run_draft_handler, self._run_draft)

    def _cancel_active_study(self) -> None:
        study_id = self._active_study_id
        if study_id is None or self._cancel_handler is None:
            return
        self._cancel.setEnabled(False)
        if self._cancel_handler(study_id):
            self._cancel.setText("Cancellation Requested")
        else:
            self._cancel.setEnabled(True)

    def _poll_run_future(self) -> None:
        future = self._run_future
        if future is None or not future.done():
            return
        self._run_timer.stop()
        self._run_future = None
        self._active_study_id = None
        active_button = self._active_run_button or self._run
        self._active_run_button = None
        try:
            result = future.result()
        except Exception as exc:
            if self._run_error_handler is not None:
                self._run_error_handler(exc)
            active_button.setText("Study failed")
            active_button.setToolTip(str(exc))
        else:
            status = str(getattr(result, "status", "")).strip().lower()
            message = str(getattr(result, "message", "") or "").strip()
            terminal_labels = {
                "completed": "Study completed",
                "cancelled": "Study cancelled",
                "failed": "Study failed",
            }
            label = terminal_labels.get(status, "Study finished")
            active_button.setText(label)
            active_button.setToolTip(message or f"StudyService terminal status: {status or 'not reported'}.")
        self._cancel.setEnabled(False)
        self._cancel.setText("Cancel Study")
        self._run.setEnabled(True)
        self._update_draft_run_enabled()


__all__ = ["StudyCasesPanelWidget"]
