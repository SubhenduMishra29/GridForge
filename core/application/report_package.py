"""Deterministic, provenance-checked cross-discipline report packages.

The package builder consumes immutable Application report documents. It never
executes engineering workflows or recalculates discipline results.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import math
from types import MappingProxyType
from typing import Any

from .revision import ProjectRevision


_PACKAGE_SCHEMA = "gridforge.engineering-report-package"
_PACKAGE_SCHEMA_VERSION = 2
_REQUIRED_DISCIPLINES = ("sld", "control", "protection", "studies")
_ENGINEERING_REVISION_FIELDS = (
    "model_revision",
    "topology_revision",
    "instrumentation_revision",
    "protection_equipment_revision",
    "protection_configuration_revision",
)
_ALL_REVISION_FIELDS = (
    "model_revision",
    "topology_revision",
    "presentation_revision",
    "persisted_revision",
    "instrumentation_revision",
    "protection_equipment_revision",
    "protection_configuration_revision",
)


def _revision_payload(revision: ProjectRevision) -> dict[str, int]:
    return {name: getattr(revision, name) for name in _ALL_REVISION_FIELDS}


def _revision_basis(revision: ProjectRevision) -> dict[str, int]:
    # Presentation and persistence counters are retained per report but do not
    # alter the shared engineering input basis for cross-discipline evidence.
    return {name: getattr(revision, name) for name in _ENGINEERING_REVISION_FIELDS}


def _freeze(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Report package values must not contain non-finite floats.")
        return value
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) or not key for key in value):
            raise ValueError("Report package mapping keys must be non-empty strings.")
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(item) for item in value)
    raise TypeError(
        f"Unsupported report package value type: "
        f"{type(value).__module__}.{type(value).__qualname__}."
    )


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_plain(item) for item in value]
    return value


def _snapshot_document(document: Any) -> tuple[dict[str, Any], ProjectRevision]:
    """Detach and validate one immutable Application report document."""
    to_dict = getattr(document, "to_dict", None)
    if not callable(to_dict):
        raise TypeError("Every package item must expose an Application report to_dict() contract.")
    payload = to_dict()
    if not isinstance(payload, Mapping):
        raise TypeError("Report document to_dict() must return a mapping.")

    discipline = getattr(document, "discipline", None)
    title = getattr(document, "title", None)
    project_id = getattr(document, "project_id", None)
    generation = getattr(document, "activation_generation", None)
    source_identity = getattr(document, "source_identity", None)
    revision = getattr(document, "source_revision", None)

    for name, value in (
        ("discipline", discipline),
        ("title", title),
        ("project_id", project_id),
        ("source_identity", source_identity),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Report document {name} must be a non-empty string.")
    if isinstance(generation, bool) or not isinstance(generation, int) or generation < 1:
        raise ValueError("Report document activation_generation must be a positive integer.")
    if not isinstance(revision, ProjectRevision):
        raise ValueError("Cross-discipline packages require exact ProjectRevision provenance.")

    if payload.get("schema") != "gridforge.engineering-report":
        raise ValueError("Unsupported or missing engineering report schema.")
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported engineering report schema version.")
    expected = {
        "discipline": discipline,
        "title": title,
        "project_id": project_id,
        "activation_generation": generation,
        "source_identity": source_identity,
        "source_revision": _revision_payload(revision),
    }
    for name, value in expected.items():
        if payload.get(name) != value:
            raise ValueError(f"Report document {name} differs from its immutable source metadata.")
    if not isinstance(payload.get("sections"), (tuple, list)) or not payload.get("sections"):
        raise ValueError("Report document must contain at least one section.")

    snapshot = _freeze(dict(payload))
    # Ensure the detached snapshot is canonical-JSON compatible now, not only
    # when a downstream exporter eventually serializes the package.
    json.dumps(_plain(snapshot), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return _plain(snapshot), revision


@dataclass(frozen=True, slots=True)
class EngineeringReportPackageIssue:
    """One stable, user-presentable reason a report package is not ready."""

    code: str
    message: str
    document_identities: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("Package readiness issue code must be non-empty.")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("Package readiness issue message must be non-empty.")
        identities = tuple(self.document_identities)
        if any(not isinstance(value, str) or not value.strip() for value in identities):
            raise ValueError("Package readiness issue document identities must be non-empty strings.")
        object.__setattr__(self, "document_identities", identities)


@dataclass(frozen=True, slots=True)
class EngineeringReportPackageReadiness:
    """Detached compatibility decision for the exact selected report snapshots."""

    status: str
    can_build: bool
    selected_document_count: int
    project_id: str | None
    activation_generation: int | None
    revision_basis: Mapping[str, int] | None
    included_disciplines: tuple[str, ...]
    missing_disciplines: tuple[str, ...]
    issues: tuple[EngineeringReportPackageIssue, ...]

    def __post_init__(self) -> None:
        if self.status not in {"ready", "incomplete", "incompatible", "unavailable"}:
            raise ValueError("Unsupported report package readiness status.")
        if not isinstance(self.can_build, bool):
            raise TypeError("can_build must be bool.")
        if isinstance(self.selected_document_count, bool) or not isinstance(self.selected_document_count, int) or self.selected_document_count < 0:
            raise ValueError("selected_document_count must be a non-negative integer.")
        if self.can_build != (self.status == "ready"):
            raise ValueError("Only ready report packages may be buildable.")
        if self.can_build and self.issues:
            raise ValueError("A buildable report package cannot contain readiness issues.")
        if self.project_id is not None and (not isinstance(self.project_id, str) or not self.project_id.strip()):
            raise ValueError("project_id must be a non-empty string or None.")
        if self.activation_generation is not None and (
            isinstance(self.activation_generation, bool)
            or not isinstance(self.activation_generation, int)
            or self.activation_generation < 1
        ):
            raise ValueError("activation_generation must be positive or None.")
        if self.revision_basis is not None:
            object.__setattr__(self, "revision_basis", _freeze(self.revision_basis))
        object.__setattr__(self, "included_disciplines", tuple(self.included_disciplines))
        object.__setattr__(self, "missing_disciplines", tuple(self.missing_disciplines))
        issues = tuple(self.issues)
        if any(not isinstance(item, EngineeringReportPackageIssue) for item in issues):
            raise TypeError("issues must contain EngineeringReportPackageIssue values.")
        object.__setattr__(self, "issues", issues)


def inspect_engineering_report_package_readiness(
    documents: tuple[Any, ...] | list[Any],
) -> EngineeringReportPackageReadiness:
    """Explain package coverage and revision compatibility without assembling a package."""
    issues: list[EngineeringReportPackageIssue] = []
    if not isinstance(documents, (tuple, list)):
        documents = ()
        issues.append(EngineeringReportPackageIssue(
            "INVALID_SELECTION",
            "Select report documents from the Engineering Reports catalogue.",
        ))
    selected = tuple(documents)
    if len(selected) < 2:
        issues.append(EngineeringReportPackageIssue(
            "INSUFFICIENT_REPORTS",
            "Select at least two discipline reports; a complete package requires all four disciplines.",
        ))

    snapshots: list[dict[str, Any]] = []
    revisions: list[ProjectRevision] = []
    for index, document in enumerate(selected):
        try:
            snapshot, revision = _snapshot_document(document)
        except (AttributeError, TypeError, ValueError, RuntimeError) as exc:
            issues.append(EngineeringReportPackageIssue(
                "INVALID_REPORT_DOCUMENT",
                f"Selected report {index + 1} is not a complete immutable package source: {exc}",
            ))
            continue
        snapshots.append(snapshot)
        revisions.append(revision)

    project_ids = {item["project_id"] for item in snapshots}
    generations = {item["activation_generation"] for item in snapshots}
    if len(project_ids) > 1:
        issues.append(EngineeringReportPackageIssue(
            "PROJECT_MISMATCH",
            "Selected reports belong to different projects; select reports from one project.",
        ))
    if len(generations) > 1:
        issues.append(EngineeringReportPackageIssue(
            "ACTIVATION_MISMATCH",
            "Selected reports come from different project activations; do not combine their evidence.",
        ))

    source_identities = [item["source_identity"] for item in snapshots]
    duplicate_sources = tuple(sorted({
        identity for identity in source_identities
        if source_identities.count(identity) > 1
    }))
    if duplicate_sources:
        issues.append(EngineeringReportPackageIssue(
            "DUPLICATE_SOURCE_IDENTITY",
            "The selection contains duplicate report source identities.",
            duplicate_sources,
        ))

    included = tuple(sorted({item["discipline"] for item in snapshots}))
    unknown = tuple(item for item in included if item not in _REQUIRED_DISCIPLINES)
    if unknown:
        issues.append(EngineeringReportPackageIssue(
            "UNSUPPORTED_DISCIPLINE",
            "Selected reports contain unsupported disciplines: " + ", ".join(unknown) + ".",
        ))
    missing = tuple(item for item in _REQUIRED_DISCIPLINES if item not in included)
    if missing:
        issues.append(EngineeringReportPackageIssue(
            "MISSING_DISCIPLINES",
            "The complete package is missing discipline reports: " + ", ".join(missing) + ".",
        ))

    revision_bases = tuple(_revision_basis(item) for item in revisions)
    distinct_bases = {
        tuple(sorted(basis.items()))
        for basis in revision_bases
    }
    if len(distinct_bases) > 1:
        issues.append(EngineeringReportPackageIssue(
            "ENGINEERING_REVISION_MISMATCH",
            "Selected reports have different model, topology, instrumentation or Protection engineering revisions.",
        ))
    common_basis = revision_bases[0] if revision_bases and len(distinct_bases) == 1 else None

    blocking_codes = {
        "INVALID_SELECTION", "INVALID_REPORT_DOCUMENT", "PROJECT_MISMATCH",
        "ACTIVATION_MISMATCH", "DUPLICATE_SOURCE_IDENTITY",
        "UNSUPPORTED_DISCIPLINE", "ENGINEERING_REVISION_MISMATCH",
    }
    status = (
        "ready" if not issues else
        "incompatible" if any(item.code in blocking_codes for item in issues) else
        "incomplete"
    )
    return EngineeringReportPackageReadiness(
        status=status,
        can_build=status == "ready",
        selected_document_count=len(selected),
        project_id=next(iter(project_ids)) if len(project_ids) == 1 else None,
        activation_generation=next(iter(generations)) if len(generations) == 1 else None,
        revision_basis=common_basis,
        included_disciplines=included,
        missing_disciplines=missing,
        issues=tuple(issues),
    )


@dataclass(frozen=True, slots=True)
class EngineeringReportPackage:
    """Immutable, deterministic package of compatible discipline reports."""

    package_id: str
    title: str
    project_id: str
    activation_generation: int
    revision_basis: Mapping[str, int]
    disciplines: tuple[str, ...]
    missing_disciplines: tuple[str, ...]
    documents: tuple[Mapping[str, Any], ...]
    lineage: Mapping[str, Any]
    status: str
    schema: str = _PACKAGE_SCHEMA
    schema_version: int = _PACKAGE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for name in ("package_id", "title", "project_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        if self.status not in {"complete", "partial"}:
            raise ValueError("status must be 'complete' or 'partial'.")
        if self.schema != _PACKAGE_SCHEMA or self.schema_version != _PACKAGE_SCHEMA_VERSION:
            raise ValueError("Unsupported report package schema.")
        object.__setattr__(self, "revision_basis", _freeze(self.revision_basis))
        object.__setattr__(self, "disciplines", tuple(self.disciplines))
        object.__setattr__(self, "missing_disciplines", tuple(self.missing_disciplines))
        object.__setattr__(self, "documents", tuple(_freeze(item) for item in self.documents))
        if not isinstance(self.lineage, Mapping):
            raise TypeError("lineage must be a mapping.")
        object.__setattr__(self, "lineage", _freeze(self.lineage))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "schema_version": self.schema_version,
            "package_id": self.package_id,
            "title": self.title,
            "status": self.status,
            "project_id": self.project_id,
            "activation_generation": self.activation_generation,
            "revision_basis": _plain(self.revision_basis),
            "coverage": {
                "required_disciplines": list(_REQUIRED_DISCIPLINES),
                "included_disciplines": list(self.disciplines),
                "missing_disciplines": list(self.missing_disciplines),
                "status": self.status,
            },
            "compatibility": {
                "status": "compatible",
                "revision_basis": _plain(self.revision_basis),
                "presentation_and_persistence_revisions": "preserved per source document; excluded from shared engineering-basis equality",
            },
            "document_count": len(self.documents),
            "documents": [_plain(item) for item in self.documents],
            "lineage": _plain(self.lineage),
        }

    def to_json(self) -> str:
        """Return stable canonical JSON for repeatable package export."""
        try:
            return json.dumps(
                self.to_dict(),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Engineering report package is not canonical JSON: {exc}") from exc

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EngineeringReportPackage":
        """Restore a package only when its canonical contents and lineage recompute exactly."""
        if not isinstance(data, Mapping):
            raise TypeError("Engineering report package payload must be a mapping.")
        expected_fields = {
            "schema", "schema_version", "package_id", "title", "status",
            "project_id", "activation_generation", "revision_basis",
            "coverage", "compatibility", "document_count", "documents", "lineage",
        }
        if set(data) != expected_fields:
            raise ValueError("Engineering report package fields are not canonical.")
        if data.get("status") not in {"complete", "partial"}:
            raise ValueError("Engineering report package status must be complete or partial.")
        raw_documents = data.get("documents")
        if not isinstance(raw_documents, (list, tuple)):
            raise TypeError("Engineering report package documents must be an array.")
        from .report_document import EngineeringReportDocument

        documents = tuple(
            EngineeringReportDocument.from_dict(item)
            for item in raw_documents
        )
        rebuilt = EngineeringReportPackageBuilder.build(
            documents,
            title=data.get("title"),
            allow_partial=data.get("status") == "partial",
        )
        if rebuilt.to_dict() != dict(data):
            raise ValueError(
                "Engineering report package integrity mismatch: coverage, compatibility, "
                "document count, lineage, identity or canonical digest differs."
            )
        return rebuilt

    @classmethod
    def from_json(cls, payload: str) -> "EngineeringReportPackage":
        """Parse canonical package JSON while rejecting duplicate members and non-finite numbers."""
        if not isinstance(payload, str) or not payload.strip():
            raise ValueError("Engineering report package JSON must be non-empty text.")

        def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError(f"Duplicate engineering report package member {key!r}.")
                result[key] = value
            return result

        def reject_constant(value: str) -> Any:
            raise ValueError(f"Non-finite JSON numeric constant {value!r} is not permitted.")

        try:
            data = json.loads(
                payload,
                object_pairs_hook=reject_duplicates,
                parse_constant=reject_constant,
            )
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError(f"Engineering report package JSON is invalid: {exc}") from exc
        return cls.from_dict(data)


class EngineeringReportPackageBuilder:
    """Assemble a reproducible package from already-built discipline reports."""

    @classmethod
    def build(
        cls,
        documents: tuple[Any, ...] | list[Any],
        *,
        title: str = "Engineering Evidence Package",
        allow_partial: bool = False,
    ) -> EngineeringReportPackage:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Package title must be a non-empty string.")
        if not isinstance(allow_partial, bool):
            raise TypeError("allow_partial must be a boolean.")
        if not isinstance(documents, (tuple, list)) or len(documents) < 2:
            raise ValueError("A cross-discipline package requires at least two report documents.")

        snapshots_and_revisions = tuple(_snapshot_document(item) for item in documents)
        snapshots = [item[0] for item in snapshots_and_revisions]
        revisions = [item[1] for item in snapshots_and_revisions]

        project_ids = {item["project_id"] for item in snapshots}
        generations = {item["activation_generation"] for item in snapshots}
        if len(project_ids) != 1:
            raise ValueError("Report package cannot combine different project identities.")
        if len(generations) != 1:
            raise ValueError("Report package cannot combine different activation generations.")

        source_identities = [item["source_identity"] for item in snapshots]
        if len(set(source_identities)) != len(source_identities):
            raise ValueError("Report package contains duplicate source identities.")

        bases = [_revision_basis(item) for item in revisions]
        canonical_basis = bases[0]
        if any(item != canonical_basis for item in bases[1:]):
            raise ValueError(
                "Report package source revisions are incompatible: model, topology, "
                "instrumentation or protection revisions differ."
            )

        included = tuple(sorted({item["discipline"] for item in snapshots}))
        unknown = tuple(item for item in included if item not in _REQUIRED_DISCIPLINES)
        if unknown:
            raise ValueError(f"Unsupported report disciplines: {', '.join(unknown)}.")
        missing = tuple(item for item in _REQUIRED_DISCIPLINES if item not in included)
        if missing and not allow_partial:
            raise ValueError(
                "Complete engineering package is missing discipline reports: "
                + ", ".join(missing)
                + ". Set allow_partial=True only when a clearly marked partial package is intended."
            )

        ordered = tuple(sorted(snapshots, key=lambda item: (item["discipline"], item["source_identity"])))
        source_documents: list[dict[str, Any]] = []
        study_archive_records: list[dict[str, Any]] = []
        study_execution_records: list[dict[str, Any]] = []
        for item in ordered:
            canonical_document = json.dumps(
                item, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            )
            source_documents.append({
                "discipline": item["discipline"],
                "source_identity": item["source_identity"],
                "source_revision": item["source_revision"],
                "document_sha256": hashlib.sha256(canonical_document.encode("utf-8")).hexdigest(),
            })
            if item["discipline"] != "studies":
                continue
            for section in item.get("sections", ()):
                if not isinstance(section, Mapping):
                    continue
                for record in section.get("records", ()):
                    if not isinstance(record, Mapping):
                        continue
                    source = record.get("source")
                    if source not in {"live", "archive"}:
                        continue
                    execution_id = record.get("execution_record_id")
                    if source == "archive" and not execution_id:
                        execution_id = record.get("record_id")
                    if not isinstance(execution_id, str) or not execution_id.strip():
                        raise ValueError("Study report lineage requires an exact execution_record_id.")
                    execution = {
                        "source": source,
                        "execution_record_id": execution_id,
                        "study_id": record.get("study_id"),
                        "project_id": record.get("project_id"),
                        "activation_generation": record.get("activation_generation"),
                        "saved_at": record.get("saved_at"),
                        "source_identity": item["source_identity"],
                    }
                    study_execution_records.append(execution)
                    if source == "archive":
                        archive_id = record.get("record_id")
                        saved_at = record.get("saved_at")
                        if not isinstance(archive_id, str) or not archive_id.strip():
                            raise ValueError("Archived Study report lineage requires its exact archive record ID.")
                        if not isinstance(saved_at, str) or not saved_at.strip():
                            raise ValueError("Archived Study report lineage requires the archive saved_at timestamp.")
                        study_archive_records.append({
                            **execution,
                            "archive_record_id": archive_id,
                            "archive_integrity_status": record.get("archive_integrity_status", "unverified"),
                            "archive_integrity_message": record.get("archive_integrity_message", ""),
                            "evidence_eligible": record.get("evidence_eligible", False),
                            "eligibility_reasons": record.get("eligibility_reasons", ()),
                        })
        lineage = {
            "schema": "gridforge.engineering-report-lineage",
            "schema_version": 1,
            "source_documents": source_documents,
            "study_execution_records": sorted(
                study_execution_records,
                key=lambda item: (item["source"], item["execution_record_id"], item["source_identity"]),
            ),
            "study_archive_records": sorted(
                study_archive_records,
                key=lambda item: (item["archive_record_id"], item["source_identity"]),
            ),
        }
        project_id = next(iter(project_ids))
        generation = next(iter(generations))
        identity_material = {
            "project_id": project_id,
            "activation_generation": generation,
            "revision_basis": canonical_basis,
            "documents": ordered,
            "lineage": lineage,
        }
        canonical = json.dumps(
            identity_material,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        package_id = f"engineering-report-package:{project_id}:{generation}:{digest}"
        status = "complete" if not missing else "partial"
        return EngineeringReportPackage(
            package_id=package_id,
            title=title.strip(),
            project_id=project_id,
            activation_generation=generation,
            revision_basis=canonical_basis,
            disciplines=included,
            missing_disciplines=missing,
            documents=ordered,
            lineage=lineage,
            status=status,
        )


def build_engineering_report_package(
    documents: tuple[Any, ...] | list[Any],
    *,
    title: str = "Engineering Evidence Package",
    allow_partial: bool = False,
) -> EngineeringReportPackage:
    """Convenience entry point for deterministic report package assembly."""
    return EngineeringReportPackageBuilder.build(
        documents,
        title=title,
        allow_partial=allow_partial,
    )


__all__ = [
    "EngineeringReportPackage",
    "EngineeringReportPackageIssue",
    "EngineeringReportPackageReadiness",
    "EngineeringReportPackageBuilder",
    "inspect_engineering_report_package_readiness",
    "build_engineering_report_package",
]
