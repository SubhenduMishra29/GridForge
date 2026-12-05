"""User-triggered export of canonical instrumentation wiring schedules."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ui.core.qt import QFileDialog, QGroupBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget


class InstrumentationWiringScheduleExportPanel(QGroupBox):
    """Export the active project's canonical schedules as separate CSV files."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Instrumentation Wiring Schedule Export", parent)
        self.setObjectName("InstrumentationWiringScheduleExportPanel")
        self._application: Any | None = None

        layout = QVBoxLayout(self)
        self._status = QLabel(
            "Exports cable/core, terminal-block, CT/PT secondary, interconnection, "
            "point-to-point and instrument-loop schedules. Unresolved diagnostics "
            "are retained in the instrument-loop export.",
            self,
        )
        self._status.setWordWrap(True)
        layout.addWidget(self._status)
        self._export_button = QPushButton("Export Engineering Schedules (CSV)", self)
        self._export_button.setObjectName("ExportInstrumentationWiringSchedules")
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
            if not isinstance(documents, dict) or not documents:
                raise RuntimeError("Application returned no schedule documents.")
            destination = Path(directory)
            written: list[str] = []
            for filename, document in sorted(documents.items()):
                if Path(filename).name != filename or not filename.lower().endswith(".csv"):
                    raise ValueError(f"Unsafe schedule export filename: {filename!r}")
                if not isinstance(document, str):
                    raise TypeError(f"Schedule document {filename!r} is not text.")
                (destination / filename).write_text(document, encoding="utf-8", newline="")
                written.append(filename)
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"Schedule export failed: {type(exc).__name__}: {exc}")
            QMessageBox.warning(self, "Engineering Schedule Export", self._status.text())
            return

        self._status.setText(
            f"Exported {len(written)} CSV schedules to {directory}: " + ", ".join(written)
        )
        QMessageBox.information(
            self,
            "Engineering Schedule Export",
            f"Exported {len(written)} CSV files to:\\n{directory}",
        )


__all__ = ["InstrumentationWiringScheduleExportPanel"]
