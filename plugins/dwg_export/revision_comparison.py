"""Deterministic comparison of detached CAD drawing-plan revisions.

This module compares immutable Application-derived DrawingPlan snapshots. It
does not parse DWG/DXF files, mutate a project, or infer electrical semantics.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .drawing_plan import DrawingEntity, DrawingPlan


@dataclass(frozen=True, slots=True)
class DrawingEntityRevisionChange:
    """One stable-identity entity addition, removal, or exact content change."""

    entity_id: str
    change: str
    before: DrawingEntity | None
    after: DrawingEntity | None
    changed_fields: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.entity_id, str) or not self.entity_id.strip():
            raise ValueError("entity_id must be a non-empty string")
        if self.change not in {"added", "removed", "modified"}:
            raise ValueError("change must be added, removed, or modified")
        if self.change == "added" and (self.before is not None or self.after is None):
            raise ValueError("added changes require only an after entity")
        if self.change == "removed" and (self.before is None or self.after is not None):
            raise ValueError("removed changes require only a before entity")
        if self.change == "modified" and (self.before is None or self.after is None):
            raise ValueError("modified changes require both before and after entities")
        if self.change == "modified" and not self.changed_fields:
            raise ValueError("modified changes must identify at least one changed field")
        if self.change != "modified" and self.changed_fields:
            raise ValueError("only modified changes may declare changed_fields")
        object.__setattr__(self, "entity_id", self.entity_id.strip())
        object.__setattr__(self, "changed_fields", tuple(self.changed_fields))


@dataclass(frozen=True, slots=True)
class DrawingPlanFieldChange:
    """A changed plan/title-block field, represented without mutable containers."""

    field_name: str
    before: Any
    after: Any

    def __post_init__(self) -> None:
        if not isinstance(self.field_name, str) or not self.field_name.strip():
            raise ValueError("field_name must be a non-empty string")
        object.__setattr__(self, "field_name", self.field_name.strip())


@dataclass(frozen=True, slots=True)
class DrawingPlanRevisionDiff:
    """Immutable, deterministically ordered difference between two plan revisions."""

    project_id: str
    source_kind: str | None
    source_id: str | None
    source_document_id: str | None
    drawing_types: tuple[str, ...]
    before_revision: str
    after_revision: str
    added_entities: tuple[DrawingEntityRevisionChange, ...]
    removed_entities: tuple[DrawingEntityRevisionChange, ...]
    modified_entities: tuple[DrawingEntityRevisionChange, ...]
    field_changes: tuple[DrawingPlanFieldChange, ...]

    @property
    def has_changes(self) -> bool:
        return bool(
            self.added_entities or self.removed_entities
            or self.modified_entities or self.field_changes
        )


def _entity_index(plan: DrawingPlan, *, side: str) -> dict[str, DrawingEntity]:
    indexed: dict[str, DrawingEntity] = {}
    for entity in plan.entities:
        if entity.entity_id in indexed:
            raise ValueError(
                f"{side} drawing plan contains duplicate entity identity "
                f"{entity.entity_id!r}; revision comparison requires stable unique IDs"
            )
        indexed[entity.entity_id] = entity
    return indexed


def _field_changes(before: DrawingPlan, after: DrawingPlan) -> tuple[DrawingPlanFieldChange, ...]:
    changes: list[DrawingPlanFieldChange] = []
    for name in ("schema_version", "symbol_profile"):
        left = getattr(before, name)
        right = getattr(after, name)
        if left != right:
            changes.append(DrawingPlanFieldChange(name, left, right))

    metadata_fields = (
        "project_name", "project_id", "drawing_number", "title", "discipline",
        "revision", "status", "sheet_size", "scale",
    )
    left_metadata = before.document_metadata
    right_metadata = after.document_metadata
    if (left_metadata is None) != (right_metadata is None):
        changes.append(DrawingPlanFieldChange(
            "document_metadata", left_metadata, right_metadata
        ))
    elif left_metadata is not None and right_metadata is not None:
        for name in metadata_fields:
            left = getattr(left_metadata, name)
            right = getattr(right_metadata, name)
            if left != right:
                changes.append(DrawingPlanFieldChange(
                    f"document_metadata.{name}", left, right
                ))
    return tuple(changes)


def compare_drawing_plans(
    before: DrawingPlan,
    after: DrawingPlan,
) -> DrawingPlanRevisionDiff:
    """Compare two plans for the same project/source/drawing in one coordinate frame.

    Entity identity is exact and stable-ID based. Geometry and metadata are
    compared exactly; no tolerance, snapping, topology inference, or numeric
    blending is applied. Coordinate-system and unit changes are rejected rather
    than misreported as thousands of entity edits.
    """
    if not isinstance(before, DrawingPlan) or not isinstance(after, DrawingPlan):
        raise TypeError("before and after must be DrawingPlan values")

    identity_fields = (
        "project_id", "source_kind", "source_id", "source_document_id",
        "drawing_types", "coordinate_system", "units",
    )
    mismatches = [
        name for name in identity_fields
        if getattr(before, name) != getattr(after, name)
    ]
    if mismatches:
        raise ValueError(
            "drawing-plan revisions are not directly comparable; mismatched "
            "identity/frame fields: " + ", ".join(mismatches)
        )

    before_entities = _entity_index(before, side="before")
    after_entities = _entity_index(after, side="after")
    before_ids = set(before_entities)
    after_ids = set(after_entities)

    added = tuple(
        DrawingEntityRevisionChange(entity_id, "added", None, after_entities[entity_id])
        for entity_id in sorted(after_ids - before_ids)
    )
    removed = tuple(
        DrawingEntityRevisionChange(entity_id, "removed", before_entities[entity_id], None)
        for entity_id in sorted(before_ids - after_ids)
    )

    modified: list[DrawingEntityRevisionChange] = []
    for entity_id in sorted(before_ids & after_ids):
        left = before_entities[entity_id]
        right = after_entities[entity_id]
        changed_fields = tuple(
            name for name in ("kind", "layer", "geometry", "metadata")
            if getattr(left, name) != getattr(right, name)
        )
        if changed_fields:
            modified.append(DrawingEntityRevisionChange(
                entity_id, "modified", left, right, changed_fields
            ))

    return DrawingPlanRevisionDiff(
        project_id=before.project_id,
        source_kind=before.source_kind,
        source_id=before.source_id,
        source_document_id=before.source_document_id,
        drawing_types=before.drawing_types,
        before_revision=before.source_revision,
        after_revision=after.source_revision,
        added_entities=added,
        removed_entities=removed,
        modified_entities=tuple(modified),
        field_changes=_field_changes(before, after),
    )


__all__ = [
    "DrawingEntityRevisionChange",
    "DrawingPlanFieldChange",
    "DrawingPlanRevisionDiff",
    "compare_drawing_plans",
]
