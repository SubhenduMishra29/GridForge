"""Project-linked metadata dialog for one governed DWG export request.

The dialog gathers intent only. CAD generation, publication, and Drawing
Register acceptance remain owned by the injected plugin workflow and
ApplicationDrawingRegisterAdapter.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from plugins.dwg_export.drawing_plan import DrawingDocumentMetadata
from plugins.dwg_export.service import ExportResult
from ui.core.qt import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
    Qt,
)


@dataclass(frozen=True, slots=True)
class DWGExportRequest:
    """Validated immutable intent for one separately numbered drawing."""

    drawing_types: tuple[str, ...]
    symbol_profile: str
    output_directory: Path
    file_stem: str
    document_metadata: DrawingDocumentMetadata

    def __post_init__(self) -> None:
        drawing_types = tuple(self.drawing_types)
        if len(drawing_types) != 1 or drawing_types[0] not in {"sld", "control"}:
            raise ValueError("Select exactly one drawing type: SLD or Control.")
        if self.symbol_profile not in {"ansi_ieee", "iec_60617"}:
            raise ValueError("Unsupported CAD symbol profile.")
        directory = Path(self.output_directory)
        if not directory.is_dir():
            raise ValueError("The selected output directory must already exist.")
        stem = self.file_stem.strip() if isinstance(self.file_stem, str) else ""
        if not stem or stem in {".", ".."} or any(c in stem for c in '/\\:*?"<>|'):
            raise ValueError("Enter a valid file name prefix without a path or extension.")
        if not isinstance(self.document_metadata, DrawingDocumentMetadata):
            raise TypeError("document_metadata must be DrawingDocumentMetadata.")
        if self.document_metadata.status not in {"Preliminary", "For Review"}:
            raise ValueError("DWG export cannot assign Approved or As Built status.")
        object.__setattr__(self, "drawing_types", drawing_types)
        object.__setattr__(self, "output_directory", directory)
        object.__setattr__(self, "file_stem", stem)


class DWGExportDialog(QDialog):
    """Collect drawing-specific metadata for the active Application project."""

    def __init__(
        self,
        application: object,
        on_export: Callable[[DWGExportRequest], object],
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if application is None:
            raise TypeError("application is required")
        if not callable(on_export):
            raise TypeError("on_export must be callable")
        self._application = application
        self._on_export = on_export
        self._export_results: tuple[ExportResult, ...] = ()
        self.setWindowTitle("New CAD / DWG Export")
        self.setAccessibleName("New CAD and DWG export")
        self.setAccessibleDescription("Prepare one project-scoped SLD or Control DWG drawing. Publication is not an approval action; issue status is limited to Preliminary or For Review.")
        self.setMinimumWidth(620)

        lifecycle = getattr(application, "project_lifecycle", None)
        context = getattr(lifecycle, "context", None)
        project_id = getattr(context, "project_id", None)
        project_name = getattr(context, "name", None)
        if not isinstance(project_id, str) or not project_id.strip():
            project_id = ""
        if not isinstance(project_name, str) or not project_name.strip():
            project_name = "Active project"

        self._project = QLineEdit(project_name, self)
        self._project.setReadOnly(True)
        self._project_id = QLineEdit(project_id, self)
        self._project_id.setReadOnly(True)
        self._drawing_type = QComboBox(self)
        self._drawing_type.addItem("Single-line diagram (SLD)", "sld")
        self._drawing_type.addItem("Control schematic", "control")
        self._number = QLineEdit(self)
        self._number.setPlaceholderText("Required controlled drawing number")
        self._title = QLineEdit(self)
        self._title.setPlaceholderText("Required drawing title")
        self._discipline = QLineEdit("Electrical", self)
        self._revision = QLineEdit("A", self)
        self._status = QComboBox(self)
        self._status.addItem("Preliminary", "Preliminary")
        self._status.addItem("For Review", "For Review")
        self._sheet = QComboBox(self)
        for value in ("A0", "A1", "A2", "A3", "A4"):
            self._sheet.addItem(value, value)
        self._sheet.setCurrentText("A3")
        self._scale = QLineEdit("NTS", self)
        self._profile = QComboBox(self)
        self._profile.addItem("ANSI / IEEE", "ansi_ieee")
        self._profile.addItem("IEC 60617", "iec_60617")
        self._directory = QLineEdit(self)
        self._directory.setPlaceholderText("Choose an existing output folder")
        self._browse = QPushButton("Browse…", self)
        self._stem = QLineEdit("gridforge_export", self)

        form = QFormLayout()
        form.addRow("Project", self._project)
        form.addRow("Project ID", self._project_id)
        form.addRow("Drawing type", self._drawing_type)
        form.addRow("Drawing number", self._number)
        form.addRow("Drawing title", self._title)
        form.addRow("Discipline", self._discipline)
        form.addRow("Revision", self._revision)
        form.addRow("Issue status", self._status)
        form.addRow("Sheet size", self._sheet)
        form.addRow("Scale", self._scale)
        form.addRow("Symbol convention", self._profile)
        folder = QHBoxLayout()
        folder.addWidget(self._directory)
        folder.addWidget(self._browse)
        form.addRow("Output folder", folder)
        form.addRow("File name prefix", self._stem)

        self._status_label = QLabel(
            "Export publication is not an approval action. Only Preliminary and For Review are available.",
            self,
        )
        self._status_label.setObjectName("DWGExportStatus")
        self._status_label.setAccessibleName("DWG export status")
        self._status_label.setAccessibleDescription("Reports validation, publication success or recoverable export failure. Technical details are available in the status details.")
        self._status_label.setProperty("role", "status")
        self._status_label.setWordWrap(True)
        self._export = QPushButton("Prepare and Export DWG", self)
        self._cancel = QPushButton("Cancel", self)
        controls = (
            (self._project, "Active project name", "Read-only name of the project that owns this export."),
            (self._project_id, "Active project identity", "Read-only canonical project identity; export is refused if the active project changes."),
            (self._drawing_type, "Drawing type", "Choose exactly one SLD or Control drawing."),
            (self._number, "Controlled drawing number", "Required drawing number for the Drawing Register."),
            (self._title, "Drawing title", "Required title for the controlled drawing."),
            (self._discipline, "Drawing discipline", "Discipline recorded in the drawing metadata."),
            (self._revision, "Drawing revision", "Revision recorded in the drawing metadata."),
            (self._status, "Drawing issue status", "Select Preliminary or For Review; this does not approve the drawing."),
            (self._sheet, "Drawing sheet size", "Select the output sheet size."),
            (self._scale, "Drawing scale", "Enter the drawing scale notation."),
            (self._profile, "CAD symbol convention", "Select the reviewed ANSI/IEEE or IEC 60617 symbol convention."),
            (self._directory, "DWG output folder", "Existing destination folder. No files are overwritten."),
            (self._browse, "Browse for DWG output folder", "Choose an existing destination folder."),
            (self._stem, "DWG file name prefix", "Prefix used for the generated DWG file."),
            (self._cancel, "Cancel DWG export", "Close without starting an export."),
            (self._export, "Prepare and export DWG", "Validate the project scope and metadata, then publish the requested DWG and Drawing Register record."),
        )
        for control, name, description in controls:
            control.setAccessibleName(name)
            control.setAccessibleDescription(description)
            control.setFocusPolicy(Qt.StrongFocus)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self._cancel)
        buttons.addWidget(self._export)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._status_label)
        layout.addLayout(buttons)

        self._browse.clicked.connect(self._choose_directory)
        self._export.clicked.connect(self._submit)
        self._cancel.clicked.connect(self.reject)
        self._export.setEnabled(bool(project_id))
        focus_order = (
            self._project, self._project_id, self._drawing_type, self._number,
            self._title, self._discipline, self._revision, self._status,
            self._sheet, self._scale, self._profile, self._directory,
            self._browse, self._stem, self._cancel, self._export,
        )
        for previous, current in zip(focus_order, focus_order[1:]):
            QWidget.setTabOrder(previous, current)

    @property
    def export_results(self) -> tuple[ExportResult, ...]:
        """Return exact published results only after the handler confirms them."""
        return self._export_results

    def _choose_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self, "Choose DWG output folder", self._directory.text().strip()
        )
        if selected:
            self._directory.setText(selected)

    def _submit(self) -> None:
        try:
            lifecycle = getattr(self._application, "project_lifecycle", None)
            context = getattr(lifecycle, "context", None)
            project_id = getattr(context, "project_id", None)
            project_name = getattr(context, "name", None)
            if not isinstance(project_id, str) or not project_id.strip():
                raise RuntimeError("Open a project before starting a DWG export.")
            if self._project_id.text().strip() != project_id:
                raise RuntimeError("The active project changed. Close and reopen the export dialog.")
            metadata = DrawingDocumentMetadata(
                project_name=str(project_name or "Active project"),
                project_id=project_id,
                drawing_number=self._number.text(),
                title=self._title.text(),
                discipline=self._discipline.text(),
                revision=self._revision.text(),
                status=str(self._status.currentData()),
                sheet_size=str(self._sheet.currentData()),
                scale=self._scale.text(),
            )
            directory_text = self._directory.text().strip()
            if not directory_text:
                raise ValueError("Choose an existing DWG output folder before exporting.")
            output_directory = Path(directory_text)
            if not output_directory.is_dir():
                raise ValueError("The selected DWG output folder does not exist or is not a directory.")
            request = DWGExportRequest(
                drawing_types=(str(self._drawing_type.currentData()),),
                symbol_profile=str(self._profile.currentData()),
                output_directory=output_directory,
                file_stem=self._stem.text(),
                document_metadata=metadata,
            )
            results = self._on_export(request)
            if (
                not isinstance(results, tuple)
                or len(results) != len(request.drawing_types)
                or not all(isinstance(result, ExportResult) for result in results)
            ):
                raise RuntimeError("The export handler did not return the exact published drawing result set.")
            expected_directory = output_directory.resolve()
            for result in results:
                if (
                    result.format.lower().lstrip(".") != "dwg"
                    or result.destination.parent.resolve() != expected_directory
                    or result.project_id != project_id
                    or result.document_metadata != metadata
                ):
                    raise RuntimeError("The export handler returned a result outside the requested project, destination or drawing metadata.")
            self._export_results = results
            destinations = ", ".join(str(result.destination) for result in results)
            self._status_label.setText(f"DWG published and registered: {destinations}")
            self._status_label.setToolTip("")
        except Exception as exc:
            self._status_label.setText("DWG export was not completed. Correct the input or configuration and retry.")
            self._status_label.setToolTip(f"{type(exc).__name__}: {exc}")
            self._export_results = ()
            return
        self.accept()


__all__ = ["DWGExportDialog", "DWGExportRequest"]
