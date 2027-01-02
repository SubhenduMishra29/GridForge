"""Revision-head selection for the read-only project merge sandbox."""

from __future__ import annotations

from typing import Any

from ui.core.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    Qt,
)

from .project_merge_sandbox import ProjectMergeSandboxDialog


class ProjectMergeHeadSelectionDialog(QDialog):
    """Select two archived revision heads and inspect their detached merge preview."""

    def __init__(
        self,
        *,
        application: Any,
        revision_records: tuple[Any, ...],
        comparison_widget_factory: Any = None,
        on_apply_merge: Any = None,
        parent: Any = None,
    ) -> None:
        super().__init__(parent)
        preview = getattr(application, "preview_project_merge", None)
        if not callable(preview):
            raise TypeError("application must expose preview_project_merge().")
        if not isinstance(revision_records, tuple) or not revision_records:
            raise ValueError("At least one archived project revision is required.")
        if any(
            not isinstance(getattr(item, "revision_id", None), str)
            or not item.revision_id.strip()
            for item in revision_records
        ):
            raise TypeError("Every revision record must expose a non-empty revision_id.")
        if comparison_widget_factory is not None and not callable(comparison_widget_factory):
            raise TypeError("comparison_widget_factory must be callable or None.")
        if on_apply_merge is not None and not callable(on_apply_merge):
            raise TypeError("on_apply_merge must be callable or None.")
        self._application = application
        self._records = revision_records
        self._comparison_widget_factory = comparison_widget_factory
        self._on_apply_merge = on_apply_merge
        self.setObjectName("ProjectMergeHeadSelectionDialog")
        self.setWindowTitle("Compare Project Revisions")
        self.setAccessibleName("Compare project revisions")
        self.setAccessibleDescription("Choose two persisted revisions and inspect a detached three-way merge preview. No project changes are applied by comparing revisions.")
        self.setMinimumWidth(620)

        root = QVBoxLayout(self)
        introduction = QLabel(
            "Choose two revisions from this project's persisted history. "
            "GridForge will resolve their common ancestor and build a detached three-way preview.",
            self,
        )
        introduction.setAccessibleName("Revision comparison instructions")
        introduction.setAccessibleDescription("Select distinct baseline and incoming revisions. Comparison is detached and does not itself mutate the active project.")
        root.addWidget(introduction)
        fields = QFormLayout()
        self._baseline = QComboBox(self)
        self._baseline.setObjectName("ProjectMergeBaselineRevision")
        self._baseline.setAccessibleName("Baseline project revision")
        self._baseline.setAccessibleDescription("Choose the persisted revision that provides the comparison baseline.")
        self._baseline.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._incoming = QComboBox(self)
        self._incoming.setObjectName("ProjectMergeIncomingRevision")
        self._incoming.setAccessibleName("Incoming project revision")
        self._incoming.setAccessibleDescription("Choose a different persisted revision to compare against the baseline.")
        self._incoming.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for record in revision_records:
            parents = ", ".join(record.parent_revision_ids) or "root"
            label = f"{record.revision_id}  ·  parents: {parents}"
            self._baseline.addItem(label, record.revision_id)
            self._incoming.addItem(label, record.revision_id)
        if len(revision_records) > 1:
            self._incoming.setCurrentIndex(1)
        fields.addRow("Baseline revision", self._baseline)
        fields.addRow("Incoming revision", self._incoming)
        root.addLayout(fields)

        self._status = QLabel("No comparison has been run.", self)
        self._status.setObjectName("ProjectMergeHeadSelectionStatus")
        self._status.setWordWrap(True)
        self._status.setAccessibleName("Revision comparison status")
        self._status.setAccessibleDescription("Reports validation, comparison results and recoverable failures. Technical details are available in the tooltip.")
        self._status.setProperty("role", "status")
        root.addWidget(self._status)

        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        actions.setAccessibleName("Revision comparison dialog actions")
        actions.setAccessibleDescription("Close the revision selector or start the detached comparison preview.")
        actions.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._compare_button = QPushButton("Compare Revisions…", self)
        self._compare_button.setObjectName("ProjectMergeCompareRevisions")
        self._compare_button.setAccessibleName("Compare selected project revisions")
        self._compare_button.setAccessibleDescription("Build a detached three-way comparison for the selected baseline and incoming revisions.")
        self._compare_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._compare_button.clicked.connect(self._compare)
        actions.addButton(self._compare_button, QDialogButtonBox.ButtonRole.ActionRole)
        actions.rejected.connect(self.reject)
        root.addWidget(actions)
        self._compare_button.setEnabled(len(revision_records) > 1)
        close_button = actions.button(QDialogButtonBox.StandardButton.Close)
        if close_button is not None:
            close_button.setAccessibleName("Close revision comparison")
            close_button.setAccessibleDescription("Close without changing the active project.")
            close_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        focus_order = (self._baseline, self._incoming, self._compare_button, close_button)
        focus_order = tuple(control for control in focus_order if control is not None)
        for previous, current in zip(focus_order, focus_order[1:]):
            QWidget.setTabOrder(previous, current)

    def _compare(self) -> None:
        baseline_id = self._baseline.currentData()
        incoming_id = self._incoming.currentData()
        if not isinstance(baseline_id, str) or not isinstance(incoming_id, str):
            self._status.setText("Select two valid archived revisions.")
            return
        if baseline_id == incoming_id:
            self._status.setText("Choose two different revisions.")
            return
        try:
            head_preview = self._application.preview_project_merge(
                baseline_id,
                incoming_id,
            )
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText("The selected revisions could not be compared. Refresh project history and retry.")
            self._status.setToolTip(f"{type(exc).__name__}: {exc}")
            return

        comparison = head_preview.comparison
        comparison_widget = None
        if callable(self._comparison_widget_factory):
            try:
                comparison_widget = self._comparison_widget_factory(comparison)
            except (KeyError, RuntimeError, TypeError, ValueError) as exc:
                self._status.setText("The detached SLD comparison could not be prepared. Close this dialog and retry.")
                self._status.setToolTip(f"{type(exc).__name__}: {exc}")
                return
        self._status.setText(
            f"Common ancestor: {head_preview.merge_base_revision_id} · "
            f"{len(comparison.changes)} independent changes · "
            f"{len(comparison.conflicts)} conflicts"
        )
        self._status.setToolTip("")
        def _highlight_conflict(conflict: Any) -> None:
            if comparison_widget is None:
                return
            entity_ids = comparison.sld_entity_ids_for_conflict(conflict.path)
            comparison_widget.highlight_merge_conflicts(entity_ids)

        sandbox = ProjectMergeSandboxDialog(
            comparison,
            on_conflict_selected=_highlight_conflict if comparison_widget is not None else None,
            comparison_widget=comparison_widget,
            on_apply_merge=self._on_apply_merge,
            parent=self,
        )
        try:
            result = sandbox.exec()
            if result == QDialog.DialogCode.Accepted:
                self.accept()
        except Exception as exc:
            self._status.setText("The revision comparison workflow did not complete. The active project has not been changed by this comparison dialog.")
            self._status.setToolTip(f"{type(exc).__name__}: {exc}")
        finally:
            if comparison_widget is not None:
                dispose = getattr(comparison_widget, "dispose", None)
                if callable(dispose):
                    dispose()


__all__ = ["ProjectMergeHeadSelectionDialog"]
