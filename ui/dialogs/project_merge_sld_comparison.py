"""Detached, read-only side-by-side SLD comparison for project merge previews."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from ui.core.qt import QHBoxLayout, QLabel, QVBoxLayout, QWidget
from ui.canvas.canvas_composition import ReadOnlySLDViewport
from ui.sld.sld_document import SLDDocument


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _thaw(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_thaw(item) for item in value]
    return value


def _active_document(snapshot: Mapping[str, Any], factory: Callable[[str], Mapping[str, Any]] | None):
    presentations = snapshot.get("presentations")
    if not isinstance(presentations, Mapping):
        return None
    documents = presentations.get("documents")
    if not isinstance(documents, (tuple, list)):
        return None
    active_id = presentations.get("active_document_id")
    selected = next(
        (item for item in documents if isinstance(item, Mapping) and item.get("document_id") == active_id),
        None,
    )
    if selected is None:
        selected = next((item for item in documents if isinstance(item, Mapping)), None)
    if selected is None:
        return None
    return SLDDocument.from_dict(
        _thaw(selected),
        default_symbol_presentation_factory=factory,
    )


class ProjectMergeSLDComparisonWidget(QWidget):
    """Render baseline and incoming SLDs in isolated, non-interactive scenes."""

    def __init__(
        self,
        *,
        baseline_snapshot: Mapping[str, Any],
        incoming_snapshot: Mapping[str, Any],
        viewport_factory: Callable[[QWidget], ReadOnlySLDViewport],
        default_symbol_presentation_factory: Callable[[str], Mapping[str, Any]] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if not isinstance(baseline_snapshot, Mapping) or not isinstance(incoming_snapshot, Mapping):
            raise TypeError("Both merge source snapshots must be mappings.")
        if not callable(viewport_factory):
            raise TypeError("viewport_factory must be callable.")
        self.setObjectName("ProjectMergeSLDComparison")
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self._viewports: list[ReadOnlySLDViewport] = []
        for label, snapshot in (
            ("Baseline SLD", baseline_snapshot),
            ("Incoming SLD", incoming_snapshot),
        ):
            pane = QWidget(self)
            layout = QVBoxLayout(pane)
            layout.setContentsMargins(2, 2, 2, 2)
            heading = QLabel(label, pane)
            heading.setObjectName("ProjectMergeBaselineHeading" if label.startswith("Baseline") else "ProjectMergeIncomingHeading")
            layout.addWidget(heading)
            viewport = viewport_factory(pane)
            if not isinstance(viewport, ReadOnlySLDViewport):
                raise TypeError("viewport_factory must return a ReadOnlySLDViewport.")
            viewport.setParent(pane)
            layout.addWidget(viewport, 1)
            document = _active_document(snapshot, default_symbol_presentation_factory)
            if document is None:
                empty = QLabel("No SLD document in this revision.", pane)
                empty.setObjectName("ProjectMergeEmptySLD")
                layout.addWidget(empty)
                viewport.hide()
            else:
                viewport.present_document(document)
                viewport.show()
                viewport.fit_content()
            self._viewports.append(viewport)
            root.addWidget(pane, 1)
        self.setMinimumHeight(280)

    def highlight_merge_conflicts(self, entity_ids: tuple[str, ...]) -> tuple[tuple[str, ...], ...]:
        """Highlight the same exact entity identities in both isolated scenes."""
        return tuple(viewport.highlight_merge_conflicts(entity_ids) for viewport in self._viewports)

    def clear_merge_conflicts(self) -> None:
        for viewport in self._viewports:
            viewport.clear_merge_conflicts()

    def dispose(self) -> None:
        for viewport in self._viewports:
            viewport.dispose()


__all__ = ["ProjectMergeSLDComparisonWidget"]
