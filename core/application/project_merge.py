"""Detached, conservative three-way comparison for canonical project snapshots.

This module deliberately does not load files, mutate a Network, write a package,
or execute commands. It produces a read-only candidate only when every change
can be merged without an unresolved conflict. Property blending is not offered.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
import math
from types import MappingProxyType
from typing import Any, Mapping


_MISSING = object()

# These collections have stable canonical identities in the persisted project
# representation. Unknown arrays are treated as atomic values when both
# branches edit them; positional/index-based merging is never attempted.
_IDENTITY_COLLECTIONS: dict[tuple[str, ...], tuple[str, ...]] = {
    ("network", "elements"): ("type", "id"),
    ("network", "connectivity", "junctions"): ("junction_id",),
    ("network", "connectivity", "simple_wires"): ("connection_id",),
    ("presentations", "documents"): ("document_id",),
    ("presentations", "documents", "*", "model", "nodes"): ("node_id",),
    ("presentations", "documents", "*", "model", "connections"): ("connection_id",),
    ("presentations", "documents", "*", "annotation_blocks"): ("block_id",),
    ("presentations", "documents", "*", "layers"): ("layer_id",),
}


class ProjectMergeChangeKind(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"


class ProjectMergeConflictKind(str, Enum):
    ADD_ADD = "add_add"
    DELETE_MODIFY = "delete_modify"
    MODIFY_MODIFY = "modify_modify"
    COLLECTION_ORDER = "collection_order"
    UNSUPPORTED_COLLECTION = "unsupported_collection"


@dataclass(frozen=True, slots=True)
class ProjectMergeChange:
    """One non-conflicting difference from the common ancestor."""

    path: str
    kind: ProjectMergeChangeKind
    ancestor_exists: bool
    ancestor_value: Any
    baseline_exists: bool
    baseline_value: Any
    incoming_exists: bool
    incoming_value: Any


@dataclass(frozen=True, slots=True)
class ProjectMergeConflict:
    """One unresolved path-level conflict; values are immutable snapshots."""

    path: str
    kind: ProjectMergeConflictKind
    ancestor_exists: bool
    ancestor_value: Any
    baseline_exists: bool
    baseline_value: Any
    incoming_exists: bool
    incoming_value: Any


class ProjectMergeResolutionChoice(str, Enum):
    """Explicit source selection for one conflict; numeric blending is unsupported."""

    BASELINE = "baseline"
    INCOMING = "incoming"


@dataclass(frozen=True, slots=True)
class ProjectMergeResolutionDecision:
    """A human-selected source value for one exact conflict path."""

    path: str
    choice: ProjectMergeResolutionChoice

    def __post_init__(self) -> None:
        if not isinstance(self.path, str) or not self.path.startswith("/"):
            raise ValueError("Resolution path must be an absolute project path.")
        if not isinstance(self.choice, ProjectMergeResolutionChoice):
            raise TypeError("Resolution choice must be BASELINE or INCOMING.")


@dataclass(frozen=True, slots=True)
class ProjectMergeResolvedCandidate:
    """Immutable candidate produced after every conflict has an explicit decision."""

    project_id: str
    schema_version: int
    candidate: Mapping[str, Any]
    decisions: tuple[ProjectMergeResolutionDecision, ...]
    merge_base_revision_id: str | None = None
    baseline_revision_id: str | None = None
    incoming_revision_id: str | None = None


@dataclass(frozen=True, slots=True)
class ProjectMergePreview:
    """Read-only result of comparing ancestor, baseline and incoming snapshots."""

    project_id: str
    schema_version: int
    changes: tuple[ProjectMergeChange, ...]
    conflicts: tuple[ProjectMergeConflict, ...]
    candidate: Mapping[str, Any] | None
    ancestor_snapshot: Mapping[str, Any]
    baseline_snapshot: Mapping[str, Any]
    incoming_snapshot: Mapping[str, Any]
    merge_base_revision_id: str | None = None
    baseline_revision_id: str | None = None
    incoming_revision_id: str | None = None

    @property
    def ready(self) -> bool:
        """Whether the conflict-free candidate can proceed to validation."""
        return not self.conflicts and self.candidate is not None

    def sld_entity_ids_for_conflict(self, conflict_path: str) -> frozenset[str]:
        """Map one exact conflict path to any stable SLD node/connection identities."""
        if not isinstance(conflict_path, str) or not any(
            item.path == conflict_path for item in self.conflicts
        ):
            raise KeyError(f"Unknown merge conflict path: {conflict_path!r}")
        identities: set[str] = set()
        for segment in conflict_path.strip("/").split("/"):
            decoded = segment.replace("~1", "/").replace("~0", "~")
            for identity_field in ("node_id", "connection_id"):
                prefix = f"@{identity_field}="
                if decoded.startswith(prefix):
                    value = decoded[len(prefix):]
                    if value:
                        identities.add(value)
        return frozenset(identities)

    @property
    def sld_conflict_entity_ids(self) -> frozenset[str]:
        """Return stable SLD node/connection IDs implicated by path-level conflicts."""
        identities: set[str] = set()
        for conflict in self.conflicts:
            for segment in conflict.path.strip("/").split("/"):
                decoded = segment.replace("~1", "/").replace("~0", "~")
                for identity_field in ("node_id", "connection_id"):
                    prefix = f"@{identity_field}="
                    if decoded.startswith(prefix):
                        value = decoded[len(prefix):]
                        if value:
                            identities.add(value)
        return frozenset(identities)


def _validate_json_value(value: Any, path: str = "$") -> None:
    """Reject non-JSON containers, non-string keys, and non-finite numbers."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path} contains a non-string object key {key!r}.")
            _validate_json_value(item, f"{path}/{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_json_value(item, f"{path}/{index}")
        return
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float) and math.isfinite(value):
        return
    raise ValueError(f"{path} contains a value that is not canonical JSON data.")


def _json_equal(left: Any, right: Any) -> bool:
    """Compare JSON values without Python's bool/int equality ambiguity."""
    if left is _MISSING or right is _MISSING:
        return left is right
    if type(left) is not type(right):
        return False
    if isinstance(left, Mapping):
        return left.keys() == right.keys() and all(
            _json_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, (list, tuple)):
        return len(left) == len(right) and all(
            _json_equal(a, b) for a, b in zip(left, right)
        )
    return left == right


def _freeze(value: Any) -> Any:
    """Return recursively immutable values suitable for a preview DTO."""
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, tuple):
        return tuple(_freeze(item) for item in value)
    return deepcopy(value)


def _thaw(value: Any) -> Any:
    """Copy immutable preview/archive mappings back to JSON-compatible values."""
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_thaw(item) for item in value]
    return deepcopy(value)


def _display_path(path: tuple[str, ...]) -> str:
    return "/" + "/".join(
        segment.replace("~", "~0").replace("/", "~1") for segment in path
    )


def _exists(value: Any) -> bool:
    return value is not _MISSING


def _change_kind(before: Any, after: Any) -> ProjectMergeChangeKind:
    if before is _MISSING:
        return ProjectMergeChangeKind.ADDED
    if after is _MISSING:
        return ProjectMergeChangeKind.REMOVED
    return ProjectMergeChangeKind.MODIFIED


class ProjectMergeComparison:
    """Compare three canonical project.json payloads without mutating them.

    Callers must supply snapshots from the same real common ancestor and must
    normalize all three to the same schema version before comparison. This
    service verifies project identity and schema equality but cannot prove
    source-control ancestry or revision provenance.
    """

    @classmethod
    def compare(
        cls,
        ancestor: Mapping[str, Any],
        baseline: Mapping[str, Any],
        incoming: Mapping[str, Any],
    ) -> ProjectMergePreview:
        for name, value in (
            ("ancestor", ancestor),
            ("baseline", baseline),
            ("incoming", incoming),
        ):
            if not isinstance(value, Mapping):
                raise TypeError(f"{name} project snapshot must be a mapping.")
            try:
                _validate_json_value(value)
            except ValueError as exc:
                raise ValueError(f"{name} snapshot is not canonical JSON data: {exc}") from exc

        project_ids = tuple(
            cls._project_identity(value, name)
            for name, value in (
                ("ancestor", ancestor),
                ("baseline", baseline),
                ("incoming", incoming),
            )
        )
        if len(set(project_ids)) != 1:
            raise ValueError("Three-way merge snapshots must have the same project_id.")

        schemas = tuple(
            cls._schema_version(value, name)
            for name, value in (
                ("ancestor", ancestor),
                ("baseline", baseline),
                ("incoming", incoming),
            )
        )
        if len(set(schemas)) != 1:
            raise ValueError(
                "Three-way merge snapshots must use the same migrated project schema."
            )

        changes: list[ProjectMergeChange] = []
        conflicts: list[ProjectMergeConflict] = []
        merged = cls._merge_value(
            ancestor,
            baseline,
            incoming,
            (),
            changes,
            conflicts,
        )
        candidate = None
        if not conflicts and merged is not _MISSING:
            candidate = _freeze(merged)
        return ProjectMergePreview(
            project_id=project_ids[0],
            schema_version=schemas[0],
            changes=tuple(changes),
            conflicts=tuple(conflicts),
            candidate=candidate,
            ancestor_snapshot=_freeze(ancestor),
            baseline_snapshot=_freeze(baseline),
            incoming_snapshot=_freeze(incoming),
        )

    @classmethod
    def resolve(
        cls,
        preview: ProjectMergePreview,
        decisions: tuple[ProjectMergeResolutionDecision, ...],
    ) -> ProjectMergeResolvedCandidate:
        """Apply explicit baseline/incoming choices; never blend conflicting values."""
        if not isinstance(preview, ProjectMergePreview):
            raise TypeError("preview must be a ProjectMergePreview.")
        if not isinstance(decisions, tuple):
            raise TypeError("decisions must be a tuple of explicit resolution decisions.")
        if any(not isinstance(item, ProjectMergeResolutionDecision) for item in decisions):
            raise TypeError("Every resolution must be a ProjectMergeResolutionDecision.")

        by_path: dict[str, ProjectMergeResolutionChoice] = {}
        for decision in decisions:
            if decision.path in by_path:
                raise ValueError(f"Duplicate resolution for conflict path {decision.path!r}.")
            by_path[decision.path] = decision.choice

        expected_paths = {item.path for item in preview.conflicts}
        supplied_paths = set(by_path)
        missing = expected_paths - supplied_paths
        extra = supplied_paths - expected_paths
        if missing or extra:
            details = []
            if missing:
                details.append(f"missing decisions for {sorted(missing)!r}")
            if extra:
                details.append(f"decisions do not match conflicts {sorted(extra)!r}")
            raise ValueError("Incomplete or invalid project merge decisions: " + "; ".join(details))

        changes: list[ProjectMergeChange] = []
        unresolved: list[ProjectMergeConflict] = []
        merged = cls._merge_value(
            preview.ancestor_snapshot,
            preview.baseline_snapshot,
            preview.incoming_snapshot,
            (),
            changes,
            unresolved,
            by_path,
        )
        if unresolved or merged is _MISSING:
            raise RuntimeError("Explicit project merge decisions did not resolve every conflict.")
        return ProjectMergeResolvedCandidate(
            project_id=preview.project_id,
            schema_version=preview.schema_version,
            candidate=_freeze(merged),
            decisions=decisions,
            merge_base_revision_id=preview.merge_base_revision_id,
            baseline_revision_id=preview.baseline_revision_id,
            incoming_revision_id=preview.incoming_revision_id,
        )

    @staticmethod
    def _project_identity(snapshot: Mapping[str, Any], name: str) -> str:
        project = snapshot.get("project")
        project_id = project.get("project_id") if isinstance(project, Mapping) else None
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError(f"{name} snapshot is missing a canonical project.project_id.")
        return project_id

    @staticmethod
    def _schema_version(snapshot: Mapping[str, Any], name: str) -> int:
        value = snapshot.get("schema")
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} snapshot has an invalid project schema version.")
        return value

    @classmethod
    def _record_change(
        cls,
        path: tuple[str, ...],
        ancestor: Any,
        baseline: Any,
        incoming: Any,
        changes: list[ProjectMergeChange],
    ) -> None:
        selected = baseline if not _json_equal(baseline, ancestor) else incoming
        changes.append(ProjectMergeChange(
            path=_display_path(path),
            kind=_change_kind(ancestor, selected),
            ancestor_exists=_exists(ancestor),
            ancestor_value=_freeze(ancestor) if _exists(ancestor) else None,
            baseline_exists=_exists(baseline),
            baseline_value=_freeze(baseline) if _exists(baseline) else None,
            incoming_exists=_exists(incoming),
            incoming_value=_freeze(incoming) if _exists(incoming) else None,
        ))

    @classmethod
    def _record_conflict(
        cls,
        path: tuple[str, ...],
        kind: ProjectMergeConflictKind,
        ancestor: Any,
        baseline: Any,
        incoming: Any,
        conflicts: list[ProjectMergeConflict],
    ) -> None:
        conflicts.append(ProjectMergeConflict(
            path=_display_path(path),
            kind=kind,
            ancestor_exists=_exists(ancestor),
            ancestor_value=_freeze(ancestor) if _exists(ancestor) else None,
            baseline_exists=_exists(baseline),
            baseline_value=_freeze(baseline) if _exists(baseline) else None,
            incoming_exists=_exists(incoming),
            incoming_value=_freeze(incoming) if _exists(incoming) else None,
        ))

    @classmethod
    def _merge_value(
        cls,
        ancestor: Any,
        baseline: Any,
        incoming: Any,
        path: tuple[str, ...],
        changes: list[ProjectMergeChange],
        conflicts: list[ProjectMergeConflict],
        resolutions: Mapping[str, ProjectMergeResolutionChoice] | None = None,
    ) -> Any:
        selected = (resolutions or {}).get(_display_path(path))
        if selected is not None:
            value = baseline if selected is ProjectMergeResolutionChoice.BASELINE else incoming
            return _thaw(value) if _exists(value) else _MISSING

        if all(isinstance(value, Mapping) for value in (ancestor, baseline, incoming)):
            merged: dict[str, Any] = {}
            keys = set(ancestor) | set(baseline) | set(incoming)
            for key in sorted(keys):
                child = cls._merge_value(
                    ancestor.get(key, _MISSING),
                    baseline.get(key, _MISSING),
                    incoming.get(key, _MISSING),
                    path + (str(key),),
                    changes,
                    conflicts,
                    resolutions,
                )
                if child is not _MISSING:
                    merged[key] = child
            return merged

        # A document is selected by its stable identity before recursively
        # merging its SLD collections. Normalize only that identity segment;
        # all remaining path components must match an explicitly supported
        # collection contract.
        identity_path = tuple(
            "*" if segment.startswith("@document_id=") else segment
            for segment in path
        )
        identity_fields = _IDENTITY_COLLECTIONS.get(identity_path)
        if identity_fields is not None and all(
            isinstance(value, (list, tuple)) for value in (ancestor, baseline, incoming)
        ):
            return cls._merge_identity_collection(
                ancestor,
                baseline,
                incoming,
                path,
                identity_fields,
                changes,
                conflicts,
                resolutions,
            )

        if _json_equal(baseline, ancestor):
            if not _json_equal(incoming, ancestor):
                cls._record_change(path, ancestor, baseline, incoming, changes)
            return _thaw(incoming) if _exists(incoming) else _MISSING
        if _json_equal(incoming, ancestor):
            cls._record_change(path, ancestor, baseline, incoming, changes)
            return _thaw(baseline) if _exists(baseline) else _MISSING
        if _json_equal(baseline, incoming):
            cls._record_change(path, ancestor, baseline, incoming, changes)
            return _thaw(baseline) if _exists(baseline) else _MISSING

        if ancestor is _MISSING:
            kind = ProjectMergeConflictKind.ADD_ADD
        elif baseline is _MISSING or incoming is _MISSING:
            kind = ProjectMergeConflictKind.DELETE_MODIFY
        elif any(isinstance(value, (list, tuple)) for value in (ancestor, baseline, incoming)):
            kind = ProjectMergeConflictKind.UNSUPPORTED_COLLECTION
        else:
            kind = ProjectMergeConflictKind.MODIFY_MODIFY
        cls._record_conflict(path, kind, ancestor, baseline, incoming, conflicts)
        return _MISSING

    @classmethod
    def _identity_map(
        cls,
        values: list[Any],
        fields: tuple[str, ...],
        path: tuple[str, ...],
    ) -> dict[tuple[Any, ...], Mapping[str, Any]]:
        result: dict[tuple[Any, ...], Mapping[str, Any]] = {}
        for item in values:
            if not isinstance(item, Mapping) or any(field not in item for field in fields):
                raise ValueError(
                    f"Identity collection {_display_path(path)} contains an item "
                    f"without required identity fields {fields!r}."
                )
            identity = tuple(item[field] for field in fields)
            if any(not isinstance(value, (str, int)) or isinstance(value, bool) for value in identity):
                raise ValueError(
                    f"Identity collection {_display_path(path)} contains an invalid identity {identity!r}."
                )
            if identity in result:
                raise ValueError(
                    f"Identity collection {_display_path(path)} contains duplicate identity {identity!r}."
                )
            result[identity] = item
        return result

    @classmethod
    def _merge_identity_collection(
        cls,
        ancestor: list[Any],
        baseline: list[Any],
        incoming: list[Any],
        path: tuple[str, ...],
        fields: tuple[str, ...],
        changes: list[ProjectMergeChange],
        conflicts: list[ProjectMergeConflict],
        resolutions: Mapping[str, ProjectMergeResolutionChoice] | None = None,
    ) -> list[Any] | object:
        base_map = cls._identity_map(ancestor, fields, path)
        baseline_map = cls._identity_map(baseline, fields, path)
        incoming_map = cls._identity_map(incoming, fields, path)
        base_order = tuple(base_map)
        baseline_order = tuple(baseline_map)
        incoming_order = tuple(incoming_map)
        shared_base_order = tuple(
            item for item in base_order
            if item in baseline_map and item in incoming_map
        )
        shared_ids = set(shared_base_order)
        baseline_shared_order = tuple(item for item in baseline_order if item in shared_ids)
        incoming_shared_order = tuple(item for item in incoming_order if item in shared_ids)

        if (
            baseline_shared_order != shared_base_order
            and incoming_shared_order != shared_base_order
            and baseline_shared_order != incoming_shared_order
        ):
            cls._record_conflict(
                path,
                ProjectMergeConflictKind.COLLECTION_ORDER,
                ancestor,
                baseline,
                incoming,
                conflicts,
            )
            return _MISSING

        if baseline_shared_order == shared_base_order:
            preferred_order = list(incoming_order)
            secondary_order = baseline_order
        else:
            preferred_order = list(baseline_order)
            secondary_order = incoming_order
        for identity in (*secondary_order, *base_order):
            if identity not in preferred_order:
                preferred_order.append(identity)

        if baseline_shared_order != shared_base_order or incoming_shared_order != shared_base_order:
            cls._record_change(path, ancestor, baseline, incoming, changes)

        result: list[Any] = []
        for identity in preferred_order:
            base_item = base_map.get(identity, _MISSING)
            baseline_item = baseline_map.get(identity, _MISSING)
            incoming_item = incoming_map.get(identity, _MISSING)
            segment = "@" + ",".join(
                f"{field}={value}" for field, value in zip(fields, identity)
            )
            merged = cls._merge_value(
                base_item,
                baseline_item,
                incoming_item,
                path + (segment,),
                changes,
                conflicts,
                resolutions,
            )
            if merged is not _MISSING:
                result.append(merged)
        return result


__all__ = [
    "ProjectMergeChange",
    "ProjectMergeChangeKind",
    "ProjectMergeComparison",
    "ProjectMergeConflict",
    "ProjectMergeConflictKind",
    "ProjectMergePreview",
    "ProjectMergeResolutionChoice",
    "ProjectMergeResolutionDecision",
    "ProjectMergeResolvedCandidate",
]
