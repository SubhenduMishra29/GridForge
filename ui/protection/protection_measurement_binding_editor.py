# Author: Subhendu Mishra
"""Explicit CT/PT/CVT-to-RelayInput protection measurement binding editor."""

from __future__ import annotations

import math
from types import SimpleNamespace
from typing import Any, Mapping
from uuid import uuid4

from core.model import EndpointReference, EquipmentType
from core.protection.protection_measurement_binding import ProtectionMeasurementBinding
from core.protection.instrument_commissioning import ProtectionInstrumentCommissioning
from core.application.commands.protection_configuration_commands import (
    CommissionProtectionMeasurementBindingCommand,
    CreateProtectionMeasurementBindingCommand,
)
from ui.core.qt import (
    QComboBox,
    QDoubleValidator,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QListWidget,
    QVBoxLayout,
    QWidget,
    Qt,
)


def _active_project_scope(application: Any) -> tuple[str, int] | None:
    try:
        lifecycle = application.project_lifecycle
        context = lifecycle.context
        if not lifecycle.has_project or lifecycle.state != "ACTIVE" or context is None:
            return None
        generation = int(lifecycle.activation_generation)
        if generation <= 0:
            return None
        return str(context.project_id), generation
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return None


def _commissioning_schema_version(record: Mapping[str, Any]) -> int | None:
    """Return only an actual integer schema version; malformed persisted data is never coerced."""
    value = record.get("schema_version", 1)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _commissioning_display_state(binding_metadata: Any) -> str:
    """Classify persisted evidence for the inventory without claiming live qualification."""
    if not isinstance(binding_metadata, Mapping):
        return "INVALID"
    if "instrument_commissioning" not in binding_metadata:
        return "NOT COMMISSIONED"
    record = binding_metadata.get("instrument_commissioning")
    if not isinstance(record, Mapping):
        return "INVALID"
    schema_version = _commissioning_schema_version(record)
    if schema_version == 1:
        return "LEGACY-UNQUALIFIED"
    if schema_version != 2:
        return "INVALID"
    try:
        # Reuse the canonical immutable record contract rather than maintaining
        # a second, potentially divergent list of schema-v2 field rules here.
        ProtectionInstrumentCommissioning.from_dict(record)
    except (KeyError, TypeError, ValueError, OverflowError):
        return "INVALID"
    return "SCHEMA-V2-STRUCTURALLY-VALID"


class ProtectionMeasurementBindingEditor(QGroupBox):
    """Author explicit CT/PT/CVT source-to-RelayInput associations through Application."""

    _SOURCE_TYPES = frozenset({"bus", "line", "cable"})
    _INSTRUMENT_TYPES = {
        "pt": "PT",
        "potential_transformer": "PT",
        "cvt": "CVT",
        "ct": "CT",
        "current_transformer": "CT",
    }

    def __init__(self, *, application: Any, parent: Any | None = None) -> None:
        super().__init__("CT/PT/CVT Protection Measurement Binding", parent)
        self.setAccessibleName("Protection CT PT CVT measurement binding editor")
        self.setAccessibleDescription(
            "Create and review physical CT, PT and CVT measurement bindings to Protection RelayInputs, "
            "and record instrument commissioning evidence."
        )
        if application is None or not callable(getattr(application, "execute", None)):
            raise TypeError("Protection binding editor requires Application.execute().")
        self._application = application
        self._refreshing = False
        self._project_scope: tuple[str, int] | None = None
        self._network_elements: dict[str, Any] = {}
        self._functions: dict[str, Any] = {}
        self._function_configurations: dict[str, Any] = {}
        self._channels: dict[str, Any] = {}
        self._instruments: dict[str, Any] = {}
        self._persisted_bindings: dict[str, Any] = {}

        self._element = QComboBox(self)
        self._element.setAccessibleName("Protection element")
        self._element.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._element.setObjectName("ProtectionBindingElement")
        self._relay_input = QComboBox(self)
        self._relay_input.setAccessibleName("Protection RelayInput")
        self._relay_input.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._relay_input.setObjectName("ProtectionBindingRelayInput")
        self._instrument = QComboBox(self)
        self._instrument.setAccessibleName("Physical CT PT CVT instrument")
        self._instrument.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._instrument.setObjectName("ProtectionBindingInstrument")
        self._channel = QComboBox(self)
        self._channel.setAccessibleName("Configured measurement channel")
        self._channel.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._channel.setObjectName("ProtectionBindingChannel")
        self._source_endpoint = QComboBox(self)
        self._source_endpoint.setAccessibleName("Measured equipment endpoint")
        self._source_endpoint.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._source_endpoint.setObjectName("ProtectionBindingSourceEndpoint")
        self._electrical_side = QComboBox(self)
        self._electrical_side.setAccessibleName("Electrical side")
        self._electrical_side.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._electrical_side.setObjectName("ProtectionBindingElectricalSide")
        self._phase = QComboBox(self)
        self._phase.setAccessibleName("Phase or sequence")
        self._phase.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._phase.setObjectName("ProtectionBindingPhase")
        self._result_quantity = QLineEdit(self)
        self._result_quantity.setAccessibleName("Result quantity key")
        self._result_quantity.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._result_quantity.setObjectName("ProtectionBindingResultQuantity")
        self._result_quantity.setPlaceholderText("Exact result quantity key expected by the protection input")
        self._ratio = QLineEdit(self)
        self._ratio.setAccessibleName("Physical instrument ratio")
        self._ratio.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._ratio.setObjectName("ProtectionBindingInstrumentRatio")
        self._ratio.setValidator(QDoubleValidator(0.000000001, 1.0e15, 9, self))
        self._ratio.setPlaceholderText("Enter the physical instrument ratio explicitly")
        self._ratio_reference = QLabel("Select a CT/PT/CVT to inspect its authoritative model ratio.", self)
        self._status = QLabel("", self)
        self._status.setWordWrap(True)
        self._status.setAccessibleName("Protection measurement binding status")
        self._existing_bindings = QListWidget(self)
        self._existing_bindings.setObjectName("ProtectionMeasurementBindingInventory")
        self._existing_bindings.setAccessibleName("Persisted Protection measurement bindings")
        self._existing_bindings.setAccessibleDescription("Select a persisted CT PT CVT measurement binding to inspect or commission it.")
        self._existing_bindings.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._existing_bindings.currentItemChanged.connect(self._select_binding_for_commissioning)
        self._commissioning_evidence = QLabel(
            "Select a persisted binding to inspect its commissioning record and qualification evidence.",
            self,
        )
        self._commissioning_evidence.setObjectName("ProtectionCommissioningEvidenceDetail")
        self._commissioning_evidence.setWordWrap(True)
        self._commissioning_evidence.setAccessibleName(
            "Selected binding commissioning evidence detail"
        )
        self._commissioning_evidence.setAccessibleDescription(
            "Read-only commissioning record identity, canonical ratings and units, polarity, "
            "phase, endpoint and revision. Legacy schema-v1 evidence is shown without inferred units."
        )
        self._commission_primary = QLineEdit(self)
        self._commission_primary.setAccessibleName("Commissioning primary rating")
        self._commission_primary.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission_primary.setObjectName("ProtectionCommissioningPrimaryRating")
        self._commission_primary.setValidator(QDoubleValidator(0.000000001, 1.0e15, 9, self))
        self._commission_secondary = QLineEdit(self)
        self._commission_secondary.setAccessibleName("Commissioning secondary rating")
        self._commission_secondary.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission_secondary.setObjectName("ProtectionCommissioningSecondaryRating")
        self._commission_secondary.setValidator(QDoubleValidator(0.000000001, 1.0e15, 9, self))
        self._commission_primary_unit = QComboBox(self)
        self._commission_primary_unit.setAccessibleName("Commissioning primary display unit")
        self._commission_primary_unit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission_primary_unit.setObjectName("ProtectionCommissioningPrimaryDisplayUnit")
        self._commission_secondary_unit = QComboBox(self)
        self._commission_secondary_unit.setAccessibleName("Commissioning secondary display unit")
        self._commission_secondary_unit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission_secondary_unit.setObjectName("ProtectionCommissioningSecondaryDisplayUnit")
        self._commission_display_factors = {"primary": 1.0, "secondary": 1.0}
        self._commission_primary_unit.currentIndexChanged.connect(
            lambda *_: self._convert_commission_display_value("primary", self._commission_primary, self._commission_primary_unit)
        )
        self._commission_secondary_unit.currentIndexChanged.connect(
            lambda *_: self._convert_commission_display_value("secondary", self._commission_secondary, self._commission_secondary_unit)
        )
        self._commission_polarity = QComboBox(self)
        self._commission_polarity.setAccessibleName("Commissioning polarity convention")
        self._commission_polarity.setAccessibleDescription(
            "Select the documented CT/PT/CVT polarity convention used by the commissioned channel."
        )
        self._commission_polarity.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission_polarity.setObjectName("ProtectionCommissioningPolarity")
        self._commission_revision = QLineEdit(self)
        self._commission_revision.setAccessibleName("Commissioning revision reference")
        self._commission_revision.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission_revision.setObjectName("ProtectionCommissioningRevision")
        self._commission_revision.setPlaceholderText("Approved commissioning revision / record reference")
        self._commission_ratio = QLabel("Select a persisted binding.", self)
        self._commission_ratio.setAccessibleName("Selected binding commissioning ratio")
        self._commission_ratio.setAccessibleDescription(
            "Read-only ratio evidence associated with the selected persisted measurement binding."
        )
        self._commission_status = QLabel("Select a terminal or Bus attachment binding to commission.", self)
        self._commission_status.setWordWrap(True)
        self._commission_status.setAccessibleName("Instrument commissioning status")
        self._commission = QPushButton("Record Instrument Commissioning", self)
        self._commission.setObjectName("RecordProtectionInstrumentCommissioning")
        self._commission.setAccessibleName("Record instrument commissioning")
        self._commission.setAccessibleDescription("Persist commissioning ratings, display units, polarity and revision for the selected binding.")
        self._commission.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._commission.setEnabled(False)
        self._commission.clicked.connect(self._record_commissioning)
        self._create = QPushButton("Create Protection Measurement Binding", self)
        self._create.setObjectName("CreateProtectionMeasurementBinding")
        self._create.setAccessibleName("Create Protection measurement binding")
        self._create.setAccessibleDescription("Create the selected physical instrument to RelayInput association through the Application.")
        self._create.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._create.clicked.connect(self._create_binding)

        self._ratio_reference.setAccessibleName("Authoritative instrument model ratio reference")
        self._ratio_reference.setAccessibleDescription(
            "Read-only ratio published by the selected CT, PT or CVT engineering model; it does not replace the explicit binding ratio."
        )
        self._commission_ratio.setAccessibleName("Selected binding commissioning ratio")
        self._commission_ratio.setAccessibleDescription(
            "Read-only ratio evidence associated with the selected persisted measurement binding."
        )
        self._status.setAccessibleDescription(
            "Reports binding validation, project-scope availability and Application command feedback."
        )
        self._commission_status.setAccessibleDescription(
            "Reports commissioning eligibility, validation and persistence feedback for the selected binding."
        )
        input_descriptions = (
            (self._element, "Select the Protection relay or element that owns the target RelayInput."),
            (self._relay_input, "Select the exact typed RelayInput declared by the selected Protection element."),
            (self._instrument, "Select a physical CT, PT or CVT from the active project's engineering inventory."),
            (self._channel, "Select the configured physical measurement channel supplied by the selected instrument."),
            (self._source_endpoint, "Select the measured Core equipment endpoint; this is not a free-form equipment identity."),
            (self._electrical_side, "Select the electrical side represented by the physical instrument channel."),
            (self._phase, "Select the phase or sequence represented by the measurement channel."),
            (self._result_quantity, "Enter the exact result quantity key expected by the target RelayInput; no quantity alias is inferred."),
            (self._ratio, "Enter the explicit physical instrument ratio. The authoritative model ratio is shown separately for comparison."),
            (self._commission_primary, "Enter the commissioned primary rating in the selected primary display unit."),
            (self._commission_secondary, "Enter the commissioned secondary rating in the selected secondary display unit."),
            (self._commission_primary_unit, "Select the display unit for the commissioned primary rating."),
            (self._commission_secondary_unit, "Select the display unit for the commissioned secondary rating."),
            (self._commission_polarity, "Select the documented CT/PT/CVT polarity convention used by the commissioned channel."),
            (self._commission_revision, "Enter the approved commissioning revision or record reference supporting these values."),
        )
        for widget, description in input_descriptions:
            widget.setAccessibleDescription(description)

        form = QFormLayout()
        form.addRow("Protection element", self._element)
        form.addRow("RelayInput", self._relay_input)
        form.addRow("Physical CT/PT/CVT", self._instrument)
        form.addRow("Configured measurement channel", self._channel)
        form.addRow("Measured equipment endpoint", self._source_endpoint)
        form.addRow("Electrical side", self._electrical_side)
        form.addRow("Phase / sequence", self._phase)
        form.addRow("Result quantity key", self._result_quantity)
        form.addRow("Instrument ratio", self._ratio)
        form.addRow("Model ratio reference", self._ratio_reference)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._create)
        layout.addWidget(QLabel("Persisted physical measurement bindings", self))
        layout.addWidget(self._existing_bindings)
        layout.addWidget(self._commissioning_evidence)
        commissioning_form = QFormLayout()
        commissioning_form.addRow("Primary rating", self._commission_primary)
        commissioning_form.addRow("Primary display unit", self._commission_primary_unit)
        commissioning_form.addRow("Secondary rating", self._commission_secondary)
        commissioning_form.addRow("Secondary display unit", self._commission_secondary_unit)
        commissioning_form.addRow("Polarity convention", self._commission_polarity)
        commissioning_form.addRow("Commissioning revision", self._commission_revision)
        commissioning_form.addRow("Binding ratio", self._commission_ratio)
        layout.addLayout(commissioning_form)
        layout.addWidget(self._commission)
        layout.addWidget(self._commission_status)
        layout.addWidget(self._status)

        # Match keyboard traversal to the visible engineering workflow rather
        # than QObject construction order (the commissioning controls are
        # constructed before the Create action but appear after the binding list).
        focus_order = (
            self._element,
            self._relay_input,
            self._instrument,
            self._channel,
            self._source_endpoint,
            self._electrical_side,
            self._phase,
            self._result_quantity,
            self._ratio,
            self._create,
            self._existing_bindings,
            self._commission_primary,
            self._commission_primary_unit,
            self._commission_secondary,
            self._commission_secondary_unit,
            self._commission_polarity,
            self._commission_revision,
            self._commission,
        )
        for previous, current in zip(focus_order, focus_order[1:]):
            QWidget.setTabOrder(previous, current)

        self._element.currentIndexChanged.connect(self._refresh_inputs)
        self._relay_input.currentIndexChanged.connect(self._refresh_input_channel)
        self._instrument.currentIndexChanged.connect(self._refresh_ratio_reference)
        self._source_endpoint.currentIndexChanged.connect(self._refresh_side_choices)
        for control in (self._element, self._relay_input, self._instrument, self._channel, self._source_endpoint, self._electrical_side, self._phase):
            control.currentIndexChanged.connect(self._update_create_enabled)
        self._ratio.textChanged.connect(self._update_create_enabled)
        self._result_quantity.textChanged.connect(self._update_create_enabled)
        self.refresh()

    @staticmethod
    def _normalized_type(value: Any) -> str:
        normalized = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
        return {
            "buses": "bus",
            "lines": "line",
            "cables": "cable",
            "pts": "pt",
            "potential_transformers": "potential_transformer",
            "capacitive_voltage_transformers": "cvt",
            "cvts": "cvt",
        }.get(normalized, normalized)

    @classmethod
    def _instrument_kind(cls, element: Any) -> str | None:
        kind = cls._normalized_type(getattr(element, "element_type", ""))
        if kind in cls._INSTRUMENT_TYPES:
            return cls._INSTRUMENT_TYPES[kind]
        labels = getattr(element, "labels", {}) or {}
        for key in ("type", "equipment_type", "family"):
            candidate = cls._normalized_type(labels.get(key))
            if candidate in cls._INSTRUMENT_TYPES:
                return cls._INSTRUMENT_TYPES[candidate]
        return None

    def _add_placeholder(self, combo: QComboBox, label: str = "Select explicitly…") -> None:
        combo.clear()
        combo.addItem(label, None)

    def refresh(self) -> None:
        """Rebuild all choices from detached active-project Application read models."""
        self._refreshing = True
        self._create.setEnabled(False)
        self._existing_bindings.clear()
        self._project_scope = None
        self._persisted_bindings = {}
        self._commission.setEnabled(False)
        self._commission_primary.clear()
        self._commission_secondary.clear()
        self._commission_primary_unit.clear()
        self._commission_secondary_unit.clear()
        self._commission_display_factors = {"primary": 1.0, "secondary": 1.0}
        self._commission_revision.clear()
        self._commission_polarity.clear()
        self._commission_ratio.setText("Select a persisted binding.")
        self._commission_status.setText("Select a terminal or Bus attachment binding to commission.")
        self._commissioning_evidence.setText(
            "Select a persisted binding to inspect its commissioning record and qualification evidence."
        )
        self._ratio.clear()
        self._result_quantity.clear()
        has_eligible_elements = False
        try:
            self._add_placeholder(self._element)
            self._add_placeholder(self._relay_input)
            self._add_placeholder(self._instrument)
            self._add_placeholder(self._channel)
            self._add_placeholder(self._source_endpoint)
            self._add_placeholder(self._electrical_side)
            self._add_placeholder(self._phase)
            self._network_elements = {}
            self._functions = {}
            self._function_configurations = {}
            self._channels = {}
            self._instruments = {}
            try:
                lifecycle = self._application.project_lifecycle
                context = lifecycle.context
                if not lifecycle.has_project or lifecycle.state != "ACTIVE" or context is None:
                    raise RuntimeError("An active project is required for PT/CVT protection binding authoring.")
                project_scope = (str(context.project_id), int(lifecycle.activation_generation))
                network = self._application.read_network()
                functions = self._application.read_protection_function_configurations()
                channel_configs = self._application.read_measurement_channel_configurations()
                current_lifecycle = self._application.project_lifecycle
                current_context = current_lifecycle.context
                current_scope = (
                    (str(current_context.project_id), int(current_lifecycle.activation_generation))
                    if current_lifecycle.has_project and current_lifecycle.state == "ACTIVE" and current_context is not None
                    else None
                )
                if current_scope != project_scope:
                    raise RuntimeError("Project activation changed while binding editor choices were being loaded.")
                self._project_scope = project_scope
            except (RuntimeError, AttributeError) as exc:
                self._status.setText(f"Binding editor unavailable: {exc}")
                self._create.setEnabled(False)
                return

            self._network_elements = {str(item.object_id): item for item in network.elements}
            self._channels = {str(item.channel_id): item for item in channel_configs}
            self._instruments = {
                object_id: item for object_id, item in self._network_elements.items()
                if self._instrument_kind(item) in {"CT", "PT", "CVT"}
            }
            for configuration in sorted(functions, key=lambda item: (str(item.relay_id), str(item.element_id))):
                self._function_configurations[str(configuration.element_id)] = configuration
                eligible = False
                for channel_id in configuration.input_channel_ids.values():
                    channel = self._channels.get(str(channel_id))
                    instrument = self._instruments.get(str(getattr(channel, "source_id", ""))) if channel else None
                    if channel is None or instrument is None:
                        continue
                    instrument_kind = self._instrument_kind(instrument)
                    expected_signal = "current" if instrument_kind == "CT" else "voltage"
                    if str(channel.signal_type).strip().lower() == expected_signal:
                        eligible = True
                        break
                if eligible:
                    self._functions[str(configuration.element_id)] = configuration
                    self._element.addItem(
                        f"{configuration.function_code} | {configuration.element_id} | Relay {configuration.relay_id}",
                        str(configuration.element_id),
                    )

            self._populate_source_endpoints(network)
            has_eligible_elements = self._element.count() > 1
            if not has_eligible_elements:
                self._status.setText(
                    "No configured protection RelayInput is currently backed by a compatible CT current or PT/CVT voltage channel. "
                    "Configure the function input and physical instrument secondary channel first."
                )
            self._refresh_existing_bindings()
        finally:
            self._refreshing = False
        if has_eligible_elements:
            self._refresh_inputs()

    def select_protection_element(self, element_id: str) -> bool:
        """Select one existing eligible function by its canonical element identity."""
        normalized = str(element_id).strip()
        if not normalized:
            return False
        index = self._element.findData(normalized)
        if index < 0:
            return False
        self._element.setCurrentIndex(index)
        if str(self._element.currentData() or "") != normalized:
            return False
        # Prefer an already-persisted binding for this exact function so the
        # engineer lands on evidence, not merely on the function filter.
        for row in range(self._existing_bindings.count()):
            item = self._existing_bindings.item(row)
            binding_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
            binding = self._persisted_bindings.get(binding_id)
            if binding is not None and str(binding.protection_element_id) == normalized:
                self._existing_bindings.setCurrentRow(row)
                return True
        self._existing_bindings.setCurrentRow(-1)
        self._commissioning_evidence.setText(
            "No persisted measurement binding exists for this Protection function yet. "
            "Configured RelayInputs are shown above; create an explicit CT/PT/CVT binding "
            "before commissioning evidence can be recorded."
        )
        return True

    def _bus_attachment_count(self, bus_id: str) -> int:
        """Read the active SLD Bus presentation's configured attachment count."""
        from ui.sld.bus_presentation import DEFAULT_SLD_BUS_PRESENTATION

        lifecycle = getattr(self._application, "project_lifecycle", None)
        presentation = getattr(lifecycle, "presentation", None)
        document = getattr(presentation, "active_document", presentation)
        model = getattr(document, "model", None)
        nodes = tuple(getattr(model, "nodes", ()))
        matches = tuple(
            node for node in nodes
            if str(getattr(node, "equipment_id", "")) == bus_id
        )
        if len(matches) != 1:
            return DEFAULT_SLD_BUS_PRESENTATION.attachment_count
        properties = getattr(matches[0], "properties", {})
        try:
            return DEFAULT_SLD_BUS_PRESENTATION.from_mapping(properties).attachment_count
        except (TypeError, ValueError, OverflowError):
            # A malformed presentation must not make the entire protection
            # editor unavailable. The renderer uses the same canonical default.
            return DEFAULT_SLD_BUS_PRESENTATION.attachment_count

    def _populate_source_endpoints(self, network: Any) -> None:
        self._add_placeholder(self._source_endpoint)
        roles_by_type = getattr(self._application, "TERMINAL_ROLES_BY_TYPE", {})
        for element in sorted(network.elements, key=lambda item: (str(item.element_type), str(item.object_id))):
            kind = self._normalized_type(element.element_type)
            if kind == "bus":
                attachment_count = self._bus_attachment_count(str(element.object_id))
                for slot in range(attachment_count):
                    endpoint = EndpointReference.bus(
                        bus_id=str(element.object_id),
                        attachment_id=f"attachment-{slot}",
                    )
                    self._source_endpoint.addItem(
                        f"BUS {element.object_id} | attachment-{slot}", endpoint
                    )
                continue
            if kind not in roles_by_type:
                continue
            try:
                equipment_type = EquipmentType(kind)
            except (TypeError, ValueError):
                continue
            for role in roles_by_type.get(kind, ()):
                endpoint = EndpointReference.terminal(
                    equipment_type=equipment_type,
                    equipment_id=str(element.object_id),
                    terminal_role=str(role),
                )
                self._source_endpoint.addItem(
                    f"{kind.upper()} {element.object_id} | {role}", endpoint
                )

    def _refresh_inputs(self, *_: Any) -> None:
        if self._refreshing:
            return
        self._refreshing = True
        try:
            self._add_placeholder(self._relay_input)
            self._add_placeholder(self._channel)
            self._add_placeholder(self._instrument)
            self._add_placeholder(self._phase)
            element_id = self._element.currentData()
            configuration = self._functions.get(str(element_id)) if element_id else None
            if configuration is None:
                return
            for input_name, channel_id in sorted(configuration.input_channel_ids.items()):
                channel = self._channels.get(str(channel_id))
                instrument = self._instruments.get(str(getattr(channel, "source_id", ""))) if channel else None
                if (
                    channel is None
                    or instrument is None
                    or str(channel.signal_type).strip().lower() != (
                        "current" if self._instrument_kind(instrument) == "CT" else "voltage"
                    )
                ):
                    continue
                self._relay_input.addItem(str(input_name), (str(input_name), str(channel_id)))
            self._create.setEnabled(False)
            self._status.setText("Select a RelayInput, its configured channel, and the physical CT/PT/CVT explicitly.")
        finally:
            self._refreshing = False

    def _refresh_input_channel(self, *_: Any) -> None:
        if self._refreshing:
            return
        self._refreshing = True
        try:
            self._add_placeholder(self._channel)
            self._add_placeholder(self._instrument)
            self._add_placeholder(self._phase)
            selection = self._relay_input.currentData()
            if not selection:
                self._create.setEnabled(False)
                return
            _, channel_id = selection
            channel = self._channels.get(str(channel_id))
            if channel is None:
                self._create.setEnabled(False)
                return
            self._channel.addItem(
                f"{channel.channel_id} | {channel.name} | {channel.signal_type} / {channel.unit}",
                str(channel.channel_id),
            )
            instrument_id = str(channel.source_id or "")
            instrument = self._instruments.get(instrument_id)
            if instrument is not None:
                self._instrument.addItem(
                    f"{self._instrument_kind(instrument)} | {instrument_id}",
                    instrument_id,
                )
            self._phase.addItem(str(channel.phase), str(channel.phase))
            self._create.setEnabled(False)
            self._refresh_ratio_reference()
            self._status.setText(
                "Channel and physical instrument are identified from the configured source; "
                "select each explicitly and enter the exact phase and instrument ratio."
            )
        finally:
            self._refreshing = False

    def _refresh_ratio_reference(self, *_: Any) -> None:
        instrument_id = self._instrument.currentData()
        instrument = self._instruments.get(str(instrument_id)) if instrument_id else None
        if instrument is None:
            self._ratio_reference.setText("Select a CT/PT/CVT to inspect its authoritative model ratio.")
            return
        instrument_kind = self._instrument_kind(instrument)
        ratio_key = "ratio" if instrument_kind == "CT" else "voltage_ratio"
        ratio_label = "current" if instrument_kind == "CT" else "voltage"
        ratio = instrument.attributes.get(ratio_key)
        self._ratio_reference.setText(
            f"Authoritative model {ratio_label} ratio: "
            + (str(ratio) if ratio is not None else "not exposed — Application validation will reject unavailable ratio")
        )

    def _refresh_side_choices(self, *_: Any) -> None:
        if self._refreshing:
            return
        endpoint = self._source_endpoint.currentData()
        self._add_placeholder(self._electrical_side)
        if endpoint is None:
            return
        if endpoint.is_bus:
            self._electrical_side.addItem("Bus side", "bus")
        elif endpoint.terminal_role == "FROM":
            self._electrical_side.addItem("From side", "from")
        elif endpoint.terminal_role == "TO":
            self._electrical_side.addItem("To side", "to")
        else:
            self._electrical_side.addItem("Equipment terminal side", "equipment")

    def _update_create_enabled(self, *_: Any) -> None:
        if self._refreshing:
            return
        complete = all((
            self._element.currentData(), self._relay_input.currentData(),
            self._instrument.currentData(), self._channel.currentData(),
            self._source_endpoint.currentData(), self._electrical_side.currentData(),
            self._phase.currentData(), self._result_quantity.text().strip(),
            self._ratio.text().strip(),
        ))
        self._create.setEnabled(bool(complete))

    def _create_binding(self) -> None:
        scope = self._project_scope
        current_scope = _active_project_scope(self._application)
        if scope is None or current_scope != scope:
            self._status.setText("Binding authoring stopped: the active project changed. Reload the editor and reselect every source.")
            self.refresh()
            return
        element_id = self._element.currentData()
        input_selection = self._relay_input.currentData()
        instrument_id = self._instrument.currentData()
        channel_id = self._channel.currentData()
        endpoint = self._source_endpoint.currentData()
        electrical_side = self._electrical_side.currentData()
        phase = self._phase.currentData()
        result_quantity = self._result_quantity.text().strip()
        ratio_text = self._ratio.text().strip()
        if not all((element_id, input_selection, instrument_id, channel_id, endpoint, electrical_side, phase, result_quantity, ratio_text)):
            self._status.setText("Every binding field is explicit and required; complete all selections and numeric entries.")
            return
        try:
            ratio = float(ratio_text)
            if ratio <= 0:
                raise ValueError("Instrument ratio must be positive.")
            channel = self._channels[str(channel_id)]
            instrument = self._instruments[str(instrument_id)]
            instrument_kind = self._instrument_kind(instrument)
            expected_measurement_type = "current" if instrument_kind == "CT" else "voltage"
            if instrument_kind not in {"CT", "PT", "CVT"}:
                raise ValueError("Selected physical instrument is not a supported CT/PT/CVT.")
            if str(channel.source_id) != str(instrument_id):
                raise ValueError("Selected channel is not sourced by the selected physical CT/PT/CVT.")
            if str(channel.signal_type).strip().lower() != expected_measurement_type:
                raise ValueError("Selected channel signal type does not match the physical instrument family.")
            if str(channel.phase).strip().upper() != str(phase).strip().upper():
                raise ValueError("Selected phase/sequence does not match the configured physical channel.")
            binding = ProtectionMeasurementBinding(
                binding_id=str(uuid4()),
                protection_element_id=str(element_id),
                source_equipment_id=str(endpoint.object_id),
                source_endpoint_reference=endpoint,
                electrical_side=str(electrical_side),
                measurement_type=expected_measurement_type,
                phase_or_sequence=str(phase),
                result_quantity=result_quantity,
                instrument_id=str(instrument_id),
                instrument_ratio=ratio,
                channel_id=str(channel_id),
                relay_input_id=str(input_selection[0]),
            )
            if _active_project_scope(self._application) != scope:
                raise RuntimeError("Project activation changed before the binding command could be submitted.")
            result = self._application.execute(
                CreateProtectionMeasurementBindingCommand(binding=binding)
            )
            if _active_project_scope(self._application) != scope:
                self._status.setText("Binding command returned after the project activation changed; reload the editor before continuing.")
                return
        except Exception as exc:
            self._status.setText(f"Binding rejected: {exc}")
            return
        if not getattr(result, "success", False):
            self._status.setText(
                getattr(result, "message", "Application rejected the protection measurement binding.")
            )
            return
        self._ratio.clear()
        self._result_quantity.clear()
        self.refresh()
        self._status.setText(
            getattr(result, "message", "Protection measurement binding created and validated.")
        )

    def _refresh_existing_bindings(self) -> None:
        """Project persisted bindings against current project read models."""
        lifecycle = getattr(self._application, "project_lifecycle", None)
        context = getattr(lifecycle, "context", None)
        current_scope = (
            (str(context.project_id), int(lifecycle.activation_generation))
            if lifecycle is not None
            and lifecycle.has_project
            and lifecycle.state == "ACTIVE"
            and context is not None
            else None
        )
        if self._project_scope is None or current_scope != self._project_scope:
            self._existing_bindings.addItem(
                "Binding inventory withheld: project activation changed; refresh the editor."
            )
            return
        try:
            bindings = self._application.read_protection_measurement_bindings()
        except (RuntimeError, AttributeError) as exc:
            if _active_project_scope(self._application) == self._project_scope:
                self._existing_bindings.addItem(f"Binding inventory unavailable: {exc}")
            return
        if _active_project_scope(self._application) != self._project_scope:
            self._existing_bindings.clear()
            self._persisted_bindings = {}
            self._existing_bindings.addItem("Binding inventory withheld: project activation changed during the read.")
            return

        self._existing_bindings.clear()
        self._persisted_bindings = {str(item.binding_id): item for item in bindings}
        if not bindings:
            self._existing_bindings.addItem("No persisted Protection measurement bindings.")
            return

        for binding in bindings:
            issues: list[str] = []
            review: list[str] = []
            configuration = self._function_configurations.get(
                str(binding.protection_element_id)
            )
            if configuration is None:
                issues.append("protection element is not configured")
            else:
                configured_channel = configuration.input_channel_ids.get(
                    str(binding.relay_input_id)
                )
                if configured_channel is None:
                    issues.append("RelayInput is absent from the function configuration")
                elif str(configured_channel) != str(binding.channel_id):
                    issues.append("binding channel differs from the configured RelayInput channel")

            channel = self._channels.get(str(binding.channel_id))
            if channel is None:
                issues.append("measurement channel is missing")
            else:
                if str(getattr(channel, "source_id", "")) != str(binding.instrument_id):
                    issues.append("channel source does not match the physical instrument")
                if str(getattr(channel, "signal_type", "")).strip().lower() != str(
                    binding.measurement_type
                ).strip().lower():
                    issues.append("channel signal type does not match the binding measurement")
                if str(getattr(channel, "phase", "")).strip().upper() != str(
                    binding.phase_or_sequence
                ).strip().upper():
                    issues.append("channel phase/sequence does not match the binding")

            instrument = self._network_elements.get(str(binding.instrument_id))
            if instrument is None:
                issues.append("physical instrument is missing from the active project")
            elif str(getattr(instrument, "object_id", "")) != str(binding.instrument_id):
                issues.append("physical instrument identity does not match the binding")
            else:
                instrument_kind = self._instrument_kind(instrument)
                if str(binding.measurement_type).strip().lower() == "voltage" and instrument_kind not in {"PT", "CVT"}:
                    issues.append("voltage binding instrument is not a PT/CVT")
                elif str(binding.measurement_type).strip().lower() == "current" and instrument_kind != "CT":
                    issues.append("current binding instrument is not a CT")
                model_ratio = (getattr(instrument, "attributes", {}) or {}).get(
                    "voltage_ratio" if str(binding.measurement_type).lower() == "voltage"
                    else "ratio"
                )
                if model_ratio is None:
                    review.append("model ratio not exposed; explicit ratio retained without inference")
                else:
                    try:
                        if float(model_ratio) != float(binding.instrument_ratio):
                            issues.append("explicit binding ratio differs from the instrument model ratio")
                    except (TypeError, ValueError, OverflowError):
                        review.append("instrument model ratio is not numeric; manual engineering review required")

            endpoint = binding.source_endpoint_reference
            endpoint_kind = str(endpoint.get("kind", "")).strip().lower()
            endpoint_id = str(endpoint.get("object_id", ""))
            endpoint_role = str(endpoint.get("terminal_role", ""))
            endpoint_type = str(endpoint.get("equipment_type", ""))
            source_id = str(binding.source_equipment_id)
            source = self._network_elements.get(source_id)
            if source is None:
                issues.append("measured source equipment is missing")
            if endpoint_id != source_id:
                issues.append("source endpoint identity differs from source equipment")
            if source is not None:
                source_kind = self._normalized_type(getattr(source, "element_type", ""))
                if endpoint_kind == "bus" and source_kind != "bus":
                    issues.append("Bus attachment endpoint does not reference Bus equipment")
                elif endpoint_kind == "terminal" and endpoint_type:
                    if self._normalized_type(endpoint_type) != source_kind:
                        issues.append("terminal equipment family differs from source equipment")
            if endpoint_kind == "terminal":
                expected_side = {"FROM": "from", "TO": "to"}.get(endpoint_role, "equipment")
                if not endpoint_role:
                    issues.append("source terminal role is missing")
                elif str(binding.electrical_side).strip().lower() != expected_side:
                    issues.append("electrical side does not match the terminal role")
            elif endpoint_kind == "bus":
                if str(binding.electrical_side).strip().lower() != "bus":
                    issues.append("electrical side does not match the Bus attachment endpoint")
            else:
                issues.append("source endpoint kind is unsupported")

            if issues:
                state = "INVALID"
                detail = "; ".join(issues)
            elif review:
                state = "REVIEW"
                detail = "; ".join(review)
            else:
                state = "CONSISTENT"
                detail = "Current project links and explicit instrument ratio agree."

            commissioning_state = _commissioning_display_state(
                getattr(binding, "metadata", None)
            )
            endpoint_label = (
                f"{endpoint_kind}:{endpoint_id}:{endpoint_role}"
                if endpoint_kind == "terminal"
                else f"bus:{endpoint_id}:{endpoint.get('attachment_id', '')}"
            )
            ratio_label = f"{float(binding.instrument_ratio):g}"
            primary_side = getattr(binding, "instrument_primary_side", None)
            if primary_side:
                ratio_label += f" · primary {primary_side}"
            self._existing_bindings.addItem(
                f"[{state} · {commissioning_state}] Binding {binding.binding_id} | "
                f"{binding.protection_element_id}:{binding.relay_input_id} | "
                f"{binding.measurement_type} {binding.result_quantity} | "
                f"Instrument {binding.instrument_id} ratio {ratio_label} | "
                f"Channel {binding.channel_id} phase {binding.phase_or_sequence}\n"
                f"Source {source_id} / {binding.electrical_side} / {endpoint_label}\n"
                f"{detail}"
            )
            self._existing_bindings.item(self._existing_bindings.count() - 1).setData(
                Qt.ItemDataRole.UserRole, str(binding.binding_id)
            )



    def _populate_commission_unit_choices(self, instrument_type: str) -> None:
        """Offer explicit display units while keeping stored ratings canonical."""
        choices = (("A", 1.0), ("kA", 1000.0)) if instrument_type == "CT" else (("V", 1.0), ("kV", 1000.0))
        self._commission_primary.clear()
        self._commission_secondary.clear()
        self._commission_display_factors = {"primary": 1.0, "secondary": 1.0}
        for combo in (self._commission_primary_unit, self._commission_secondary_unit):
            combo.clear()
            for label, factor in choices:
                combo.addItem(label, (choices[0][0], factor))
            combo.setCurrentIndex(0)

    def _convert_commission_display_value(self, field: str, line: QLineEdit, combo: QComboBox) -> None:
        """Change the displayed unit without changing the canonical physical quantity."""
        try:
            new_factor = self._display_unit_factor(combo)
        except (TypeError, ValueError):
            return
        old_factor = float(self._commission_display_factors.get(field, 1.0))
        raw = line.text().strip()
        if raw:
            try:
                canonical_value = float(raw) * old_factor
                line.setText(f"{canonical_value / new_factor:.12g}")
            except (TypeError, ValueError, OverflowError):
                line.clear()
        self._commission_display_factors[field] = new_factor

    @staticmethod
    def _display_unit_factor(combo: QComboBox) -> float:
        data = combo.currentData()
        if not isinstance(data, (tuple, list)) or len(data) != 2:
            raise ValueError("Select an explicit commissioning display unit.")
        return float(data[1])

    def _commissioning_live_diagnostics(self, binding: Any, record: Mapping[str, Any]) -> tuple[str, ...]:
        """Compare persisted evidence with the exposed active-project channel contract only."""
        if self._project_scope is None or _active_project_scope(self._application) != self._project_scope:
            return ("CURRENT CORRELATION WITHHELD — project activation changed; refresh before review.",)
        try:
            ProtectionInstrumentCommissioning.from_dict(record)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            return (f"CURRENT CORRELATION NOT RUN — structurally invalid record ({exc}).",)

        issues: list[str] = []
        observations: list[str] = []
        instrument = self._instruments.get(str(getattr(binding, "instrument_id", "")))
        if instrument is None:
            issues.append("physical instrument is missing from the active network read model")
        elif self._instrument_kind(instrument) != record.get("instrument_type"):
            issues.append("physical instrument family differs from commissioning record")

        channel = self._channels.get(str(getattr(binding, "channel_id", "")))
        if channel is None:
            issues.append("MeasurementChannel configuration is missing")
        else:
            config = self._function_configurations.get(str(getattr(binding, "protection_element_id", "")))
            configured = config.input_channel_ids.get(str(getattr(binding, "relay_input_id", ""))) if config else None
            if configured is None:
                issues.append("current RelayInput configuration is unresolved")
            elif str(configured) != str(getattr(binding, "channel_id", "")):
                issues.append("current RelayInput channel differs from persisted binding")

            if str(getattr(channel, "channel_id", "")) != str(record.get("channel_id", "")):
                issues.append("current channel identity differs from commissioning record")
            source_id = getattr(channel, "source_id", None)
            if str(source_id or "") != str(getattr(binding, "instrument_id", "")):
                issues.append("current channel source identity differs from persisted instrument")

            source_family = str(getattr(channel, "source_equipment_type", "") or "").strip().upper()
            if not source_family:
                issues.append("channel configuration does not expose its physical source equipment family")
            elif source_family != str(record.get("instrument_type", "")).strip().upper():
                issues.append("channel source equipment family differs from commissioning record")

            signal_type = str(getattr(channel, "signal_type", "")).strip().upper()
            binding_type = str(getattr(binding, "measurement_type", "")).strip().upper()
            if signal_type != binding_type:
                issues.append("current channel signal family differs from persisted binding")

            phase = str(getattr(channel, "phase", "")).strip().upper()
            if phase and phase != str(getattr(binding, "phase_or_sequence", "")).strip().upper():
                issues.append("current channel phase/sequence differs from persisted binding")
            if not phase:
                issues.append("channel configuration does not expose phase/sequence")

            channel_unit = str(getattr(channel, "unit", "")).strip()
            commissioned_secondary_unit = str(record.get("secondary_unit", "")).strip()
            if not channel_unit:
                issues.append("channel configuration does not expose its engineering unit")
            elif commissioned_secondary_unit and channel_unit.casefold() != commissioned_secondary_unit.casefold():
                issues.append("channel engineering unit differs from the persisted commissioning secondary unit")

            terminal = getattr(channel, "source_terminal_reference", None)
            if not isinstance(terminal, Mapping):
                issues.append("channel configuration does not expose a canonical source terminal reference")
            else:
                terminal_equipment = str(terminal.get("object_id", "")).strip()
                terminal_family = str(terminal.get("equipment_type", "")).strip().upper()
                terminal_role = str(terminal.get("terminal_role", "")).strip()
                if terminal_equipment != str(getattr(binding, "instrument_id", "")):
                    issues.append("channel source terminal belongs to a different physical instrument")
                commissioned_terminal_id = str(record.get("terminal_id", "")).strip()
                if commissioned_terminal_id and terminal_equipment != commissioned_terminal_id:
                    issues.append("channel source terminal owner differs from commissioning evidence")
                if terminal_family and source_family and terminal_family != source_family:
                    issues.append("channel source terminal equipment family conflicts with channel source family")
                commissioned_role = str(record.get("terminal_role", "")).strip()
                if commissioned_role and terminal_role != commissioned_role:
                    issues.append("channel source terminal role differs from commissioning evidence")
                observations.append(
                    "channel source terminal="
                    f"{terminal_family or 'family unavailable'}:{terminal_equipment or 'identity unavailable'}:{terminal_role or 'role unavailable'}"
                )

            channel_polarity = getattr(channel, "polarity", None)
            polarity_convention = str(record.get("polarity_convention", "")).strip().upper()
            expected_polarity = (
                1.0 if polarity_convention in {"P1_TO_P2", "H1_TO_H2"}
                else -1.0 if polarity_convention in {"P2_TO_P1", "H2_TO_H1"}
                else None
            )
            try:
                actual_polarity = float(channel_polarity)
            except (TypeError, ValueError, OverflowError):
                actual_polarity = None
            if expected_polarity is None:
                issues.append("commissioning polarity convention is unsupported or unavailable")
            elif actual_polarity != expected_polarity:
                issues.append("current channel polarity multiplier differs from the commissioned direction")
            observations.append(
                f"channel polarity multiplier={channel_polarity if channel_polarity is not None else 'not exposed'}; "
                f"commissioned polarity convention={polarity_convention or 'not recorded'}; "
                f"expected multiplier={expected_polarity if expected_polarity is not None else 'unresolved'}"
            )
            observations.append(
                f"channel nominal={getattr(channel, 'nominal_value', 'not exposed')}; "
                f"scale={getattr(channel, 'scale', 'not exposed')}; "
                f"unit={channel_unit or 'not exposed'}"
            )

        if issues:
            return tuple(
                [*(f"CURRENT CONFIGURATION DRIFT / UNRESOLVED — {issue}." for issue in issues), *observations]
            )
        return (
            "EXPOSED CONFIGURATION CONSISTENT — active instrument, RelayInput/channel association, source family, "
            "signal, phase, unit and exposed source-terminal identity/role agree with the persisted binding/evidence.",
            *observations,
            "Polarity multiplier and commissioning polarity convention are both displayed but are not equated: "
            "their semantic crosswalk is not established by this read-model comparison.",
            "Full live qualification remains UNRESOLVED — this is a bounded read-model consistency check, not "
            "authoritative commissioning validation of the complete physical MeasurementChannel contract.",
        )

    def _commissioning_history_timeline(self, metadata: Mapping[str, Any]) -> tuple[str, ...]:
        """Present retained commissioning records in grouped, read-only sections."""
        history_present = "instrument_commissioning_history" in metadata
        history = metadata.get("instrument_commissioning_history") if history_present else ()
        if not history_present:
            lines = ["Commissioning history: NOT RETAINED — no historical snapshots are present."]
        elif not isinstance(history, (list, tuple)):
            return ("Commissioning history: INVALID — history metadata is not a list or tuple.",)
        elif not history:
            lines = ["Commissioning history: RETAINED — zero historical snapshots."]
        else:
            lines = [f"Commissioning history: {len(history)} retained snapshot(s), oldest first (read-only)."]
        snapshots: list[tuple[str, Mapping[str, Any]]] = []
        records: list[tuple[str, Mapping[str, Any], bool]] = []
        for index, snapshot in enumerate(history if isinstance(history, (list, tuple)) else (), start=1):
            label = f"Historical snapshot {index}/{len(history)}"
            if not isinstance(snapshot, Mapping):
                lines.append(f"{label}: INVALID — entry is not a mapping; original entry is retained.")
                continue
            records.append((label, snapshot, True))
        current = metadata.get("instrument_commissioning")
        if isinstance(current, Mapping):
            records.append(("Current persisted record", current, False))
        for label, snapshot, historical in records:
            snapshots.append((label, snapshot))
            schema_version = _commissioning_schema_version(snapshot)
            if schema_version == 1:
                integrity = "LEGACY-UNQUALIFIED — original unit basis remains unknown"
            elif schema_version == 2:
                try:
                    from core.protection.instrument_commissioning import ProtectionInstrumentCommissioning
                    restored = ProtectionInstrumentCommissioning.from_dict(snapshot)
                    integrity = "schema-v2 record structurally accepted" if restored.is_qualified else "INVALID schema-v2 qualification state"
                except (KeyError, TypeError, ValueError, OverflowError) as exc:
                    integrity = f"INVALID schema-v2 record ({type(exc).__name__})"
            else:
                integrity = "INVALID or unsupported schema"
            record_kind = "HISTORICAL SNAPSHOT — not current qualification" if historical else "CURRENT PERSISTED SNAPSHOT — structural status only"
            lines.extend((
                f"{label}: {record_kind}",
                f"  Integrity: {integrity}; schema={schema_version if schema_version is not None else 'unrecognized'}",
                "  Identity: "
                + f"record={snapshot.get('commissioning_id', 'unavailable')}; "
                + f"revision={snapshot.get('commissioning_revision', 'unavailable')}; "
                + f"instrument={snapshot.get('instrument_id', 'unavailable')}; "
                + f"family={snapshot.get('instrument_type', 'unavailable')}; "
                + f"binding={snapshot.get('binding_id', 'unavailable')}; "
                + f"channel={snapshot.get('channel_id', 'unavailable')}",
                "  Ratings and units: "
                + f"primary={snapshot.get('primary_rating', 'unavailable')} {snapshot.get('primary_unit', 'unit unavailable')}; "
                + f"secondary={snapshot.get('secondary_rating', 'unavailable')} {snapshot.get('secondary_unit', 'unit unavailable')}; "
                + f"ratio={snapshot.get('ratio', 'unavailable')}",
                "  Polarity and phase: "
                + f"polarity={snapshot.get('polarity_convention', 'unavailable')}; "
                + f"phase/sequence={snapshot.get('phase_or_sequence', 'unavailable')}",
                "  Terminals: "
                + f"identity={snapshot.get('terminal_id', 'unavailable')}; role={snapshot.get('terminal_role', 'unavailable')}",
            ))
        if not records and not history_present:
            lines.append("Current persisted commissioning record: not present.")
        elif not isinstance(current, Mapping) and "instrument_commissioning" not in metadata:
            lines.append("Current persisted commissioning record: NOT COMMISSIONED — no record is present.")
        elif not isinstance(current, Mapping):
            lines.append("Current persisted commissioning record: INVALID — record is not a mapping.")
        lines.append("History integrity and continuity diagnostics (read-only):")
        for field, label in (("commissioning_id", "record identity"), ("commissioning_revision", "revision identifier")):
            occurrences: dict[str, list[str]] = {}
            for snapshot_label, snapshot in snapshots:
                raw_value = snapshot.get(field)
                if raw_value is None or raw_value == "":
                    lines.append(f"{snapshot_label}: {label} unavailable; no identity was inferred.")
                    continue
                occurrences.setdefault(str(raw_value), []).append(snapshot_label)
            duplicates = {value: labels for value, labels in occurrences.items() if len(labels) > 1}
            if duplicates:
                for value, labels in duplicates.items():
                    lines.append(f"DUPLICATE {label}: {value!r} appears in " + ", ".join(labels) + ".")
            elif occurrences:
                lines.append(f"{label.capitalize()}: no duplicate values found among {len(occurrences)} distinct value(s).")
        for field, label in (("instrument_id", "instrument"), ("binding_id", "binding"), ("channel_id", "channel")):
            values = {str(snapshot[field]) for _, snapshot in snapshots if snapshot.get(field) not in (None, "")}
            missing = sum(1 for _, snapshot in snapshots if snapshot.get(field) in (None, ""))
            if len(values) > 1:
                lines.append(f"LINEAGE CHANGE — {label} identity varies across retained snapshots: " + ", ".join(sorted(values)) + ". This is a persisted difference, not proof of invalidity or live drift.")
            elif len(values) == 1 and missing:
                lines.append(f"{label.capitalize()} lineage: one recorded identity plus {missing} snapshot(s) without that field; continuity cannot be established for all entries.")
            elif len(values) == 1:
                lines.append(f"{label.capitalize()} lineage: same recorded identity across available snapshots.")
            else:
                lines.append(f"{label.capitalize()} lineage: unavailable; no identity was inferred.")
        if len(snapshots) < 2:
            lines.append("Continuity assessment limited: fewer than two mapping snapshots are available.")
        comparison_fields = (
            "schema_version", "instrument_type", "instrument_id", "binding_id", "channel_id",
            "primary_rating", "primary_unit", "secondary_rating", "secondary_unit", "ratio",
            "polarity_convention", "phase_or_sequence", "terminal_id", "terminal_role",
            "commissioning_revision",
        )
        if len(snapshots) >= 2:
            lines.append("Revision comparison (exact persisted fields; no unit conversion or qualification inference):")
            for (older_label, older), (newer_label, newer) in zip(snapshots, snapshots[1:]):
                changes = [field for field in comparison_fields if older.get(field, "<absent>") != newer.get(field, "<absent>")]
                delta = "; ".join(
                    f"{field}: {older.get(field, '<absent>')} → {newer.get(field, '<absent>')}"
                    for field in changes
                ) if changes else "no differences in compared persisted fields"
                lines.append(f"{older_label} → {newer_label}: {delta}")
        else:
            lines.append("Revision comparison: unavailable — at least two mapping snapshots are required.")
        return tuple(lines)
    def _commissioning_evidence_summary(self, binding: Any) -> str:
        """Describe persisted commissioning provenance without qualifying or converting it."""
        raw_metadata = getattr(binding, "metadata", {})
        metadata = raw_metadata if isinstance(raw_metadata, Mapping) else None
        record_present = metadata is not None and "instrument_commissioning" in metadata
        record = metadata.get("instrument_commissioning") if metadata is not None else None
        lines = [
            f"Binding: {getattr(binding, 'binding_id', 'unavailable')}",
            f"Protection element / RelayInput: {getattr(binding, 'protection_element_id', 'unavailable')} / {getattr(binding, 'relay_input_id', 'unavailable')}",
            f"Physical instrument / channel: {getattr(binding, 'instrument_id', 'unavailable')} / {getattr(binding, 'channel_id', 'unavailable')}",
            f"Signal / quantity / phase: {getattr(binding, 'measurement_type', 'unavailable')} / {getattr(binding, 'result_quantity', 'unavailable')} / {getattr(binding, 'phase_or_sequence', 'unavailable')}",
        ]
        if metadata is not None:
            lines.extend(self._commissioning_history_timeline(metadata))
        if metadata is None:
            lines.append("Evidence category: CURRENT PERSISTED COMMISSIONING RECORD — INVALID; binding metadata is not a mapping.")
            lines.append("Historical commissioning evidence: unavailable because binding metadata cannot be interpreted.")
            lines.append("Current live configuration consistency: NOT ASSESSED.")
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED.")
            return "\n".join(lines)
        if not record_present:
            lines.append("Evidence category: CURRENT PERSISTED COMMISSIONING RECORD — NOT COMMISSIONED; no record is present.")
            lines.append("Historical commissioning evidence, if any, is shown separately above and does not qualify the current installation.")
            lines.append("Current live configuration consistency: NOT ASSESSED — no current persisted commissioning record is available.")
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED.")
            return "\n".join(lines)
        if not isinstance(record, Mapping):
            lines.append("Evidence category: CURRENT PERSISTED COMMISSIONING RECORD — INVALID; record is not a mapping.")
            lines.append("Historical commissioning evidence, if any, is shown separately above.")
            lines.append("Current live configuration consistency: NOT ASSESSED — current record is malformed.")
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED.")
            return "\n".join(lines)

        schema_version = _commissioning_schema_version(record)
        lines.append(f"Commissioning record: {record.get('commissioning_id', 'identity unavailable')}")
        lines.append(f"Recorded commissioning revision: {record.get('commissioning_revision', 'unavailable')}")
        # Full read-only historical timeline was added before current-record validation.
        lines.append(f"Schema version: {schema_version if schema_version is not None else 'INVALID / unrecognized'}")
        if schema_version == 1:
            lines.append("Evidence category: CURRENT PERSISTED COMMISSIONING RECORD — historical records are listed separately above.")
            lines.append(
                "Persisted evidence status: LEGACY-UNQUALIFIED — original evidence retained; primary/secondary "
                "unit basis is not inferred and these values are not presented as validated ratings."
            )
            lines.append("Current live configuration consistency: NOT ASSESSED — legacy evidence is not used to claim live qualification.")
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED — legacy evidence lacks a confirmed canonical rating/unit basis.")
            lines.append("Stored legacy keys: " + ", ".join(sorted(str(key) for key in record.keys())))
            return "\n".join(lines)
        if schema_version != 2:
            lines.append("Evidence category: CURRENT PERSISTED COMMISSIONING RECORD — historical records are listed separately above.")
            lines.append(
                "Persisted evidence status: INVALID — schema version is malformed or unsupported; original metadata is retained."
            )
            lines.append("Current live configuration consistency: NOT ASSESSED — persisted record is not structurally interpretable.")
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED.")
            return "\n".join(lines)

        validation_issues: list[str] = []
        instrument_type = record.get("instrument_type")
        if instrument_type not in {"CT", "PT", "CVT"}:
            validation_issues.append("instrument_type must be CT, PT or CVT.")
        expected_unit = "A" if instrument_type == "CT" else "V" if instrument_type in {"PT", "CVT"} else None
        for field in (
            "commissioning_id", "instrument_id", "binding_id", "channel_id",
            "terminal_id", "terminal_role", "commissioning_revision",
        ):
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                validation_issues.append(f"{field} must be a non-empty identity/value.")
        numeric_values: dict[str, float] = {}
        for field in ("primary_rating", "secondary_rating", "ratio"):
            value = record.get(field)
            if isinstance(value, bool):
                validation_issues.append(f"{field} must be a finite positive number.")
                continue
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                validation_issues.append(f"{field} must be a finite positive number.")
                continue
            if not math.isfinite(number) or number <= 0:
                validation_issues.append(f"{field} must be a finite positive number.")
                continue
            numeric_values[field] = number
        if len(numeric_values) == 3:
            expected_ratio = numeric_values["primary_rating"] / numeric_values["secondary_rating"]
            if not math.isfinite(expected_ratio) or abs(expected_ratio - numeric_values["ratio"]) > max(1e-9, abs(expected_ratio) * 1e-9):
                validation_issues.append("ratio must equal primary_rating / secondary_rating.")
        if expected_unit is not None:
            for field in ("primary_unit", "secondary_unit"):
                if record.get(field) != expected_unit:
                    validation_issues.append(f"{field} must use canonical {expected_unit} storage units for {instrument_type}.")
        allowed_polarities = (
            {"P1_TO_P2", "P2_TO_P1"} if instrument_type == "CT"
            else {"H1_TO_H2", "H2_TO_H1"} if instrument_type in {"PT", "CVT"}
            else set()
        )
        if record.get("polarity_convention") not in allowed_polarities:
            validation_issues.append("polarity_convention is missing or incompatible with the instrument family.")
        allowed_phases = {
            "A", "B", "C", "AB", "BC", "CA", "N",
            "POSITIVE_SEQUENCE", "NEGATIVE_SEQUENCE", "ZERO_SEQUENCE", "THREE_PHASE",
        }
        if record.get("phase_or_sequence") not in allowed_phases:
            validation_issues.append("phase_or_sequence is missing or unsupported.")
        raw_record_metadata = record.get("metadata")
        if not isinstance(raw_record_metadata, Mapping):
            validation_issues.append("metadata must be a mapping.")
        else:
            raw_entry_units = raw_record_metadata.get("entry_display_units", {})
            if not isinstance(raw_entry_units, Mapping):
                validation_issues.append("metadata.entry_display_units must be a mapping when present.")

        lines.append("Evidence category: CURRENT PERSISTED COMMISSIONING RECORD — historical records are listed separately above.")
        if validation_issues:
            lines.append("Persisted evidence status: INVALID — schema-v2 field validation failed; this is not proof of live installation status.")
            lines.extend(f"Validation issue: {issue}" for issue in validation_issues)
            lines.append("Current live configuration consistency: NOT ASSESSED — persisted evidence failed structural validation.")
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED.")
        else:
            lines.append("Persisted evidence status: STRUCTURALLY VALID schema-v2 record — this validates stored fields only, not the live installation.")
            lines.append("Current live configuration consistency:")
            lines.extend(self._commissioning_live_diagnostics(binding, record))
            lines.append("Full live CT/PT/CVT qualification: UNRESOLVED — exposed configuration checks do not establish the complete authoritative MeasurementChannel contract, including polarity.")
        for field, label in (
            ("instrument_type", "Instrument family"),
            ("instrument_id", "Instrument identity"),
            ("binding_id", "Binding identity"),
            ("channel_id", "Measurement channel"),
            ("primary_rating", "Stored primary rating"),
            ("primary_unit", "Stored primary unit"),
            ("secondary_rating", "Stored secondary rating"),
            ("secondary_unit", "Stored secondary unit"),
            ("ratio", "Recorded ratio"),
            ("polarity_convention", "Polarity convention"),
            ("phase_or_sequence", "Commissioned phase / sequence"),
            ("terminal_id", "Source endpoint identity"),
            ("terminal_role", "Source endpoint role"),
            ("commissioning_revision", "Commissioning revision"),
        ):
            value = record.get(field)
            lines.append(f"{label}: {value if value not in (None, '') else 'not present in record'}")
        record_metadata = record.get("metadata", {})
        entry_units = (
            record_metadata.get("entry_display_units", {})
            if isinstance(record_metadata, Mapping) else {}
        )
        if isinstance(entry_units, Mapping) and entry_units:
            lines.append(
                "Entry display units (metadata): "
                + ", ".join(f"{key}={value}" for key, value in sorted(entry_units.items()))
            )
        return "\n".join(lines)

    def _select_binding_for_commissioning(self, *_: Any) -> None:
        if self._refreshing:
            return
        item = self._existing_bindings.currentItem()
        binding_id = str(item.data(Qt.ItemDataRole.UserRole)) if item is not None else ""
        binding = self._persisted_bindings.get(binding_id)
        if binding is None:
            self._commission.setEnabled(False)
            self._commission_status.setText("Select a persisted binding.")
            self._commissioning_evidence.setText(
                "No persisted binding is selected. Select an inventory row to inspect its commissioning evidence."
            )
            return
        self._commissioning_evidence.setText(
            self._commissioning_evidence_summary(binding)
        )
        endpoint = binding.source_endpoint_reference
        endpoint_kind = str(endpoint.get("kind", "")).strip().lower()
        if endpoint_kind not in {"terminal", "bus"}:
            self._commission.setEnabled(False)
            self._commission_status.setText("Commissioning requires an explicit terminal or Bus attachment endpoint.")
            return
        instrument = self._network_elements.get(str(binding.instrument_id))
        instrument_type = self._instrument_kind(instrument) if instrument is not None else None
        if instrument_type not in {"CT", "PT", "CVT"}:
            self._commission.setEnabled(False)
            self._commission_status.setText("The physical instrument is unavailable or unsupported.")
            return
        choices = (
            ("P1_TO_P2", "P2_TO_P1")
            if instrument_type == "CT"
            else ("H1_TO_H2", "H2_TO_H1")
        )
        self._populate_commission_unit_choices(instrument_type)
        self._commission_polarity.clear()
        self._commission_polarity.addItem("Select explicitly…", None)
        for choice in choices:
            self._commission_polarity.addItem(choice, choice)
        binding_metadata = getattr(binding, "metadata", {})
        record = (
            binding_metadata.get("instrument_commissioning")
            if isinstance(binding_metadata, Mapping)
            else None
        )
        if isinstance(record, Mapping) and _commissioning_schema_version(record) == 2:
            raw_record_metadata = record.get("metadata", {})
            record_metadata = raw_record_metadata if isinstance(raw_record_metadata, Mapping) else {}
            raw_entry_units = record_metadata.get("entry_display_units", {})
            entry_units = raw_entry_units if isinstance(raw_entry_units, Mapping) else {}
            primary_display = str(entry_units.get("primary", self._commission_primary_unit.currentText()))
            secondary_display = str(entry_units.get("secondary", self._commission_secondary_unit.currentText()))
            self._commission_primary_unit.setCurrentText(primary_display)
            self._commission_secondary_unit.setCurrentText(secondary_display)
            self._commission_primary.setText(
                str(float(record.get("primary_rating", 0.0)) / self._display_unit_factor(self._commission_primary_unit))
            )
            self._commission_secondary.setText(
                str(float(record.get("secondary_rating", 0.0)) / self._display_unit_factor(self._commission_secondary_unit))
            )
            self._commission_revision.setText(str(record.get("commissioning_revision", "")))
            self._commission_polarity.setCurrentText(str(record.get("polarity_convention", "")))
            self._commission_status.setText(
                "Qualified schema-v2 evidence loaded. Ratings are stored canonically; display units are explicit."
            )
        elif isinstance(record, Mapping):
            self._commission_primary.clear()
            self._commission_secondary.clear()
            self._commission_revision.clear()
            self._commission_status.setText(
                "LEGACY-UNQUALIFIED schema-v1 evidence retained unchanged. Re-enter and explicitly confirm both ratings and canonical unit basis to recommission."
                if _commissioning_schema_version(record) == 1
                else "INVALID commissioning schema metadata. Existing evidence is retained; submit a fully explicit recommissioning record to replace it."
            )
        else:
            self._commission_primary.clear()
            self._commission_secondary.clear()
            self._commission_revision.clear()
            self._commission_status.setText(
                f"{instrument_type} commissioning requires explicit primary/secondary ratings, polarity and revision."
            )
        self._commission_ratio.setText(
            f"{instrument_type} {binding.instrument_id} | required ratio: "
            f"{binding.instrument_ratio:g} | phase {binding.phase_or_sequence}"
        )
        self._commission.setEnabled(True)

    def _record_commissioning(self) -> None:
        scope = self._project_scope
        if scope is None or _active_project_scope(self._application) != scope:
            self._commission_status.setText("Commissioning stopped: the active project changed. Reload the editor and reselect the binding.")
            self.refresh()
            return
        item = self._existing_bindings.currentItem()
        binding_id = str(item.data(Qt.ItemDataRole.UserRole)) if item is not None else ""
        binding = self._persisted_bindings.get(binding_id)
        if binding is None:
            self._commission_status.setText("Select a current persisted binding.")
            return
        endpoint = binding.source_endpoint_reference
        endpoint_kind = str(endpoint.get("kind", "")).strip().lower()
        if endpoint_kind not in {"terminal", "bus"}:
            self._commission_status.setText("Commissioning requires a terminal or Bus attachment binding.")
            return
        instrument = self._network_elements.get(str(binding.instrument_id))
        instrument_type = self._instrument_kind(instrument) if instrument is not None else None
        try:
            primary_display = self._commission_primary_unit.currentText()
            secondary_display = self._commission_secondary_unit.currentText()
            primary_unit = str(self._commission_primary_unit.currentData()[0])
            secondary_unit = str(self._commission_secondary_unit.currentData()[0])
            primary_rating = float(self._commission_primary.text().strip()) * self._display_unit_factor(self._commission_primary_unit)
            secondary_rating = float(self._commission_secondary.text().strip()) * self._display_unit_factor(self._commission_secondary_unit)
            if not math.isfinite(primary_rating) or not math.isfinite(secondary_rating):
                raise ValueError("Primary and secondary ratings must be finite.")
            if primary_rating <= 0 or secondary_rating <= 0:
                raise ValueError("Primary and secondary ratings must be positive.")
            if self._commission_polarity.currentData() is None:
                raise ValueError("Select the commissioning polarity convention explicitly.")
            ratio = primary_rating / secondary_rating
            if not math.isfinite(ratio) or not math.isclose(
                ratio, float(binding.instrument_ratio), rel_tol=1e-9, abs_tol=1e-9
            ):
                raise ValueError(
                    f"Commissioned ratio {ratio:g} does not match the persisted binding ratio {binding.instrument_ratio:g}."
                )
            commissioning = ProtectionInstrumentCommissioning(
                commissioning_id=str(uuid4()),
                schema_version=2,
                instrument_type=str(instrument_type),
                instrument_id=str(binding.instrument_id),
                binding_id=str(binding.binding_id),
                channel_id=str(binding.channel_id),
                primary_rating=primary_rating,
                secondary_rating=secondary_rating,
                ratio=ratio,
                polarity_convention=str(self._commission_polarity.currentData()),
                phase_or_sequence=str(binding.phase_or_sequence),
                terminal_id=str(endpoint.get("object_id", "")),
                terminal_role=(
                    f"BUS_ATTACHMENT:{endpoint.get('attachment_id', '')}"
                    if endpoint_kind == "bus"
                    else str(endpoint.get("terminal_role", ""))
                ),
                commissioning_revision=self._commission_revision.text().strip(),
                metadata={
                    "source": "ProtectionMeasurementBindingEditor",
                    "entry_display_units": {
                        "primary": primary_display,
                        "secondary": secondary_display,
                    },
                },
                primary_unit=primary_unit,
                secondary_unit=secondary_unit,
            )
            if _active_project_scope(self._application) != scope:
                raise RuntimeError("Project activation changed before commissioning could be submitted.")
            result = self._application.execute(
                CommissionProtectionMeasurementBindingCommand(
                    binding_id=binding_id,
                    commissioning=commissioning,
                )
            )
            if _active_project_scope(self._application) != scope:
                self._commission_status.setText("Commissioning command returned after the project activation changed; reload the editor before continuing.")
                return
            if not getattr(result, "success", False):
                raise RuntimeError(
                    getattr(result, "message", "Application rejected instrument commissioning.")
                )
        except (KeyError, RuntimeError, TypeError, ValueError, OverflowError) as exc:
            self._commission_status.setText(
                f"Commissioning rejected: {type(exc).__name__}: {exc}"
            )
            return
        self.refresh()
        self._commission_status.setText(
            getattr(result, "message", "CT/PT/CVT commissioning evidence recorded.")
        )


__all__ = ["ProtectionMeasurementBindingEditor"]
