"""Canonical project-package serialization for physical Panel Designs."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from core.model.panel_design import (
    PanelDesign, PanelDimensions, PanelEquipmentReference, PanelPlacement,
)


def serialize_panel_designs(designs: Sequence[PanelDesign], project_id: str) -> list[dict[str, Any]]:
    if not isinstance(designs, Sequence) or isinstance(designs, (str, bytes)):
        raise TypeError("panel_designs must be a sequence of PanelDesign values.")
    if any(not isinstance(item, PanelDesign) for item in designs):
        raise TypeError("panel_designs contains an invalid value.")
    if any(item.project_id != project_id for item in designs):
        raise ValueError("panel_designs contains a design for another project.")
    ids = [item.panel_id for item in designs]
    if len(ids) != len(set(ids)):
        raise ValueError("panel_designs contains duplicate panel identities.")
    result = []
    for design in sorted(designs, key=lambda item: item.panel_id):
        placements = []
        for item in design.placements:
            placements.append({
                "placement_id": item.placement_id,
                "placement_kind": item.placement_kind,
                "x_mm": item.x_mm, "y_mm": item.y_mm,
                "width_mm": item.width_mm, "height_mm": item.height_mm,
                "rotation_deg": item.rotation_deg,
                "equipment": (
                    {"equipment_id": item.equipment.equipment_id,
                     "equipment_incarnation_id": item.equipment.equipment_incarnation_id}
                    if item.equipment is not None else None
                ),
                "accessory_identity": item.accessory_identity,
                "mounting_interface_id": item.mounting_interface_id,
            })
        result.append({
            "project_id": design.project_id, "panel_id": design.panel_id,
            "revision": design.revision,
            "enclosure": {"width_mm": design.enclosure.width_mm,
                          "height_mm": design.enclosure.height_mm,
                          "depth_mm": design.enclosure.depth_mm},
            "placements": placements, "panel_family": design.panel_family,
            "lifecycle_status": design.lifecycle_status,
        })
    return result


def deserialize_panel_designs(payload: Any, project_id: str) -> tuple[PanelDesign, ...]:
    if not isinstance(payload, list):
        raise ValueError("Canonical panel_designs must be an array.")
    designs = []
    for index, raw in enumerate(payload):
        if not isinstance(raw, Mapping):
            raise ValueError(f"panel_designs[{index}] must be an object.")
        if raw.get("project_id") != project_id:
            raise ValueError(f"panel_designs[{index}] belongs to another project.")
        enclosure_data = raw.get("enclosure")
        placements_data = raw.get("placements")
        if not isinstance(enclosure_data, Mapping) or not isinstance(placements_data, list):
            raise ValueError(f"panel_designs[{index}] has malformed enclosure or placements.")
        placements = []
        for placement_index, item in enumerate(placements_data):
            if not isinstance(item, Mapping):
                raise ValueError(f"panel_designs[{index}].placements[{placement_index}] must be an object.")
            equipment_data = item.get("equipment")
            equipment = None
            if equipment_data is not None:
                if not isinstance(equipment_data, Mapping):
                    raise ValueError("Panel equipment reference must be an object or null.")
                equipment = PanelEquipmentReference(
                    equipment_id=equipment_data["equipment_id"],
                    equipment_incarnation_id=equipment_data["equipment_incarnation_id"],
                )
            placements.append(PanelPlacement(
                placement_id=item["placement_id"], placement_kind=item["placement_kind"],
                x_mm=item["x_mm"], y_mm=item["y_mm"],
                width_mm=item["width_mm"], height_mm=item["height_mm"],
                rotation_deg=item.get("rotation_deg", 0.0), equipment=equipment,
                accessory_identity=item.get("accessory_identity"),
                mounting_interface_id=item.get("mounting_interface_id"),
            ))
        designs.append(PanelDesign(
            project_id=project_id, panel_id=raw["panel_id"], revision=raw["revision"],
            enclosure=PanelDimensions(**dict(enclosure_data)),
            placements=tuple(placements), panel_family=raw.get("panel_family"),
            lifecycle_status=raw.get("lifecycle_status", "DRAFT"),
        ))
    if len({item.panel_id for item in designs}) != len(designs):
        raise ValueError("Persisted Panel Designs contain duplicate panel identities.")
    return tuple(sorted(designs, key=lambda item: item.panel_id))


def validate_panel_design_equipment_references(designs: Sequence[PanelDesign], network: Any) -> None:
    for design in designs:
        for reference in design.equipment_references:
            try:
                element = network.get_by_identity(reference.equipment_id)
            except (KeyError, LookupError) as exc:
                raise ValueError(
                    f"Panel Design {design.panel_id!r} references missing equipment {reference.equipment_id!r}."
                ) from exc
            if getattr(element, "equipment_incarnation_id", None) != reference.equipment_incarnation_id:
                raise ValueError(
                    f"Panel Design {design.panel_id!r} references stale equipment incarnation "
                    f"{reference.equipment_id!r}."
                )
