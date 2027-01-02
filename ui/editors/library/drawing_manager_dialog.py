"""Project-scoped Drawing Manager dialog.

The dialog is a presentation over the Application Drawing Register read model.
All record removal is dispatched through the Application command service; the
dialog never edits project state or grants governed issue statuses.
"""
from __future__ import annotations

from typing import Any

from plugins.dwg_export import DWGExportWorkflow
from plugins.dwg_export.drawing_register_adapter import ApplicationDrawingRegisterAdapter
from ui.core.qt import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    Qt,
)


_GOVERNED_STATUSES = frozenset({"Approved", "As Built"})


class DrawingManagerDialog(QDialog):
    """Inspect and maintain the active project's issued Drawing Register."""

    def __init__(
        self,
        application: Any,
        *,
        source_document_navigation_handler: Any | None = None,
        export_handler: Any | None = None,
        readiness_handler: Any | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        if application is None or not callable(getattr(application, "read_drawing_register", None)):
            raise TypeError("application must expose read_drawing_register().")
        if source_document_navigation_handler is not None and not callable(source_document_navigation_handler):
            raise TypeError("source_document_navigation_handler must be callable or None.")
        if export_handler is not None and not callable(export_handler):
            raise TypeError("export_handler must be callable or None.")
        if readiness_handler is not None and not callable(readiness_handler):
            raise TypeError("readiness_handler must be callable or None.")
        self._application = application
        self._source_document_navigation_handler = source_document_navigation_handler
        self._export_handler = export_handler
        self._readiness_handler = readiness_handler
        self._project_scope = self._current_project_scope()
        self._entries: dict[str, Any] = {}

        self.setWindowTitle("Drawing Manager")
        self.setMinimumSize(940, 560)
        root = QVBoxLayout(self)
        self._scope_label = QLabel(self)
        self._scope_label.setAccessibleName("Drawing Manager project scope")
        root.addWidget(self._scope_label)

        self._search = QLineEdit(self)
        self._search.setPlaceholderText("Search drawing number, title, discipline, revision, status or artifact…")
        self._search.setAccessibleName("Search Drawing Register")
        root.addWidget(self._search)

        self._table = QTableWidget(0, 7, self)
        self._table.setAccessibleName("Drawing Manager records")
        self._table.setAccessibleDescription(
            "Project-scoped drawing issues. Select a row to inspect provenance and available actions."
        )
        self._table.setHorizontalHeaderLabels(
            ("Drawing Number", "Title", "Discipline", "Revision", "Status", "Type", "Format")
        )
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        root.addWidget(self._table, 3)

        self._details = QPlainTextEdit(self)
        self._details.setReadOnly(True)
        self._details.setAccessibleName("Drawing Manager record details")
        self._details.setPlaceholderText("Select a drawing to inspect its title block, source and artifact evidence.")
        root.addWidget(self._details, 2)

        actions = QHBoxLayout()
        self._export_button = QPushButton("New DWG Export…", self)
        self._export_button.setEnabled(callable(self._export_handler) and self._project_scope[0] is not None)
        self._recover_button = QPushButton("Recover DWG Export…", self)
        self._recover_button.setEnabled(self._project_scope[0] is not None)
        self._readiness_button = QPushButton("DWG Readiness…", self)
        self._readiness_button.setToolTip(
            "Inspect configured ODA, symbol catalogue, coordinate transforms and Control mapping without running an export."
        )
        self._recover_button.setToolTip(
            "Inspect interrupted DWG publication journals and explicitly complete or roll back a verified export."
        )
        if not callable(self._export_handler):
            self._export_button.setToolTip(
                "DWG export is unavailable until the host supplies a configured workflow, "
                "ODA backend and reviewed CAD projection/symbol configuration."
            )
        self._refresh_button = QPushButton("Refresh", self)
        self._open_source_button = QPushButton("Open Source SLD", self)
        self._remove_button = QPushButton("Remove Record…", self)
        self._close_button = QPushButton("Close", self)
        for button in (
            self._export_button, self._recover_button, self._readiness_button,
            self._refresh_button, self._open_source_button, self._remove_button,
        ):
            actions.addWidget(button)
        actions.addStretch(1)
        actions.addWidget(self._close_button)
        root.addLayout(actions)

        self._status = QLabel("", self)
        self._status.setWordWrap(True)
        root.addWidget(self._status)

        self._search.textChanged.connect(self._populate)
        self._table.itemSelectionChanged.connect(self._show_selected_details)
        self._export_button.clicked.connect(self.start_export)
        self._recover_button.clicked.connect(self.recover_exports)
        self._readiness_button.clicked.connect(self.show_dwg_readiness)
        self._refresh_button.clicked.connect(self.refresh)
        self._open_source_button.clicked.connect(self.open_selected_source)
        self._remove_button.clicked.connect(self.remove_selected)
        self._close_button.clicked.connect(self.accept)
        self.refresh()

    def _current_project_scope(self) -> tuple[str | None, int | None]:
        lifecycle = getattr(self._application, "project_lifecycle", None)
        context = getattr(lifecycle, "context", None)
        project_id = getattr(context, "project_id", None)
        generation = getattr(lifecycle, "activation_generation", None)
        return (
            project_id if isinstance(project_id, str) and project_id else None,
            generation if isinstance(generation, int) else None,
        )

    def _read_snapshot(self):
        if self._project_scope[0] is None or self._project_scope[1] is None:
            raise RuntimeError("Open a project before managing drawings.")
        if self._current_project_scope() != self._project_scope:
            raise RuntimeError("The active project changed. Close and reopen Drawing Manager.")
        snapshot = self._application.read_drawing_register()
        if (snapshot.project_id, snapshot.activation_generation) != self._project_scope:
            raise RuntimeError("Drawing Register scope no longer matches the active project.")
        return snapshot

    def _invalidate_scope(self, message: str, *, error: BaseException | None = None) -> None:
        """Fail closed when the dialog can no longer prove its captured project scope."""
        self._entries.clear()
        signals_were_blocked = self._table.blockSignals(True)
        try:
            self._table.setRowCount(0)
        finally:
            self._table.blockSignals(signals_were_blocked)
        self._details.clear()
        self._open_source_button.setEnabled(False)
        self._remove_button.setEnabled(False)
        self._export_button.setEnabled(False)
        self._recover_button.setEnabled(False)
        # Readiness describes host deployment inputs, not the captured project.
        self._readiness_button.setEnabled(True)
        self._scope_label.setText("Project scope unavailable")
        self._status.setText(message)
        self._status.setToolTip(f"{type(error).__name__}: {error}" if error is not None else "")

    def _report_action_error(self, prefix: str, error: Exception) -> None:
        """Show an actionable summary and retain technical details separately."""
        message = str(error)
        scope_failure = (
            self._current_project_scope() != self._project_scope
            or "scope" in message.casefold()
            or "project changed" in message.casefold()
        )
        if scope_failure:
            self._invalidate_scope("The active project changed. Refresh the Drawing Manager before retrying.", error=error)
        else:
            self._status.setText(f"{prefix}. Review the technical details and retry after correcting the cause.")
        self._status.setToolTip(f"{type(error).__name__}: {message}")

    def refresh(self) -> None:
        try:
            snapshot = self._read_snapshot()
        except (RuntimeError, TypeError, ValueError) as exc:
            self._invalidate_scope("The active project scope could not be confirmed. Refresh the Drawing Manager after restoring project context.", error=exc)
            return
        self._scope_label.setText(
            f"Project: {snapshot.project_id}    |    Activation: {snapshot.activation_generation}    |    "
            f"Drawing records: {len(snapshot.entries)}"
        )
        self._export_button.setEnabled(callable(self._export_handler))
        self._recover_button.setEnabled(True)
        self._readiness_button.setEnabled(True)
        self._populate()

    def _populate(self, _query: str = "") -> None:
        try:
            snapshot = self._read_snapshot()
        except (RuntimeError, TypeError, ValueError) as exc:
            self._invalidate_scope(str(exc))
            return
        query = self._search.text().strip().casefold()
        selected = self._selected_record_id()
        self._entries = {entry.record_id: entry for entry in snapshot.entries}
        self._table.setRowCount(0)
        for entry in snapshot.entries:
            searchable = " ".join((
                entry.record_id, entry.drawing_number, entry.title, entry.discipline,
                entry.revision, entry.status, entry.drawing_type, entry.format,
                entry.source_id or "", entry.source_document_id or "", entry.output_location,
            )).casefold()
            if query and query not in searchable:
                continue
            row = self._table.rowCount()
            self._table.insertRow(row)
            values = (
                entry.drawing_number, entry.title, entry.discipline, entry.revision,
                entry.status, entry.drawing_type.upper(), entry.format.upper(),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, entry.record_id)
                self._table.setItem(row, column, item)
            if entry.record_id == selected:
                self._table.selectRow(row)
        self._table.resizeColumnsToContents()
        if self._table.rowCount() == 0:
            self._details.setPlainText(
                "No drawing records match this search." if snapshot.entries else
                "No drawings have been issued for this project yet."
            )
        self._status.setText(f"Showing {self._table.rowCount()} of {len(snapshot.entries)} drawing record(s).")
        self._show_selected_details()

    def _selected_record_id(self) -> str | None:
        row = self._table.currentRow()
        item = self._table.item(row, 0) if row >= 0 else None
        value = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return value if isinstance(value, str) else None

    def _show_selected_details(self) -> None:
        if self._current_project_scope() != self._project_scope:
            self._invalidate_scope(
                "The active project changed. Close and reopen Drawing Manager."
            )
            return
        record_id = self._selected_record_id()
        entry = self._entries.get(record_id) if record_id is not None else None
        if entry is None:
            self._details.clear()
            self._open_source_button.setEnabled(False)
            self._remove_button.setEnabled(False)
            return
        details = (
            ("Record identity", entry.record_id),
            ("Drawing number", entry.drawing_number),
            ("Title", entry.title),
            ("Discipline", entry.discipline),
            ("Revision / status", f"{entry.revision} / {entry.status}"),
            ("Drawing type / format", f"{entry.drawing_type.upper()} / {entry.format.upper()}"),
            ("Sheet / scale", f"{entry.sheet_size} / {entry.scale}"),
            ("Source revision", entry.source_revision),
            ("Source kind", entry.source_kind or "Not recorded"),
            ("Source ID", entry.source_id or "Not recorded"),
            ("Source document", entry.source_document_id or "Not recorded"),
            ("Export identity", entry.export_id),
            ("Output artifact", entry.output_location),
            ("Artifact size", f"{entry.artifact_size} bytes" if entry.artifact_size is not None else "Not recorded"),
            ("SHA-256", entry.artifact_sha256 or "Not recorded"),
            ("Entity count", entry.entity_count),
            ("Export backend", entry.backend_id),
        )
        self._details.setPlainText("\n".join(f"{label}: {value}" for label, value in details))
        self._open_source_button.setEnabled(
            entry.drawing_type == "sld"
            and bool(entry.source_document_id)
            and callable(self._source_document_navigation_handler)
        )
        self._remove_button.setEnabled(entry.status not in _GOVERNED_STATUSES)

    def show_dwg_readiness(self) -> None:
        """Show a non-mutating report of explicit production DWG host inputs."""
        if not callable(self._readiness_handler):
            self._status.setText("DWG readiness details are unavailable from this host composition.")
            return
        try:
            readiness = self._readiness_handler()
            blockers = tuple(getattr(readiness, "blockers", ()))
            if any(not isinstance(item, str) or not item for item in blockers):
                raise TypeError("DWG readiness provider returned invalid blocker identifiers.")
            state = "Configured inputs present" if bool(getattr(readiness, "ready", False)) else "Configuration incomplete"
            lines = [state]
            if blockers:
                lines.append("")
                lines.append("Outstanding requirements:")
                lines.extend(f"• {item}" for item in blockers)
            else:
                lines.extend(("", "This is a configuration-presence report only. It does not execute ODA or validate CAD interoperability."))
            QMessageBox.information(self, "DWG Export Readiness", "\\n".join(lines))
            self._status.setText(state + (f" — {len(blockers)} blocker(s)." if blockers else "."))
        except Exception as exc:
            self._report_action_error("Could not inspect DWG readiness", exc)

    def start_export(self) -> None:
        """Open the metadata form only when a configured export workflow is injected."""
        if not callable(self._export_handler):
            self._status.setText(
                "DWG export is not configured. The host must provide a validated workflow, "
                "ODA backend and reviewed CAD projection/symbol configuration."
            )
            return
        try:
            self._read_snapshot()
        except (RuntimeError, TypeError, ValueError) as exc:
            self._invalidate_scope(str(exc))
            return
        try:
            from ui.plugins.dwg_export_dialog import DWGExportDialog
            dialog = DWGExportDialog(self._application, self._export_handler, parent=self)
            if dialog.exec():
                results = dialog.export_results
                destinations = ", ".join(str(result.destination) for result in results)
                self.refresh()
                self._status.setText(
                    f"DWG export published and Drawing Register refreshed: {destinations}"
                    if destinations else
                    "DWG export dialog closed without a confirmed publication result."
                )
                self._status.setToolTip("")
        except Exception as exc:
            self._report_action_error("Could not start DWG export", exc)


    def recover_exports(self) -> None:
        """Inspect and explicitly reconcile verified DWG journals for this project."""
        try:
            snapshot = self._read_snapshot()
            directory = QFileDialog.getExistingDirectory(
                self, "Select DWG output folder containing recovery journals"
            )
            if not directory:
                return
            inspections = DWGExportWorkflow.inspect_recovery(directory)
            if not inspections:
                self._status.setText("No DWG export recovery journals were found in the selected folder.")
                return
            eligible = [
                item for item in inspections
                if item.project_id == snapshot.project_id and item.recoverable
            ]
            mismatched = [
                item for item in inspections
                if item.project_id != snapshot.project_id and item.state not in {"COMPLETE", "ROLLED_BACK"}
            ]
            blocked = [
                item for item in inspections
                if item.project_id == snapshot.project_id and not item.recoverable
                and item.state not in {"COMPLETE", "ROLLED_BACK"}
            ]
            if not eligible:
                detail = "; ".join(
                    f"{item.journal_path.name}: {', '.join(item.issues) or item.state}"
                    for item in inspections
                )
                self._status.setText(
                    "No recoverable journals match the active project. " + detail
                )
                return

            adapter = ApplicationDrawingRegisterAdapter(self._application)
            commit, compensate = adapter.callbacks()
            completed = 0
            rolled_back = 0
            skipped = 0
            for item in eligible:
                if self._current_project_scope() != self._project_scope:
                    raise RuntimeError("The active project changed during DWG recovery; remaining journals were left untouched.")
                file_summary = ", ".join(
                    f"{file.drawing_type.upper()}={file.status}" for file in item.files
                )
                prompt = (
                    f"Export: {item.export_id}\nState: {item.state}\n"
                    f"Project: {item.project_id}\nFiles: {file_summary}\n\n"
                    "Yes: complete publication and idempotently reconcile the Drawing Register.\n"
                    "No: roll back only journal-matching artifacts and compensate an attempted register commit.\n"
                    "Cancel: stop without changing this or any remaining journal."
                )
                answer = QMessageBox.question(
                    self, "Reconcile DWG Export", prompt,
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No
                    | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                if answer == QMessageBox.StandardButton.Cancel:
                    skipped += 1
                    break
                action = "complete" if answer == QMessageBox.StandardButton.Yes else "rollback"
                DWGExportWorkflow.recover_journal(
                    item.journal_path,
                    action=action,
                    on_published=commit,
                    on_publish_rollback=compensate,
                )
                if action == "complete":
                    completed += 1
                else:
                    rolled_back += 1
            self._status.setText(
                f"DWG recovery finished: {completed} completed, {rolled_back} rolled back, "
                f"{skipped} left untouched; {len(blocked)} same-project journal(s) require manual reconciliation; "
                f"{len(mismatched)} other-project journal(s) were not opened."
            )
            self.refresh()
        except Exception as exc:
            self._report_action_error("DWG recovery stopped; journal evidence was retained", exc)

    def open_selected_source(self) -> None:
        record_id = self._selected_record_id()
        if record_id is None or not callable(self._source_document_navigation_handler):
            return
        try:
            snapshot = self._read_snapshot()
            entry = next((item for item in snapshot.entries if item.record_id == record_id), None)
            if entry is None or not entry.source_document_id:
                raise RuntimeError("The selected record has no exact source_document_id.")
            if entry.drawing_type != "sld":
                raise RuntimeError("Only SLD source documents can be opened from this action.")
            self._source_document_navigation_handler(
                snapshot.project_id, snapshot.activation_generation, entry.source_document_id
            )
            self._status.setText(f"Opened source SLD document: {entry.source_document_id}")
        except Exception as exc:
            self._report_action_error("Could not open source document", exc)

    def remove_selected(self) -> None:
        record_id = self._selected_record_id()
        if record_id is None:
            return
        try:
            snapshot = self._read_snapshot()
            entry = next((item for item in snapshot.entries if item.record_id == record_id), None)
            if entry is None:
                raise RuntimeError("The selected drawing record is no longer present.")
            if entry.status in _GOVERNED_STATUSES:
                raise RuntimeError("Approved and As Built records cannot be removed through the generic Drawing Manager.")
            answer = QMessageBox.question(
                self,
                "Remove Drawing Register Record",
                f"Remove {entry.drawing_number} revision {entry.revision} from this project register?\n"
                "The exported artifact will not be deleted.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            service = getattr(self._application, "drawing_register_service", None)
            remove = getattr(service, "remove_entry", None)
            if not callable(remove):
                raise RuntimeError("Application Drawing Register command service is unavailable.")
            result = remove(record_id)
            if not bool(getattr(result, "success", False)):
                raise RuntimeError(getattr(result, "message", "Application rejected the register update."))
            self._status.setText(
                f"Removed {entry.drawing_number} revision {entry.revision} from the register. "
                "The exported file was left untouched."
            )
            self.refresh()
        except Exception as exc:
            self._report_action_error("Could not remove drawing record", exc)


__all__ = ["DrawingManagerDialog"]
