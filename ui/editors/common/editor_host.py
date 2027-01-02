# ============================================================
# File: ui/editors/common/editor_host.py
# GridForge V2 — Engineering Editor Host
# Author: Subhendu Mishra
# ============================================================

"""Qt realization of the canonical Area → Editor → Region composition."""

from __future__ import annotations

from types import MappingProxyType

from typing import Any

from ui.styling import resolve_style_tokens
from ui.core.qt import QFrame, QGraphicsView, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget


class EngineeringEditorHost(QWidget):
    """Presentation-only host for active Area, Editor and Region context."""

    def __init__(self, *, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._editors: dict[str, QWidget] = {}
        # Retain the last failed teardown phase while its widget remains
        # registered, so callers can distinguish normal editors from cleanup
        # requiring an explicit retry.
        self._editor_teardown_status: dict[str, str] = {}
        self._editor_deactivation_retry_steps: dict[str, set[str]] = {}
        self._editor_unregistration_in_progress: set[str] = set()
        self._editor_deactivation_in_progress: set[str] = set()
        self._editor_removal_completed_steps: dict[str, set[str]] = {}
        self._shutdown_requested = False
        self._shutdown_complete = False
        self._shutdown_in_progress = False
        self._editor_context: Any | None = None
        self._active_area: Any | None = None
        self._active_editor_id: str | None = None
        self._active_region_id: str | None = None
        self._maximized_area_id: str | None = None
        self._stack = QStackedWidget(self)
        self._stack.setObjectName("GridForgeEditorStack")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

    @property
    def editor_ids(self) -> tuple[str, ...]:
        return tuple(self._editors)

    @property
    def shutdown_started(self) -> bool:
        """Whether the host has closed its editor registration/activation gate."""
        return self._shutdown_requested

    @property
    def shutdown_complete(self) -> bool:
        """Whether every registered editor has completed host-owned teardown."""
        return self._shutdown_complete

    @property
    def shutdown_progress(self) -> MappingProxyType:
        """Return a detached snapshot of host shutdown state without advancing it."""
        return MappingProxyType({
            "started": self._shutdown_requested,
            "in_progress": self._shutdown_in_progress,
            "complete": self._shutdown_complete,
            "registered_editor_ids": tuple(self._editors),
            "editor_teardown_status": tuple(
                (editor_id, self._editor_teardown_status.get(editor_id))
                for editor_id in self._editors
            ),
            "deactivation_retry_steps": tuple(
                (editor_id, tuple(sorted(steps)))
                for editor_id, steps in self._editor_deactivation_retry_steps.items()
            ),
            "removal_completed_steps": tuple(
                (editor_id, tuple(sorted(steps)))
                for editor_id, steps in self._editor_removal_completed_steps.items()
            ),
        })

    def shutdown(self) -> None:
        """Tear down all editors; a failed phase remains registered for retry."""
        if self._shutdown_complete:
            return
        if self._shutdown_in_progress:
            raise RuntimeError("EngineeringEditorHost.shutdown() is already in progress.")
        self._shutdown_requested = True
        self._shutdown_in_progress = True
        try:
            # Reverse registration order so later workspaces release their
            # owned resources before the editors they may depend on.
            for editor_id in reversed(tuple(self._editors)):
                try:
                    self.unregister_editor(editor_id)
                except BaseException as exc:
                    phase = self._editor_teardown_status.get(editor_id, "unknown")
                    try:
                        exc.add_note(
                            f"EngineeringEditorHost shutdown editor={editor_id!r}, "
                            f"teardown_phase={phase!r}."
                        )
                    except BaseException:
                        pass
                    raise
            self._shutdown_complete = not self._editors
        finally:
            self._shutdown_in_progress = False

    @property
    def active_editor_id(self) -> str | None:
        return self._active_editor_id

    def editor_teardown_status(self, editor_id: str) -> str | None:
        """Return the current teardown phase, or None when no cleanup is pending."""
        if editor_id not in self._editors:
            return None
        return self._editor_teardown_status.get(editor_id)

    @property
    def active_area(self) -> Any | None:
        return self._active_area

    @property
    def editor_context(self) -> Any | None:
        return self._editor_context

    @property
    def maximized_area_id(self) -> str | None:
        return self._maximized_area_id

    @property
    def active_region_widget(self) -> QWidget | None:
        """Return the realized widget for the active Region, when available."""
        if self._active_editor_id is None or self._active_region_id is None:
            return None
        editor = self._editors.get(self._active_editor_id)
        resolver = getattr(editor, "region_widget", None) if editor is not None else None
        return resolver(self._active_region_id) if callable(resolver) else None

    def unregister_editor(self, editor_id: str) -> QWidget | None:
        """Permanently remove an editor after invoking its owned teardown contract."""
        widget = self._editors.get(editor_id)
        if widget is None:
            return None
        if editor_id in self._editor_unregistration_in_progress:
            raise RuntimeError(f"Editor {editor_id!r} is already being unregistered.")
        self._editor_unregistration_in_progress.add(editor_id)
        try:
            if editor_id == self._active_editor_id:
                self._editor_teardown_status[editor_id] = "deactivating"
                try:
                    self.deactivate()
                except BaseException:
                    self._editor_teardown_status[editor_id] = "deactivation_failed"
                    raise
            elif self._editor_deactivation_retry_steps.get(editor_id):
                self._editor_teardown_status[editor_id] = "deactivating"
                try:
                    self._retry_editor_deactivation(editor_id, widget)
                except BaseException:
                    self._editor_teardown_status[editor_id] = "deactivation_failed"
                    raise
            completed = self._editor_removal_completed_steps.setdefault(editor_id, set())
            if "dispose" not in completed:
                self._editor_teardown_status[editor_id] = "disposing"
                dispose = getattr(widget, "dispose_editor", None)
                if callable(dispose):
                    try:
                        dispose()
                    except BaseException:
                        self._editor_teardown_status[editor_id] = "disposal_failed"
                        raise
                completed.add("dispose")
            if "remove_from_stack" not in completed:
                self._editor_teardown_status[editor_id] = "removing_from_stack"
                try:
                    self._stack.removeWidget(widget)
                except BaseException:
                    self._editor_teardown_status[editor_id] = "stack_removal_failed"
                    raise
                completed.add("remove_from_stack")
            if "detach_parent" not in completed:
                self._editor_teardown_status[editor_id] = "detaching"
                try:
                    widget.setParent(None)
                except BaseException:
                    self._editor_teardown_status[editor_id] = "detachment_failed"
                    raise
                completed.add("detach_parent")
            self._editors.pop(editor_id, None)
            self._editor_teardown_status.pop(editor_id, None)
            self._editor_deactivation_retry_steps.pop(editor_id, None)
            self._editor_removal_completed_steps.pop(editor_id, None)
            return widget
        finally:
            self._editor_unregistration_in_progress.discard(editor_id)

    @staticmethod
    def _is_editor_disposed(widget: QWidget) -> bool:
        state = getattr(widget, "is_disposed", False)
        return bool(state() if callable(state) else state)

    def register_editor(self, editor_id: str, widget: QWidget) -> None:
        if not isinstance(editor_id, str) or not editor_id.strip():
            raise ValueError("editor_id must be a non-empty string.")
        if not isinstance(widget, QWidget):
            raise TypeError("widget must be QWidget.")
        if self._is_editor_disposed(widget):
            raise RuntimeError(f"Cannot register disposed editor: {editor_id!r}.")
        if self._shutdown_requested:
            raise RuntimeError("Cannot register editors after host shutdown has started.")
        if editor_id in self._editors:
            raise ValueError(f"Editor already registered: {editor_id!r}")
        if (
            editor_id in self._editor_unregistration_in_progress
            or editor_id in self._editor_removal_completed_steps
            or editor_id in self._editor_teardown_status
            or editor_id in self._editor_deactivation_retry_steps
        ):
            raise RuntimeError(
                f"Editor identity {editor_id!r} still has pending lifecycle state."
            )
        if any(registered is widget for registered in self._editors.values()):
            raise ValueError("The same editor widget cannot be registered under multiple identities.")
        # Qt may mutate parent/stack ownership before reporting an insertion
        # failure. Keep the original parent so a failed registration can be
        # rolled back without silently transferring widget ownership.
        original_parent = widget.parent()
        try:
            self._stack.addWidget(widget)
        except BaseException as insertion_error:
            rollback_error: BaseException | None = None
            try:
                self._stack.removeWidget(widget)
            except BaseException as exc:
                rollback_error = exc
                self._editors[editor_id] = widget
                self._editor_teardown_status[editor_id] = "registration_rollback_failed"
            else:
                self._editor_removal_completed_steps.setdefault(editor_id, set()).add(
                    "remove_from_stack"
                )
                try:
                    widget.setParent(original_parent)
                except BaseException as exc:
                    rollback_error = exc
                    self._editors[editor_id] = widget
                    self._editor_teardown_status[editor_id] = "registration_rollback_failed"
            if rollback_error is not None:
                add_note = getattr(insertion_error, "add_note", None)
                if callable(add_note):
                    add_note(
                        "Editor stack insertion failed and rollback also failed; "
                        f"the editor remains registered for explicit teardown: {rollback_error!r}"
                    )
            else:
                self._editor_removal_completed_steps.pop(editor_id, None)
            raise
        self._editors[editor_id] = widget

    def activate(
        self,
        editor_id: str,
        *,
        area: Any | None = None,
        region_id: str | None = None,
        context: Any | None = None,
    ) -> None:
        widget = self._editors.get(editor_id)
        if widget is None:
            raise KeyError(f"Unknown editor: {editor_id!r}")
        if self._shutdown_requested:
            raise RuntimeError("Cannot activate editors after host shutdown has started.")
        if self._is_editor_disposed(widget):
            raise RuntimeError(f"Cannot activate disposed editor: {editor_id!r}.")
        pending_teardown = next(
            (
                (
                    pending_editor_id,
                    self._editor_teardown_status.get(pending_editor_id)
                    or ("unregistration_in_progress" if pending_editor_id in self._editor_unregistration_in_progress else "removal_incomplete"),
                )
                for pending_editor_id in self._editors
                if self._editor_teardown_status.get(pending_editor_id) is not None
                or self._editor_deactivation_retry_steps.get(pending_editor_id)
                or pending_editor_id in self._editor_unregistration_in_progress
                or pending_editor_id in self._editor_removal_completed_steps
            ),
            None,
        )
        if pending_teardown is not None:
            pending_editor_id, status = pending_teardown
            raise RuntimeError(
                f"Cannot activate editor {editor_id!r} while editor "
                f"{pending_editor_id!r} teardown is incomplete ({status})."
            )
        previous_id = self._active_editor_id
        previous_context = self._editor_context
        previous_widget = self._editors.get(previous_id or "")
        previous_workspace = getattr(previous_context, "workspace", None)
        next_workspace = getattr(context, "workspace", None)

        # Validate and prepare the candidate before disturbing the active editor.
        if context is not None and getattr(context, "editor", None) is not None:
            canonical_editor_id = getattr(context.editor, "editor_id", editor_id)
            if canonical_editor_id != editor_id:
                raise ValueError(f"Editor activation ID {editor_id!r} does not match context editor {canonical_editor_id!r}.")
            if area is not None and getattr(context, "area", None) is not area and getattr(context.area, "area_id", None) != getattr(area, "area_id", None):
                raise ValueError("EditorContext area does not match the activated Area.")
            if region_id is not None and getattr(context, "region", None) is not None and getattr(context.region, "region_id", None) != region_id:
                raise ValueError("EditorContext region does not match the activated Region.")
            workspace_id = getattr(context, "workspace", None)
            if workspace_id is None or not isinstance(workspace_id, str) or not workspace_id.strip():
                raise ValueError("EditorContext must identify the active workspace.")
        resolved_region_id = region_id or self._default_region_id(widget)
        if resolved_region_id is not None:
            resolver = getattr(widget, "region_widget", None)
            if not callable(resolver) or resolver(resolved_region_id) is None:
                raise KeyError(f"Editor {editor_id!r} does not realize Region {resolved_region_id!r}.")
        if context is not None and callable(getattr(context, "with_updates", None)):
            context = context.with_updates(view_state=self._read_view_state(widget))
        configure = getattr(widget, "apply_editor_definition", None)
        if callable(configure) and context is not None and getattr(context, "editor", None) is not None:
            configure(context.editor)
        apply_context = getattr(widget, "set_editor_context", None)
        if callable(apply_context):
            apply_context(context)

        # Maximization belongs to the outgoing Area. Restore it before changing
        # the active Area/editor, and never publish stale maximize metadata.
        maximized_area_id = self._maximized_area_id
        next_area_id = getattr(area, "area_id", None)
        leaving_maximized_area = maximized_area_id is not None and (
            previous_id != editor_id
            or (previous_workspace is not None and next_workspace is not None and previous_workspace != next_workspace)
            or next_area_id != maximized_area_id
        )
        if leaving_maximized_area:
            restore_presentation = getattr(previous_widget, "set_presentation_maximized", None)
            if callable(restore_presentation):
                try:
                    restore_presentation(False)
                except BaseException as presentation_error:
                    self._maximized_area_id = None
                    self.setProperty("gridforge_area_maximized", False)
                    try:
                        restore_presentation(False)
                    except BaseException as rollback_error:
                        if previous_id is not None:
                            self._editor_deactivation_retry_steps.setdefault(previous_id, set()).add("presentation")
                            self._editor_teardown_status[previous_id] = "deactivation_failed"
                        add_note = getattr(presentation_error, "add_note", None)
                        if callable(add_note):
                            add_note(f"Outgoing editor presentation rollback also failed: {rollback_error!r}")
                    raise
            self._maximized_area_id = None
            self.setProperty("gridforge_area_maximized", False)

        # Project-scoped canvas cleanup belongs to the committed
        # ProjectWorkspaceChanged projection handler. Activation may roll back,
        # so this host must not duplicate project/document cleanup.
        leaving_editor = previous_widget is not None and (
            previous_id != editor_id
            or (previous_workspace is not None and next_workspace is not None and previous_workspace != next_workspace)
        )
        if leaving_editor:
            deactivate_workspace = getattr(previous_widget, "deactivate_workspace", None)
            if callable(deactivate_workspace):
                try:
                    deactivate_workspace()
                except BaseException:
                    # Teardown may have partially released the outgoing editor.
                    # Retain an explicit retry phase and block all later activation.
                    if previous_id is not None:
                        self._editor_deactivation_retry_steps.setdefault(previous_id, set()).add("workspace")
                        self._editor_teardown_status[previous_id] = "deactivation_failed"
                    self._stack.setCurrentIndex(-1)
                    self._clear_active_identity()
                    raise

        self._stack.setCurrentWidget(widget)
        self._active_editor_id = editor_id
        self._active_area = area
        self._active_region_id = resolved_region_id
        self._editor_context = context

    @staticmethod
    def _read_view_state(widget: QWidget) -> dict[str, object]:
        view = widget if isinstance(widget, QGraphicsView) else widget.findChild(QGraphicsView)
        if view is None:
            return {
                "zoom": None,
                "pan": None,
                "grid_visibility": getattr(widget, "grid_visible", None),
                "snap_state": getattr(widget, "snap_enabled", None),
                "overlay_state": getattr(widget, "overlay_state", None),
                "routing_preferences": getattr(widget, "routing_preferences", None),
                "display_preferences": getattr(widget, "display_preferences", None),
            }
        return {
            "zoom": float(view.transform().m11()),
            "pan": (int(view.horizontalScrollBar().value()), int(view.verticalScrollBar().value())),
            "grid_visibility": getattr(widget, "grid_visible", None),
            "snap_state": getattr(widget, "snap_enabled", None),
            "overlay_state": getattr(widget, "overlay_state", None),
            "routing_preferences": getattr(widget, "routing_preferences", None),
            "display_preferences": getattr(widget, "display_preferences", None),
        }

    @staticmethod
    def _default_region_id(widget: QWidget) -> str | None:
        resolver = getattr(widget, "default_region_id", None)
        value = resolver() if callable(resolver) else getattr(widget, "DEFAULT_REGION_ID", None)
        return str(value) if value is not None else None

    def _clear_active_identity(self) -> None:
        """Drop host metadata when the active editor realization is no longer trustworthy."""
        self._active_editor_id = None
        self._active_area = None
        self._active_region_id = None
        self._editor_context = None
        self._maximized_area_id = None
        self.setProperty("gridforge_area_maximized", False)

    def deactivate(self) -> None:
        """Deactivate the active editor and retain any failed cleanup phases."""
        editor_id = self._active_editor_id
        if editor_id is not None and editor_id in self._editor_deactivation_in_progress:
            raise RuntimeError(f"Editor {editor_id!r} deactivation is already in progress.")
        widget = self._editors.get(editor_id or "")
        restore_presentation = getattr(widget, "set_presentation_maximized", None) if widget is not None else None
        deactivate_workspace = getattr(widget, "deactivate_workspace", None) if widget is not None else None
        retry_steps = self._editor_deactivation_retry_steps.setdefault(editor_id, set()) if editor_id is not None else set()
        if editor_id is not None:
            self._editor_deactivation_in_progress.add(editor_id)
            self._editor_teardown_status[editor_id] = "deactivating"
        first_error: BaseException | None = None
        try:
            if self._maximized_area_id is not None and callable(restore_presentation):
                try:
                    restore_presentation(False)
                    retry_steps.discard("presentation")
                except BaseException as exc:
                    retry_steps.add("presentation")
                    first_error = exc
            if callable(deactivate_workspace):
                try:
                    deactivate_workspace()
                    retry_steps.discard("workspace")
                except BaseException as exc:
                    retry_steps.add("workspace")
                    if first_error is None:
                        first_error = exc
                    else:
                        add_note = getattr(first_error, "add_note", None)
                        if callable(add_note):
                            add_note(f"Editor workspace teardown also failed: {exc!r}")
            if not retry_steps and editor_id is not None:
                self._editor_deactivation_retry_steps.pop(editor_id, None)
        finally:
            # Presentation teardown is an independently retryable phase. A
            # Qt stack failure must not skip identity clearing or release the
            # re-entrancy guard.
            try:
                self._stack.setCurrentIndex(-1)
            except BaseException as exc:
                if editor_id is not None:
                    retry_steps.add("stack")
                if first_error is None:
                    first_error = exc
                else:
                    add_note = getattr(first_error, "add_note", None)
                    if callable(add_note):
                        add_note(f"Editor stack presentation cleanup also failed: {exc!r}")
            finally:
                try:
                    self._clear_active_identity()
                finally:
                    if editor_id is not None:
                        self._editor_deactivation_in_progress.discard(editor_id)
                        if first_error is None and not retry_steps:
                            if self._editor_teardown_status.get(editor_id) == "deactivating":
                                self._editor_teardown_status.pop(editor_id, None)
        if first_error is not None:
            if editor_id is not None and retry_steps:
                self._editor_teardown_status[editor_id] = "deactivation_failed"
            raise first_error

    def _retry_editor_deactivation(self, editor_id: str, widget: QWidget) -> None:
        """Retry only deactivation phases that failed before host identity cleared."""
        pending = self._editor_deactivation_retry_steps.get(editor_id)
        if not pending:
            return
        first_error: BaseException | None = None
        if "presentation" in pending:
            restore_presentation = getattr(widget, "set_presentation_maximized", None)
            if callable(restore_presentation):
                try:
                    restore_presentation(False)
                    pending.discard("presentation")
                except BaseException as exc:
                    first_error = exc
            else:
                pending.discard("presentation")
        if "workspace" in pending:
            deactivate_workspace = getattr(widget, "deactivate_workspace", None)
            if callable(deactivate_workspace):
                try:
                    deactivate_workspace()
                    pending.discard("workspace")
                except BaseException as exc:
                    if first_error is None:
                        first_error = exc
                    else:
                        add_note = getattr(first_error, "add_note", None)
                        if callable(add_note):
                            add_note(f"Workspace deactivation retry also failed: {exc!r}")
            else:
                pending.discard("workspace")
        if "stack" in pending:
            try:
                self._stack.setCurrentIndex(-1)
                pending.discard("stack")
            except BaseException as exc:
                if first_error is None:
                    first_error = exc
                else:
                    add_note = getattr(first_error, "add_note", None)
                    if callable(add_note):
                        add_note(f"Editor stack presentation retry also failed: {exc!r}")
        if not pending:
            self._editor_deactivation_retry_steps.pop(editor_id, None)
            if self._editor_teardown_status.get(editor_id) == "deactivation_failed":
                self._editor_teardown_status.pop(editor_id, None)
        elif first_error is not None:
            self._editor_teardown_status[editor_id] = "deactivation_failed"
        if first_error is not None:
            raise first_error

    def set_editor_context(self, context: Any | None) -> None:
        """Install the current immutable EditorContext snapshot."""
        self._editor_context = context

    def set_area_maximized(self, area_id: str | None, maximized: bool) -> None:
        if maximized:
            if not isinstance(area_id, str) or not area_id.strip():
                raise ValueError("area_id is required when maximizing an Area.")
            if self._active_area is not None and getattr(self._active_area, "area_id", area_id) != area_id:
                raise RuntimeError(f"Area {area_id!r} is not the active Area.")

        # Apply editor presentation before publishing host metadata. A callback
        # may fail after a partial widget change; clear the claim and attempt restore.
        editor = self._editors.get(self._active_editor_id or "")
        apply_presentation_state = getattr(editor, "set_presentation_maximized", None)
        if callable(apply_presentation_state):
            try:
                apply_presentation_state(bool(maximized))
            except BaseException as activation_error:
                self._maximized_area_id = None
                self.setProperty("gridforge_area_maximized", False)
                try:
                    apply_presentation_state(False)
                except BaseException as restore_error:
                    add_note = getattr(activation_error, "add_note", None)
                    if callable(add_note):
                        add_note(f"Editor presentation rollback also failed: {restore_error!r}")
                raise

        self._maximized_area_id = area_id if maximized else None
        self.setProperty("gridforge_area_maximized", bool(maximized))

    def widget(self, editor_id: str) -> QWidget | None:
        return self._editors.get(editor_id)


class EditorRegionFrame(QFrame):
    """Reusable Qt realization of one logical Region."""

    def __init__(self, title: str = "", *, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(f"GridForgeRegion_{title.lower().replace(' ', '_') or 'region'}")
        tokens = resolve_style_tokens()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(tokens.space_xs_px, tokens.space_xs_px, tokens.space_xs_px, tokens.space_xs_px)
        self._title_label = None
        if title:
            label = QLabel(title, self)
            label.setObjectName("GridForgeRegionTitle")
            layout.addWidget(label)
            self._title_label = label
        self._content = QVBoxLayout()
        layout.addLayout(self._content)

    @property
    def contained_widget(self) -> QWidget | None:
        """Return the widget currently mounted in this Region frame."""
        for index in range(self._content.count()):
            item = self._content.itemAt(index)
            widget = item.widget() if item is not None else None
            if widget is not None:
                return widget
        return None

    def set_title_visible(self, visible: bool) -> None:
        if self._title_label is not None:
            self._title_label.setVisible(bool(visible))

    def set_widget(self, widget: QWidget) -> None:
        if not isinstance(widget, QWidget):
            raise TypeError("widget must be QWidget.")
        while self._content.count():
            item = self._content.takeAt(0)
            old = item.widget()
            if old is not None:
                old.setParent(None)
        self._content.addWidget(widget)


__all__ = ["EngineeringEditorHost", "EditorRegionFrame"]
