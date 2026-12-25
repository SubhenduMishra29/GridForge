"""Headless graph-program structure for Function Block Diagram authoring.

A graph program owns component membership and project diagram coordinates while
LogicEngine remains the single authority for signal compatibility, execution
dependencies, component state and evaluation. It has no Ladder rung semantics
and no UI/Qt dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Any, Mapping
from uuid import UUID

from .base import LogicControlComponent
from .engine import LogicConnection, LogicDependency, LogicEngine


class GraphProgramError(ValueError):
    """Invalid graph-program structure or stale graph identity."""


@dataclass(frozen=True, slots=True)
class GraphNodePlacement:
    """Stable project-owned placement for one graph component."""

    component_id: str
    component_instance_id: str
    x: float
    y: float

    def __post_init__(self) -> None:
        component_id = str(self.component_id).strip()
        if not component_id:
            raise GraphProgramError("component_id must be non-empty.")
        try:
            instance_id = str(UUID(str(self.component_instance_id)))
        except (TypeError, ValueError, AttributeError) as exc:
            raise GraphProgramError("component_instance_id must be a valid UUID.") from exc
        x, y = float(self.x), float(self.y)
        if not math.isfinite(x) or not math.isfinite(y):
            raise GraphProgramError("Graph node coordinates must be finite.")
        object.__setattr__(self, "component_id", component_id)
        object.__setattr__(self, "component_instance_id", instance_id)
        object.__setattr__(self, "x", x)
        object.__setattr__(self, "y", y)


@dataclass(frozen=True, slots=True)
class GraphComponentSnapshot:
    """Detached membership and graph references needed for transactional restore."""

    component: LogicControlComponent
    component_id: str
    component_instance_id: str
    order: int
    state: Mapping[str, Any]
    enabled: bool
    placement: GraphNodePlacement
    connections: tuple[LogicConnection, ...]
    dependencies: tuple[LogicDependency, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", MappingProxyType(dict(self.state)))
        object.__setattr__(self, "enabled", bool(self.enabled))
        object.__setattr__(self, "connections", tuple(self.connections))
        object.__setattr__(self, "dependencies", tuple(self.dependencies))


class ControlGraphProgram:
    """Core graph program backed by the canonical LogicEngine.

    The program owns graph-node placement only. Signal ports, type checking,
    connection uniqueness, dependency ordering and evaluation remain owned by
    LogicEngine. Coordinates are finite project data, not graphics objects.
    """

    def __init__(self, program_id: str, *, engine: LogicEngine | None = None) -> None:
        identity = str(program_id).strip()
        if not identity:
            raise GraphProgramError("program_id must be non-empty.")
        self._program_id = identity
        self._engine = engine if engine is not None else LogicEngine()
        self._placements: dict[str, GraphNodePlacement] = {}

    @property
    def program_id(self) -> str:
        return self._program_id

    @property
    def engine(self) -> LogicEngine:
        return self._engine

    def placements(self) -> tuple[GraphNodePlacement, ...]:
        """Return placements in canonical LogicEngine component order."""
        return tuple(
            self._placements[record.component_id]
            for record in self._engine.records()
            if record.component_id in self._placements
        )

    def placement(self, component_id: str) -> GraphNodePlacement:
        identity = str(component_id).strip()
        try:
            placement = self._placements[identity]
        except KeyError as exc:
            raise GraphProgramError(f"Unknown graph component '{identity}'.") from exc
        if placement.component_instance_id != self._engine.component_instance_id(identity):
            raise GraphProgramError(f"Graph component '{identity}' has stale placement identity.")
        return placement

    def add_component(
        self,
        component: LogicControlComponent,
        *,
        x: float,
        y: float,
        component_instance_id: str | None = None,
        order: int | None = None,
        initial_state: Mapping[str, Any] | None = None,
        enabled: bool = True,
    ) -> GraphNodePlacement:
        """Register a graph component and its initial project placement."""
        if not isinstance(component, LogicControlComponent):
            raise TypeError("component must implement LogicControlComponent.")
        # Validate coordinates before the authoritative engine is mutated.
        candidate = GraphNodePlacement(
            component_id=component.component_id,
            component_instance_id=component_instance_id or "00000000-0000-4000-8000-000000000000",
            x=x,
            y=y,
        )
        self._engine.register(
            component,
            order=order,
            initial_state=initial_state,
            component_instance_id=component_instance_id,
        )
        self._engine.set_component_enabled(component.component_id, enabled)
        placement = GraphNodePlacement(
            component_id=candidate.component_id,
            component_instance_id=self._engine.component_instance_id(candidate.component_id),
            x=candidate.x,
            y=candidate.y,
        )
        self._placements[placement.component_id] = placement
        return placement

    def move_component(
        self,
        component_id: str,
        *,
        x: float,
        y: float,
        expected_component_instance_id: str,
    ) -> GraphNodePlacement:
        """Move a node without changing its semantic or incarnation identity."""
        current = self.placement(component_id)
        expected = str(UUID(str(expected_component_instance_id)))
        if current.component_instance_id != expected:
            raise GraphProgramError("Stale graph component reference: incarnation identity has changed.")
        updated = GraphNodePlacement(
            component_id=current.component_id,
            component_instance_id=current.component_instance_id,
            x=x,
            y=y,
        )
        self._placements[current.component_id] = updated
        return updated

    def remove_component(
        self, component_id: str, *, expected_component_instance_id: str
    ) -> GraphComponentSnapshot:
        """Remove a node while preserving exact graph references for undo."""
        placement = self.placement(component_id)
        expected = str(UUID(str(expected_component_instance_id)))
        if placement.component_instance_id != expected:
            raise GraphProgramError("Stale graph component reference: incarnation identity has changed.")
        record = next(
            (item for item in self._engine.records() if item.component_id == placement.component_id),
            None,
        )
        if record is None:
            raise GraphProgramError(f"Unknown graph component '{placement.component_id}'.")
        snapshot = GraphComponentSnapshot(
            component=record.component,
            component_id=record.component_id,
            component_instance_id=record.component_instance_id,
            order=record.order,
            state=self._engine.states()[record.component_id],
            enabled=self._engine.component_enabled(record.component_id),
            placement=placement,
            connections=tuple(
                item for item in self._engine.connections()
                if item.source_component == placement.component_id
                or item.target_component == placement.component_id
            ),
            dependencies=tuple(
                item for item in self._engine.explicit_dependencies()
                if item.source_component == placement.component_id
                or item.target_component == placement.component_id
            ),
        )
        self._engine.unregister(placement.component_id)
        del self._placements[placement.component_id]
        return snapshot

    def restore_component(self, snapshot: GraphComponentSnapshot) -> GraphNodePlacement:
        """Restore a removed node and its prior graph edges/dependencies."""
        if not isinstance(snapshot, GraphComponentSnapshot):
            raise TypeError("snapshot must be a GraphComponentSnapshot.")
        if self._engine.contains(snapshot.component_id):
            raise GraphProgramError(f"Graph component '{snapshot.component_id}' already exists.")
        neighbors = {
            endpoint
            for connection in snapshot.connections
            for endpoint in (connection.source_component, connection.target_component)
            if endpoint != snapshot.component_id
        }
        neighbors.update(
            endpoint
            for dependency in snapshot.dependencies
            for endpoint in (dependency.source_component, dependency.target_component)
            if endpoint != snapshot.component_id
        )
        missing = sorted(identity for identity in neighbors if not self._engine.contains(identity))
        if missing:
            raise GraphProgramError(
                "Cannot restore graph component while referenced component(s) are absent: "
                + ", ".join(missing)
            )
        self._engine.register(
            snapshot.component,
            order=snapshot.order,
            initial_state=dict(snapshot.state),
            component_instance_id=snapshot.component_instance_id,
        )
        self._engine.set_component_enabled(snapshot.component_id, snapshot.enabled)
        try:
            for connection in snapshot.connections:
                self._engine.connect(
                    connection.source_component,
                    connection.source_output,
                    connection.target_component,
                    connection.target_input,
                    source_component_instance_id=connection.source_component_instance_id,
                    target_component_instance_id=connection.target_component_instance_id,
                )
            for dependency in snapshot.dependencies:
                self._engine.add_dependency(
                    dependency.source_component,
                    dependency.target_component,
                    source_component_instance_id=dependency.source_component_instance_id,
                    target_component_instance_id=dependency.target_component_instance_id,
                )
        except BaseException:
            self._engine.unregister(snapshot.component_id)
            raise
        self._placements[snapshot.component_id] = snapshot.placement
        return snapshot.placement

    def connections(self) -> tuple[LogicConnection, ...]:
        return self._engine.connections()

    def dependencies(self) -> tuple[LogicDependency, ...]:
        return self._engine.dependencies()


__all__ = [
    "ControlGraphProgram",
    "GraphComponentSnapshot",
    "GraphNodePlacement",
    "GraphProgramError",
]
