"""Provider-schema-driven TCC device configuration draft editor.

This view captures only exact provider-declared settings and provenance supplied
by the engineer. It never synthesizes device ratings, manufacturer data, curve
coefficients or commissioning authorization.
"""
from __future__ import annotations

from math import isfinite
from typing import Any
from uuid import uuid4

from ui.core.qt import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
    QVBoxLayout, QWidget,
)
from ui.styling.presentation_style import resolve_style_tokens


class TCCDeviceConfigurationDialog(QDialog):
    """Create a project-scoped draft using one provider's exact family schema."""

    def __init__(
        self, *, application: Any, equipment_id: str, device_family: Any,
        protection_element_id: str, parent: QWidget | None = None,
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
        lifecycle = application.project_lifecycle
        context = lifecycle.context
        if not lifecycle.has_project or lifecycle.state != "ACTIVE" or context is None:
            raise RuntimeError("TCC configuration requires an active project.")
        self._scope = (str(context.project_id), int(lifecycle.activation_generation))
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
        self._evidence_edits: dict[str, QLineEdit] = {}
        self.setWindowTitle(f"TCC device configuration — {device_family.value}")
        self.setAccessibleName("TCC device configuration draft editor")
        self.setAccessibleDescription(
            "Create a draft TCC configuration from the selected provider's exact typed family schema. "
            "Only supplied equipment identity, settings and evidence are accepted."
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
        self._schema_host = QVBoxLayout()
        self._form.addRow("Provider family inputs", self._schema_host)
        self._source_kind = QComboBox(self)
        for label, value in (
            ("Engineer entered (draft only until evidenced)", "engineer_entered"),
            ("Manufacturer publication", "manufacturer_publication"),
            ("Standard publication", "standard_publication"),
            ("Commissioning test", "commissioning_test"),
        ):
            self._source_kind.addItem(label, value)
        self._form.addRow("Scalar input source", self._source_kind)
        for name, label in (
            ("evidence_id", "Exact evidence identity (must match provider source ID)"),
            ("document_title", "Evidence document title"),
            ("document_revision", "Evidence document revision"),
            ("page_reference", "Page / clause reference"),
            ("locator", "Table / figure / row locator"),
            ("source_uri", "Source URI (optional)"),
        ):
            edit = QLineEdit(self)
            edit.setObjectName(f"TCCEvidence_{name}")
            edit.setAccessibleName(label)
            self._evidence_edits[name] = edit
            self._form.addRow(label, edit)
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
        if not self._descriptors:
            self._status.setText(
                "No available provider declares a typed input schema for this family. "
                "Draft creation is disabled; no generic or guessed settings are offered."
            )
            self._save_button.setEnabled(False)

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
        from ui.core.qt import QFormLayout
        form = QFormLayout()
        for definition in contract.inputs:
            edit = QLineEdit(self)
            edit.setObjectName(f"TCCScalar_{definition.name}")
            edit.setAccessibleName(f"{definition.label} ({definition.unit})")
            bounds = []
            if definition.minimum_value is not None:
                bounds.append(f"min {definition.minimum_value:g}")
            if definition.maximum_value is not None:
                bounds.append(f"max {definition.maximum_value:g}")
            suffix = f" [{definition.unit}]"
            if bounds:
                suffix += " — " + ", ".join(bounds)
            form.addRow(definition.label + suffix, edit)
            self._scalar_edits[definition.name] = edit
        for name in contract.text_inputs:
            edit = QLineEdit(self)
            edit.setObjectName(f"TCCText_{name}")
            edit.setAccessibleName(f"Text setting {name}")
            form.addRow(name, edit)
            self._text_edits[name] = edit
        self._schema_host.addLayout(form)
        self._save_button.setEnabled(True)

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
            source_kind = TCCInputSourceKind(self._source_kind.currentData())
            evidence = ()
            evidence_ids: tuple[str, ...] = ()
            evidence_values = {name: edit.text().strip() for name, edit in self._evidence_edits.items()}
            if any(evidence_values[name] for name in ("evidence_id", "document_title", "document_revision", "page_reference", "locator", "source_uri")):
                if not all(evidence_values[name] for name in ("evidence_id", "document_title", "document_revision", "page_reference", "locator")):
                    raise ValueError(
                        "Evidence requires its exact identity, document title, revision, page/clause and table/figure locator."
                    )
                evidence_id = evidence_values["evidence_id"]
                evidence_ids = (evidence_id,)
                evidence = (TCCConfigurationEvidence(
                    evidence_id=evidence_id, source_kind=source_kind,
                    document_title=evidence_values["document_title"],
                    document_revision=evidence_values["document_revision"],
                    page_reference=evidence_values["page_reference"],
                    locator=evidence_values["locator"],
                    source_uri=evidence_values["source_uri"] or None,
                ),)
            if source_kind is not TCCInputSourceKind.ENGINEER_ENTERED and not evidence_ids:
                raise ValueError("Publication/test-derived scalar settings require directly linked evidence.")
            inputs = tuple(TCCConfiguredInput(
                name=value.name, value=value.value, unit=value.unit,
                source_kind=source_kind, evidence_ids=evidence_ids,
            ) for value in scalar_values)
            configuration = TCCDeviceConfiguration(
                configuration_id=f"tcc-config-{uuid4()}",
                project_id=self._scope[0], equipment_id=self._equipment_id,
                protection_element_id=self._protection_element_id,
                configuration_revision=1, device_family=self._family.value,
                provider_id=descriptor.provider_id, provider_version=descriptor.provider_version,
                plugin_id=descriptor.plugin_id, manufacturer=metadata["manufacturer"] or None,
                model=metadata["model"] or None, characteristic_id=metadata["characteristic_id"],
                catalogue_revision=metadata["catalogue_revision"] or None,
                inputs=inputs, attributes=tuple(
                    TCCConfiguredTextInput(item.name, item.value) for item in text_values
                ), evidence=evidence,
            )
            command = CreateTCCDeviceConfigurationCommand(
                configuration=configuration, project_id=self._scope[0],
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
