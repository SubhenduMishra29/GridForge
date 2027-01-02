"""Canonical physical Panel Design records.

Panel layout is a physical-engineering domain, not an electrical network or
drawing-space model. Equipment placements reference existing Core identities;
they never instantiate or duplicate electrical equipment.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Optional


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


def _positive_finite(value: object, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a positive finite number.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric.") from exc
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field} must be positive and finite.")
    return number


def _finite(value: object, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be finite.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric.") from exc
    if not isfinite(number):
        raise ValueError(f"{field} must be finite.")
    return number


@dataclass(frozen=True, slots=True)
class PanelDimensions:
    """Declared physical enclosure dimensions, in millimetres."""

    width_mm: float
    height_mm: float
    depth_mm: float

    def __post_init__(self) -> None:
        for name in ("width_mm", "height_mm", "depth_mm"):
            object.__setattr__(self, name, _positive_finite(getattr(self, name), name))


@dataclass(frozen=True, slots=True)
class PanelEquipmentReference:
    """Exact reference to an existing Core equipment incarnation."""

    equipment_id: str
    equipment_incarnation_id: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "equipment_id", _text(self.equipment_id, "equipment_id"))
        object.__setattr__(
            self, "equipment_incarnation_id",
            _text(self.equipment_incarnation_id, "equipment_incarnation_id"),
        )


@dataclass(frozen=True, slots=True)
class PanelPlacement:
    """Explicit physical placement in the panel's local coordinate frame.

    Coordinates locate the placement origin in millimetres. Rotation is a
    clockwise angle in degrees around the enclosure normal. The record does
    not infer mounting holes, clearances or geometry from an SLD/DWG symbol.
    """

    placement_id: str
    placement_kind: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    rotation_deg: float = 0.0
    equipment: Optional[PanelEquipmentReference] = None
    accessory_identity: Optional[str] = None
    mounting_interface_id: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "placement_id", _text(self.placement_id, "placement_id"))
        kind = _text(self.placement_kind, "placement_kind").upper()
        if kind not in {"EQUIPMENT", "ACCESSORY"}:
            raise ValueError("placement_kind must be EQUIPMENT or ACCESSORY.")
        object.__setattr__(self, "placement_kind", kind)
        for name in ("x_mm", "y_mm", "rotation_deg"):
            object.__setattr__(self, name, _finite(getattr(self, name), name))
        for name in ("width_mm", "height_mm"):
            object.__setattr__(self, name, _positive_finite(getattr(self, name), name))
        if kind == "EQUIPMENT":
            if not isinstance(self.equipment, PanelEquipmentReference):
                raise ValueError("Equipment placement requires an exact Core equipment reference.")
            if self.accessory_identity is not None:
                raise ValueError("Equipment placement cannot carry accessory_identity.")
        else:
            if self.equipment is not None:
                raise ValueError("Accessory placement cannot claim a Core equipment identity.")
            object.__setattr__(
                self, "accessory_identity", _text(self.accessory_identity, "accessory_identity")
            )
        if self.mounting_interface_id is not None:
            object.__setattr__(
                self, "mounting_interface_id",
                _text(self.mounting_interface_id, "mounting_interface_id"),
            )


@dataclass(frozen=True, slots=True)
class PanelDesign:
    """Immutable revision of one physical panel arrangement.

    Application commands own publication, project activation, transactions,
    revision history and persistence. This Core value object owns only the
    validated physical arrangement and exact references to electrical objects.
    """

    project_id: str
    panel_id: str
    revision: int
    enclosure: PanelDimensions
    placements: tuple[PanelPlacement, ...]
    panel_family: Optional[str] = None
    lifecycle_status: str = "DRAFT"

    def __post_init__(self) -> None:
        object.__setattr__(self, "project_id", _text(self.project_id, "project_id"))
        object.__setattr__(self, "panel_id", _text(self.panel_id, "panel_id"))
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer.")
        if not isinstance(self.enclosure, PanelDimensions):
            raise TypeError("enclosure must be PanelDimensions.")
        status = _text(self.lifecycle_status, "lifecycle_status").upper()
        if status not in {"DRAFT", "IN_REVIEW", "APPROVED", "RETIRED"}:
            raise ValueError("lifecycle_status must be DRAFT, IN_REVIEW, APPROVED or RETIRED.")
        object.__setattr__(self, "lifecycle_status", status)
        if self.panel_family is not None:
            object.__setattr__(self, "panel_family", _text(self.panel_family, "panel_family"))
        placements = tuple(self.placements)
        if any(not isinstance(item, PanelPlacement) for item in placements):
            raise TypeError("placements must contain PanelPlacement records.")
        if not placements:
            raise ValueError("PanelDesign requires at least one explicit placement.")
        placement_ids = [item.placement_id for item in placements]
        if len(placement_ids) != len(set(placement_ids)):
            raise ValueError("PanelDesign contains duplicate placement_id values.")
        equipment_ids = [
            (item.equipment.equipment_id, item.equipment.equipment_incarnation_id)
            for item in placements if item.equipment is not None
        ]
        if len(equipment_ids) != len(set(equipment_ids)):
            raise ValueError("A Core equipment incarnation may be placed only once in a panel design.")
        accessory_ids = [item.accessory_identity for item in placements if item.accessory_identity]
        if len(accessory_ids) != len(set(accessory_ids)):
            raise ValueError("PanelDesign contains duplicate accessory identities.")
        for item in placements:
            if item.x_mm < 0 or item.y_mm < 0:
                raise ValueError("Placement origins must not be negative.")
            # Placement x/y identifies the unrotated lower-left origin; rotation
            # is around the footprint centre. Validate the rotated bounding box
            # so a quarter-turn cannot silently extend beyond the enclosure.
            from math import cos, radians, sin
            angle = radians(item.rotation_deg)
            half_width = item.width_mm / 2.0
            half_height = item.height_mm / 2.0
            rotated_half_width = abs(half_width * cos(angle)) + abs(half_height * sin(angle))
            rotated_half_height = abs(half_width * sin(angle)) + abs(half_height * cos(angle))
            centre_x = item.x_mm + half_width
            centre_y = item.y_mm + half_height
            if centre_x - rotated_half_width < 0 or centre_x + rotated_half_width > self.enclosure.width_mm:
                raise ValueError(f"Rotated placement {item.placement_id!r} exceeds enclosure width.")
            if centre_y - rotated_half_height < 0 or centre_y + rotated_half_height > self.enclosure.height_mm:
                raise ValueError(f"Rotated placement {item.placement_id!r} exceeds enclosure height.")
        object.__setattr__(self, "placements", placements)

    @property
    def equipment_references(self) -> tuple[PanelEquipmentReference, ...]:
        return tuple(item.equipment for item in self.placements if item.equipment is not None)


__all__ = [
    "PanelDimensions",
    "PanelEquipmentReference",
    "PanelPlacement",
    "PanelDesign",
]
