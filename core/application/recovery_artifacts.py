"""Operator-facing catalog and lifecycle for volatile recovery artifacts.

The shared checksum/schema inspector lives in :mod:`recovery`. This module
adds catalog and explicit maintenance operations without creating a second
artifact-verification contract or replaying snapshots into Core.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import tempfile

from .recovery import RecoveryArtifactInspection, inspect_recovery_artifact


@dataclass(frozen=True, slots=True)
class RecoveryArtifactCatalogEntry:
    """One artifact row suitable for an operator-facing recovery catalog."""

    path: str
    captured_at: str
    modified_at: str
    size_bytes: int
    project_id: str | None
    verification_status: str
    schema: str | None
    failure_type: str
    inspection_error: str | None = None


@dataclass(frozen=True, slots=True)
class RecoveryArtifactMaintenanceResult:
    """Explicit result of an export, discard, or retention preview/action."""

    operation: str
    affected_paths: tuple[str, ...]
    dry_run: bool


class RecoveryArtifactStore:
    """Discover, inspect, export, discard and prune artifacts under one directory.

    Discard requires explicit confirmation. Retention cleanup is a preview by
    default and only removes artifacts that pass the canonical inspector.
    Unreadable evidence is kept visible and is never silently deleted.
    """

    def __init__(
        self,
        directory: str | Path,
        *,
        max_age_days: int = 30,
        max_artifacts: int = 100,
    ) -> None:
        if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 1:
            raise ValueError("max_age_days must be a positive integer.")
        if isinstance(max_artifacts, bool) or not isinstance(max_artifacts, int) or max_artifacts < 1:
            raise ValueError("max_artifacts must be a positive integer.")
        self._directory = Path(directory).expanduser()
        self._max_age_days = max_age_days
        self._max_artifacts = max_artifacts

    @property
    def directory(self) -> Path:
        return self._directory

    def _root(self) -> Path:
        self._directory.mkdir(parents=True, exist_ok=True)
        return self._directory.resolve()

    def _managed_file(self, path: str | Path) -> Path:
        root = self._root()
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            candidate = root / candidate
        if candidate.is_symlink():
            raise ValueError("Recovery artifact operations do not follow symbolic links.")
        resolved = candidate.resolve(strict=True)
        if resolved.parent != root or not resolved.is_file() or resolved.suffix.lower() != ".json":
            raise ValueError("Path is not a managed GridForge recovery artifact.")
        return resolved

    def list_artifacts(self) -> tuple[RecoveryArtifactCatalogEntry, ...]:
        """List regular JSON artifacts, retaining unreadable entries as evidence."""
        root = self._root()
        entries: list[RecoveryArtifactCatalogEntry] = []
        for candidate in root.iterdir():
            if candidate.is_symlink() or not candidate.is_file() or candidate.suffix.lower() != ".json":
                continue
            stat = candidate.stat()
            modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
            try:
                inspected = inspect_recovery_artifact(candidate)
                entries.append(RecoveryArtifactCatalogEntry(
                    path=str(candidate.resolve()),
                    captured_at=inspected.captured_at,
                    modified_at=modified,
                    size_bytes=stat.st_size,
                    project_id=inspected.project_id,
                    verification_status=inspected.verification_status,
                    schema=inspected.schema,
                    failure_type=inspected.failure_type,
                ))
            except (OSError, ValueError) as exc:
                entries.append(RecoveryArtifactCatalogEntry(
                    path=str(candidate.resolve()),
                    captured_at="",
                    modified_at=modified,
                    size_bytes=stat.st_size,
                    project_id=None,
                    verification_status="UNREADABLE",
                    schema=None,
                    failure_type="",
                    inspection_error=f"{type(exc).__name__}: {exc}",
                ))
        entries.sort(key=lambda item: (item.modified_at, item.path), reverse=True)
        return tuple(entries)

    def inspect(self, path: str | Path) -> RecoveryArtifactInspection:
        """Inspect one catalogued artifact; this never applies its snapshot."""
        return inspect_recovery_artifact(self._managed_file(path))

    def export(self, source: str | Path, destination: str | Path) -> Path:
        """Copy an inspected artifact to a new destination without overwriting."""
        managed = self._managed_file(source)
        inspect_recovery_artifact(managed)
        target = Path(destination).expanduser()
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Recovery artifact export destination already exists: {target}")
        parent = target.parent.resolve()
        if not parent.is_dir():
            raise FileNotFoundError(f"Recovery artifact export directory does not exist: {parent}")
        root = self._root()
        if parent == root or root in parent.parents:
            raise ValueError("Recovery artifact exports must be outside the managed recovery directory.")
        data = managed.read_bytes()
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=parent, prefix=".gridforge-export-", suffix=".tmp", delete=False
            ) as stream:
                temporary_path = stream.name
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            # Verify the exact staged bytes, including v2 checksums.
            inspect_recovery_artifact(temporary_path)
            # Exclusive hard-link creation prevents replacing a concurrent target.
            os.link(temporary_path, target)
            os.unlink(temporary_path)
            temporary_path = None
        finally:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except OSError:
                    pass
        return target

    def discard(
        self,
        path: str | Path,
        *,
        confirmed: bool = False,
    ) -> RecoveryArtifactMaintenanceResult:
        """Delete exactly one managed artifact after explicit operator confirmation."""
        if confirmed is not True:
            raise PermissionError("Discard requires confirmed=True after operator review.")
        managed = self._managed_file(path)
        managed.unlink()
        return RecoveryArtifactMaintenanceResult("discard", (str(managed),), False)

    def prune(
        self,
        *,
        now: datetime | None = None,
        dry_run: bool = True,
        expected_paths: tuple[str, ...] | None = None,
    ) -> RecoveryArtifactMaintenanceResult:
        """Preview or execute retention cleanup; unreadable artifacts are preserved."""
        if not isinstance(dry_run, bool):
            raise TypeError("dry_run must be a boolean.")
        reference = now or datetime.now(timezone.utc)
        if reference.tzinfo is None:
            raise ValueError("now must be timezone-aware.")
        root = self._root()
        valid: list[tuple[Path, datetime]] = []
        for candidate in root.iterdir():
            if candidate.is_symlink() or not candidate.is_file() or candidate.suffix.lower() != ".json":
                continue
            try:
                inspect_recovery_artifact(candidate)
            except (OSError, ValueError):
                continue
            modified = datetime.fromtimestamp(candidate.stat().st_mtime, timezone.utc)
            valid.append((candidate, modified))
        valid.sort(key=lambda item: (item[1], item[0].name), reverse=True)
        cutoff = reference.astimezone(timezone.utc) - timedelta(days=self._max_age_days)
        keep = {path for path, modified in valid[:self._max_artifacts] if modified >= cutoff}
        eligible = tuple(path for path, _ in valid if path not in keep)
        if expected_paths is not None:
            if not isinstance(expected_paths, tuple) or any(not isinstance(item, str) for item in expected_paths):
                raise TypeError("expected_paths must be a tuple of absolute artifact paths or None.")
            expected = tuple(str(Path(item).resolve()) for item in expected_paths)
            actual = tuple(str(path.resolve()) for path in eligible)
            if expected != actual:
                raise RuntimeError("Recovery artifact retention set changed after preview; no files were deleted.")
        if not dry_run:
            for path in eligible:
                path.unlink(missing_ok=True)
        return RecoveryArtifactMaintenanceResult(
            "retention_prune",
            tuple(str(path.resolve()) for path in eligible),
            dry_run,
        )


__all__ = [
    "RecoveryArtifactCatalogEntry",
    "RecoveryArtifactMaintenanceResult",
    "RecoveryArtifactStore",
]
