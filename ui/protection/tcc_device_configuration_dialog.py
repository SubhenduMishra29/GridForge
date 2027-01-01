"""Provider-schema-driven TCC device configuration draft editor.

This view creates or edits one exact draft using provider-declared settings and
engineer-supplied provenance. It never synthesizes device ratings, manufacturer
data, curve coefficients or commissioning authorization.
"""
from __future__ import annotations

from typing import Any
from uuid import uuid4

from ui.core.qt import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel, QLineEdit,
    QScrollArea, QPushButton, QVBoxLayout, QWidget,
)
from ui.styling.presentation_style import resolve_style_tokens


class TCCDeviceConfigurationDialog(QDialog):
    """Create or edit a project-scoped draft using its exact provider family schema."""

    def __init__(
        self, *, application: Any, equipment_id: str, device_family: Any,
        protection_element_id: str, configuration: Any | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        from core.protection.tcc_provider_contract import TCCDeviceFamily

        if application is None:
            raise ValueError("Application is required.")
        for name, value in (("equipment_id", equipment_id), ("protection_element_id", protection_element_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be an exact non-empty canonical identity.")
        if not isinstance(device_family, TCCDeviceFamily):
            raise TypeError("device_family must be a TCCDeviceFamily.")
        self._application = application
        self._equipment_id = equipment_id.strip()
        self._family = device_family
        self._protection_element_id = protection_element_id.strip()
        self._existing_configuration = configuration
        lifecycle = application.project_lifecycle
        context = lifecycle.context
        if not lifecycle.has_project or lifecycle.state != "ACTIVE" or context is None:
            raise RuntimeError("TCC configuration requires an active project.")
        self._scope = (str(context.project_id), int(lifecycle.activation_generation))
        if configuration is not None:
            from core.protection.tcc_device_configuration import TCCConfigurationStatus
            if (
                configuration.project_id != self._scope[0]
                or configuration.equipment_id != self._equipment_id
                or configuration.device_family != device_family.value
                or configuration.protection_element_id != self._protection_element_id
                or configuration.status is not TCCConfigurationStatus.DRAFT
            ):
                raise ValueError(
                    "Only the exact active-project draft for this equipment, family and Protection function can be edited."
                )
        self._registry = application.tcc_provider_registry
        self._descriptors = tuple(
            item for item in self._registry.descriptors()
            if item.available and device_family in item.supported_families
            and any(contract.device_family is device_family for contract in item.input_contracts)
        )
        self._descriptor_by_id = {item.provider_id: item for item in self._descriptors}
        self._scalar_edits: dict[str, QLineEdit] = {}
        self._text_edits: dict[str, QLineEdit] = {}
        self._metadata: dict[str, QLineEdit] = {}
        self._input_provenance_edits: dict[str, dict[str, Any]] = {}
        self.setWindowTitle(
            f"Edit TCC device configuration — {device_family.value}"
            if configuration is not None else
            f"TCC device configuration — {device_family.value}"
        )
        self.setAccessibleName("TCC device configuration draft editor")
        self.setAccessibleDescription(
            "Create or edit one exact draft from the selected provider's typed family schema. "
            "Equipment and Protection-function identity remain fixed; only supplied settings and evidence are accepted."
        )
        tokens = resolve_style_tokens()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(tokens.space_md_px, tokens.space_md_px, tokens.space_md_px, tokens.space_md_px)
        layout.setSpacing(tokens.space_sm_px)
        self._status = QLabel("", self)
        self._status.setWordWrap(True)
        self._form = QFormLayout()
        self._provider = QComboBox(self)
        self._provider.setAccessibleName("TCC provider for device family")
        for descriptor in sorted(self._descriptors, key=lambda item: item.provider_id):
            self._provider.addItem(
                f"{descriptor.plugin_id} · {descriptor.provider_id} v{descriptor.provider_version}",
                descriptor.provider_id,
            )
        self._provider.currentIndexChanged.connect(self._rebuild_schema_fields)
        self._form.addRow("Provider", self._provider)
        self._form.addRow("Canonical equipment ID", QLabel(self._equipment_id, self))
        self._form.addRow("Protection function ID", QLabel(self._protection_element_id, self))
        for name, label in (
            ("manufacturer", "Manufacturer / source owner (optional for generic characteristics)"),
            ("model", "Exact equipment model (optional for generic characteristics)"),
            ("characteristic_id", "Exact characteristic ID"),
            ("catalogue_revision", "Catalogue / source revision (optional for generic characteristics)"),
        ):
            edit = QLineEdit(self)
            edit.setObjectName(f"TCCConfig_{name}")
            edit.setAccessibleName(label)
            self._metadata[name] = edit
            self._form.addRow(label, edit)
        self._schema_scroll = QScrollArea(self)
        self._schema_scroll.setWidgetResizable(True)
        self._schema_scroll.setMinimumHeight(260)
        self._schema_host_widget = QWidget(self._schema_scroll)
        self._schema_host = QVBoxLayout(self._schema_host_widget)
        self._schema_scroll.setWidget(self._schema_host_widget)
        self._form.addRow(
            "Provider family inputs",
            QLabel(
                "Set source kind and evidence independently for each scalar input. "
                "Publication/test-derived values require their own exact evidence link.",
                self,
            ),
        )
        self._form.addRow("", self._schema_scroll)
        layout.addLayout(self._form)
        layout.addWidget(self._status)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Save draft")
        buttons.accepted.connect(self._save_draft)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        self._rebuild_schema_fields()
        if configuration is not None:
            self._populate_existing_configuration(configuration)
        if not self._descriptors:
            self._status.setText(
                "No available provider declares a typed input schema for this family. "
                "Draft creation is disabled; no generic or guessed settings are offered."
            )
            self._save_button.setEnabled(False)

    def _populate_existing_configuration(self, configuration: Any) -> None:
        """Load one exact draft without flattening mixed per-input provenance."""
        provider_index = self._provider.findData(configuration.provider_id)
        if provider_index < 0:
            self._status.setText(
                "This draft's exact provider is no longer available with its declared family schema; "
                "editing is blocked rather than migrating provider identity implicitly."
            )
            self._save_button.setEnabled(False)
            return
        self._provider.setCurrentIndex(provider_index)
        self._provider.setEnabled(False)
        descriptor = self._descriptor_by_id[configuration.provider_id]
        if (
            descriptor.provider_version != configuration.provider_version
            or descriptor.plugin_id != configuration.plugin_id
        ):
            self._status.setText(
                "The draft's exact provider version or plugin identity has changed; "
                "editing is blocked until a controlled successor/recommissioning workflow is used."
            )
            self._save_button.setEnabled(False)
            return
        contract = next(
            (item for item in descriptor.input_contracts if item.device_family is self._family),
            None,
        )
        if contract is None:
            self._status.setText("The draft's original provider input contract is unavailable; editing is blocked.")
            self._save_button.setEnabled(False)
            return

        configured_inputs = {item.name: item for item in configuration.inputs}
        if set(configured_inputs) != set(self._scalar_edits):
            self._status.setText(
                "The draft input schema differs from the provider's current schema; "
                "editing is blocked to prevent silent setting loss."
            )
            self._save_button.setEnabled(False)
            return
        for name, edit in self._scalar_edits.items():
            edit.setText(format(configured_inputs[name].value, ".17g"))

        configured_attributes = {item.name: item.value for item in configuration.attributes}
        if set(configured_attributes) != set(self._text_edits):
            self._status.setText(
                "The draft text-attribute schema differs from the provider's current schema; "
                "editing is blocked to prevent silent attribute loss."
            )
            self._save_button.setEnabled(False)
            return
        for name, edit in self._text_edits.items():
            edit.setText(configured_attributes[name])

        for name, value in (
            ("manufacturer", configuration.manufacturer or ""),
            ("model", configuration.model or ""),
            ("characteristic_id", configuration.characteristic_id),
            ("catalogue_revision", configuration.catalogue_revision or ""),
        ):
            self._metadata[name].setText(value)

        evidence_by_id = {item.evidence_id: item for item in configuration.evidence}
        used_evidence_ids: set[str] = set()
        for name, configured_input in configured_inputs.items():
            fields = self._input_provenance_edits[name]
            source_index = fields["source_kind"].findData(configured_input.source_kind.value)
            if source_index < 0:
                self._status.setText(
                    f"Input {name!r} uses an unsupported source kind; editing is blocked."
                )
                self._save_button.setEnabled(False)
                return
            fields["source_kind"].setCurrentIndex(source_index)
            if len(configured_input.evidence_ids) > 1:
                self._status.setText(
                    f"Input {name!r} links multiple evidence records; the current editor supports one exact evidence record per input."
                )
                self._save_button.setEnabled(False)
                return
            if configured_input.evidence_ids:
                evidence_id = configured_input.evidence_ids[0]
                evidence = evidence_by_id.get(evidence_id)
                if evidence is None or evidence.source_kind is not configured_input.source_kind:
                    self._status.setText(
                        f"Input {name!r} has an unresolved or mismatched evidence record; editing is blocked."
                    )
                    self._save_button.setEnabled(False)
                    return
                used_evidence_ids.add(evidence_id)
                values = {
                    "evidence_id": evidence.evidence_id,
                    "document_title": evidence.document_title,
                    "document_revision": evidence.document_revision,
                    "page_reference": evidence.page_reference,
                    "locator": evidence.locator,
                    "source_uri": evidence.source_uri or "",
                }
                for field_name, value in values.items():
                    fields[field_name].setText(value)
            elif configured_input.source_kind.value != "engineer_entered":
                self._status.setText(
                    f"Input {name!r} requires evidence for its configured source kind; editing is blocked."
                )
                self._save_button.setEnabled(False)
                return
        if used_evidence_ids != set(evidence_by_id):
            self._status.setText(
                "The draft contains unlinked evidence records; editing is blocked to prevent silent provenance loss."
            )
            self._save_button.setEnabled(False)
            return
        self._save_button.setText("Update draft")
        self._status.setText(
            f"Editing draft revision {configuration.configuration_revision}; "
            "provider and equipment/Protection-function identity are fixed."
        )

    def _rebuild_schema_fields(self, *_: Any) -> None:
        while self._schema_host.count():
            item = self._schema_host.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
            child_layout = item.layout()
            if child_layout is not None:
                while child_layout.count():
                    nested = child_layout.takeAt(0)
                    if nested.widget() is not None:
                        nested.widget().deleteLater()
        self._scalar_edits.clear()
        self._text_edits.clear()
        self._input_provenance_edits.clear()
        provider_id = self._provider.currentData()
        descriptor = self._descriptor_by_id.get(provider_id) if isinstance(provider_id, str) else None
        contract = None if descriptor is None else next(
            (item for item in descriptor.input_contracts if item.device_family is self._family), None
        )
        if contract is None:
            self._schema_host.addWidget(QLabel("Selected provider has no exact family schema.", self))
            self._save_button.setEnabled(False)
            return
        if not contract.inputs:
            self._schema_host.addWidget(QLabel(
                "This provider declares no numeric settings. The current persisted TCC device contract "
                "requires at least one typed scalar input; text-only draft creation is therefore blocked.",
                self,
            ))
            self._save_button.setEnabled(False)
            return

        source_choices = (
            ("Engineer entered (draft only until evidenced)", "engineer_entered"),
            ("Manufacturer publication", "manufacturer_publication"),
            ("Standard publication", "standard_publication"),
            ("Commissioning test", "commissioning_test"),
        )
        for definition in contract.inputs:
            group = QGroupBox(f"{definition.label} ({definition.unit})", self)
            group_form = QFormLayout(group)
            value_edit = QLineEdit(group)
            value_edit.setObjectName(f"TCCScalar_{definition.name}")
            value_edit.setAccessibleName(f"{definition.label} ({definition.unit})")
            bounds = []
            if definition.minimum_value is not None:
                bounds.append(f"min {definition.minimum_value:g}")
            if definition.maximum_value is not None:
                bounds.append(f"max {definition.maximum_value:g}")
            if bounds:
                value_edit.setPlaceholderText(" — ".join(bounds))
            group_form.addRow("Setting value", value_edit)
            self._scalar_edits[definition.name] = value_edit

            source_selector = QComboBox(group)
            source_selector.setAccessibleName(f"Source kind for {definition.label}")
            for label, value in source_choices:
                source_selector.addItem(label, value)
            group_form.addRow("Source kind", source_selector)

            evidence_host = QWidget(group)
            evidence_layout = QVBoxLayout(evidence_host)
            evidence_layout.setContentsMargins(0, 0, 0, 0)
            group_form.addRow("Evidence records", evidence_host)
            add_evidence_button = QPushButton("Add evidence record…", group)
            add_evidence_button.setAccessibleName(f"Add evidence record for {definition.label}")
            add_evidence_button.setAccessibleDescription(
                "Add another independently identified evidence document for this exact scalar input."
            )
            add_evidence_button.clicked.connect(
                lambda _checked=False, name=definition.name: self._add_input_evidence_row(name)
            )
            group_form.addRow("", add_evidence_button)
            self._input_provenance_edits[definition.name] = {
                "source_kind": source_selector,
                "evidence_rows": [],
                "evidence_layout": evidence_layout,
                "evidence_host": evidence_host,
            }
            self._schema_host.addWidget(group)

        if contract.text_inputs:
            text_form = QFormLayout()
            for name in contract.text_inputs:
                edit = QLineEdit(self)
                edit.setObjectName(f"TCCText_{name}")
                edit.setAccessibleName(f"Text setting {name}")
                text_form.addRow(name, edit)
                self._text_edits[name] = edit
            self._schema_host.addLayout(text_form)
        self._save_button.setEnabled(True)

    def _add_input_evidence_row(self, input_name: str, evidence: Any | None = None) -> None:
        """Add one independent evidence record editor for a provider scalar input."""
        provenance = self._input_provenance_edits.get(input_name)
        if provenance is None:
            return
        row_widget = QWidget(provenance["evidence_host"])
        row_layout = QVBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        row_layout.addLayout(form)
        fields: dict[str, Any] = {"widget": row_widget}
        for field_name, label in (
            ("evidence_id", "Exact evidence identity (provider source ID)"),
            ("document_title", "Document title"),
            ("document_revision", "Document revision"),
            ("page_reference", "Page / clause"),
            ("locator", "Table / figure / row locator"),
            ("source_uri", "Source URI (optional)"),
        ):
            edit = QLineEdit(row_widget)
            edit.setObjectName(
                f"TCCEvidence_{input_name}_{len(provenance['evidence_rows'])}_{field_name}"
            )
            edit.setAccessibleName(f"{label} for {input_name}")
            fields[field_name] = edit
            form.addRow(label, edit)
        remove_button = QPushButton("Remove this evidence record", row_widget)
        remove_button.setAccessibleName(f"Remove evidence record for {input_name}")
        remove_button.clicked.connect(
            lambda _checked=False, name=input_name, row=fields: self._remove_input_evidence_row(name, row)
        )
        row_layout.addWidget(remove_button)
        if evidence is not None:
            values = {
                "evidence_id": evidence.evidence_id,
                "document_title": evidence.document_title,
                "document_revision": evidence.document_revision,
                "page_reference": evidence.page_reference,
                "locator": evidence.locator,
                "source_uri": evidence.source_uri or "",
            }
            for field_name, value in values.items():
                fields[field_name].setText(value)
        provenance["evidence_rows"].append(fields)
        provenance["evidence_layout"].addWidget(row_widget)

    def _remove_input_evidence_row(self, input_name: str, row: dict[str, Any]) -> None:
        provenance = self._input_provenance_edits.get(input_name)
        if provenance is None:
            return
        try:
            provenance["evidence_rows"].remove(row)
        except ValueError:
            return
        row["widget"].deleteLater()

    def _save_draft(self) -> None:
        from core.application.commands.tcc_device_configuration_commands import CreateTCCDeviceConfigurationCommand
        from core.protection.tcc_device_configuration import (
            TCCConfigurationEvidence, TCCConfiguredInput, TCCConfiguredTextInput,
            TCCDeviceConfiguration, TCCInputSourceKind,
        )
        from core.protection.tcc_provider_contract import TCCScalarInput, TCCTextInput

        from core.application.workbench_mode import WorkbenchMode
        if self._application.workbench_mode is not WorkbenchMode.EDIT:
            self._status.setText("TCC base engineering data can only be changed in Edit Mode. Study Mode is read-only.")
            return
        if _active_scope(self._application) != self._scope:
            self._status.setText("Save refused: active project or activation generation changed.")
            return
        provider_id = self._provider.currentData()
        descriptor = self._descriptor_by_id.get(provider_id) if isinstance(provider_id, str) else None
        if descriptor is None:
            self._status.setText("Select an available provider with a declared family input schema.")
            return
        contract = next((item for item in descriptor.input_contracts if item.device_family is self._family), None)
        if contract is None:
            self._status.setText("Provider family schema is unavailable; no configuration was saved.")
            return
        try:
            scalar_values = tuple(
                TCCScalarInput(name, float(edit.text().strip()), next(x.unit for x in contract.inputs if x.name == name))
                for name, edit in self._scalar_edits.items()
            )
            text_values = tuple(TCCTextInput(name, edit.text().strip()) for name, edit in self._text_edits.items())
            contract.validate(scalar_values, text_values)
            metadata = {name: edit.text().strip() for name, edit in self._metadata.items()}
            if not metadata["characteristic_id"]:
                raise ValueError("An exact characteristic ID is mandatory.")
            catalogue_values = tuple(metadata[name] for name in ("manufacturer", "model", "catalogue_revision"))
            if any(catalogue_values) and not all(catalogue_values):
                raise ValueError(
                    "Manufacturer, exact equipment model and catalogue/source revision must be supplied together; "
                    "leave all three blank for a generic non-catalogue characteristic."
                )
            evidence_by_id: dict[str, TCCConfigurationEvidence] = {}
            configured_inputs: list[TCCConfiguredInput] = []
            for value in scalar_values:
                fields = self._input_provenance_edits[value.name]
                source_kind = TCCInputSourceKind(fields["source_kind"].currentData())
                evidence_values = {
                    name: fields[name].text().strip()
                    for name in (
                        "evidence_id", "document_title", "document_revision",
                        "page_reference", "locator", "source_uri",
                    )
                }
                has_evidence = any(evidence_values.values())
                evidence_ids: tuple[str, ...] = ()
                if has_evidence:
                    if not all(
                        evidence_values[name]
                        for name in (
                            "evidence_id", "document_title", "document_revision",
                            "page_reference", "locator",
                        )
                    ):
                        raise ValueError(
                            f"Input {value.name!r} evidence requires exact identity, document title, revision, "
                            "page/clause and table/figure locator."
                        )
                    evidence_id = evidence_values["evidence_id"]
                    evidence_record = TCCConfigurationEvidence(
                        evidence_id=evidence_id,
                        source_kind=source_kind,
                        document_title=evidence_values["document_title"],
                        document_revision=evidence_values["document_revision"],
                        page_reference=evidence_values["page_reference"],
                        locator=evidence_values["locator"],
                        source_uri=evidence_values["source_uri"] or None,
                    )
                    previous_evidence = evidence_by_id.get(evidence_id)
                    if previous_evidence is not None and previous_evidence != evidence_record:
                        raise ValueError(
                            f"Evidence identity {evidence_id!r} is reused with conflicting provenance details."
                        )
                    evidence_by_id[evidence_id] = evidence_record
                    evidence_ids = (evidence_id,)
                elif source_kind is not TCCInputSourceKind.ENGINEER_ENTERED:
                    raise ValueError(
                        f"Input {value.name!r} is publication/test-derived and requires directly linked evidence."
                    )
                configured_inputs.append(TCCConfiguredInput(
                    name=value.name,
                    value=value.value,
                    unit=value.unit,
                    source_kind=source_kind,
                    evidence_ids=evidence_ids,
                ))
            inputs = tuple(configured_inputs)
            evidence = tuple(evidence_by_id.values())
            existing = self._existing_configuration
            configuration = TCCDeviceConfiguration(
                configuration_id=(
                    existing.configuration_id
                    if existing is not None else f"tcc-config-{uuid4()}"
                ),
                project_id=self._scope[0], equipment_id=self._equipment_id,
                protection_element_id=self._protection_element_id,
                configuration_revision=(
                    existing.configuration_revision + 1 if existing is not None else 1
                ), device_family=self._family.value,
                provider_id=descriptor.provider_id, provider_version=descriptor.provider_version,
                plugin_id=descriptor.plugin_id, manufacturer=metadata["manufacturer"] or None,
                model=metadata["model"] or None, characteristic_id=metadata["characteristic_id"],
                catalogue_revision=metadata["catalogue_revision"] or None,
                inputs=inputs, attributes=tuple(
                    TCCConfiguredTextInput(item.name, item.value) for item in text_values
                ), evidence=evidence,
            )
            if existing is None:
                command = CreateTCCDeviceConfigurationCommand(
                    configuration=configuration, project_id=self._scope[0],
                    activation_generation=self._scope[1],
                )
            else:
                from core.application.commands.tcc_device_configuration_commands import (
                    UpdateTCCDeviceConfigurationCommand,
                )
                command = UpdateTCCDeviceConfigurationCommand(
                    configuration=configuration,
                    expected_revision=existing.configuration_revision,
                    project_id=self._scope[0],
                    activation_generation=self._scope[1],
                )
            result = self._application.execute(command)
            if not getattr(result, "success", False):
                raise RuntimeError(str(getattr(result, "message", "Application rejected the TCC configuration command.")))
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError, OverflowError) as exc:
            self._status.setText(f"TCC draft was not saved: {type(exc).__name__}: {exc}")
            return
        self.accept()


def _active_scope(application: Any) -> tuple[str, int] | None:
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


__all__ = ["TCCDeviceConfigurationDialog"]
