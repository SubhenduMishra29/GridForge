"""Operator dialog for volatile recovery artifact evidence.

This dialog is deliberately separate from project recovery. It only catalogs,
inspects, exports, discards and previews retention of diagnostic artifacts;
it never applies or replays a snapshot.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ui.core.qt import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QFileDialog, QMessageBox, Qt, QWidget,
)


class RecoveryArtifactManagerDialog(QDialog):
    """Explicit operator controls for Application-owned recovery artifacts."""

    def __init__(self, store: Any, parent=None) -> None:
        super().__init__(parent)
        if not callable(getattr(store, "list_artifacts", None)):
            raise TypeError("store must expose list_artifacts().")
        self._store = store
        self._entries: dict[str, Any] = {}
        self._retention_preview: tuple[str, ...] | None = None
        self.setWindowTitle("Recovery Artifact Evidence")
        self.setAccessibleName("Recovery artifact evidence manager")
        self.setAccessibleDescription("Inspect, export, discard and manage retention of diagnostic recovery artifacts. These artifacts are not project packages and cannot be applied or replayed.")
        self.setMinimumSize(760, 480)

        layout = QVBoxLayout(self)
        introduction = QLabel(
            "These files are diagnostic evidence only. They are not project packages "
            "and cannot be applied or replayed from this window.",
            self,
        )
        introduction.setAccessibleName("Recovery artifact safety boundary")
        introduction.setAccessibleDescription("Recovery artifacts are diagnostic evidence only and are never applied or replayed by this manager.")
        layout.addWidget(introduction)
        body = QHBoxLayout()
        self._catalog = QListWidget(self)
        self._catalog.setObjectName("RecoveryArtifactCatalog")
        self._catalog.setAccessibleName("Recovery artifact catalogue")
        self._catalog.setAccessibleDescription("Select a diagnostic recovery artifact to inspect its project identity, verification status, capture time and failure details.")
        self._catalog.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._catalog.currentItemChanged.connect(self._selection_changed)
        body.addWidget(self._catalog, 1)
        self._details = QPlainTextEdit(self)
        self._details.setReadOnly(True)
        self._details.setAccessibleName("Recovery artifact details")
        self._details.setAccessibleDescription("Read-only details for the selected diagnostic recovery artifact or retention preview.")
        self._details.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        body.addWidget(self._details, 2)
        layout.addLayout(body)

        actions = QHBoxLayout()
        self._refresh_button = QPushButton("Refresh", self)
        self._inspect_button = QPushButton("Inspect", self)
        self._export_button = QPushButton("Export…", self)
        self._discard_button = QPushButton("Discard…", self)
        self._preview_button = QPushButton("Preview Retention", self)
        self._apply_button = QPushButton("Apply Retention", self)
        for button in (
            self._refresh_button, self._inspect_button, self._export_button,
            self._discard_button, self._preview_button, self._apply_button,
        ):
            actions.addWidget(button)
        layout.addLayout(actions)
        self._status = QLabel("", self)
        self._status.setObjectName("RecoveryArtifactOperationStatus")
        self._status.setAccessibleName("Recovery artifact operation status")
        self._status.setAccessibleDescription("Reports the result of catalogue, inspection, export, discard and retention operations. Technical details are available in the tooltip.")
        self._status.setProperty("role", "status")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)
        button_metadata = (
            (self._refresh_button, "Refresh recovery artifact catalogue", "Reload the available diagnostic recovery artifacts."),
            (self._inspect_button, "Inspect selected recovery artifact", "Inspect the selected artifact without applying it or changing project state."),
            (self._export_button, "Export selected recovery artifact", "Copy the selected diagnostic artifact to a chosen destination."),
            (self._discard_button, "Discard selected recovery artifact", "Permanently discard the selected diagnostic artifact after explicit confirmation."),
            (self._preview_button, "Preview recovery artifact retention", "Show which artifacts are eligible for cleanup without deleting any files."),
            (self._apply_button, "Apply recovery artifact retention", "Delete only the exact artifact paths from the reviewed retention preview after explicit confirmation."),
        )
        for button, name, description in button_metadata:
            button.setAccessibleName(name)
            button.setAccessibleDescription(description)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        focus_order = (
            self._catalog, self._details, self._refresh_button, self._inspect_button,
            self._export_button, self._discard_button, self._preview_button,
            self._apply_button, self._status,
        )
        for previous, current in zip(focus_order, focus_order[1:]):
            QWidget.setTabOrder(previous, current)

        self._refresh_button.clicked.connect(self.refresh)
        self._inspect_button.clicked.connect(self.inspect_selected)
        self._export_button.clicked.connect(self.export_selected)
        self._discard_button.clicked.connect(self.discard_selected)
        self._preview_button.clicked.connect(self.preview_retention)
        self._apply_button.clicked.connect(self.apply_retention)
        self._apply_button.setEnabled(False)
        self.refresh()

    def refresh(self) -> None:
        self._entries.clear()
        self._catalog.clear()
        self._details.clear()
        self._retention_preview = None
        self._apply_button.setEnabled(False)
        try:
            entries = self._store.list_artifacts()
        except Exception as exc:
            self._report_failure("Recovery artifact catalogue is unavailable. Retry after checking the evidence store.", exc)
            return
        for entry in entries:
            label = (
                f"{Path(entry.path).name} — {entry.verification_status} — "
                f"{entry.modified_at}"
            )
            item = QListWidgetItem(label)
            item.setData(256, entry.path)
            self._catalog.addItem(item)
            self._entries[entry.path] = entry
        self._status.setText(f"{len(entries)} artifact(s) found.")
        self._status.setToolTip("")
        if entries:
            self._catalog.setCurrentRow(0)

    def _selected_path(self) -> str | None:
        item = self._catalog.currentItem()
        return str(item.data(256)) if item is not None else None

    def _selection_changed(self, current, _previous) -> None:
        path = str(current.data(256)) if current is not None else None
        entry = self._entries.get(path) if path is not None else None
        self._details.setPlainText(self._entry_text(entry) if entry is not None else "")
        self._retention_preview = None
        self._apply_button.setEnabled(False)

    @staticmethod
    def _entry_text(entry: Any) -> str:
        if entry is None:
            return ""
        return (
            f"Path: {entry.path}\n"
            f"Verification: {entry.verification_status}\n"
            f"Schema: {entry.schema or 'unknown'}\n"
            f"Project: {entry.project_id or 'unknown'}\n"
            f"Captured: {entry.captured_at or 'unknown'}\n"
            f"Modified: {entry.modified_at}\n"
            f"Size: {entry.size_bytes} bytes\n"
            f"Failure: {entry.failure_type or 'unknown'}\n"
            f"Inspection error: {entry.inspection_error or 'none'}"
        )

    def inspect_selected(self) -> None:
        path = self._selected_path()
        if path is None:
            return
        try:
            inspected = self._store.inspect(path)
            self._details.setPlainText(
                self._entry_text(self._entries.get(path))
                + "\n\nCanonical inspection: "
                + str(inspected.verification_status)
                + "\nSnapshot: detached read-only evidence; not applied."
            )
            self._status.setText("Inspection completed; no project state was changed.")
            self._status.setToolTip("")
        except Exception as exc:
            self._report_failure("The selected recovery artifact could not be inspected. Refresh the catalogue and retry.", exc)

    def export_selected(self) -> None:
        path = self._selected_path()
        if path is None:
            return
        destination, _ = QFileDialog.getSaveFileName(
            self, "Export Recovery Evidence", Path(path).name, "JSON files (*.json)"
        )
        if not destination:
            return
        try:
            exported = self._store.export(path, destination)
            self._status.setText(f"Evidence exported to {exported}")
            self._status.setToolTip("")
        except Exception as exc:
            self._report_failure("The selected recovery artifact could not be exported. Check the destination and retry.", exc)

    def discard_selected(self) -> None:
        path = self._selected_path()
        if path is None:
            return
        answer = QMessageBox.question(
            self, "Discard Recovery Evidence",
            "Permanently discard this diagnostic artifact? This does not affect the canonical project package.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self._store.discard(path, confirmed=True)
            self._status.setText("Selected diagnostic artifact discarded.")
            self._status.setToolTip("")
            self.refresh()
        except Exception as exc:
            self._report_failure("The selected recovery artifact could not be discarded. The artifact remains available for review.", exc)

    def preview_retention(self) -> None:
        try:
            result = self._store.prune(dry_run=True)
            self._retention_preview = tuple(result.affected_paths)
            self._details.setPlainText(
                "Retention preview — no files have been deleted.\n\n"
                + ("\n".join(self._retention_preview) if self._retention_preview else "No artifacts are eligible.")
                + "\n\nUnreadable artifacts are preserved."
            )
            self._apply_button.setEnabled(bool(self._retention_preview))
            self._status.setText(f"{len(self._retention_preview)} artifact(s) eligible for retention cleanup.")
            self._status.setToolTip("")
        except Exception as exc:
            self._report_failure("Recovery artifact retention could not be previewed. No files were deleted.", exc)

    def apply_retention(self) -> None:
        if self._retention_preview is None or not self._retention_preview:
            return
        try:
            current_preview = tuple(self._store.prune(dry_run=True).affected_paths)
        except Exception as exc:
            self._report_failure("The retention preview could not be revalidated. No files were deleted.", exc)
            return
        if current_preview != self._retention_preview:
            self._retention_preview = current_preview
            self._details.setPlainText(
                "The catalog changed since the previous preview. Review this refreshed preview before applying.\n\n"
                + ("\n".join(current_preview) if current_preview else "No artifacts are eligible.")
            )
            self._apply_button.setEnabled(bool(current_preview))
            self._status.setText("Retention preview changed; review the updated list and confirm again.")
            self._status.setToolTip("")
            return
        answer = QMessageBox.question(
            self, "Apply Recovery Retention",
            f"Delete {len(self._retention_preview)} inspected artifact(s) from the preview?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            result = self._store.prune(dry_run=False, expected_paths=self._retention_preview)
            self._status.setText(f"Retention cleanup removed {len(result.affected_paths)} artifact(s).")
            self.refresh()
        except Exception as exc:
            self._report_failure("Recovery artifact retention could not be applied. Review the catalogue and retry.", exc)

    def _report_failure(self, summary: str, error: Exception) -> None:
        """Keep the operator explanation concise and retain technical detail separately."""
        self._status.setText(summary)
        self._status.setToolTip(f"{type(error).__name__}: {error}")


__all__ = ["RecoveryArtifactManagerDialog"]
