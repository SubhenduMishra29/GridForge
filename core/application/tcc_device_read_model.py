"""Read-only Application projection of canonical TCC-associated equipment.

This contract deliberately exposes existing equipment identity and source
attributes only. It does not manufacture protection settings, infer a device
family from a nearby assembly, or qualify equipment for Protection Study use.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping
from uuid import UUID

from core.application.read_models import ElementReadModel
from core.protection.tcc_provider_contract import TCCDeviceFamily


_EQUIPMENT_FAMILIES = {
    "breaker": TCCDeviceFamily.BREAKER,
    "breakers": TCCDeviceFamily.BREAKER,
    "fuse": TCCDeviceFamily.FUSE,
    "fuses": TCCDeviceFamily.FUSE,
}


def _freeze_source_value(value: Any, *, path: str) -> Any:
    """Detach and recursively freeze the supported read-model value vocabulary.

    Unknown object types are rejected rather than retained by reference: a
    frozen dataclass containing a mutable object would not provide deep
    immutability, and deepcopy alone would still leave the copy mutable.
    """
    if value is None or isinstance(value, (bool, int, float, str, bytes, Decimal, UUID, date, datetime, time)):
        return value
    if isinstance(value, Enum):
        enum_value = value.value
        if enum_value is None or isinstance(
            enum_value, (bool, int, float, str, bytes, Decimal, UUID)
        ):
            return value
        raise TypeError(f"{path} contains an enum with an unsupported mutable value.")
    if isinstance(value, Mapping):
        frozen: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"{path} mapping keys must be strings.")
            frozen[key] = _freeze_source_value(item, path=f"{path}.{key}")
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(
            _freeze_source_value(item, path=f"{path}[{index}]")
            for index, item in enumerate(value)
        )
    if isinstance(value, (set, frozenset)):
        return frozenset(
            _freeze_source_value(item, path=f"{path}{{item}}")
            for item in value
        )
    raise TypeError(
        f"{path} contains unsupported mutable or opaque value type "
        f"{type(value).__name__}; expose a supported immutable scalar or container."
    )


@dataclass(frozen=True, slots=True)
class TCCDeviceEquipmentReadModel:
    """Immutable identity snapshot for an existing network protective device."""

    project_id: str
    configuration_revision: str
    equipment_id: str
    equipment_type: str
    device_family: TCCDeviceFamily
    display_name: str
    source_attributes: Mapping[str, Any]
    configuration_review_status: str
    configuration_review_id: str | None
    in_service: bool | None
    tcc_input_status: str = "NOT_CONFIGURED"

    def __post_init__(self) -> None:
        for name in (
            "project_id", "configuration_revision", "equipment_id",
            "equipment_type", "display_name",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
            object.__setattr__(self, name, value.strip())
        if not isinstance(self.device_family, TCCDeviceFamily):
            raise TypeError("device_family must be a TCCDeviceFamily.")
        if not isinstance(self.source_attributes, Mapping):
            raise TypeError("source_attributes must be a mapping.")
        object.__setattr__(
            self,
            "source_attributes",
            _freeze_source_value(self.source_attributes, path="source_attributes"),
        )
        if self.configuration_review_status not in {
            "not_recorded", "pending", "resolved", "not_applicable"
        }:
            raise ValueError("Unsupported configuration review status.")
        if self.configuration_review_id is not None and (
            not isinstance(self.configuration_review_id, str)
            or not self.configuration_review_id.strip()
        ):
            raise ValueError("configuration_review_id must be non-empty or None.")
        if self.in_service is not None and not isinstance(self.in_service, bool):
            raise TypeError("in_service must be bool or None.")
        if self.tcc_input_status != "NOT_CONFIGURED":
            raise ValueError("TCC inputs remain unavailable until a dedicated commissioned input contract exists.")

    @classmethod
    def from_element(
        cls,
        element: ElementReadModel,
        *,
        project_id: str,
        configuration_revision: str,
    ) -> "TCCDeviceEquipmentReadModel":
        """Project only exact breaker/fuse identities from an Application snapshot."""
        if not isinstance(element, ElementReadModel):
            raise TypeError("element must be an Application ElementReadModel.")
        element_type = element.element_type.strip().lower()
        family = _EQUIPMENT_FAMILIES.get(element_type)
        if family is None:
            raise ValueError(
                f"Element type {element.element_type!r} is not a directly modelled "
                "TCC protective-device family; no family is inferred."
            )
        if len(element.configuration_reviews) > 1:
            raise ValueError("Equipment snapshot has ambiguous configuration-review records.")
        review = element.configuration_reviews[0] if element.configuration_reviews else None
        status = "not_recorded" if review is None else review.status
        review_id = None if review is None else review.record_id
        label = element.labels.get("name") or element.labels.get("display_name")
        display_name = str(label).strip() if isinstance(label, str) and label.strip() else element.object_id
        in_service_value = element.attributes.get("in_service")
        in_service = in_service_value if isinstance(in_service_value, bool) else None
        return cls(
            project_id=project_id,
            configuration_revision=configuration_revision,
            equipment_id=element.object_id,
            equipment_type=element_type,
            device_family=family,
            display_name=display_name,
            source_attributes=element.attributes,
            configuration_review_status=status,
            configuration_review_id=review_id,
            in_service=in_service,
        )


__all__ = ["TCCDeviceEquipmentReadModel"]
