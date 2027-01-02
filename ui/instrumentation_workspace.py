# ============================================================
# File: ui/instrumentation_workspace.py
# GridForge V2 — Instrumentation Equipment Projection
# ============================================================

"""Read-only Instrumentation workspace over Application/Core identities."""

from __future__ import annotations

from ui.core.qt import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Signal
from core.application.commands.measurement_commands import CreateTemperatureMeasurementChannelCommand
from plugins.transformer.profile import TransformerProfile, TransformerFamily, InsulationSystem, CoolingMethod
from plugins.transformer.measurement_binding import TransformerMeasurementBinding
from plugins.transformer.telemetry import build_transformer_channel_catalogue_for_core
import math
from core.application.events import (
    ElementCreated, ElementRemoved, ElementUpdated, NetworkChanged,
    NetworkCommitted, ProjectClosed, ProjectLoaded, ProjectTransitionFailed,
    TopologyChanged, MeasurementChannelChanged, AcquisitionAdapterChanged,
    AcquisitionProfileChanged, TemperatureInstrumentInventoryChanged,
    InstrumentationWiringChanged, ProtectionChanged,
    ControlComponentCreated, ControlComponentUpdated, ControlComponentRemoved,
    ControlConnectionCreated, ControlConnectionRemoved, TransformerProfileChanged,
    ControlDependencyCreated, ControlDependencyRemoved, ControlProgramChanged,
)


class InstrumentationWorkspace(QWidget):
    """Project-scoped RTD/Thermocouple projection; never owns Core equipment or wiring."""

    refresh_requested = Signal()

    # The workspace composes a read-through sensor/channel/consumer projection.
    # Every owning domain invalidates presentation; none of these events mutates data.
    _EVENT_TYPES = (
        ElementCreated, ElementRemoved, ElementUpdated, NetworkChanged,
        NetworkCommitted, TopologyChanged, ProjectLoaded, ProjectClosed,
        ProjectTransitionFailed, MeasurementChannelChanged, AcquisitionAdapterChanged,
        AcquisitionProfileChanged, TemperatureInstrumentInventoryChanged,
        InstrumentationWiringChanged, ProtectionChanged, ControlComponentCreated,
        ControlComponentUpdated, ControlComponentRemoved, ControlConnectionCreated,
        ControlConnectionRemoved, ControlDependencyCreated, ControlDependencyRemoved,
        ControlProgramChanged,
    )

    def __init__(self, *, application, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if (
            application is None
            or not callable(getattr(application, "read_instrumentation_equipment", None))
            or not callable(getattr(application, "read_instrumentation_acquisition_status", None))
        ):
            raise TypeError("InstrumentationWorkspace requires Application instrumentation equipment and acquisition read models.")
        self._application = application
        self._disposed = False
        self._subscriptions: list[tuple[type, object]] = []
        self._equipment_items: dict[str, Any] = {}
        self._scope_label = QLabel("Instrumentation inventory", self)
        self._scope_label.setObjectName("InstrumentationProjectScope")
        self._refresh_button = QPushButton("Refresh inventory and acquisition status", self)
        self._refresh_button.clicked.connect(self.refresh)
        self._author_sensor_selector = QComboBox(self)
        self._author_sensor_selector.setObjectName("TemperatureChannelSourceSensor")
        self._author_sensor_selector.setAccessibleName("Core RTD or Thermocouple source")
        self._author_sensor_selector.setAccessibleDescription(
            "Choose an existing canonical Core RTD or Thermocouple. This action does not create sensor equipment."
        )
        self._author_terminal_selector = QComboBox(self)
        self._author_terminal_selector.setObjectName("TemperatureChannelSourceTerminal")
        self._author_terminal_selector.setAccessibleName("Temperature sensor terminal")
        self._author_terminal_selector.setAccessibleDescription(
            "Choose one existing terminal role from the selected Core sensor."
        )
        self._authoring_status = QLabel("Select a Core temperature sensor to author its MeasurementChannel and acquisition profile.", self)
        self._authoring_status.setObjectName("TemperatureChannelAuthoringStatus")
        self._authoring_status.setWordWrap(True)
        self._create_temperature_channel = QPushButton("Create temperature channel + acquisition profile", self)
        self._create_temperature_channel.setObjectName("CreateTemperatureMeasurementChannel")
        self._create_temperature_channel.setEnabled(False)
        self._author_sensor_selector.currentIndexChanged.connect(self._update_author_terminal_choices)
        self._author_terminal_selector.currentIndexChanged.connect(self._update_authoring_controls)
        self._create_temperature_channel.clicked.connect(self._author_temperature_channel)
        self._transformer_selector = QComboBox(self)
        self._transformer_selector.setObjectName("TransformerMonitoringProfileSelector")
        self._transformer_selector.setAccessibleName("Core transformer for monitoring profile authoring")
        self._transformer_profile_button = QPushButton("Configure transformer monitoring profile", self)
        self._transformer_profile_button.setObjectName("ConfigureTransformerMonitoringProfile")
        self._transformer_profile_button.setAccessibleName("Configure transformer monitoring profile")
        self._transformer_profile_button.clicked.connect(self._author_transformer_profile)
        self._transformer_binding_button = QPushButton("Bind telemetry MeasurementChannel", self)
        self._transformer_binding_button.setObjectName("BindTransformerTelemetryMeasurementChannel")
        self._transformer_binding_button.setAccessibleName("Bind transformer telemetry to MeasurementChannel")
        self._transformer_binding_button.clicked.connect(self._author_transformer_binding)
        self._transformer_binding_remove_button = QPushButton("Remove telemetry binding", self)
        self._transformer_binding_remove_button.setObjectName("RemoveTransformerTelemetryMeasurementChannelBinding")
        self._transformer_binding_remove_button.setAccessibleName("Remove transformer telemetry binding")
        self._transformer_binding_remove_button.clicked.connect(self._remove_transformer_binding)
        self._transformer_profile_status = QLabel("Select a Core Transformer to author its construction and monitoring profile.", self)
        self._transformer_profile_status.setObjectName("TransformerMonitoringProfileStatus")
        self._transformer_profile_status.setWordWrap(True)
        self._instrument_selector = QComboBox(self)
        self._instrument_selector.setObjectName("TemperatureCommissioningInstrumentSelector")
        self._instrument_selector.setAccessibleName("Temperature instrument for commissioning")
        self._instrument_selector.setAccessibleDescription(
            "Select an existing temperature instrument to inspect and manage its commissioning record."
        )
        self._commissioning_status = QLabel("No temperature instrument selected.", self)
        self._commissioning_status.setObjectName("TemperatureCommissioningStatus")
        self._commissioning_status.setAccessibleName("Temperature instrument commissioning status")
        self._commissioning_status.setWordWrap(True)
        self._commissioning_reason = QLineEdit(self)
        self._commissioning_reason.setObjectName("TemperatureCommissioningRevocationReason")
        self._commissioning_reason.setPlaceholderText("Reason required for revocation")
        self._commissioning_reason.setAccessibleName("Temperature commissioning revocation reason")
        self._approve_commissioning = QPushButton("Approve commissioning", self)
        self._approve_commissioning.setObjectName("ApproveTemperatureCommissioning")
        self._revoke_commissioning = QPushButton("Revoke commissioning", self)
        self._revoke_commissioning.setObjectName("RevokeTemperatureCommissioning")
        self._instrument_details: dict[str, Any] = {}
        self._instrument_selector.currentIndexChanged.connect(self._update_commissioning_controls)
        self._approve_commissioning.clicked.connect(self._approve_selected_instrument)
        self._revoke_commissioning.clicked.connect(self._revoke_selected_instrument)
        self._table = QTableWidget(0, 32, self)
        self._table.setObjectName("InstrumentationEquipmentTerminalTable")
        self._table.setHorizontalHeaderLabels((
            "Equipment", "Equipment ID", "Equipment incarnation", "Type",
            "Configuration", "In service", "Terminal index", "Terminal role",
            "Terminal identity key", "Core endpoint", "Measurement channel",
            "Acquisition profile", "Adapter ID", "Adapter registered",
            "Channel quality", "Sample validity", "Sample age (s)",
            "Latest producer diagnostic", "Physical source family",
            "Physical interface", "Interface quantity", "Interface unit",
            "Installation", "Monitored equipment", "Monitored point",
            "Physical source status", "Acquisition status", "Route health",
            "Live sample", "Control / Protection consumers", "Reconciliation",
            "Commissioning history",
        ))
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._scope_label)
        layout.addWidget(self._refresh_button)
        authoring_selection = QHBoxLayout()
        authoring_selection.addWidget(QLabel("Sensor", self))
        authoring_selection.addWidget(self._author_sensor_selector, 2)
        authoring_selection.addWidget(QLabel("Source terminal", self))
        authoring_selection.addWidget(self._author_terminal_selector, 1)
        authoring_selection.addWidget(self._create_temperature_channel)
        layout.addLayout(authoring_selection)
        layout.addWidget(self._authoring_status)
        transformer_profile_row = QHBoxLayout()
        transformer_profile_row.addWidget(QLabel("Transformer", self))
        transformer_profile_row.addWidget(self._transformer_selector, 2)
        transformer_profile_row.addWidget(self._transformer_profile_button)
        transformer_profile_row.addWidget(self._transformer_binding_button)
        transformer_profile_row.addWidget(self._transformer_binding_remove_button)
        layout.addLayout(transformer_profile_row)
        layout.addWidget(self._transformer_profile_status)
        commissioning_selection = QHBoxLayout()
        commissioning_selection.addWidget(QLabel("Temperature instrument", self))
        commissioning_selection.addWidget(self._instrument_selector, 1)
        commissioning_selection.addWidget(self._commissioning_status, 2)
        layout.addLayout(commissioning_selection)
        commissioning_actions = QHBoxLayout()
        commissioning_actions.addWidget(self._commissioning_reason, 2)
        commissioning_actions.addWidget(self._approve_commissioning)
        commissioning_actions.addWidget(self._revoke_commissioning)
        layout.addLayout(commissioning_actions)
        layout.addWidget(self._table)
        self.refresh_requested.connect(self.refresh)
        event_bus = getattr(application, "event_bus", None)
        if event_bus is not None:
            subscribe = getattr(event_bus, "subscribe", None)
            if not callable(subscribe):
                raise TypeError("Application event_bus must expose subscribe().")
            for event_type in self._EVENT_TYPES:
                subscribe(event_type, self._on_application_event)
                self._subscriptions.append((event_type, self._on_application_event))
        self.refresh()

    def _on_application_event(self, _event: object) -> None:
        """Queue all event-triggered widget updates onto this QWidget's Qt thread."""
        if not self._disposed:
            self.refresh_requested.emit()

    def refresh(self) -> None:
        """Replace the visible inventory from one current Application snapshot."""
        if self._disposed:
            return
        try:
            snapshot = self._application.read_instrumentation_equipment()
        except RuntimeError:
            self._table.setRowCount(0)
            self._scope_label.setText("No active instrumentation project")
            self._populate_commissioning_instruments(())
            self._populate_authoring_sensors(())
            self._populate_transformers(())
            self._authoring_status.setText("Temperature channel authoring requires an active project.")
            self._transformer_profile_status.setText("Transformer profile authoring requires an active project.")
            return
        self._populate_authoring_sensors(snapshot.equipment)
        try:
            network_snapshot = self._application.read_network()
            transformer_items = tuple(
                item for item in network_snapshot.elements
                if str(getattr(item, "element_type", "")).strip().casefold() == "transformer"
            )
        except (AttributeError, RuntimeError, TypeError, ValueError):
            transformer_items = ()
        self._populate_transformers(transformer_items)
        try:
            acquisition_snapshot = self._application.read_instrumentation_acquisition_status()
            acquisition_by_equipment = {
                item.equipment_id: item for item in acquisition_snapshot.items
            }
            diagnostics_by_channel: dict[str, list[Any]] = {}
            for diagnostic in acquisition_snapshot.diagnostics:
                diagnostics_by_channel.setdefault(diagnostic.channel_id, []).append(diagnostic)
            acquisition_unavailable = False
        except (RuntimeError, ValueError):
            acquisition_by_equipment = {}
            acquisition_unavailable = True
        try:
            reconciliations = tuple(self._application.read_temperature_signal_consumer_reconciliation())
            reconciliation_error = None
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            reconciliations = ()
            reconciliation_error = str(exc)
        try:
            route_records = tuple(self._application.read_temperature_sensor_route_health())
            route_health_unavailable = False
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError):
            route_records = ()
            route_health_unavailable = True
        try:
            instrument_details = tuple(self._application.read_temperature_instrument_details())
            instrument_details_error = None
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            instrument_details = ()
            instrument_details_error = str(exc)
        self._populate_commissioning_instruments(instrument_details)
        by_instrument_sensor: dict[str, list[Any]] = {}
        for item in instrument_details:
            by_instrument_sensor.setdefault(item.sensor_equipment_id, []).append(item)
        by_sensor: dict[str, list[Any]] = {}
        for item in reconciliations:
            by_sensor.setdefault(item.sensor_equipment_id, []).append(item)
        by_terminal = {
            (item.equipment_id, item.terminal_role, item.equipment_incarnation_id): item
            for item in route_records
        }
        self._scope_label.setText(
            f"Project {snapshot.project_id} · activation {snapshot.activation_generation}"
        )
        rows = [
            (equipment, terminal, acquisition_by_equipment.get(equipment.equipment_id))
            for equipment in snapshot.equipment
            for terminal in equipment.terminals
        ]
        self._table.setRowCount(len(rows))
        for row, (equipment, terminal, acquisition) in enumerate(rows):
            linked = by_sensor.get(equipment.equipment_id, ())
            route = by_terminal.get((equipment.equipment_id, terminal.terminal_role, equipment.equipment_incarnation_id))
            sample_states = sorted({
                f"{item.sample_validity or 'No sample'} ({'available' if item.sample_available else 'unavailable'})"
                for item in linked
            })
            consumers = sorted({
                f"{consumer.endpoint_kind.replace('_', ' ').title()}: {consumer.owner_id}/{consumer.port} [{consumer.status}]"
                for item in linked for consumer in item.consumers
            })
            overall = sorted({item.overall_status for item in linked})
            instrument_rows = by_instrument_sensor.get(equipment.equipment_id, ())
            instrument_status = sorted({
                f"{item.tag}: {item.physical_continuity_status}/{item.join_status}"
                for item in instrument_rows
            })
            instrument_tooltip = "\n".join(
                f"{item.tag} ({item.service}) | sensor={item.sensor_equipment_id} | "
                f"interface={item.interface.get('id') if item.interface else '—'} | "
                f"receiver={item.receiver_input.get('channel_designation') if item.receiver_input else '—'} | "
                f"calibration={item.calibration.get('revision') if item.calibration else '—'} | "
                f"channel={item.measurement_channel_id or '—'} | "
                f"TC type={item.thermocouple_type or '—'} | "
                f"range={item.range_min if item.range_min is not None else '—'}..{item.range_max if item.range_max is not None else '—'} {item.unit or ''} | "
                f"sample={item.channel_reconciliation.get('sample_validity') if item.channel_reconciliation else '—'} | "
                f"commissioning qualification={item.channel_commissioning_status} | "
                f"physical={item.physical_continuity_status} | join={item.join_status} | "
                f"commissioning history: "
                + ("; ".join(
                    f"r{record['revision']} {record['action']} at {record['recorded_at']} "
                    f"(evidence r{record['evidence_revision']}, sha256={record['evidence_fingerprint']}, "
                    f"policy={record['policy_id']}, actor={record['actor_id']}, "
                    f"prepared={record.get('prepared_by') or '—'}, "
                    f"verified={record.get('verified_by') or '—'}, "
                    f"approved={record.get('approved_by') or '—'}, "
                    f"reason={record.get('reason') or '—'}, "
                    f"snapshot={record['evidence_snapshot']})"
                    for record in item.commissioning_history
                ) or "No persisted approval/revocation record") + " | "
                f"projection diagnostics={'; '.join(item.projection_diagnostics) or '—'}"
                for item in instrument_rows
            )
            values = (
                equipment.name,
                equipment.equipment_id,
                equipment.equipment_incarnation_id or "Legacy / unqualified",
                equipment.equipment_type,
                equipment.configuration,
                "Yes" if equipment.in_service else "No",
                terminal.display_index,
                terminal.terminal_role,
                terminal.terminal_key,
                "Attached" if terminal.connected else "Unattached",
                acquisition.channel_id if acquisition is not None and acquisition.channel_id else "—",
                acquisition.profile_id if acquisition is not None and acquisition.profile_id else "—",
                acquisition.adapter_id if acquisition is not None and acquisition.adapter_id else "—",
                (
                    "Yes" if acquisition.adapter_registered else "No"
                ) if acquisition is not None and acquisition.adapter_id else "—",
                acquisition.channel_quality if acquisition is not None and acquisition.channel_quality else "—",
                acquisition.channel_validity if acquisition is not None and acquisition.channel_validity else "—",
                (
                    f"{acquisition.sample_age_seconds:.3f}"
                    if acquisition is not None and acquisition.sample_age_seconds is not None else "—"
                ),
                (
                    f"{diagnostics_by_channel[acquisition.channel_id][-1].severity}: "
                    f"{diagnostics_by_channel[acquisition.channel_id][-1].code} — "
                    f"{diagnostics_by_channel[acquisition.channel_id][-1].message}"
                    if acquisition is not None and acquisition.channel_id in diagnostics_by_channel else "—"
                ),
                acquisition.physical_source_family if acquisition is not None and acquisition.physical_source_family else "—",
                acquisition.physical_interface_id if acquisition is not None and acquisition.physical_interface_id else "—",
                acquisition.physical_interface_quantity if acquisition is not None and acquisition.physical_interface_quantity else "—",
                acquisition.physical_interface_unit if acquisition is not None and acquisition.physical_interface_unit else "—",
                acquisition.physical_installation_id if acquisition is not None and acquisition.physical_installation_id else "—",
                acquisition.monitored_equipment_id if acquisition is not None and acquisition.monitored_equipment_id else "—",
                acquisition.monitored_point_id if acquisition is not None and acquisition.monitored_point_id else "—",
                acquisition.physical_source_status if acquisition is not None else "—",
                (
                    acquisition.status if acquisition is not None
                    else "Unavailable" if acquisition_unavailable else "No status"
                ),
                route.status if route is not None else ("Unavailable" if route_health_unavailable else "No route evidence"),
                "; ".join(sample_states) or "No channel sample",
                "; ".join(consumers) or "No Control/Protection consumer",
                " · ".join(part for part in (
                    ", ".join(overall),
                    ", ".join(instrument_status),
                    "Unavailable" if instrument_details_error else "",
                ) if part) or ("No instrument mapping" if not linked and not instrument_rows else "Partial"),
                "; ".join(
                    f"{item.tag}: " + (
                        f"latest r{item.commissioning_history[-1]['revision']} "
                        f"{item.commissioning_history[-1]['action']} "
                        f"({len(item.commissioning_history)} records)"
                        if item.commissioning_history else "No persisted approval/revocation record"
                    )
                    for item in instrument_rows
                ) or "No temperature instrument commissioning history",
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if column in {30, 31}:
                    tooltip_parts = [part for part in (
                        reconciliation_error, instrument_details_error, instrument_tooltip
                    ) if part]
                    if tooltip_parts:
                        cell.setToolTip("\n".join(tooltip_parts))
                self._table.setItem(row, column, cell)
        self._table.resizeColumnsToContents()

    def _populate_authoring_sensors(self, equipment_items: object) -> None:
        """Populate only existing canonical RTD/Thermocouple equipment and terminal roles."""
        records = tuple(equipment_items or ())
        previous_id = self._author_sensor_selector.currentData()
        self._equipment_items = {
            str(item.equipment_id): item
            for item in records
            if str(getattr(item, "equipment_type", "")).upper() in {"RTD", "THERMOCOUPLE"}
        }
        self._author_sensor_selector.blockSignals(True)
        self._author_sensor_selector.clear()
        for item in records:
            equipment_id = str(getattr(item, "equipment_id", "")).strip()
            if not equipment_id or equipment_id not in self._equipment_items:
                continue
            family = str(getattr(item, "equipment_type", "")).upper()
            state = "in service" if bool(getattr(item, "in_service", False)) else "out of service"
            self._author_sensor_selector.addItem(
                f"{family} · {getattr(item, 'name', equipment_id)} · {equipment_id} ({state})",
                equipment_id,
            )
        selected_index = 0
        if previous_id:
            for index in range(self._author_sensor_selector.count()):
                if self._author_sensor_selector.itemData(index) == previous_id:
                    selected_index = index
                    break
        if self._author_sensor_selector.count():
            self._author_sensor_selector.setCurrentIndex(selected_index)
        self._author_sensor_selector.blockSignals(False)
        self._update_author_terminal_choices()

    def _update_author_terminal_choices(self, *_args: object) -> None:
        equipment_id = self._author_sensor_selector.currentData()
        equipment = self._equipment_items.get(str(equipment_id)) if equipment_id else None
        previous_role = self._author_terminal_selector.currentData()
        self._author_terminal_selector.blockSignals(True)
        self._author_terminal_selector.clear()
        if equipment is not None:
            for terminal in tuple(getattr(equipment, "terminals", ())):
                role = str(getattr(terminal, "terminal_role", "")).strip()
                if role:
                    connected = "connected" if bool(getattr(terminal, "connected", False)) else "unattached"
                    self._author_terminal_selector.addItem(f"{role} · {connected}", role)
        selected_index = self._author_terminal_selector.findData(previous_role)
        if self._author_terminal_selector.count():
            self._author_terminal_selector.setCurrentIndex(selected_index if selected_index >= 0 else 0)
        self._author_terminal_selector.blockSignals(False)
        self._update_authoring_controls()

    def _update_authoring_controls(self, *_args: object) -> None:
        equipment_id = self._author_sensor_selector.currentData()
        equipment = self._equipment_items.get(str(equipment_id)) if equipment_id else None
        enabled = bool(
            not self._disposed
            and equipment is not None
            and getattr(equipment, "in_service", False)
            and self._author_terminal_selector.currentData()
            and getattr(self._application, "workbench_mode", None) is not None
            and str(getattr(getattr(self._application, "workbench_mode", None), "value", getattr(self._application, "workbench_mode", None))).strip().lower() == "edit"
        )
        self._create_temperature_channel.setEnabled(bool(enabled))
        if equipment is None:
            self._authoring_status.setText("No existing RTD/Thermocouple source is available in the active project.")
        elif not getattr(equipment, "in_service", False):
            self._authoring_status.setText("The selected sensor is out of service; temperature channel authoring is blocked.")
        else:
            self._authoring_status.setText(
                f"{equipment.equipment_type} {equipment.equipment_id} · {equipment.configuration}. "
                "A channel and typed acquisition profile will be created atomically; no hardware driver is started."
            )

    @staticmethod
    def _authoring_number(field: QLineEdit, label: str, *, optional: bool = False) -> float | None:
        raw = field.text().strip()
        if optional and not raw:
            return None
        try:
            value = float(raw)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{label} must be a numeric value.") from exc
        if not math.isfinite(value):
            raise ValueError(f"{label} must be finite.")
        return value

    @staticmethod
    def _authoring_coefficients(field: QLineEdit, label: str) -> tuple[float, ...]:
        raw = field.text().strip()
        if not raw:
            raise ValueError(f"{label} are required from the declared sensor standard or calibrated profile.")
        try:
            values = tuple(float(part.strip()) for part in raw.split(","))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{label} must be comma-separated numeric coefficients in ascending-power order.") from exc
        if not values or any(not math.isfinite(value) for value in values):
            raise ValueError(f"{label} must contain finite numeric coefficients.")
        return values

    def _populate_transformers(self, equipment_items: tuple[Any, ...]) -> None:
        selected = self._transformer_selector.currentData()
        self._transformer_selector.blockSignals(True)
        self._transformer_selector.clear()
        for item in equipment_items:
            equipment_id = str(getattr(item, "object_id", "")).strip()
            if not equipment_id:
                continue
            label = str(getattr(item, "name", "") or equipment_id)
            self._transformer_selector.addItem(f"{label} [{equipment_id}]", equipment_id)
        if selected:
            index = self._transformer_selector.findData(selected)
            if index >= 0:
                self._transformer_selector.setCurrentIndex(index)
        self._transformer_selector.blockSignals(False)
        self._transformer_profile_button.setEnabled(self._transformer_selector.count() > 0)
        if not equipment_items:
            self._transformer_profile_status.setText(
                "No active Core Transformer is available for monitoring-profile authoring."
            )
        else:
            self._transformer_profile_status.setText(
                f"{self._transformer_selector.count()} Core Transformer(s) available. "
                "Profile authoring uses exact Core winding identities; it does not create equipment."
            )

    def _selected_transformer_profile_context(self):
        transformer_id = self._transformer_selector.currentData()
        if not isinstance(transformer_id, str) or not transformer_id:
            raise ValueError("Select one current Core Transformer.")
        lifecycle = getattr(self._application, "project_lifecycle", None)
        network = getattr(lifecycle, "network", None)
        if lifecycle is None or lifecycle.context is None or network is None:
            raise RuntimeError("Transformer binding requires an active project.")
        transformer = network.get_by_identity(transformer_id)
        if transformer is None or getattr(transformer, "id", None) != transformer_id:
            raise ValueError("Selected transformer no longer resolves to its exact Core identity.")
        collection = self._application.transformer_profile_service.collection
        record = collection.get(transformer_id) if collection is not None else None
        if record is None:
            raise ValueError("Author the transformer construction profile before binding telemetry.")
        catalogue = build_transformer_channel_catalogue_for_core(transformer, record.profile)
        return transformer_id, transformer, record, catalogue

    def _author_transformer_binding(self) -> None:
        if self._disposed:
            return
        try:
            transformer_id, _transformer, record, catalogue = self._selected_transformer_profile_context()
            eligible_points = tuple(
                item for item in catalogue
                if item.quantity.value in {"voltage", "current", "winding_temperature"}
            )
            if not eligible_points:
                raise ValueError("The authored transformer profile exposes no directly bindable measurement points.")
            channel_snapshots = tuple(self._application.read_measurement_channels())
            if not channel_snapshots:
                raise ValueError("No active MeasurementChannel is available to bind.")
            dialog = QDialog(self)
            dialog.setWindowTitle("Bind transformer telemetry point")
            dialog.setAccessibleName("Bind transformer telemetry point to MeasurementChannel")
            form = QFormLayout(dialog)
            point_selector = QComboBox(dialog)
            point_selector.setAccessibleName("Transformer telemetry point")
            for point in eligible_points:
                point_selector.addItem(
                    f"{point.quantity.value} · {point.winding_id or 'common'} · {point.phase or '—'} · {point.unit}",
                    point.channel_id,
                )
            channel_selector = QComboBox(dialog)
            channel_selector.setAccessibleName("Canonical MeasurementChannel")
            for channel in channel_snapshots:
                channel_selector.addItem(
                    f"{channel.channel_id} · {channel.signal_type} · {channel.unit} · {channel.quality}",
                    channel.channel_id,
                )
            form.addRow("Transformer telemetry point", point_selector)
            form.addRow("Core MeasurementChannel", channel_selector)
            form.addRow(QLabel(
                "The Application validates exact equipment, signal, unit, phase, terminal or installed physical-source identity.",
                dialog,
            ))
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
                parent=dialog,
            )
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            form.addRow(buttons)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            binding = TransformerMeasurementBinding(
                equipment_id=transformer_id,
                telemetry_channel_id=str(point_selector.currentData()),
                measurement_channel_id=str(channel_selector.currentData()),
            )
            existing = tuple(record.measurement_bindings)
            if any(item.telemetry_channel_id == binding.telemetry_channel_id for item in existing):
                raise ValueError("The selected transformer telemetry point is already bound.")
            if any(item.measurement_channel_id == binding.measurement_channel_id for item in existing):
                raise ValueError("The selected Core MeasurementChannel is already bound to this transformer.")
            result = self._application.transformer_profile_service.set_measurement_bindings(
                transformer_id, existing + (binding,), expected_revision=record.revision
            )
            if not getattr(result, "success", False):
                raise RuntimeError(getattr(result, "message", "Transformer binding command was rejected."))
            updated = self._application.transformer_profile_service.collection.get(transformer_id)
            self._transformer_profile_status.setText(
                f"Bound {binding.telemetry_channel_id} to {binding.measurement_channel_id}; "
                f"transformer profile/binding revision is r{updated.revision}."
            )
        except Exception as exc:
            self._transformer_profile_status.setText(f"Transformer telemetry binding was not saved: {exc}")

    def _remove_transformer_binding(self) -> None:
        if self._disposed:
            return
        try:
            transformer_id, _transformer, record, _catalogue = self._selected_transformer_profile_context()
            if not record.measurement_bindings:
                raise ValueError("The selected transformer has no persisted MeasurementChannel bindings.")
            dialog = QDialog(self)
            dialog.setWindowTitle("Remove transformer telemetry binding")
            dialog.setAccessibleName("Remove transformer telemetry binding")
            form = QFormLayout(dialog)
            selector = QComboBox(dialog)
            selector.setAccessibleName("Persisted transformer telemetry binding")
            for item in record.measurement_bindings:
                selector.addItem(
                    f"{item.telemetry_channel_id} → {item.measurement_channel_id}", item
                )
            form.addRow("Binding", selector)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
                parent=dialog,
            )
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            form.addRow(buttons)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            selected = selector.currentData()
            remaining = tuple(item for item in record.measurement_bindings if item != selected)
            result = self._application.transformer_profile_service.set_measurement_bindings(
                transformer_id, remaining, expected_revision=record.revision
            )
            if not getattr(result, "success", False):
                raise RuntimeError(getattr(result, "message", "Transformer binding removal was rejected."))
            updated = self._application.transformer_profile_service.collection.get(transformer_id)
            self._transformer_profile_status.setText(
                f"Transformer telemetry binding removed; profile/binding revision is r{updated.revision}."
            )
        except Exception as exc:
            self._transformer_profile_status.setText(f"Transformer telemetry binding was not removed: {exc}")

    def _author_transformer_profile(self) -> None:
        if self._disposed:
            return
        transformer_id = self._transformer_selector.currentData()
        if not isinstance(transformer_id, str) or not transformer_id:
            self._transformer_profile_status.setText("Select one current Core Transformer.")
            return
        lifecycle = getattr(self._application, "project_lifecycle", None)
        network = getattr(lifecycle, "network", None)
        if lifecycle is None or lifecycle.context is None or network is None:
            self._transformer_profile_status.setText("Transformer profile authoring requires an active project.")
            return
        try:
            transformer = network.get_by_identity(transformer_id)
            if transformer is None or getattr(transformer, "id", None) != transformer_id:
                raise ValueError("Selected transformer no longer resolves to the exact Core equipment identity.")
            winding_ids = tuple(item.winding_id for item in transformer.windings)
            if not winding_ids or any(not isinstance(item, str) or not item for item in winding_ids):
                raise ValueError("Core Transformer has no complete canonical winding identity set.")
            dialog = QDialog(self)
            dialog.setWindowTitle("Transformer construction and monitoring profile")
            dialog.setAccessibleName("Transformer construction and monitoring profile")
            form = QFormLayout(dialog)
            family = QComboBox(dialog)
            family.setAccessibleName("Transformer family")
            family_values = tuple(item for item in TransformerFamily if item not in {
                TransformerFamily.PHASE_SHIFTING, TransformerFamily.CONVERTER
            })
            for item in family_values:
                family.addItem(item.value.replace("_", " ").title(), item)
            insulation = QComboBox(dialog)
            insulation.setAccessibleName("Transformer insulation system")
            for item in InsulationSystem:
                insulation.addItem(item.value.replace("_", " ").title(), item)
            cooling = QComboBox(dialog)
            cooling.setAccessibleName("Transformer cooling method")
            for item in CoolingMethod:
                cooling.addItem(item.value, item)
            frequency = QLineEdit(dialog)
            frequency.setAccessibleName("Rated frequency in hertz")
            frequency.setPlaceholderText("Enter the nameplate rated frequency")
            form.addRow("Family", family)
            form.addRow("Insulation system", insulation)
            form.addRow("Cooling method", cooling)
            form.addRow("Rated frequency (Hz)", frequency)
            form.addRow(QLabel("Core winding IDs: " + ", ".join(winding_ids), dialog))
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
                parent=dialog,
            )
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            form.addRow(buttons)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            raw_frequency = frequency.text().strip()
            if not raw_frequency:
                raise ValueError("Rated frequency is required; no default is inferred.")
            rated_frequency = float(raw_frequency)
            profile = TransformerProfile(
                transformer_id=transformer_id,
                family=family.currentData(),
                winding_ids=winding_ids,
                insulation=insulation.currentData(),
                cooling=cooling.currentData(),
                rated_frequency_hz=rated_frequency,
            )
            collection = self._application.transformer_profile_service.collection
            current = collection.get(transformer_id) if collection is not None else None
            result = self._application.transformer_profile_service.put(
                profile, expected_revision=current.revision if current is not None else None
            )
            if not getattr(result, "success", False):
                raise RuntimeError(getattr(result, "message", "Transformer profile command was rejected."))
            updated = self._application.transformer_profile_service.collection.get(transformer_id)
            self._transformer_profile_status.setText(
                f"Transformer profile r{updated.revision} saved for {transformer_id}. "
                "Measurement bindings must be explicitly authored before telemetry can publish."
            )
        except Exception as exc:
            self._transformer_profile_status.setText(f"Transformer profile was not saved: {exc}")

    def _author_temperature_channel(self) -> None:
        """Create a temperature MeasurementChannel and typed profile in one Application command."""
        if self._disposed or not self._create_temperature_channel.isEnabled():
            return
        try:
            snapshot = self._application.read_instrumentation_equipment()
            project_scope = (snapshot.project_id, snapshot.activation_generation)
            equipment_id = self._author_sensor_selector.currentData()
            terminal_role = self._author_terminal_selector.currentData()
            matches = tuple(item for item in snapshot.equipment if item.equipment_id == equipment_id)
            if len(matches) != 1 or not isinstance(terminal_role, str) or not terminal_role.strip():
                raise ValueError("Select exactly one current Core sensor and one of its existing terminal roles.")
            equipment = matches[0]
            if not equipment.in_service:
                raise ValueError("The selected Core temperature sensor is out of service.")
            terminal_matches = tuple(item for item in equipment.terminals if item.terminal_role == terminal_role)
            if len(terminal_matches) != 1:
                raise ValueError("The selected source terminal is missing or ambiguous in the current Core equipment.")

            dialog = QDialog(self)
            dialog.setWindowTitle("Create temperature MeasurementChannel and acquisition profile")
            dialog.setAccessibleName("Temperature channel and acquisition profile authoring")
            form = QFormLayout(dialog)
            fields: dict[str, QLineEdit] = {}
            specifications = [
                ("channel_id", "MeasurementChannel ID", ""),
                ("profile_id", "Acquisition profile ID", ""),
                ("adapter_id", "Acquisition adapter ID", ""),
                ("timestamp_domain", "Trusted timestamp domain", ""),
                ("stale_after", "Stale-after duration (s)", ""),
                ("nominal_value", "Nominal temperature (°C)", "0.0"),
                ("scale", "Channel scale", "1.0"),
                ("polarity", "Channel polarity (+1 / -1)", "1.0"),
            ]
            for key, label, default in specifications:
                field = QLineEdit(default, dialog)
                field.setAccessibleName(label)
                fields[key] = field
                form.addRow(label, field)

            profile_kind = str(equipment.equipment_type).upper()
            configuration: dict[str, Any] = {}
            if profile_kind == "RTD":
                form.addRow(QLabel("RTD Callendar–Van Dusen profile", dialog))
                rtd_specs = [
                    ("nominal_resistance_ohm", "Nominal resistance (Ω)", ""),
                    ("coefficient_a", "Coefficient A", ""),
                    ("coefficient_b", "Coefficient B", ""),
                    ("coefficient_c", "Coefficient C", "0.0"),
                    ("lead_resistance_correction_ohm", "Lead correction (Ω; required for 2/3-wire)", ""),
                    ("minimum_temperature_c", "Minimum temperature (°C)", "-200.0"),
                    ("maximum_temperature_c", "Maximum temperature (°C)", "850.0"),
                ]
                for key, label, default in rtd_specs:
                    field = QLineEdit(default, dialog)
                    field.setAccessibleName(label)
                    fields[key] = field
                    form.addRow(label, field)
                configuration["wiring"] = equipment.configuration
            elif profile_kind == "THERMOCOUPLE":
                form.addRow(QLabel("Thermocouple polynomial profile", dialog))
                tc_specs = [
                    ("emf_to_temperature_coefficients", "EMF → temperature coefficients (mV to °C)", ""),
                    ("temperature_to_emf_coefficients", "Temperature → EMF coefficients (°C to mV)", ""),
                    ("minimum_temperature_c", "Minimum temperature (°C)", "-200.0"),
                    ("maximum_temperature_c", "Maximum temperature (°C)", "1800.0"),
                ]
                for key, label, default in tc_specs:
                    field = QLineEdit(default, dialog)
                    field.setAccessibleName(label)
                    fields[key] = field
                    form.addRow(label, field)
                configuration["thermocouple_type"] = equipment.configuration
            else:
                raise ValueError("Only canonical RTD and Thermocouple equipment can author temperature profiles.")

            form.addRow(QLabel("Optional calibration (leave ID blank only when no calibration record exists)", dialog))
            calibration_specs = [
                ("calibration_id", "Calibration ID", ""),
                ("calibration_revision", "Calibration revision", ""),
                ("calibration_gain", "Calibration gain", "1.0"),
                ("calibration_offset", "Calibration offset (°C)", "0.0"),
                ("calibration_valid_min", "Calibration valid minimum (°C)", "-273.15"),
                ("calibration_valid_max", "Calibration valid maximum (°C)", "2000.0"),
            ]
            for key, label, default in calibration_specs:
                field = QLineEdit(default, dialog)
                field.setAccessibleName(label)
                fields[key] = field
                form.addRow(label, field)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
                parent=dialog,
            )
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            form.addRow(buttons)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            def required_text(key: str, label: str) -> str:
                value = fields[key].text().strip()
                if not value:
                    raise ValueError(f"{label} is required.")
                return value

            calibration_id = fields["calibration_id"].text().strip()
            calibration = None
            if calibration_id:
                try:
                    calibration_revision = int(required_text("calibration_revision", "Calibration revision"))
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError("Calibration revision must be a positive integer.") from exc
                calibration = {
                    "calibration_id": calibration_id,
                    "revision": calibration_revision,
                    "gain": self._authoring_number(fields["calibration_gain"], "Calibration gain"),
                    "offset_c": self._authoring_number(fields["calibration_offset"], "Calibration offset"),
                    "valid_min_c": self._authoring_number(fields["calibration_valid_min"], "Calibration valid minimum"),
                    "valid_max_c": self._authoring_number(fields["calibration_valid_max"], "Calibration valid maximum"),
                }

            if profile_kind == "RTD":
                configuration.update({
                    "nominal_resistance_ohm": self._authoring_number(fields["nominal_resistance_ohm"], "Nominal resistance"),
                    "coefficient_a": self._authoring_number(fields["coefficient_a"], "Coefficient A"),
                    "coefficient_b": self._authoring_number(fields["coefficient_b"], "Coefficient B"),
                    "coefficient_c": self._authoring_number(fields["coefficient_c"], "Coefficient C"),
                    "lead_resistance_correction_ohm": self._authoring_number(fields["lead_resistance_correction_ohm"], "Lead correction", optional=True),
                    "minimum_temperature_c": self._authoring_number(fields["minimum_temperature_c"], "Minimum temperature"),
                    "maximum_temperature_c": self._authoring_number(fields["maximum_temperature_c"], "Maximum temperature"),
                })
            else:
                configuration.update({
                    "emf_to_temperature_coefficients": self._authoring_coefficients(fields["emf_to_temperature_coefficients"], "EMF-to-temperature coefficients"),
                    "temperature_to_emf_coefficients": self._authoring_coefficients(fields["temperature_to_emf_coefficients"], "Temperature-to-EMF coefficients"),
                    "minimum_temperature_c": self._authoring_number(fields["minimum_temperature_c"], "Minimum temperature"),
                    "maximum_temperature_c": self._authoring_number(fields["maximum_temperature_c"], "Maximum temperature"),
                })
            if calibration is not None:
                configuration["calibration"] = calibration

            channel_id = required_text("channel_id", "MeasurementChannel ID")
            profile_id = required_text("profile_id", "Acquisition profile ID")
            source_type = "rtd" if profile_kind == "RTD" else "thermocouple"
            definition = {
                "channel_id": channel_id,
                "name": channel_id,
                "source": equipment_id,
                "source_terminal": {
                    "kind": "terminal",
                    "object_id": equipment_id,
                    "equipment_type": source_type,
                    "terminal_role": terminal_role,
                },
                "signal_type": "TEMPERATURE",
                "phase": "NONE",
                "unit": "degC",
                "nominal_value": self._authoring_number(fields["nominal_value"], "Nominal temperature"),
                "scale": self._authoring_number(fields["scale"], "Channel scale"),
                "polarity": self._authoring_number(fields["polarity"], "Channel polarity"),
                "timestamp_domain": required_text("timestamp_domain", "Trusted timestamp domain"),
                "stale_after": self._authoring_number(fields["stale_after"], "Stale-after duration"),
                "producer_id": equipment_id,
            }
            acquisition_profile = {
                "profile_id": profile_id,
                "profile_kind": profile_kind,
                "source_id": equipment_id,
                "channel_id": channel_id,
                "adapter_id": required_text("adapter_id", "Acquisition adapter ID"),
                "configuration": configuration,
            }
            result = self._application.execute(CreateTemperatureMeasurementChannelCommand(
                definition=definition,
                acquisition_profile=acquisition_profile,
            ))
            if not bool(getattr(result, "success", False)):
                raise RuntimeError(str(getattr(result, "message", "Application rejected temperature channel/profile authoring.")))
            success_message = (
                f"Created {profile_kind} MeasurementChannel {channel_id} and acquisition profile {profile_id} atomically. "
                "No acquisition driver was started; adapter registration and trusted commissioning remain separate."
            )
            self.refresh()
            self._authoring_status.setText(success_message)
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._authoring_status.setText(f"Temperature channel/profile authoring rejected: {exc}")

    def _populate_commissioning_instruments(self, instruments: object) -> None:
        """Refresh the selector from the active Application temperature read models."""
        records = tuple(instruments or ())
        previous_id = self._instrument_selector.currentData()
        self._instrument_details = {
            str(item.instrument_id): item
            for item in records
            if isinstance(getattr(item, "instrument_id", None), str)
        }
        self._instrument_selector.blockSignals(True)
        self._instrument_selector.clear()
        for item in records:
            instrument_id = str(getattr(item, "instrument_id", "")).strip()
            if not instrument_id:
                continue
            label = (
                f"{getattr(item, 'tag', instrument_id)} · "
                f"{getattr(item, 'service', 'Temperature')} · {instrument_id}"
            )
            self._instrument_selector.addItem(label, instrument_id)
        selected_index = 0
        if previous_id:
            for index in range(self._instrument_selector.count()):
                if self._instrument_selector.itemData(index) == previous_id:
                    selected_index = index
                    break
        if self._instrument_selector.count():
            self._instrument_selector.setCurrentIndex(selected_index)
        self._instrument_selector.blockSignals(False)
        self._update_commissioning_controls()

    def _update_commissioning_controls(self, *_args: object) -> None:
        """Project trusted Application qualification and enforce the Edit Mode affordance."""
        instrument_id = self._instrument_selector.currentData()
        detail = self._instrument_details.get(str(instrument_id)) if instrument_id else None
        if detail is None:
            self._commissioning_status.setText("No temperature instrument is available for commissioning.")
            self._commissioning_status.setToolTip("")
            self._approve_commissioning.setEnabled(False)
            self._revoke_commissioning.setEnabled(False)
            self._commissioning_reason.setEnabled(False)
            return
        history = tuple(getattr(detail, "commissioning_history", ()))
        latest = max(history, key=lambda item: int(item.get("revision", 0))) if history else None
        qualification = str(getattr(detail, "channel_commissioning_status", "NOT COMMISSIONED"))
        latest_text = (
            f"Latest record r{latest.get('revision')}: {latest.get('action')}"
            if latest is not None else "No provider-attested commissioning record"
        )
        diagnostics = tuple(getattr(detail, "channel_commissioning_diagnostics", ()))
        self._commissioning_status.setText(f"{qualification} · {latest_text}")
        self._commissioning_status.setToolTip("\n".join(str(item) for item in diagnostics))
        mode = getattr(self._application, "workbench_mode", None)
        mode_value = str(getattr(mode, "value", mode)).strip().lower()
        edit_mode = mode_value == "edit"
        self._instrument_selector.setEnabled(True)
        self._approve_commissioning.setEnabled(edit_mode)
        self._revoke_commissioning.setEnabled(
            edit_mode and latest is not None and str(latest.get("action", "")).upper() == "APPROVED"
        )
        self._commissioning_reason.setEnabled(
            edit_mode and latest is not None and str(latest.get("action", "")).upper() == "APPROVED"
        )

    def _approve_selected_instrument(self) -> None:
        instrument_id = self._instrument_selector.currentData()
        if not instrument_id:
            self._commissioning_status.setText("Select a temperature instrument before approval.")
            return
        try:
            record = self._application.approve_temperature_instrument_commissioning(str(instrument_id))
        except Exception as exc:
            self._commissioning_status.setText(f"Approval rejected: {exc}")
            return
        self._commissioning_status.setText(
            f"Approval record r{record.revision} appended for {record.instrument_id}."
        )
        self.refresh()

    def _revoke_selected_instrument(self) -> None:
        instrument_id = self._instrument_selector.currentData()
        reason = self._commissioning_reason.text().strip()
        if not instrument_id:
            self._commissioning_status.setText("Select a temperature instrument before revocation.")
            return
        if not reason:
            self._commissioning_status.setText("A reason is required to revoke commissioning.")
            return
        try:
            record = self._application.revoke_temperature_instrument_commissioning(
                str(instrument_id), reason
            )
        except Exception as exc:
            self._commissioning_status.setText(f"Revocation rejected: {exc}")
            return
        self._commissioning_reason.clear()
        self._commissioning_status.setText(
            f"Revocation record r{record.revision} appended for {record.instrument_id}."
        )
        self.refresh()

    def dispose(self) -> None:
        """Release only this projection's event subscriptions."""
        if self._disposed:
            return
        self._create_temperature_channel.setEnabled(False)
        self._author_sensor_selector.setEnabled(False)
        self._author_terminal_selector.setEnabled(False)
        self._transformer_selector.setEnabled(False)
        self._transformer_profile_button.setEnabled(False)
        self._transformer_binding_button.setEnabled(False)
        self._transformer_binding_remove_button.setEnabled(False)
        event_bus = getattr(self._application, "event_bus", None)
        unsubscribe = getattr(event_bus, "unsubscribe", None)
        failures: list[BaseException] = []
        remaining: list[tuple[type, object]] = []
        if callable(unsubscribe):
            for event_type, handler in reversed(self._subscriptions):
                try:
                    unsubscribe(event_type, handler)
                except BaseException as exc:
                    failures.append(exc)
                    remaining.append((event_type, handler))
        else:
            remaining.extend(self._subscriptions)
            if self._subscriptions:
                failures.append(RuntimeError("Application event_bus no longer exposes unsubscribe()."))
        self._subscriptions = list(reversed(remaining))
        if failures:
            raise BaseExceptionGroup(
                "InstrumentationWorkspace event subscription cleanup failed; failed subscriptions remain retryable.",
                failures,
            )
        self._disposed = True


__all__ = ["InstrumentationWorkspace"]
