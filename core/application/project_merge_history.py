"""Revision-DAG ancestry resolution for detached project merge previews.

The graph is supplied by a persistence/revision adapter. It must contain the
complete ancestry needed for the two selected heads; this module never guesses
a merge base from timestamps or revision counters.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Mapping

from .project_merge import ProjectMergeComparison, ProjectMergePreview


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, tuple):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class ProjectMergeRevisionNode:
    """One immutable project snapshot and its explicit parent revision IDs."""

    revision_id: str
    parent_revision_ids: tuple[str, ...]
    payload: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not isinstance(self.revision_id, str) or not self.revision_id.strip():
            raise ValueError("revision_id must be a non-empty string.")
        if not isinstance(self.parent_revision_ids, tuple):
            raise TypeError("parent_revision_ids must be a tuple.")
        if any(not isinstance(item, str) or not item.strip() for item in self.parent_revision_ids):
            raise ValueError("Parent revision IDs must be non-empty strings.")
        if len(set(self.parent_revision_ids)) != len(self.parent_revision_ids):
            raise ValueError("A revision cannot repeat a parent revision ID.")
        if self.revision_id in self.parent_revision_ids:
            raise ValueError("A revision cannot be its own parent.")
        if not isinstance(self.payload, Mapping):
            raise TypeError("Revision payload must be a project mapping.")
        object.__setattr__(self, "parent_revision_ids", tuple(self.parent_revision_ids))
        object.__setattr__(self, "payload", _freeze(self.payload))


@dataclass(frozen=True, slots=True)
class ProjectMergeHeadPreview:
    """Three-way comparison plus the exact revision IDs used to derive it."""

    merge_base_revision_id: str
    baseline_revision_id: str
    incoming_revision_id: str
    comparison: ProjectMergePreview


class ProjectMergeRevisionGraph:
    """Resolve a unique best common ancestor in a complete revision DAG."""

    @classmethod
    def from_archive(cls, archive: Any) -> "ProjectMergeRevisionGraph":
        """Build the merge graph from the complete persistence-owned snapshot archive."""
        from core.persistence.project_history import ProjectHistoryArchive

        if not isinstance(archive, ProjectHistoryArchive):
            raise TypeError("archive must be a ProjectHistoryArchive.")
        nodes = tuple(
            ProjectMergeRevisionNode(
                revision_id=item.record.revision_id,
                parent_revision_ids=item.record.parent_revision_ids,
                payload=item.snapshot,
            )
            for item in archive.revisions
        )
        return cls(nodes)

    def __init__(self, nodes: tuple[ProjectMergeRevisionNode, ...]) -> None:
        if not isinstance(nodes, tuple) or not nodes:
            raise ValueError("Revision graph must contain at least one node.")
        if any(not isinstance(node, ProjectMergeRevisionNode) for node in nodes):
            raise TypeError("Revision graph entries must be ProjectMergeRevisionNode values.")
        indexed: dict[str, ProjectMergeRevisionNode] = {}
        for node in nodes:
            if node.revision_id in indexed:
                raise ValueError(f"Duplicate revision ID {node.revision_id!r}.")
            indexed[node.revision_id] = node
        for node in nodes:
            for parent_id in node.parent_revision_ids:
                if parent_id not in indexed:
                    raise ValueError(
                        f"Revision {node.revision_id!r} references missing parent {parent_id!r}; "
                        "the supplied ancestry graph is incomplete."
                    )
        self._nodes = MappingProxyType(indexed)
        self._validate_acyclic()
        project_ids = {
            self._project_id(node.payload, node.revision_id) for node in nodes
        }
        if len(project_ids) != 1:
            raise ValueError("All revisions in a merge graph must belong to one project.")
        self._project_id_value = next(iter(project_ids))

    @staticmethod
    def _project_id(payload: Mapping[str, Any], revision_id: str) -> str:
        project = payload.get("project")
        value = project.get("project_id") if isinstance(project, Mapping) else None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Revision {revision_id!r} has no canonical project.project_id.")
        return value

    def _validate_acyclic(self) -> None:
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(revision_id: str) -> None:
            if revision_id in visiting:
                raise ValueError(f"Revision ancestry contains a cycle at {revision_id!r}.")
            if revision_id in visited:
                return
            visiting.add(revision_id)
            for parent_id in self._nodes[revision_id].parent_revision_ids:
                visit(parent_id)
            visiting.remove(revision_id)
            visited.add(revision_id)

        for revision_id in self._nodes:
            visit(revision_id)

    def _ancestors_including_self(self, revision_id: str) -> set[str]:
        if revision_id not in self._nodes:
            raise KeyError(f"Unknown project revision {revision_id!r}.")
        found: set[str] = set()
        pending = [revision_id]
        while pending:
            current = pending.pop()
            if current in found:
                continue
            found.add(current)
            pending.extend(self._nodes[current].parent_revision_ids)
        return found

    def merge_base(self, baseline_revision_id: str, incoming_revision_id: str) -> str:
        """Return the unique best common ancestor or reject an ambiguous history."""
        baseline_ancestors = self._ancestors_including_self(baseline_revision_id)
        incoming_ancestors = self._ancestors_including_self(incoming_revision_id)
        common = baseline_ancestors & incoming_ancestors
        if not common:
            raise ValueError("Selected project revisions have no common ancestor.")

        best = [
            candidate
            for candidate in common
            if not any(
                candidate != other
                and candidate in self._ancestors_including_self(other)
                for other in common
            )
        ]
        if len(best) != 1:
            raise ValueError(
                "Project history has multiple best common ancestors; "
                "explicit merge-base resolution is required."
            )
        return best[0]

    def compare_heads(
        self,
        baseline_revision_id: str,
        incoming_revision_id: str,
    ) -> ProjectMergeHeadPreview:
        """Compare two heads using their uniquely resolved common-ancestor snapshot."""
        base_id = self.merge_base(baseline_revision_id, incoming_revision_id)
        base = self._nodes[base_id]
        baseline = self._nodes[baseline_revision_id]
        incoming = self._nodes[incoming_revision_id]
        comparison = ProjectMergeComparison.compare(
            base.payload,
            baseline.payload,
            incoming.payload,
        )
        comparison = replace(
            comparison,
            merge_base_revision_id=base_id,
            baseline_revision_id=baseline_revision_id,
            incoming_revision_id=incoming_revision_id,
        )
        return ProjectMergeHeadPreview(
            merge_base_revision_id=base_id,
            baseline_revision_id=baseline_revision_id,
            incoming_revision_id=incoming_revision_id,
            comparison=comparison,
        )


__all__ = [
    "ProjectMergeHeadPreview",
    "ProjectMergeRevisionGraph",
    "ProjectMergeRevisionNode",
]
