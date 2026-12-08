"""Read-only project merge conflict inspection and explicit source selection."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from core.application.project_merge import (
    ProjectMergeComparison,
    ProjectMergeConflict,
    ProjectMergePreview,
    ProjectMergeResolutionChoice,
    ProjectMergeResolutionDecision,
    ProjectMergeResolvedCandidate,
)
from ui.core.qt import (
    QBrush,
    QColor,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


_CONFLICT_BACKGROUND = "#E65100"
_CONFLICT_FOREGROUND = "#FFFFFF"


def _plain(value: Any) -> Any:
    """Convert immutable merge values into JSON-displayable structures."""
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return repr(value)


class ProjectMergeSandboxDialog(QDialog):
    """Inspect a detached merge preview and record explicit per-conflict choices.

    This dialog is presentation-only. It never mutates the active Network,
    SLDDocument, DraftNetwork, or persisted project package. A completed
    decision set can be converted into a detached resolved candidate; the
    caller remains responsible for candidate validation and transactional
    Application activation.
    """

    def __init__(
        self,
        preview: ProjectMergePreview,
        *,
        on_decision: Callable[[ProjectMergeResolutionDecision], None] | None = None,
        on_conflict_selected: Callable[[ProjectMergeConflict], None] | None = None,
        comparison_widget: QWidget | None = None,
        on_apply_merge: Callable[[ProjectMergeResolvedCandidate], Any] | None = None,
        parent: Any = None,
    ) -> None:
        super().__init__(parent)
        if not isinstance(preview, ProjectMergePreview):
            raise TypeError("preview must be a ProjectMergePreview.")
        if on_decision is not None and not callable(on_decision):
            raise TypeError("on_decision must be callable or None.")
        if on_conflict_selected is not None and not callable(on_conflict_selected):
            raise TypeError("on_conflict_selected must be callable or None.")
        if comparison_widget is not None and not isinstance(comparison_widget, QWidget):
            raise TypeError("comparison_widget must be a QWidget or None.")
        if on_apply_merge is not None and not callable(on_apply_merge):
            raise TypeError("on_apply_merge must be callable or None.")
        self._preview = preview
        self._on_decision = on_decision
        self._on_conflict_selected = on_conflict_selected
        self._comparison_widget = comparison_widget
        self._on_apply_merge = on_apply_merge
        self._decisions: dict[str, ProjectMergeResolutionDecision] = {}
        self.setObjectName("ProjectMergeSandboxDialog")
        self.setWindowTitle("Project Merge — Conflict Sandbox")
        self.setMinimumSize(760, 520)

        root = QVBoxLayout(self)
        self._summary = QLabel(self)
        self._summary.setObjectName("ProjectMergeSummary")
        root.addWidget(self._summary)
        if comparison_widget is not None:
            comparison_widget.setParent(self)
            root.addWidget(comparison_widget, 2)

        body = QHBoxLayout()
        self._conflict_list = QListWidget(self)
        self._conflict_list.setObjectName("ProjectMergeConflictList")
        self._conflict_list.currentRowChanged.connect(self._show_conflict)
        body.addWidget(self._conflict_list, 1)

        self._details = QPlainTextEdit(self)
        self._details.setObjectName("ProjectMergeConflictDetails")
        self._details.setReadOnly(True)
        body.addWidget(self._details, 2)
        root.addLayout(body, 1)

        self._decision_status = QLabel(self)
        self._decision_status.setObjectName("ProjectMergeDecisionStatus")
        root.addWidget(self._decision_status)

        actions = QHBoxLayout()
        self._baseline_button = QPushButton("Retain Baseline", self)
        self._baseline_button.setObjectName("ProjectMergeRetainBaseline")
        self._baseline_button.clicked.connect(
            lambda _checked=False: self._choose(ProjectMergeResolutionChoice.BASELINE)
        )
        actions.addWidget(self._baseline_button)

        self._incoming_button = QPushButton("Accept Incoming", self)
        self._incoming_button.setObjectName("ProjectMergeAcceptIncoming")
        self._incoming_button.clicked.connect(
            lambda _checked=False: self._choose(ProjectMergeResolutionChoice.INCOMING)
        )
        actions.addWidget(self._incoming_button)

        self._blend_button = QPushButton("Blend Data Values", self)
        self._blend_button.setObjectName("ProjectMergeBlendValues")
        self._blend_button.setEnabled(False)
        self._blend_button.setToolTip(
            "Generic blending is disabled. Electrical values require property-specific "
            "engineering rules and cannot be averaged safely."
        )
        actions.addWidget(self._blend_button)
        self._apply_button = QPushButton("Validate & Apply Merge", self)
        self._apply_button.setObjectName("ProjectMergeValidateAndApply")
        self._apply_button.setToolTip(
            "Validate the fully resolved detached candidate and activate it through the "
            "Application's transactional project lifecycle."
        )
        self._apply_button.setEnabled(False)
        self._apply_button.setVisible(callable(on_apply_merge))
        self._apply_button.clicked.connect(self._apply_merge)
        actions.addWidget(self._apply_button)
        actions.addStretch(1)

        close_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close,
            parent=self,
        )
        close_buttons.rejected.connect(self.reject)
        actions.addWidget(close_buttons)
        root.addLayout(actions)

        self._populate_conflicts()

    @property
    def decisions(self) -> tuple[ProjectMergeResolutionDecision, ...]:
        """Return recorded decisions in canonical preview conflict order."""
        return tuple(
            self._decisions[item.path]
            for item in self._preview.conflicts
            if item.path in self._decisions
        )

    @property
    def is_complete(self) -> bool:
        """Whether every preview conflict has one explicit source decision."""
        return len(self._decisions) == len(self._preview.conflicts)

    def resolved_candidate(self) -> ProjectMergeResolvedCandidate:
        """Build a detached resolved candidate; this does not activate or mutate it."""
        if not self.is_complete:
            raise ValueError("Every merge conflict requires an explicit source decision.")
        return ProjectMergeComparison.resolve(self._preview, self.decisions)

    def _populate_conflicts(self) -> None:
        count = len(self._preview.conflicts)
        self._summary.setText(
            f"Project {self._preview.project_id} · "
            f"{len(self._preview.changes)} non-conflicting changes · "
            f"{count} conflicts"
        )
        if not count:
            self._conflict_list.addItem("No conflicts — preview is ready for validation.")
            self._conflict_list.setEnabled(False)
            self._baseline_button.setEnabled(False)
            self._incoming_button.setEnabled(False)
            self._decision_status.setText("No conflict decisions required.")
            self._apply_button.setEnabled(callable(self._on_apply_merge))
            self._details.setPlainText(
                "The detached three-way comparison produced no unresolved conflicts. "
                "Validate the candidate before Application activation."
            )
            return
        for conflict in self._preview.conflicts:
            item = QListWidgetItem(f"●  {conflict.kind.value.upper()}  {conflict.path}")
            item.setBackground(QBrush(QColor(_CONFLICT_BACKGROUND)))
            item.setForeground(QBrush(QColor(_CONFLICT_FOREGROUND)))
            self._conflict_list.addItem(item)
        self._conflict_list.setCurrentRow(0)
        self._update_decision_status()

    def _show_conflict(self, row: int) -> None:
        if row < 0 or row >= len(self._preview.conflicts):
            self._details.clear()
            self._baseline_button.setEnabled(False)
            self._incoming_button.setEnabled(False)
            return
        conflict = self._preview.conflicts[row]
        self._baseline_button.setEnabled(True)
        self._incoming_button.setEnabled(True)
        self._details.setPlainText(self._format_conflict(conflict))
        if callable(self._on_conflict_selected):
            self._on_conflict_selected(conflict)

    @staticmethod
    def _format_conflict(conflict: ProjectMergeConflict) -> str:
        values = {
            "path": conflict.path,
            "classification": conflict.kind.value,
            "ancestor": (
                _plain(conflict.ancestor_value) if conflict.ancestor_exists else "<absent>"
            ),
            "baseline": (
                _plain(conflict.baseline_value) if conflict.baseline_exists else "<absent>"
            ),
            "incoming": (
                _plain(conflict.incoming_value) if conflict.incoming_exists else "<absent>"
            ),
        }
        return json.dumps(values, indent=2, ensure_ascii=False, allow_nan=False)

    def _apply_merge(self) -> None:
        callback = self._on_apply_merge
        if not callable(callback) or not self.is_complete:
            return
        try:
            candidate = self.resolved_candidate()
            callback(candidate)
        except Exception as exc:
            self._decision_status.setText(
                f"Merge was not activated: {type(exc).__name__}: {exc}"
            )
            return
        self._decision_status.setText(
            "Validated merge activated. Save the project to persist the two-parent revision."
        )
        self.accept()

    def _choose(self, choice: ProjectMergeResolutionChoice) -> None:
        row = self._conflict_list.currentRow()
        if row < 0 or row >= len(self._preview.conflicts):
            return
        conflict = self._preview.conflicts[row]
        decision = ProjectMergeResolutionDecision(conflict.path, choice)
        self._decisions[conflict.path] = decision
        item = self._conflict_list.item(row)
        item.setText(
            f"✓  {conflict.kind.value.upper()}  {conflict.path}  [{choice.value.upper()}]"
        )
        if callable(self._on_decision):
            self._on_decision(decision)
        self._update_decision_status()
        self._show_conflict(row)

    def _update_decision_status(self) -> None:
        total = len(self._preview.conflicts)
        selected = len(self._decisions)
        self._decision_status.setText(
            f"Resolved {selected} of {total} conflicts. "
            + ("Candidate can proceed to detached validation." if selected == total else
               "Choose Baseline or Incoming for each remaining conflict.")
        )
        self._apply_button.setEnabled(
            callable(self._on_apply_merge) and selected == total
        )


__all__ = ["ProjectMergeSandboxDialog"]
