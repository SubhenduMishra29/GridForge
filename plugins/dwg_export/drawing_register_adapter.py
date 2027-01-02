"""Bridge verified DWG publication to the Application-owned Drawing Register.

The plugin supplies immutable export evidence; this adapter submits one
reversible Application command. It never writes project persistence or Core.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
from pathlib import Path
from typing import Any

from core.cad.drawing_register import DrawingRegister, DrawingRegisterEntry
from core.application.commands.drawing_register_commands import SetDrawingRegisterCommand

from .drawing_plan import DrawingDocumentMetadata
from .service import ExportResult


_SOURCE_DRAWING_TYPES = {
    "sld_export_snapshot": "sld",
    "control_program_read_model": "control",
}


class ApplicationDrawingRegisterAdapter:
    """Idempotent commit/compensation callbacks for :class:`DWGExportWorkflow`.

    Construct immediately before starting an export, while its source project
    is active. Keep the same adapter for both callbacks and in-process recovery.
    For restart recovery, construct a new adapter after reopening the same
    project. Commit replay is fenced by source revision; compensation is fenced
    by active project identity and exact immutable record equality.
    """

    def __init__(
        self,
        application: object,
        *,
        document_metadata: DrawingDocumentMetadata | Mapping[str, DrawingDocumentMetadata] | None = None,
    ) -> None:
        if application is None or not callable(getattr(application, "execute", None)):
            raise TypeError("application must expose execute().")
        if not hasattr(application, "revision"):
            raise TypeError("application must expose its revision.")
        lifecycle = getattr(application, "project_lifecycle", None)
        if lifecycle is None or not hasattr(lifecycle, "context") or not hasattr(lifecycle, "activation_generation"):
            raise TypeError("application must expose project_lifecycle context and activation_generation.")
        service = getattr(application, "drawing_register_service", None)
        if service is None or not isinstance(getattr(service, "register", None), DrawingRegister):
            raise TypeError("application must expose the canonical drawing_register_service.")
        if document_metadata is None:
            metadata: DrawingDocumentMetadata | Mapping[str, DrawingDocumentMetadata] | None = None
        elif isinstance(document_metadata, DrawingDocumentMetadata):
            metadata = document_metadata
        elif isinstance(document_metadata, Mapping):
            copied = dict(document_metadata)
            if not copied or any(key not in {"sld", "control"} for key in copied):
                raise ValueError("document_metadata mapping keys must be 'sld' and/or 'control'.")
            if any(not isinstance(value, DrawingDocumentMetadata) for value in copied.values()):
                raise TypeError("each document_metadata mapping value must be DrawingDocumentMetadata.")
            metadata = copied
        else:
            raise TypeError("document_metadata must be DrawingDocumentMetadata, a drawing-type mapping, or None.")

        context = lifecycle.context
        if context is None:
            raise RuntimeError("A project must be active before binding DWG export acceptance.")
        self._application = application
        self._lifecycle = lifecycle
        self._project_id = context.project_id
        self._activation_generation = lifecycle.activation_generation
        self._metadata = metadata

    def callbacks(self) -> tuple[Any, Any]:
        """Return (commit, compensation) callbacks for DWGExportWorkflow.execute."""
        return self.commit, self.compensate

    def commit(self, results: tuple[ExportResult, ...]) -> DrawingRegister:
        """Record verified, published DWG artifacts in one Application command.

        Replaying the callback for the same export identity is a no-op when
        the exact records already exist; conflicting reuse of an identity fails.
        """
        entries = self._entries(results)
        service = self._service()
        current = service.register
        replacement = current
        for entry in entries:
            existing = next((item for item in replacement.entries if item.record_id == entry.record_id), None)
            if existing is not None:
                if existing != entry:
                    raise RuntimeError(
                        f"Drawing Register identity {entry.record_id!r} already exists with different provenance."
                    )
                continue
            replacement = replacement.with_entry(entry)
        if replacement == current:
            return current
        self._assert_source_current(entries)
        outcome = self._application.execute(SetDrawingRegisterCommand(
            expected_register=current, replacement_register=replacement,
        ))
        if not getattr(outcome, "success", False):
            raise RuntimeError("Application rejected the Drawing Register export-acceptance command.")
        return service.register

    def compensate(self, results: tuple[ExportResult, ...]) -> DrawingRegister:
        """Remove only exact records created by this export, through Application.execute."""
        entries = self._entries(results)
        self._assert_active_project()
        service = self._service()
        current = service.register
        replacement = current
        for entry in entries:
            existing = next((item for item in replacement.entries if item.record_id == entry.record_id), None)
            if existing is None:
                continue
            if existing != entry:
                raise RuntimeError(
                    f"Refusing to compensate changed Drawing Register record {entry.record_id!r}."
                )
            replacement = replacement.without_entry(entry.record_id)
        if replacement == current:
            return current
        outcome = self._application.execute(SetDrawingRegisterCommand(
            expected_register=current, replacement_register=replacement,
        ))
        if not getattr(outcome, "success", False):
            raise RuntimeError("Application rejected the Drawing Register export-compensation command.")
        return service.register

    def _entries(self, results: tuple[ExportResult, ...]) -> tuple[DrawingRegisterEntry, ...]:
        if not isinstance(results, tuple) or not results:
            raise TypeError("published export results must be a non-empty tuple.")
        entries: list[DrawingRegisterEntry] = []
        seen: set[str] = set()
        export_identity: tuple[str, str, str] | None = None
        for result in results:
            if not isinstance(result, ExportResult):
                raise TypeError("published results must contain ExportResult values.")
            drawing_type = _SOURCE_DRAWING_TYPES.get(result.source_kind)
            if drawing_type is None:
                raise ValueError(f"Unsupported drawing source kind for register acceptance: {result.source_kind!r}.")
            if result.format.lower().lstrip(".") != "dwg":
                raise ValueError("Only verified DWG artifacts can be accepted into the Drawing Register.")
            if not isinstance(result.export_id, str) or not result.export_id.strip():
                raise ValueError("ExportResult must carry the originating DrawingPlan export_id.")
            if result.project_id != self._project_id or not isinstance(result.source_revision, str):
                raise RuntimeError("Export result project/revision provenance is incomplete or belongs to another project.")
            identity = (result.export_id, result.project_id, result.source_revision)
            if export_identity is None:
                export_identity = identity
            elif identity != export_identity:
                raise RuntimeError("A single Drawing Register acceptance must share export, project and source revision.")
            if drawing_type in seen:
                raise ValueError("An export may contain only one artifact per drawing type.")
            seen.add(drawing_type)
            configured_metadata = (
                self._metadata.get(drawing_type)
                if isinstance(self._metadata, Mapping)
                else self._metadata
            )
            embedded_metadata = result.document_metadata
            if embedded_metadata is not None and not isinstance(embedded_metadata, DrawingDocumentMetadata):
                raise TypeError("ExportResult.document_metadata must be DrawingDocumentMetadata or None.")
            if (
                embedded_metadata is not None and configured_metadata is not None
                and embedded_metadata != configured_metadata
            ):
                raise RuntimeError("Recovery metadata differs from the immutable metadata captured by the export.")
            metadata = embedded_metadata or configured_metadata
            if metadata is None:
                raise ValueError(f"Missing captured DrawingDocumentMetadata for {drawing_type!r}.")
            if metadata.project_id != result.project_id:
                raise RuntimeError("Drawing title-block project identity does not match export provenance.")
            # Exporting a file is not an approval action. Approval and As-Built
            # states require their own governed workflow and cannot be asserted here.
            if metadata.status not in {"Preliminary", "For Review"}:
                raise ValueError("DWG export acceptance cannot assign Approved or As Built status.")
            if drawing_type == "sld":
                if not result.source_document_id or result.source_id != result.source_document_id:
                    raise ValueError("SLD register acceptance requires matching source document provenance.")
            elif not result.source_id or result.source_document_id is not None:
                raise ValueError("Control register acceptance requires a Control program identity only.")
            destination = Path(result.destination)
            if destination.suffix.lower() != ".dwg" or destination.is_symlink() or not destination.is_file():
                raise RuntimeError("Only an existing, regular, non-symlink .dwg artifact can be registered.")
            before = destination.stat()
            if before.st_size <= 0:
                raise RuntimeError("Empty DWG artifacts cannot be registered.")
            digest = hashlib.sha256()
            with destination.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            after = destination.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise RuntimeError("Published DWG changed while its integrity digest was captured.")
            artifact_sha256 = digest.hexdigest()
            if result.artifact_size is not None and result.artifact_size != after.st_size:
                raise RuntimeError("Published DWG size does not match staged export evidence.")
            if result.artifact_sha256 is not None and result.artifact_sha256 != artifact_sha256:
                raise RuntimeError("Published DWG digest does not match staged export evidence.")
            entries.append(DrawingRegisterEntry(
                record_id=f"{result.export_id}:{drawing_type}",
                project_id=result.project_id,
                drawing_type=drawing_type,
                drawing_number=metadata.drawing_number,
                title=metadata.title,
                discipline=metadata.discipline,
                revision=metadata.revision,
                status=metadata.status,
                sheet_size=metadata.sheet_size,
                scale=metadata.scale,
                export_id=result.export_id,
                source_revision=result.source_revision,
                output_location=str(destination.resolve()),
                format="dwg",
                entity_count=result.entity_count,
                backend_id=result.backend_id,
                artifact_size=after.st_size,
                artifact_sha256=artifact_sha256,
                source_kind=result.source_kind,
                source_id=result.source_id,
                source_document_id=result.source_document_id,
            ))
        if len({entry.drawing_type for entry in entries}) != len(entries):
            raise ValueError("An export may contain only one artifact per drawing type.")
        return tuple(entries)

    def _service(self) -> Any:
        self._assert_active_project()
        service = getattr(self._application, "drawing_register_service", None)
        if service is None:
            raise RuntimeError("Canonical Drawing Register Application service is unavailable.")
        return service

    def _assert_active_project(self) -> None:
        if (
            getattr(self._application, "project_lifecycle", None) is not self._lifecycle
            or self._lifecycle.context is None
            or self._lifecycle.context.project_id != self._project_id
            or self._lifecycle.activation_generation != self._activation_generation
        ):
            raise RuntimeError("Stale DWG export callback rejected after project activation changed.")

    def _assert_source_current(self, entries: tuple[DrawingRegisterEntry, ...]) -> None:
        self._assert_active_project()
        if any(str(self._application.revision) != entry.source_revision for entry in entries):
            raise RuntimeError("Application revision changed after drawing capture; export acceptance is stale.")
