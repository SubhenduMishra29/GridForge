"""Application-owned, provenance-preserving Study report envelopes.

A report wraps an already-published Study export. It never reruns a study,
recomputes engineering values, or mutates an archive record.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from .revision import ProjectRevision


class StudyResultReportService:
    """Build canonical report JSON from live or archived Study read models."""

    SCHEMA = "gridforge.study-result-report"
    SCHEMA_VERSION = 1

    @staticmethod
    def _revision_payload(revision: ProjectRevision) -> dict[str, int]:
        return {
            "model_revision": revision.model_revision,
            "topology_revision": revision.topology_revision,
            "presentation_revision": revision.presentation_revision,
            "persisted_revision": revision.persisted_revision,
            "instrumentation_revision": revision.instrumentation_revision,
            "protection_equipment_revision": revision.protection_equipment_revision,
            "protection_configuration_revision": revision.protection_configuration_revision,
        }

    @classmethod
    def build_document(
        cls,
        record: Any,
        *,
        source: str,
        execution_document: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Wrap a canonical Study export after verifying its identity against the read model."""
        normalized_source = str(source).strip().upper()
        if normalized_source not in {"LIVE", "ARCHIVE"}:
            raise ValueError("source must be LIVE or ARCHIVE.")
        if not isinstance(execution_document, Mapping):
            raise TypeError("execution_document must be a mapping.")

        project_id = getattr(record, "project_id", None)
        study_id = getattr(record, "study_id", None)
        activation_generation = getattr(record, "activation_generation", None)
        source_revision = getattr(record, "source_revision", None)
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("Study report requires a canonical project identity.")
        if study_id is None:
            raise ValueError("Study report requires a Study Case identity.")
        if (
            isinstance(activation_generation, bool)
            or not isinstance(activation_generation, int)
            or activation_generation < 1
        ):
            raise ValueError("Study report requires a positive activation generation.")
        if not isinstance(source_revision, ProjectRevision):
            raise ValueError("Study report requires the exact source ProjectRevision.")

        identity = (
            execution_document.get("execution")
            if normalized_source == "LIVE"
            else execution_document.get("provenance")
        )
        if not isinstance(identity, Mapping):
            raise ValueError("Study export is missing its execution provenance.")
        identity_fields = {
            "study_id": str(study_id),
            "project_id": project_id,
            "activation_generation": activation_generation,
        }
        for name, expected in identity_fields.items():
            actual = identity.get(name)
            if str(actual) != str(expected):
                raise ValueError(
                    f"Study report source identity mismatch for {name}: "
                    "read model and export do not describe the same execution."
                )

        archive_record_id = getattr(record, "record_id", None) if normalized_source == "ARCHIVE" else None
        if normalized_source == "ARCHIVE":
            if archive_record_id is None:
                raise ValueError("Archived Study report requires an archive record identity.")
            if str(identity.get("record_id")) != str(archive_record_id):
                raise ValueError("Archive report identity does not match the selected archive record.")
            archive_integrity = {
                "status": str(getattr(record, "integrity_status", "unverified")),
                "message": str(getattr(record, "integrity_message", "")),
            }
            freshness = "ARCHIVED"
        else:
            if archive_record_id is not None:
                raise ValueError("Live Study report cannot carry an archive record identity.")
            archive_integrity = {
                "status": "not_applicable",
                "message": "Live Study execution; archive integrity is not applicable.",
            }
            freshness = "CURRENT" if bool(getattr(record, "current", False)) else "STALE"

        eligibility_reasons = tuple(getattr(record, "eligibility_reasons", ()) or ())
        evidence_eligible = bool(getattr(record, "evidence_eligible", False))
        if evidence_eligible and eligibility_reasons:
            raise ValueError("Evidence-eligible Study report cannot carry refusal reasons.")

        source_identity = (
            f"study-{normalized_source.lower()}:{project_id}:{activation_generation}:"
            f"{archive_record_id if archive_record_id is not None else study_id}:"
            f"{source_revision.model_revision}:{source_revision.topology_revision}:"
            f"{source_revision.presentation_revision}:{source_revision.persisted_revision}"
        )
        return {
            "schema": cls.SCHEMA,
            "schema_version": cls.SCHEMA_VERSION,
            "source": normalized_source,
            "source_identity": source_identity,
            "project": {
                "project_id": project_id,
                "activation_generation": activation_generation,
            },
            "study": {
                "study_id": str(study_id),
                "study_type": str(getattr(record, "study_type", "")),
                "status": str(getattr(record, "status", "")),
                "message": str(getattr(record, "message", "")),
                "case_revision": getattr(record, "case_revision", None),
                "case_fingerprint": getattr(record, "case_fingerprint", None),
                "draft_document_id": getattr(record, "draft_document_id", None),
                "draft_snapshot_id": getattr(record, "draft_snapshot_id", None),
                "draft_revision": getattr(record, "draft_revision", None),
            },
            "provenance": {
                "source_revision": cls._revision_payload(source_revision),
                "freshness": freshness,
                "evidence_eligible": evidence_eligible,
                "eligibility_reasons": list(eligibility_reasons),
                "archive_record_id": None if archive_record_id is None else str(archive_record_id),
                "saved_at": getattr(record, "saved_at", None),
                "archive_integrity": archive_integrity,
            },
            # Preserve the existing typed, lossless export as the authoritative
            # result payload; the report layer does not reinterpret engineering data.
            "execution_document": dict(execution_document),
        }

    @classmethod
    def build_json(
        cls,
        record: Any,
        *,
        source: str,
        execution_document: Mapping[str, Any],
    ) -> str:
        document = cls.build_document(
            record,
            source=source,
            execution_document=execution_document,
        )
        try:
            return json.dumps(
                document,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Study report is not canonical JSON: {exc}") from exc


__all__ = ["StudyResultReportService"]
