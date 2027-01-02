"""Build independent ladder-drawing entities from the Application Control read model.

Coordinates are local millimetres. They are a deterministic drawing layout,
not physical equipment coordinates or an assertion about runtime wiring routes.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Mapping

from core.application.services.control_service import ControlProgramReadModel

from .drawing_plan import DrawingEntity, SymbolProfile
from .symbol_registry import SymbolRegistry


@dataclass(frozen=True, slots=True)
class ControlDrawingLayout:
    """Explicit CAD layout dimensions, independent of the Qt canvas geometry."""

    origin: tuple[float, float] = (0.0, 0.0)
    component_pitch_mm: float = 120.0
    rung_pitch_mm: float = 100.0
    rail_width_mm: float = 900.0
    rail_extension_mm: float = 30.0

    def __post_init__(self) -> None:
        if len(self.origin) != 2 or any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(float(value))
            for value in self.origin
        ):
            raise ValueError("origin must contain two finite millimetre coordinates")
        for name in ("component_pitch_mm", "rung_pitch_mm", "rail_width_mm", "rail_extension_mm"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(float(value)) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        object.__setattr__(self, "origin", (float(self.origin[0]), float(self.origin[1])))


@dataclass(frozen=True, slots=True)
class ControlSymbolMappingCoverage:
    """Complete mapping evidence for the component types in one Control snapshot."""

    component_types: tuple[str, ...]
    missing_component_types: tuple[str, ...]
    unused_mapping_types: tuple[str, ...]
    unresolved_symbols: tuple[str, ...]
    missing_port_anchors: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return not (
            self.missing_component_types
            or self.unresolved_symbols
            or self.missing_port_anchors
        )


def inspect_control_symbol_mapping(
    read_model: ControlProgramReadModel,
    registry: SymbolRegistry,
    symbol_ids: Mapping[str, str],
    profile: SymbolProfile,
) -> ControlSymbolMappingCoverage:
    """Check every used Control type, symbol definition and required port anchor.

    This is a pure preflight over the exact Application read model supplied to
    the export builder. It never consults UI canvas state or invents mappings.
    """
    if not isinstance(read_model, ControlProgramReadModel):
        raise TypeError("read_model must be a ControlProgramReadModel")
    if not isinstance(registry, SymbolRegistry):
        raise TypeError("registry must be a DWG SymbolRegistry")
    if not isinstance(symbol_ids, Mapping):
        raise TypeError("symbol_ids must be an explicit mapping")
    try:
        selected_profile = (
            profile if isinstance(profile, SymbolProfile) else SymbolProfile(profile)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("profile must be ansi_ieee or iec_60617") from exc

    normalized: dict[str, str] = {}
    for component_type, symbol_id in symbol_ids.items():
        if (
            not isinstance(component_type, str) or not component_type.strip()
            or not isinstance(symbol_id, str) or not symbol_id.strip()
        ):
            raise ValueError("Control symbol mappings require non-empty string types and symbol IDs")
        normalized[component_type.strip()] = symbol_id.strip()
    if len(normalized) != len(symbol_ids):
        raise ValueError("Control symbol mapping component types must be unique after normalization")

    used_types = tuple(sorted({component.component_type for component in read_model.components}))
    missing_types = tuple(item for item in used_types if item not in normalized)
    unused_types = tuple(sorted(set(normalized).difference(used_types)))
    unresolved: list[str] = []
    missing_anchors: list[str] = []

    required_by_type: dict[str, set[str]] = {}
    for component in read_model.components:
        required = required_by_type.setdefault(component.component_type, set())
        required.update(f"input:{name}" for name in component.inputs)
        required.update(f"output:{name}" for name in component.outputs)

    for component_type in used_types:
        symbol_id = normalized.get(component_type)
        if symbol_id is None:
            continue
        try:
            definition = registry.resolve(symbol_id, selected_profile)
        except (KeyError, ValueError) as exc:
            unresolved.append(f"{component_type} -> {symbol_id}: {exc}")
            continue
        for anchor in sorted(required_by_type.get(component_type, set()).difference(definition.terminal_anchors)):
            missing_anchors.append(f"{component_type} -> {symbol_id}: {anchor}")

    return ControlSymbolMappingCoverage(
        component_types=used_types,
        missing_component_types=missing_types,
        unused_mapping_types=unused_types,
        unresolved_symbols=tuple(unresolved),
        missing_port_anchors=tuple(missing_anchors),
    )


class ControlDrawingEntityBuilder:
    """Translate persisted rung order, component positions and signal links."""

    def __init__(
        self,
        registry: SymbolRegistry,
        *,
        symbol_ids: Mapping[str, str],
        layout: ControlDrawingLayout = ControlDrawingLayout(),
    ) -> None:
        if not isinstance(registry, SymbolRegistry):
            raise TypeError("registry must be a DWG SymbolRegistry")
        if not isinstance(symbol_ids, Mapping) or not symbol_ids:
            raise ValueError("symbol_ids must explicitly map Control component types to reviewed symbol IDs")
        normalized: dict[str, str] = {}
        for key, value in symbol_ids.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError("symbol_ids component types must be non-empty strings")
            if not isinstance(value, str) or not value.strip():
                raise ValueError("symbol_ids values must be non-empty symbol ID strings")
            normalized[key.strip()] = value.strip()
        if len(normalized) != len(symbol_ids):
            raise ValueError("symbol_ids component types must be unique after normalization")
        if not isinstance(layout, ControlDrawingLayout):
            raise TypeError("layout must be a ControlDrawingLayout")
        self._registry = registry
        self._symbol_ids = normalized
        self._layout = layout

    def build(
        self,
        read_model: ControlProgramReadModel,
        profile: SymbolProfile,
    ) -> tuple[DrawingEntity, ...]:
        if not isinstance(read_model, ControlProgramReadModel):
            raise TypeError("read_model must be a ControlProgramReadModel")
        try:
            profile = profile if isinstance(profile, SymbolProfile) else SymbolProfile(profile)
        except (TypeError, ValueError) as exc:
            raise ValueError("profile must be ansi_ieee or iec_60617") from exc

        rungs = {rung.rung_id: rung for rung in read_model.rungs}
        if len(rungs) != len(read_model.rungs):
            raise ValueError("Control read model contains duplicate rung identities")
        components = {component.component_id: component for component in read_model.components}
        if len(components) != len(read_model.components):
            raise ValueError("Control read model contains duplicate component identities")

        coverage = inspect_control_symbol_mapping(
            read_model, self._registry, self._symbol_ids, profile,
        )
        if not coverage.complete:
            problems: list[str] = []
            if coverage.missing_component_types:
                problems.append(
                    "No explicit Control symbol mapping for component types: "
                    + ", ".join(coverage.missing_component_types)
                )
            if coverage.unresolved_symbols:
                problems.append(
                    "Control symbol definitions unavailable or unreviewed: "
                    + "; ".join(coverage.unresolved_symbols)
                )
            if coverage.missing_port_anchors:
                problems.append(
                    "Control symbol lacks required port anchors: "
                    + "; ".join(coverage.missing_port_anchors)
                )
            raise ValueError(
                "Control symbol mapping coverage is incomplete: " + " | ".join(problems)
            )

        positions: dict[str, tuple[float, float]] = {}
        anchors: dict[tuple[str, str, str], tuple[float, float]] = {}
        entities: list[DrawingEntity] = []
        ox, oy = self._layout.origin

        for rung in sorted(read_model.rungs, key=lambda item: (item.order, item.rung_id)):
            if not isinstance(rung.enabled, bool):
                raise ValueError(f"Control rung {rung.rung_id!r} enabled state must be Boolean")
            if isinstance(rung.order, bool) or not isinstance(rung.order, int) or rung.order < 0:
                raise ValueError(f"Control rung {rung.rung_id!r} has an invalid order")
            y = oy + rung.order * self._layout.rung_pitch_mm
            entities.append(DrawingEntity(
                entity_id=f"control-rung:{rung.rung_id}",
                kind="LINE",
                layer="CONTROL_RUNG" if rung.enabled else "CONTROL_RUNG_DISABLED",
                geometry={"start": (ox, y), "end": (ox + self._layout.rail_width_mm, y)},
                metadata={"rung_id": rung.rung_id, "rung_order": rung.order, "enabled": rung.enabled,
                          "source_kind": "persisted_control_rung"},
            ))

        if read_model.rungs:
            orders = [rung.order for rung in read_model.rungs]
            top = oy + min(orders) * self._layout.rung_pitch_mm - self._layout.rail_extension_mm
            bottom = oy + max(orders) * self._layout.rung_pitch_mm + self._layout.rail_extension_mm
            for rail, x in (("left", ox), ("right", ox + self._layout.rail_width_mm)):
                entities.append(DrawingEntity(
                    entity_id=f"control-rail:{rail}",
                    kind="LINE",
                    layer="CONTROL_RAILS",
                    geometry={"start": (x, top), "end": (x, bottom)},
                    metadata={"rail": rail, "source_kind": "control_ladder_layout"},
                ))

        for component in sorted(read_model.components, key=lambda item: item.component_id):
            rung = rungs.get(component.rung_id) if component.rung_id is not None else None
            if rung is None:
                rung = next((item for item in read_model.rungs if component.component_id in item.component_ids), None)
            if rung is None:
                raise ValueError(f"Control component {component.component_id!r} has no persisted rung placement")
            position = component.position
            if position is None:
                position = rung.positions.get(component.component_id)
            if isinstance(position, bool) or not isinstance(position, int) or position < 0:
                raise ValueError(f"Control component {component.component_id!r} has no valid persisted position")
            if component.component_id not in rung.component_ids and component.component_id not in rung.positions:
                raise ValueError(f"Control rung {rung.rung_id!r} does not contain component {component.component_id!r}")
            if component.component_type not in self._symbol_ids:
                raise ValueError(f"No explicit Control symbol mapping for component type {component.component_type!r}")
            definition = self._registry.resolve(self._symbol_ids[component.component_type], profile)
            x = ox + position * self._layout.component_pitch_mm
            y = oy + rung.order * self._layout.rung_pitch_mm
            positions[component.component_id] = (x, y)

            required_anchors = {
                *(f"input:{name}" for name in component.inputs),
                *(f"output:{name}" for name in component.outputs),
            }
            missing = sorted(required_anchors.difference(definition.terminal_anchors))
            if missing:
                raise ValueError(
                    f"Control symbol {definition.symbol_id!r} lacks required port anchors: {', '.join(missing)}"
                )
            for port_name in component.inputs:
                local_x, local_y = definition.terminal_anchors[f"input:{port_name}"]
                anchors[(component.component_id, "input", port_name)] = (x + local_x, y + local_y)
            for port_name in component.outputs:
                local_x, local_y = definition.terminal_anchors[f"output:{port_name}"]
                anchors[(component.component_id, "output", port_name)] = (x + local_x, y + local_y)

            entities.append(DrawingEntity(
                entity_id=f"control-component:{component.component_id}",
                kind="INSERT",
                layer="CONTROL_COMPONENTS",
                geometry={"symbol_id": definition.symbol_id, "insert": (x, y), "scale": (1.0, 1.0, 1.0), "rotation": 0.0},
                metadata={
                    "control_component_id": component.component_id,
                    "component_type": component.component_type,
                    "rung_id": rung.rung_id,
                    "rung_order": rung.order,
                    "position": position,
                    "enabled": rung.enabled,
                    "component_configuration": dict(component.configuration),
                    "symbol_profile": profile.value,
                    "symbol_definition_id": definition.symbol_id,
                    "symbol_definition_version": definition.definition_version,
                    "symbol_definition_units": definition.units,
                    "symbol_definition_base_point": definition.base_point,
                    "symbol_source_units": definition.source_units,
                    "symbol_unit_to_mm": definition.unit_to_mm,
                    "symbol_unit_mapping_reference": definition.unit_mapping_reference,
                    "symbol_terminal_anchors": {name: definition.terminal_anchors[name] for name in sorted(definition.terminal_anchors)},
                    "symbol_terminal_anchor_coordinate_system": "symbol_local_mm",
                    "symbol_review_status": definition.review_status,
                    "symbol_reviewer": definition.reviewer,
                    "symbol_reviewed_on": definition.reviewed_on,
                    "symbol_review_reference": definition.review_reference,
                    "symbol_standard_reference": definition.standard_reference,
                    "symbol_registry_schema_version": self._registry.schema_version,
                    "symbol_catalogue_version": self._registry.catalogue_version,
                    "symbol_registry_fingerprint": self._registry.fingerprint,
                    "source_project_id": read_model.project_id,
                    "source_program_id": read_model.program_id,
                    "source_kind": "persisted_control_component",
                },
            ))

        seen_connections: set[tuple[str, str, str, str]] = set()
        for connection in sorted(
            read_model.connections,
            key=lambda item: (item.source_component, item.source_output, item.target_component, item.target_input),
        ):
            identity = (connection.source_component, connection.source_output, connection.target_component, connection.target_input)
            if identity in seen_connections:
                raise ValueError(f"Duplicate Control signal connection {identity!r}")
            seen_connections.add(identity)
            source = anchors.get((connection.source_component, "output", connection.source_output))
            target = anchors.get((connection.target_component, "input", connection.target_input))
            if source is None or target is None:
                raise ValueError(f"Control connection {identity!r} references an unknown component port")
            if source == target:
                raise ValueError(f"Control connection {identity!r} has zero-length display geometry")
            entities.append(DrawingEntity(
                entity_id="control-connection:" + ":".join(identity),
                kind="LWPOLYLINE",
                layer="CONTROL_SIGNAL_CONNECTIONS",
                geometry={"points": (source, target), "closed": False},
                metadata={
                    "source_component_id": connection.source_component,
                    "source_output": connection.source_output,
                    "target_component_id": connection.target_component,
                    "target_input": connection.target_input,
                    "route_geometry_source": "logical_connection_display_chord",
                    "source_kind": "persisted_control_signal_connection",
                    "source_project_id": read_model.project_id,
                    "source_program_id": read_model.program_id,
                },
            ))

        return tuple(sorted(entities, key=lambda item: item.entity_id))


__all__ = [\n    "ControlDrawingLayout",\n    "ControlSymbolMappingCoverage",\n    "inspect_control_symbol_mapping",\n    "ControlDrawingEntityBuilder",\n]
