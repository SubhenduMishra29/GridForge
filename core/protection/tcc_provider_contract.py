"""Immutable provider contracts for device-specific TCC characteristics.

Provider implementations belong to validated plugins, not Core. This module
defines data contracts only; it owns no coefficients, equations, registry,
persistence, device identity registry, or presentation behavior.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite
from typing import Protocol, runtime_checkable
from urllib.parse import urlsplit


class TCCDeviceFamily(str, Enum):
    FUSE = "fuse"
    BREAKER = "breaker"
    TRIP_UNIT = "trip_unit"
    OVERCURRENT_RELAY = "overcurrent_relay"
    RECLOSER = "recloser"
    MOTOR_PROTECTION = "motor_protection"
    TRANSFORMER_PROTECTION = "transformer_protection"


def _positive(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be numeric, not bool.")
    result = float(value)
    if not isfinite(result) or result <= 0.0:
        raise ValueError(f"{name} must be finite and positive.")
    return result


def _required_text(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value.strip()


@dataclass(frozen=True, slots=True)
class TCCScalarInput:
    name: str
    value: float
    unit: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _required_text(self.name, "name"))
        object.__setattr__(self, "unit", _required_text(self.unit, "unit"))
        object.__setattr__(self, "value", _positive(self.value, "value"))


@dataclass(frozen=True, slots=True)
class TCCTextInput:
    """Named textual provider setting; never coerced into a numeric scalar."""
    name: str
    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _required_text(self.name, "text input name"))
        object.__setattr__(self, "value", _required_text(self.value, "text input value"))


@dataclass(frozen=True, slots=True)
class TCCRequestIdentity:
    """Exact device/project/family/configuration tuple echoed by provider results."""
    device_id: str
    project_id: str
    device_family: TCCDeviceFamily
    configuration_revision: str
    characteristic_id: str | None = None
    manufacturer: str | None = None
    equipment_model: str | None = None
    catalogue_revision: str | None = None

    def __post_init__(self) -> None:
        for field in ("device_id", "project_id", "configuration_revision"):
            object.__setattr__(self, field, _required_text(getattr(self, field), field))
        if not isinstance(self.device_family, TCCDeviceFamily):
            raise TypeError("device_family must be a TCCDeviceFamily.")
        if self.characteristic_id is not None:
            object.__setattr__(self, "characteristic_id", _required_text(self.characteristic_id, "characteristic_id"))
        catalogue_fields = ("manufacturer", "equipment_model", "catalogue_revision")
        for field in catalogue_fields:
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _required_text(value, field))
        supplied = tuple(getattr(self, field) is not None for field in catalogue_fields)
        if any(supplied) and not all(supplied):
            raise ValueError("manufacturer, equipment_model and catalogue_revision must be supplied together.")


@dataclass(frozen=True, slots=True)
class TCCProviderInputDefinition:
    name: str
    label: str
    unit: str
    minimum_value: float | None = None
    maximum_value: float | None = None

    def __post_init__(self) -> None:
        for field in ("name", "label", "unit"):
            object.__setattr__(self, field, _required_text(getattr(self, field), field))
        for field in ("minimum_value", "maximum_value"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _positive(value, field))
        if self.minimum_value is not None and self.maximum_value is not None and self.minimum_value >= self.maximum_value:
            raise ValueError("minimum_value must be lower than maximum_value.")

    def validate(self, value: TCCScalarInput) -> None:
        if not isinstance(value, TCCScalarInput) or value.name.casefold() != self.name.casefold():
            raise ValueError(f"Expected provider scalar input {self.name!r}.")
        if value.unit != self.unit:
            raise ValueError(f"Input {self.name!r} requires unit {self.unit!r}.")
        if self.minimum_value is not None and value.value < self.minimum_value:
            raise ValueError(f"Input {self.name!r} is below its declared minimum.")
        if self.maximum_value is not None and value.value > self.maximum_value:
            raise ValueError(f"Input {self.name!r} exceeds its declared maximum.")


@dataclass(frozen=True, slots=True)
class TCCProviderFamilyInputContract:
    """Provider-declared exact scalar and textual input schema for one family."""
    device_family: TCCDeviceFamily
    inputs: tuple[TCCProviderInputDefinition, ...]
    text_inputs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.device_family, TCCDeviceFamily):
            raise TypeError("device_family must be a TCCDeviceFamily.")
        values = tuple(self.inputs)
        if any(not isinstance(item, TCCProviderInputDefinition) for item in values):
            raise TypeError("Family inputs must contain TCCProviderInputDefinition values.")
        if len({item.name.casefold() for item in values}) != len(values):
            raise ValueError("Family scalar input names must be unique.")
        names = tuple(_required_text(item, "text input name") for item in self.text_inputs)
        if len({item.casefold() for item in names}) != len(names):
            raise ValueError("Family text input names must be unique.")
        if not values and not names:
            raise ValueError("Family contract must declare at least one scalar or textual input.")
        object.__setattr__(self, "inputs", values)
        object.__setattr__(self, "text_inputs", names)

    def validate(self, values: tuple[TCCScalarInput, ...], attributes: tuple[TCCTextInput, ...] = ()) -> None:
        supplied = tuple(values)
        expected_names = {item.name.casefold() for item in self.inputs}
        supplied_names = {item.name.casefold() for item in supplied}
        if len(supplied_names) != len(supplied) or supplied_names != expected_names:
            missing = sorted(expected_names - supplied_names)
            unexpected = sorted(supplied_names - expected_names)
            detail = []
            if missing:
                detail.append("missing: " + ", ".join(missing))
            if unexpected:
                detail.append("unexpected: " + ", ".join(unexpected))
            raise ValueError("Provider scalar input names do not exactly match the family schema (" + "; ".join(detail) + ").")
        by_name = {item.name.casefold(): item for item in supplied}
        for definition in self.inputs:
            definition.validate(by_name[definition.name.casefold()])
        text_values = tuple(attributes)
        if any(not isinstance(item, TCCTextInput) for item in text_values):
            raise TypeError("attributes must contain TCCTextInput values.")
        text_names = {item.name.casefold() for item in text_values}
        if len(text_names) != len(text_values) or text_names != {item.casefold() for item in self.text_inputs}:
            raise ValueError("Provider textual input names do not exactly match the family schema.")


@dataclass(frozen=True, slots=True)
class TCCCharacteristicRequest:
    device_id: str
    project_id: str
    configuration_revision: str
    device_family: TCCDeviceFamily
    inputs: tuple[TCCScalarInput, ...]
    manufacturer: str | None = None
    equipment_model: str | None = None
    characteristic_id: str | None = None
    catalogue_revision: str | None = None
    attributes: tuple[TCCTextInput, ...] = ()

    def __post_init__(self) -> None:
        for field in ("device_id", "project_id", "configuration_revision"):
            object.__setattr__(self, field, _required_text(getattr(self, field), field))
        if not isinstance(self.device_family, TCCDeviceFamily):
            raise TypeError("device_family must be a TCCDeviceFamily.")
        if not isinstance(self.inputs, (tuple, list)):
            raise TypeError("inputs must be a tuple or list.")
        values = tuple(self.inputs)
        if any(not isinstance(item, TCCScalarInput) for item in values):
            raise TypeError("inputs must contain TCCScalarInput values.")
        names = [item.name.casefold() for item in values]
        if len(names) != len(set(names)):
            raise ValueError("provider input names must be unique.")
        object.__setattr__(self, "inputs", values)
        if self.characteristic_id is not None:
            object.__setattr__(self, "characteristic_id", _required_text(self.characteristic_id, "characteristic_id"))
        catalogue_fields = ("manufacturer", "equipment_model", "catalogue_revision")
        for field in catalogue_fields:
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, _required_text(value, field))
        supplied = tuple(getattr(self, field) is not None for field in catalogue_fields)
        if any(supplied) and not all(supplied):
            raise ValueError("manufacturer, equipment_model and catalogue_revision must be supplied together.")
        if not isinstance(self.attributes, (tuple, list)) or any(not isinstance(item, TCCTextInput) for item in self.attributes):
            raise TypeError("attributes must contain TCCTextInput values.")
        attrs = tuple(self.attributes)
        names = tuple(item.name.casefold() for item in attrs)
        if len(names) != len(set(names)):
            raise ValueError("text attribute names must be unique.")
        object.__setattr__(self, "attributes", attrs)

    @property
    def identity(self) -> TCCRequestIdentity:
        return TCCRequestIdentity(
            self.device_id, self.project_id, self.device_family, self.configuration_revision,
            self.characteristic_id, self.manufacturer, self.equipment_model, self.catalogue_revision,
        )


@dataclass(frozen=True, slots=True)
class TCCCharacteristicPoint:
    current_a: float
    operating_time_s: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "current_a", _positive(self.current_a, "current_a"))
        object.__setattr__(self, "operating_time_s", _positive(self.operating_time_s, "operating_time_s"))


@dataclass(frozen=True, slots=True)
class TCCOperatingBand:
    current_a: float
    minimum_time_s: float
    maximum_time_s: float

    def __post_init__(self) -> None:
        for field in ("current_a", "minimum_time_s", "maximum_time_s"):
            object.__setattr__(self, field, _positive(getattr(self, field), field))
        if self.minimum_time_s > self.maximum_time_s:
            raise ValueError("minimum_time_s cannot exceed maximum_time_s.")


@dataclass(frozen=True, slots=True)
class TCCSourceEvidence:
    """Traceable source record supporting a provider characteristic.

    References identify the exact manufacturer/standard publication location.
    The contract stores citations only; it does not claim that a source is
    authentic or that a curve has been independently commissioned.
    """

    evidence_id: str
    manufacturer: str
    equipment_model: str
    document_title: str
    document_revision: str
    page_reference: str
    curve_reference: str
    source_uri: str | None = None

    def __post_init__(self) -> None:
        for field in (
            "evidence_id", "manufacturer", "equipment_model", "document_title",
            "document_revision", "page_reference", "curve_reference",
        ):
            object.__setattr__(self, field, _required_text(getattr(self, field), field))
        if self.source_uri is not None:
            value = _required_text(self.source_uri, "source_uri")
            parsed = urlsplit(value)
            if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
                raise ValueError("source_uri must be an absolute HTTP(S) URI when supplied.")
            if parsed.username is not None or parsed.password is not None:
                raise ValueError("source_uri must not embed credentials.")
            object.__setattr__(self, "source_uri", value)


@dataclass(frozen=True, slots=True)
class TCCCharacteristicResult:
    provider_id: str
    provider_version: str
    standard: str
    characteristic_id: str
    points: tuple[TCCCharacteristicPoint, ...]
    operating_band: tuple[TCCOperatingBand, ...] = ()
    source_evidence_ids: tuple[str, ...] = ()
    source_evidence: tuple[TCCSourceEvidence, ...] = ()
    request_identity: TCCRequestIdentity | None = None

    def __post_init__(self) -> None:
        for field in ("provider_id", "provider_version", "standard", "characteristic_id"):
            object.__setattr__(self, field, _required_text(getattr(self, field), field))
        for field, expected in (("points", TCCCharacteristicPoint), ("operating_band", TCCOperatingBand)):
            value = getattr(self, field)
            if not isinstance(value, (tuple, list)):
                raise TypeError(f"{field} must be a tuple or list.")
            detached = tuple(value)
            if any(not isinstance(item, expected) for item in detached):
                raise TypeError(f"{field} contains an unsupported value.")
            object.__setattr__(self, field, detached)
        if len(self.points) < 2:
            raise ValueError("a characteristic requires at least two points.")
        if any(b.current_a <= a.current_a for a, b in zip(self.points, self.points[1:])):
            raise ValueError("characteristic current samples must strictly increase.")
        if self.operating_band and len(self.operating_band) != len(self.points):
            raise ValueError("operating band must align one-to-one with curve points.")
        if self.operating_band and any(
            band.current_a != point.current_a for point, band in zip(self.points, self.operating_band)
        ):
            raise ValueError("operating-band currents must match curve-point currents.")
        if self.operating_band and any(
            not band.minimum_time_s <= point.operating_time_s <= band.maximum_time_s
            for point, band in zip(self.points, self.operating_band)
        ):
            raise ValueError("nominal operating time must lie inside its corresponding tolerance band.")
        if self.request_identity is not None and not isinstance(self.request_identity, TCCRequestIdentity):
            raise TypeError("request_identity must be a TCCRequestIdentity when supplied.")
        if self.request_identity is not None and self.request_identity.characteristic_id != self.characteristic_id:
            raise ValueError("request identity characteristic_id must match the returned characteristic.")
        if not isinstance(self.source_evidence_ids, (tuple, list)):
            raise TypeError("source_evidence_ids must be a tuple or list.")
        evidence_ids = tuple(self.source_evidence_ids)
        if any(not isinstance(item, str) or not item.strip() for item in evidence_ids):
            raise ValueError("source evidence identifiers must be non-empty strings.")
        evidence_ids = tuple(item.strip() for item in evidence_ids)
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("source evidence identifiers must be unique.")
        if not isinstance(self.source_evidence, (tuple, list)):
            raise TypeError("source_evidence must be a tuple or list.")
        evidence_records = tuple(self.source_evidence)
        if any(not isinstance(item, TCCSourceEvidence) for item in evidence_records):
            raise TypeError("source_evidence must contain TCCSourceEvidence values.")
        record_ids = tuple(item.evidence_id for item in evidence_records)
        if len(record_ids) != len(set(record_ids)):
            raise ValueError("source evidence records must have unique identities.")
        if evidence_records and evidence_ids and not set(record_ids).issubset(set(evidence_ids)):
            raise ValueError("detailed source evidence must be declared in source_evidence_ids.")
        if evidence_records and not evidence_ids:
            evidence_ids = record_ids
        object.__setattr__(self, "source_evidence_ids", evidence_ids)
        object.__setattr__(self, "source_evidence", evidence_records)


@runtime_checkable
class TCCCharacteristicProvider(Protocol):
    @property
    def provider_id(self) -> str: ...

    @property
    def provider_version(self) -> str: ...

    @property
    def supported_families(self) -> frozenset[TCCDeviceFamily]: ...

    def calculate(self, request: TCCCharacteristicRequest) -> TCCCharacteristicResult:
        """Return a validated characteristic or raise an actionable diagnostic."""


__all__ = [
    "TCCDeviceFamily", "TCCScalarInput", "TCCTextInput", "TCCRequestIdentity",
    "TCCProviderInputDefinition", "TCCProviderFamilyInputContract", "TCCCharacteristicRequest",
    "TCCCharacteristicPoint", "TCCOperatingBand", "TCCSourceEvidence", "TCCCharacteristicResult",
    "TCCCharacteristicProvider",
]
