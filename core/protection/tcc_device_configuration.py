"""Typed, provenance-aware project TCC device configuration contract.

This module contains immutable data contracts only. Application lifecycle and
canonical project persistence remain the authorities that install and retain
these records; plugin providers remain owned by the Application registry.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite
from typing import Any, Mapping
from urllib.parse import urlsplit

from .tcc_provider_contract import TCCDeviceFamily


class TCCConfigurationStatus(str, Enum):
    DRAFT = "draft"
    COMMISSIONED = "commissioned"
    REVOKED = "revoked"


class TCCInputSourceKind(str, Enum):
    ENGINEER_ENTERED = "engineer_entered"
    MANUFACTURER_PUBLICATION = "manufacturer_publication"
    STANDARD_PUBLICATION = "standard_publication"
    COMMISSIONING_TEST = "commissioning_test"


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name} must be a canonical non-empty string.")
    return value


def _positive_integer(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


@dataclass(frozen=True, slots=True)
class TCCConfigurationEvidence:
    evidence_id: str
    source_kind: TCCInputSourceKind
    document_title: str
    document_revision: str
    page_reference: str
    locator: str
    source_uri: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("evidence_id", "document_title", "document_revision", "page_reference", "locator"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), field_name))
        if not isinstance(self.source_kind, TCCInputSourceKind):
            raise TypeError("source_kind must be a TCCInputSourceKind.")
        if self.source_uri is not None:
            value = _text(self.source_uri, "source_uri")
            parsed = urlsplit(value)
            if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
                raise ValueError("source_uri must be an absolute HTTP(S) URI.")
            if parsed.username is not None or parsed.password is not None:
                raise ValueError("source_uri must not contain embedded credentials.")
            object.__setattr__(self, "source_uri", value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id, "source_kind": self.source_kind.value,
            "document_title": self.document_title, "document_revision": self.document_revision,
            "page_reference": self.page_reference, "locator": self.locator,
            "source_uri": self.source_uri,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TCCConfigurationEvidence":
        if not isinstance(data, Mapping):
            raise TypeError("TCC evidence must be an object.")
        expected = {"evidence_id", "source_kind", "document_title", "document_revision", "page_reference", "locator", "source_uri"}
        if set(data) != expected:
            raise ValueError("TCC evidence fields do not match the mandatory schema-14 contract.")
        return cls(
            evidence_id=data["evidence_id"], source_kind=TCCInputSourceKind(data["source_kind"]),
            document_title=data["document_title"], document_revision=data["document_revision"],
            page_reference=data["page_reference"], locator=data["locator"],
            source_uri=data.get("source_uri"),
        )


@dataclass(frozen=True, slots=True)
class TCCConfiguredInput:
    name: str
    value: float
    unit: str
    source_kind: TCCInputSourceKind
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _text(self.name, "input name"))
        object.__setattr__(self, "unit", _text(self.unit, "input unit"))
        if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
            raise TypeError("TCC input value must be numeric.")
        value = float(self.value)
        if not isfinite(value) or value <= 0.0:
            raise ValueError("TCC input value must be finite and positive.")
        object.__setattr__(self, "value", value)
        if not isinstance(self.source_kind, TCCInputSourceKind):
            raise TypeError("source_kind must be a TCCInputSourceKind.")
        if not isinstance(self.evidence_ids, (tuple, list)):
            raise TypeError("evidence_ids must be a tuple or list.")
        evidence_ids = tuple(_text(item, "evidence ID") for item in self.evidence_ids)
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("TCC input evidence IDs must be unique.")
        if self.source_kind is not TCCInputSourceKind.ENGINEER_ENTERED and not evidence_ids:
            raise ValueError("Publication/test-derived TCC inputs require explicit evidence IDs.")
        object.__setattr__(self, "evidence_ids", evidence_ids)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "value": self.value, "unit": self.unit,
                "source_kind": self.source_kind.value, "evidence_ids": list(self.evidence_ids)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TCCConfiguredInput":
        if not isinstance(data, Mapping):
            raise TypeError("TCC configured input must be an object.")
        expected = {"name", "value", "unit", "source_kind", "evidence_ids"}
        if set(data) != expected:
            raise ValueError("TCC configured-input fields do not match the mandatory schema-14 contract.")
        return cls(data["name"], data["value"], data["unit"],
                   TCCInputSourceKind(data["source_kind"]), tuple(data["evidence_ids"]))


@dataclass(frozen=True, slots=True)
class TCCConfiguredTextInput:
    """Persisted textual provider input, kept distinct from numeric settings."""
    name: str
    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _text(self.name, "text input name"))
        object.__setattr__(self, "value", _text(self.value, "text input value"))

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "value": self.value}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TCCConfiguredTextInput":
        if not isinstance(data, Mapping) or set(data) != {"name", "value"}:
            raise ValueError("TCC textual input fields do not match the mandatory schema-14 contract.")
        return cls(data["name"], data["value"])


@dataclass(frozen=True, slots=True)
class TCCDeviceConfiguration:
    """One project-scoped association from canonical equipment to an exact provider."""

    configuration_id: str
    project_id: str
    equipment_id: str
    configuration_revision: int
    device_family: str
    provider_id: str
    provider_version: str
    plugin_id: str
    manufacturer: str | None
    model: str | None
    characteristic_id: str
    catalogue_revision: str | None
    inputs: tuple[TCCConfiguredInput, ...]
    protection_element_id: str | None = None
    attributes: tuple[TCCConfiguredTextInput, ...] = ()
    evidence: tuple[TCCConfigurationEvidence, ...] = ()
    status: TCCConfigurationStatus = TCCConfigurationStatus.DRAFT
    prepared_by: str | None = None
    verified_by: str | None = None
    approved_by: str | None = None
    commissioning_record_id: str | None = None
    revoked_by: str | None = None
    revocation_record_id: str | None = None
    revocation_reason: str | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "configuration_id", "project_id", "equipment_id", "device_family",
            "provider_id", "provider_version", "plugin_id", "characteristic_id",
        ):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), field_name))
        catalogue_fields = ("manufacturer", "model", "catalogue_revision")
        for field_name in catalogue_fields:
            value = getattr(self, field_name)
            if value is not None:
                object.__setattr__(self, field_name, _text(value, field_name))
        catalogue_identity = tuple(getattr(self, field_name) is not None for field_name in catalogue_fields)
        if any(catalogue_identity) and not all(catalogue_identity):
            raise ValueError("manufacturer, model and catalogue_revision must be supplied together.")
        if self.protection_element_id is not None:
            object.__setattr__(self, "protection_element_id", _text(self.protection_element_id, "protection_element_id"))
        _positive_integer(self.configuration_revision, "configuration_revision")
        if self.device_family not in {item.value for item in TCCDeviceFamily}:
            raise ValueError("device_family must be an exact TCCDeviceFamily value.")
        version_parts = self.provider_version.split(".")
        if len(version_parts) != 3 or any(not part.isdigit() for part in version_parts):
            raise ValueError("provider_version must use MAJOR.MINOR.PATCH versioning.")
        if not isinstance(self.status, TCCConfigurationStatus):
            raise TypeError("status must be a TCCConfigurationStatus.")
        if not isinstance(self.inputs, (tuple, list)) or not self.inputs:
            raise ValueError("TCC configuration requires at least one typed input.")
        inputs = tuple(self.inputs)
        if any(not isinstance(item, TCCConfiguredInput) for item in inputs):
            raise TypeError("inputs must contain TCCConfiguredInput values.")
        names = tuple(item.name.casefold() for item in inputs)
        if len(names) != len(set(names)):
            raise ValueError("TCC configured input names must be unique.")
        object.__setattr__(self, "inputs", inputs)
        if not isinstance(self.attributes, (tuple, list)):
            raise TypeError("attributes must be a tuple or list.")
        attributes = tuple(self.attributes)
        if any(not isinstance(item, TCCConfiguredTextInput) for item in attributes):
            raise TypeError("attributes must contain TCCConfiguredTextInput values.")
        attribute_names = tuple(item.name.casefold() for item in attributes)
        if len(attribute_names) != len(set(attribute_names)):
            raise ValueError("TCC textual input names must be unique.")
        object.__setattr__(self, "attributes", attributes)
        if not isinstance(self.evidence, (tuple, list)):
            raise TypeError("evidence must be a tuple or list.")
        evidence = tuple(self.evidence)
        if any(not isinstance(item, TCCConfigurationEvidence) for item in evidence):
            raise TypeError("evidence must contain TCCConfigurationEvidence values.")
        evidence_ids = tuple(item.evidence_id for item in evidence)
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("TCC configuration evidence IDs must be unique.")
        object.__setattr__(self, "evidence", evidence)
        available_evidence = set(evidence_ids)
        evidence_by_id = {item.evidence_id: item for item in evidence}
        for item in inputs:
            if not set(item.evidence_ids).issubset(available_evidence):
                raise ValueError(f"TCC input {item.name!r} references evidence absent from this configuration.")
            if item.source_kind is not TCCInputSourceKind.ENGINEER_ENTERED and not item.evidence_ids:
                raise ValueError(f"TCC input {item.name!r} has no evidence supporting its configured value.")
            for evidence_id in item.evidence_ids:
                source = evidence_by_id[evidence_id]
                if source.source_kind is not item.source_kind:
                    raise ValueError(f"TCC input {item.name!r} source kind does not match referenced evidence {evidence_id!r}.")
        for field_name in ("prepared_by", "verified_by", "approved_by", "commissioning_record_id", "revoked_by", "revocation_record_id", "revocation_reason"):
            value = getattr(self, field_name)
            if value is not None:
                object.__setattr__(self, field_name, _text(value, field_name))
        if self.status in {TCCConfigurationStatus.COMMISSIONED, TCCConfigurationStatus.REVOKED}:
            if not self.prepared_by or not self.verified_by or not self.approved_by or not self.commissioning_record_id:
                raise ValueError("Commissioned/revoked TCC configuration requires prepared, verified, approved and commissioning-record identities.")
            if not self.protection_element_id:
                raise ValueError("Commissioned/revoked TCC configuration requires an explicit Protection-function identity.")
            if any(not item.evidence_ids for item in inputs):
                raise ValueError("Every commissioned TCC input requires directly linked evidence of its exact source kind.")
        elif self.prepared_by is not None or self.verified_by is not None or self.approved_by is not None or self.commissioning_record_id is not None:
            raise ValueError("Draft TCC configuration cannot carry commissioning disposition fields.")
        if self.status is TCCConfigurationStatus.REVOKED:
            if not self.revoked_by or not self.revocation_record_id or not self.revocation_reason:
                raise ValueError("Revoked TCC configuration requires revoking engineer, revocation-record identity and explicit reason.")
        elif self.revoked_by is not None or self.revocation_record_id is not None or self.revocation_reason is not None:
            raise ValueError("Only revoked TCC configuration may carry revocation disposition fields.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "configuration_id": self.configuration_id, "project_id": self.project_id,
            "equipment_id": self.equipment_id, "protection_element_id": self.protection_element_id,
            "configuration_revision": self.configuration_revision,
            "device_family": self.device_family, "provider_id": self.provider_id,
            "provider_version": self.provider_version, "plugin_id": self.plugin_id,
            "manufacturer": self.manufacturer, "model": self.model,
            "characteristic_id": self.characteristic_id, "catalogue_revision": self.catalogue_revision,
            "inputs": [item.to_dict() for item in self.inputs],
            "attributes": [item.to_dict() for item in self.attributes],
            "evidence": [item.to_dict() for item in self.evidence], "status": self.status.value,
            "prepared_by": self.prepared_by, "verified_by": self.verified_by, "approved_by": self.approved_by,
            "commissioning_record_id": self.commissioning_record_id,
            "revoked_by": self.revoked_by, "revocation_record_id": self.revocation_record_id,
            "revocation_reason": self.revocation_reason,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TCCDeviceConfiguration":
        if not isinstance(data, Mapping):
            raise TypeError("TCC device configuration must be an object.")
        expected = {"configuration_id", "project_id", "equipment_id", "configuration_revision", "device_family", "provider_id", "provider_version", "plugin_id", "manufacturer", "model", "characteristic_id", "catalogue_revision", "inputs", "protection_element_id", "attributes", "evidence", "status", "prepared_by", "verified_by", "approved_by", "commissioning_record_id", "revoked_by", "revocation_record_id", "revocation_reason"}
        if set(data) != expected:
            raise ValueError("TCC device fields do not match the mandatory schema-14 contract.")
        return cls(
            configuration_id=data["configuration_id"], project_id=data["project_id"],
            equipment_id=data["equipment_id"], protection_element_id=data.get("protection_element_id"),
            configuration_revision=data["configuration_revision"],
            device_family=data["device_family"], provider_id=data["provider_id"],
            provider_version=data["provider_version"], plugin_id=data["plugin_id"],
            manufacturer=data["manufacturer"], model=data["model"],
            characteristic_id=data["characteristic_id"], catalogue_revision=data["catalogue_revision"],
            inputs=tuple(TCCConfiguredInput.from_dict(item) for item in data["inputs"]),
            attributes=tuple(TCCConfiguredTextInput.from_dict(item) for item in data["attributes"]),
            evidence=tuple(TCCConfigurationEvidence.from_dict(item) for item in data.get("evidence", ())),
            status=TCCConfigurationStatus(data.get("status", "draft")),
            prepared_by=data["prepared_by"], verified_by=data["verified_by"], approved_by=data["approved_by"],
            commissioning_record_id=data.get("commissioning_record_id"),
            revoked_by=data.get("revoked_by"), revocation_record_id=data.get("revocation_record_id"),
            revocation_reason=data.get("revocation_reason"),
        )


@dataclass(frozen=True, slots=True)
class TCCProjectConfiguration:
    """Immutable project aggregate retaining revoked history and one active record per device function."""

    project_id: str
    devices: tuple[TCCDeviceConfiguration, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "project_id", _text(self.project_id, "project_id"))
        if not isinstance(self.devices, (tuple, list)):
            raise TypeError("devices must be a tuple or list.")
        devices = tuple(self.devices)
        if any(not isinstance(item, TCCDeviceConfiguration) for item in devices):
            raise TypeError("devices must contain TCCDeviceConfiguration values.")
        if any(item.project_id != self.project_id for item in devices):
            raise ValueError("TCC device configuration belongs to a different project.")
        ids = tuple(item.configuration_id for item in devices)
        active_equipment_function_keys = tuple(
            (item.equipment_id, item.device_family, item.protection_element_id)
            for item in devices
            if item.status is not TCCConfigurationStatus.REVOKED
        )
        if len(ids) != len(set(ids)) or len(active_equipment_function_keys) != len(set(active_equipment_function_keys)):
            raise ValueError(
                "TCC project configuration contains duplicate configuration IDs or multiple active "
                "records for one equipment/family/Protection-function identity."
            )
        object.__setattr__(self, "devices", devices)

    def to_dict(self) -> dict[str, Any]:
        return {"project_id": self.project_id, "devices": [item.to_dict() for item in self.devices]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TCCProjectConfiguration":
        if not isinstance(data, Mapping):
            raise TypeError("TCC project configuration must be an object.")
        if set(data) != {"project_id", "devices"}:
            raise ValueError("TCC project fields do not match the mandatory schema-14 contract.")
        return cls(data["project_id"], tuple(TCCDeviceConfiguration.from_dict(item) for item in data["devices"]))


__all__ = [
    "TCCConfigurationStatus", "TCCInputSourceKind", "TCCConfigurationEvidence",
    "TCCConfiguredInput", "TCCConfiguredTextInput", "TCCDeviceConfiguration", "TCCProjectConfiguration",
]
