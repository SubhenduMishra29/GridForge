"""Canonical revision metadata for the GridForge project.json payload.

The record is designed to live as the optional top-level history member of
project.json. It deliberately does not add files to the .gridforge package or
place engineering content in manifest.json. Historical snapshots remain
addressable by their content digest through the repository/history adapter.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Mapping


PROJECT_HISTORY_SCHEMA = 1
_HISTORY_FIELD = "history"


def _to_json_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _to_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json_value(item) for item in value]
    return value


def _validate_json_value(value: Any, path: str = "$") -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path} contains a non-string object key.")
            _validate_json_value(item, f"{path}/{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_json_value(item, f"{path}/{index}")
        return
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if math.isfinite(value):
            return
    raise ValueError(f"{path} contains a value that is not canonical JSON data.")


def canonical_project_snapshot_bytes(project_data: Mapping[str, Any]) -> bytes:
    """Serialize a project snapshot deterministically, excluding its history record."""
    if not isinstance(project_data, Mapping):
        raise TypeError("project_data must be a mapping.")
    snapshot = dict(project_data)
    snapshot.pop(_HISTORY_FIELD, None)
    _validate_json_value(snapshot)
    snapshot = _to_json_value(snapshot)
    try:
        return json.dumps(
            snapshot,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Project snapshot is not canonical JSON data: {exc}") from exc


def project_snapshot_digest(project_data: Mapping[str, Any]) -> str:
    """Return SHA-256 of canonical project.json content excluding history metadata."""
    return hashlib.sha256(canonical_project_snapshot_bytes(project_data)).hexdigest()


@dataclass(frozen=True, slots=True)
class ProjectHistoryRecord:
    """Immutable identity and ancestry reference for one persisted project snapshot."""

    project_id: str
    revision_id: str
    parent_revision_ids: tuple[str, ...]
    snapshot_sha256: str
    schema: int = PROJECT_HISTORY_SCHEMA

    def __post_init__(self) -> None:
        if not isinstance(self.project_id, str) or not self.project_id.strip():
            raise ValueError("history.project_id must be a non-empty string.")
        if not isinstance(self.revision_id, str) or not self.revision_id.strip():
            raise ValueError("history.revision_id must be a non-empty string.")
        if not isinstance(self.parent_revision_ids, tuple):
            raise TypeError("history.parent_revision_ids must be a tuple.")
        if any(
            not isinstance(item, str) or not item.strip() or item != item.strip()
            for item in self.parent_revision_ids
        ):
            raise ValueError("history parent revision IDs must be canonical non-empty strings.")
        if len(set(self.parent_revision_ids)) != len(self.parent_revision_ids):
            raise ValueError("history cannot repeat a parent revision ID.")
        if self.revision_id in self.parent_revision_ids:
            raise ValueError("history revision cannot be its own parent.")
        if not isinstance(self.snapshot_sha256, str) or len(self.snapshot_sha256) != 64:
            raise ValueError("history.snapshot_sha256 must be a SHA-256 hex digest.")
        try:
            int(self.snapshot_sha256, 16)
        except ValueError as exc:
            raise ValueError("history.snapshot_sha256 must be hexadecimal.") from exc
        if (
            not isinstance(self.schema, int)
            or isinstance(self.schema, bool)
            or self.schema != PROJECT_HISTORY_SCHEMA
        ):
            raise ValueError(f"Unsupported project history schema: {self.schema!r}.")
        object.__setattr__(self, "project_id", self.project_id.strip())
        object.__setattr__(self, "parent_revision_ids", tuple(self.parent_revision_ids))

    @classmethod
    def create(
        cls,
        project_data: Mapping[str, Any],
        parent_revision_ids: tuple[str, ...] = (),
    ) -> "ProjectHistoryRecord":
        """Create content-addressed revision metadata for a canonical project snapshot."""
        if not isinstance(parent_revision_ids, tuple):
            raise TypeError("parent_revision_ids must be a tuple.")
        project = project_data.get("project")
        project_id = project.get("project_id") if isinstance(project, Mapping) else None
        if (
            not isinstance(project_id, str)
            or not project_id.strip()
            or project_id != project_id.strip()
        ):
            raise ValueError("project snapshot must contain canonical project.project_id.")
        digest = project_snapshot_digest(project_data)
        revision_material = json.dumps(
            {
                "schema": PROJECT_HISTORY_SCHEMA,
                "project_id": project_id.strip(),
                "parent_revision_ids": list(parent_revision_ids),
                "snapshot_sha256": digest,
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        revision_id = hashlib.sha256(revision_material).hexdigest()
        return cls(
            project_id=project_id,
            revision_id=revision_id,
            parent_revision_ids=parent_revision_ids,
            snapshot_sha256=digest,
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ProjectHistoryRecord":
        """Parse and validate the canonical history object."""
        if not isinstance(data, Mapping):
            raise TypeError("project history must be an object.")
        required = {
            "schema", "project_id", "revision_id",
            "parent_revision_ids", "snapshot_sha256",
        }
        if set(data) != required:
            raise ValueError(
                "project history fields must be exactly "
                + ", ".join(sorted(required))
                + "."
            )
        parents = data["parent_revision_ids"]
        if not isinstance(parents, list):
            raise TypeError("history.parent_revision_ids must be an array.")
        return cls(
            schema=data["schema"],
            project_id=data["project_id"],
            revision_id=data["revision_id"],
            parent_revision_ids=tuple(parents),
            snapshot_sha256=data["snapshot_sha256"],
        )

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-compatible canonical history representation."""
        return {
            "schema": self.schema,
            "project_id": self.project_id,
            "revision_id": self.revision_id,
            "parent_revision_ids": list(self.parent_revision_ids),
            "snapshot_sha256": self.snapshot_sha256,
        }

    def verify_snapshot(self, project_data: Mapping[str, Any]) -> None:
        """Reject a history record whose identity or digest does not match the snapshot."""
        project = project_data.get("project")
        project_id = project.get("project_id") if isinstance(project, Mapping) else None
        if project_id != self.project_id:
            raise ValueError("Project history project_id does not match project metadata.")
        actual_digest = project_snapshot_digest(project_data)
        if actual_digest != self.snapshot_sha256:
            raise ValueError("Project history snapshot digest does not match project.json content.")
        expected = ProjectHistoryRecord.create(project_data, self.parent_revision_ids)
        if expected.revision_id != self.revision_id:
            raise ValueError("Project history revision_id does not match its content and parent IDs.")


__all__ = [
    "PROJECT_HISTORY_SCHEMA",
    "ProjectHistoryRecord",
    "canonical_project_snapshot_bytes",
    "project_snapshot_digest",
]
