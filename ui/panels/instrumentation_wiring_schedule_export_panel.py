"""User-triggered export of canonical instrumentation wiring schedules."""
from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path
from typing import Any, Mapping

from ui.core.qt import QFileDialog, QGroupBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget


def _validate_export_documents(documents: Mapping[str, str]) -> None:
    if not documents:
        raise ValueError("Application returned no schedule documents.")
    seen: set[str] = set()
    for filename, document in documents.items():
        if (
            not isinstance(filename, str)
            or Path(filename).name != filename
            or any(separator in filename for separator in ("/", chr(92)))
            or filename in {".", ".."}
            or ":" in filename
            or chr(0) in filename
        ):
            raise ValueError(f"Unsafe schedule export filename: {filename!r}")
        normalized_name = filename.casefold()
        if not filename.lower().endswith(".csv") or normalized_name in seen:
            raise ValueError(f"Invalid or duplicate schedule export filename: {filename!r}")
        if not isinstance(document, str) or not document:
            raise ValueError(f"Schedule document {filename!r} is empty or not text.")
        try:
            header = next(csv.reader([document.splitlines()[0]]))
        except (IndexError, csv.Error) as exc:
            raise ValueError(f"Schedule document {filename!r} has no valid CSV header.") from exc
        if header[:2] != ["project_id", "activation_generation"]:
            raise ValueError(f"Schedule document {filename!r} has an invalid project header.")
        seen.add(normalized_name)
    if "schedule_export_report.csv" not in seen:
        raise ValueError("Schedule completeness report is missing.")


def _write_new_documents(documents: Mapping[str, str], destination: Path) -> tuple[str, ...]:
    """Stage all files, then publish without overwriting existing files."""
    _validate_export_documents(documents)
    if not destination.is_dir():
        raise NotADirectoryError(f"Export destination is not a directory: {destination}")
    targets = {name: destination / name for name in documents}
    collisions = sorted(name for name, path in targets.items() if path.exists())
    if collisions:
        raise FileExistsError(
            "Export cancelled; existing files were not overwritten: " + ", ".join(collisions)
        )

    staged: dict[str, Path] = {}
    published: list[Path] = []
    try:
        for filename, document in documents.items():
            handle = tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="", prefix=".gridforge-",
                suffix=".tmp", dir=destination, delete=False,
            )
            temp_path = Path(handle.name)
            staged[filename] = temp_path
            with handle:
                handle.write(document)
                handle.flush()
                os.fsync(handle.fileno())

        # Hard-link publication is atomic and fails rather than replacing a file.
        for filename, temp_path in staged.items():
            target = targets[filename]
            os.link(temp_path, target)
            published.append(target)
    except BaseException:
        # Preserve all-or-none publication even when the operation is interrupted.
        for target in reversed(published):
            try:
                target.unlink()
            except OSError:
                pass
        raise
    finally:
        for temp_path in staged.values():
            try:
                temp_path.unlink()
            except OSError:
                pass
    return tuple(sorted(targets))


class InstrumentationWiringScheduleExportPanel(QGroupBox):
    """Export the active project's canonical schedules as separate CSV files."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Instrumentation Wiring Schedule Export", parent)
        self.setObjectName("InstrumentationWiringScheduleExportPanel")
        self.setAccessibleName("Instrumentation wiring schedule export")
        self.setAccessibleDescription(
            "Export canonical project wiring schedules as separate CSV files with a completeness report. "
            "Existing files are never overwritten."
        )
        self._application: Any | None = None

        layout = QVBoxLayout(self)
        self._status = QLabel(
            "Exports cable/core, terminal-block, CT/PT secondary, interconnection, "
            "point-to-point, instrument-loop and endpoint-reconciliation schedules. "
            "A completeness report records unresolved or incomplete rows. Existing "
            "files are never overwritten.",
            self,
        )
        self._status.setAccessibleName("Instrumentation schedule export status")
        self._status.setAccessibleDescription(
            "Persistent export outcome and recovery guidance. Technical failure details are available in the tooltip."
        )
        self._status.setProperty("statusRole", "instrumentation-export")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)
        self._export_button = QPushButton("Export Engineering Schedules (CSV)", self)
        self._export_button.setObjectName("ExportInstrumentationWiringSchedules")
        self._export_button.setAccessibleName("Export instrumentation engineering schedules")
        self._export_button.setAccessibleDescription(
            "Choose a destination and publish all validated CSV schedules and the completeness report without overwriting existing files."
        )
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._export)
        layout.addWidget(self._export_button)

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(
            getattr(application, "export_instrumentation_wiring_schedules", None)
        ):
            raise TypeError("application must expose export_instrumentation_wiring_schedules().")
        self._application = application
        self._export_button.setEnabled(True)

    def unbind_application(self) -> None:
        """Release the Application reference before project-runtime replacement."""
        self._application = None
        self._export_button.setEnabled(False)

    def _export(self) -> None:
        application = self._application
        if application is None:
            self._status.setText("Application runtime is not configured.")
            return
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Engineering Schedule Export Folder",
            "",
        )
        if not directory:
            return
        try:
            documents = application.export_instrumentation_wiring_schedules()
            if not isinstance(documents, Mapping):
                raise TypeError("Application must return a mapping of CSV filenames to documents.")
            written = _write_new_documents(documents, Path(directory))
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(
                "Schedule export failed. No partial schedule set was retained; check the destination and review diagnostics before retrying."
            )
            self._status.setToolTip(f"{type(exc).__name__}: {exc}")
            return

        self._status.setText(
            f"Exported {len(written)} CSV files to {directory}: " + ", ".join(written)
        )
        self._status.setToolTip(f"Export destination: {directory}\nFiles: " + ", ".join(written))


__all__ = ["InstrumentationWiringScheduleExportPanel"]
