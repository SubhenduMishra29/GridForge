"""Plugin-owned orchestration for backend-neutral drawing export."""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
from typing import Protocol

from .drawing_plan import DrawingDocumentMetadata, DrawingPlan
from .validation import validate_drawing_plan


@dataclass(frozen=True, slots=True)
class ExportResult:
    destination: Path
    format: str
    entity_count: int
    backend_id: str
    project_id: str | None = None
    source_revision: str | None = None
    source_kind: str | None = None
    source_id: str | None = None
    source_document_id: str | None = None
    export_id: str | None = None
    document_metadata: DrawingDocumentMetadata | None = None
    artifact_size: int | None = None
    artifact_sha256: str | None = None


class DrawingExportBackend(Protocol):
    """Backend contract. Implementations must fail rather than drop primitives."""
    backend_id: str
    supported_formats: frozenset[str]

    def export(self, plan: DrawingPlan, destination: Path, *, target_version: str | None = None) -> ExportResult:
        """Serialize a validated plan to a declared supported format."""


class DWGExportService:
    """Validate a plan before delegating; no IngeCAD process is required."""
    def __init__(self, backend: DrawingExportBackend) -> None:
        if backend is None or not callable(getattr(backend, "export", None)):
            raise TypeError("backend must implement export(plan, destination, target_version=...)")
        supported = getattr(backend, "supported_formats", None)
        if not isinstance(supported, (set, frozenset, tuple, list)):
            raise TypeError("backend.supported_formats must declare supported output formats")
        normalized = frozenset(str(item).lower().lstrip(".") for item in supported)
        if not normalized or any(item not in {"dwg", "dxf"} for item in normalized):
            raise ValueError("backend may declare only supported dwg and/or dxf formats")
        self._backend = backend
        self._supported_formats = normalized
        self._backend_id = str(getattr(backend, "backend_id", type(backend).__name__))

    def export(self, plan: DrawingPlan, destination: str | Path, *, format: str = "dwg", target_version: str | None = None) -> ExportResult:
        validate_drawing_plan(plan)
        normalized_format = str(format).lower().lstrip(".")
        if normalized_format not in self._supported_formats:
            raise ValueError(f"Backend does not support {normalized_format!r}; supported: {', '.join(sorted(self._supported_formats))}")
        target = Path(destination)
        if target.suffix.lower() != f".{normalized_format}":
            raise ValueError(f"Destination extension must be .{normalized_format}")
        result = self._backend.export(plan, target, target_version=target_version)
        if not isinstance(result, ExportResult):
            raise TypeError("backend.export() must return ExportResult")
        if result.format.lower().lstrip(".") != normalized_format:
            raise RuntimeError("Backend returned a format different from the requested format")
        if result.destination != target:
            raise RuntimeError("Backend returned a different destination than requested")
        if result.entity_count != len(plan.entities):
            raise RuntimeError("Backend entity count does not match the validated plan")
        if result.backend_id != self._backend_id:
            raise RuntimeError("Backend identity in ExportResult does not match configured backend")
        if result.export_id is not None and result.export_id != plan.export_id:
            raise RuntimeError("Backend export identity does not match the validated DrawingPlan")
        if result.document_metadata is not None and result.document_metadata != plan.document_metadata:
            raise RuntimeError("Backend drawing metadata does not match the validated DrawingPlan")
        if (result.artifact_size is None) != (result.artifact_sha256 is None):
            raise RuntimeError("Backend artifact size and SHA-256 must be supplied together")
        if target.is_symlink() or not target.is_file():
            raise RuntimeError("Backend did not produce a regular, non-symlink export artifact")
        before = target.stat()
        digest = hashlib.sha256()
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        after = target.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise RuntimeError("Export artifact changed while its integrity digest was captured")
        if after.st_size <= 0:
            raise RuntimeError("Backend produced an empty export artifact")
        artifact_sha256 = digest.hexdigest()
        if result.artifact_size is not None and result.artifact_size != after.st_size:
            raise RuntimeError("Backend artifact size does not match the published file")
        if result.artifact_sha256 is not None and result.artifact_sha256 != artifact_sha256:
            raise RuntimeError("Backend artifact SHA-256 does not match the published file")
        expected_provenance = {
            "project_id": plan.project_id,
            "source_revision": plan.source_revision,
            "source_kind": plan.source_kind,
            "source_id": plan.source_id,
            "source_document_id": plan.source_document_id,
        }
        for field_name, expected in expected_provenance.items():
            actual = getattr(result, field_name)
            if actual != expected:
                raise RuntimeError(
                    f"Backend export provenance mismatch for {field_name}: "
                    f"expected {expected!r}, received {actual!r}"
                )
        return replace(
            result, export_id=plan.export_id, document_metadata=plan.document_metadata,
            artifact_size=after.st_size, artifact_sha256=artifact_sha256,
        )
