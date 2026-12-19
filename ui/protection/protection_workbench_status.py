"""Persistent read-only diagnostics and status for the Protection workbench.

All values are projected from Application read models. This module owns no
relay state, protection evaluation, command dispatch, or engineering logic.
"""
from __future__ import annotations

from typing import Any

from ui.core.qt import QGroupBox, QLabel, QVBoxLayout, QWidget


def _active_project_scope(application: Any) -> tuple[str, int] | None:
    """Return the active project identity used to scope a read-model projection."""
    try:
        lifecycle = application.project_lifecycle
        context = lifecycle.context
        if (
            not lifecycle.has_project
            or lifecycle.state != "ACTIVE"
            or context is None
        ):
            return None
        generation = int(lifecycle.activation_generation)
        if generation <= 0:
            return None
        return str(context.project_id), generation
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return None


def _project_scope_is_current(application: Any, scope: tuple[str, int]) -> bool:
    return _active_project_scope(application) == scope


class ProtectionDiagnosticsPanel(QGroupBox):
    """Show durable Protection execution outcomes and configuration gaps."""

    def __init__(self, *, application: Any, parent: QWidget | None = None) -> None:
        super().__init__("Protection Diagnostics", parent)
        self._application = application
        self._summary = QLabel("Protection diagnostics have not been refreshed.", self)
        self._summary.setWordWrap(True)
        self._runtime_restore = QLabel("Saved timer state: not refreshed.", self)
        self._runtime_restore.setWordWrap(True)
        self._runtime_restore.setObjectName("ProtectionRuntimeRestoreStatus")
        layout = QVBoxLayout(self)
        layout.addWidget(self._summary)
        layout.addWidget(self._runtime_restore)
        self.refresh()

    def refresh(self) -> None:
        scope = _active_project_scope(self._application)
        if scope is None:
            self._summary.setText("No active project. Protection diagnostics are unavailable.")
            self._runtime_restore.setText("Saved timer state: unavailable without an active project.")
            return
        try:
            runtime_status = self._application.read_protection_runtime_restore_status()
            state = str(runtime_status.get("status", "UNKNOWN"))
            pending_count = int(runtime_status.get("pending_snapshot_count", 0))
            element_ids = tuple(runtime_status.get("element_ids", ()))
            state_messages = {
                "NO_PENDING_RUNTIME_STATE": "No saved ANSI 24/32 timer state requires restoration.",
                "PENDING_AUTHENTICATED_ACQUISITION": "Waiting for authenticated acquisition samples. Protection evaluation remains gated until the saved timer state is restored or explicitly dispositioned.",
                "RESTORED": "Saved Protection timer state restored against the authenticated live acquisition baseline.",
                "REJECTED_INCOMPATIBLE_SNAPSHOT": "Saved timer state is incompatible with the active project/acquisition identity. Evaluation remains blocked; an independently authenticated operator disposition is required.",
                "DISCARDED_REINITIALIZED": "An authorized operator disposition discarded the incompatible timer snapshot. Fresh authenticated samples must establish new timer baselines.",
            }
            state_detail = state_messages.get(state, f"Protection timer restore state: {state}.")
            if pending_count:
                state_detail += f" Pending snapshots: {pending_count}."
            if element_ids:
                state_detail += " Affected elements: " + ", ".join(element_ids[:12]) + "."
            runtime_text = (
                f"Saved timer state · Project {runtime_status.get('project_id')} · "
                f"Activation {runtime_status.get('activation_generation')}\n{state_detail}"
            )

            protection = self._application.read_protection()
            configurations = self._application.read_protection_function_configurations()
            relay_ids = {str(relay.object_id) for relay in protection.relays}
            configured_relay_ids = {str(item.relay_id) for item in configurations} & relay_ids
            unconfigured = [
                str(getattr(relay, "name", relay.object_id))
                for relay in protection.relays
                if str(relay.object_id) not in configured_relay_ids
            ]
            lines = [
                f"Project: {scope[0]}",
                f"Registered relays: {len(protection.relays)}",
                f"Configured relays: {len(configured_relay_ids)}",
            ]
            if unconfigured:
                lines.append(
                    "Relays without a function configuration: " + ", ".join(unconfigured)
                )

            recent = self._application.read_protection_execution_audit(
                project_id=scope[0], limit=500
            )
            if not recent:
                lines.append("Execution audit: no durable Protection cycle is recorded for this project.")
            else:
                cycle_id = recent[0].cycle_id
                records = self._application.read_protection_execution_audit_cycle(
                    project_id=scope[0], cycle_id=cycle_id
                )
                outcomes = tuple(
                    record for record in records
                    if record.record_type == "ELEMENT_CYCLE_OUTCOME"
                )
                lines.append(f"Latest durable cycle: {cycle_id}")
                if not outcomes:
                    lines.append("The latest cycle contains no per-element outcome records.")
                else:
                    lines.append("Per-element outcomes (read-only):")
                    for record in outcomes:
                        payload = record.payload or {}
                        element_id = record.element_id or record.record_key or "unknown element"
                        function_code = payload.get("function_code") or record.function_code or "unknown"
                        status = record.status or "unknown"
                        category = payload.get("failure_category", "none")
                        details = tuple(payload.get("diagnostics", ()))
                        if not details:
                            abort_reason = payload.get("cycle_abort_reason")
                            if abort_reason and abort_reason != "not_applicable":
                                details = (str(abort_reason),)
                        detail_text = "; ".join(str(item) for item in details if item)[:400]
                        line = f"{element_id} · ANSI {function_code}: {status} [{category}]"
                        if detail_text:
                            line += f" — {detail_text}"
                        lines.append(line)
            if not _project_scope_is_current(self._application, scope):
                return
            self._runtime_restore.setText(runtime_text)
            self._summary.setText("\n".join(lines))
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            if _project_scope_is_current(self._application, scope):
                self._summary.setText(
                    f"Protection diagnostics unavailable: {type(exc).__name__}: {exc}"
                )


class ProtectionStatusPanel(QGroupBox):
    """Show project-scoped relay/configuration and decision status."""

    def __init__(
        self,
        *,
        application: Any,
        selection_manager: Any,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("Protection Status", parent)
        self._application = application
        self._selection_manager = selection_manager
        self._summary = QLabel("Protection status has not been refreshed.", self)
        self._summary.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(self._summary)
        self._selection_manager.selection_changed.connect(self._on_selection_changed)
        self.refresh()

    def _on_selection_changed(self, _selected: Any) -> None:
        self.refresh()

    def dispose(self) -> None:
        try:
            self._selection_manager.selection_changed.disconnect(self._on_selection_changed)
        except (RuntimeError, TypeError):
            pass

    def refresh(self) -> None:
        scope = _active_project_scope(self._application)
        if scope is None:
            self._summary.setText("No active project · Protection is idle.")
            return
        try:
            protection = self._application.read_protection()
            configurations = self._application.read_protection_function_configurations()
            relay_ids = {str(relay.object_id) for relay in protection.relays}
            configured = {str(item.relay_id) for item in configurations} & relay_ids
            trip_requests = 0
            invalid_decisions = 0
            blocked_decisions = 0
            for relay in protection.relays:
                decisions = tuple(getattr(relay, "element_decisions", ()) or ())
                if not decisions:
                    decision = getattr(relay, "decision", None)
                    decisions = (decision,) if decision is not None else ()
                for decision in decisions:
                    trip_requests += int(bool(getattr(decision, "trip_request", False)))
                    invalid_decisions += int(not bool(getattr(decision, "valid", True)))
                    blocked_decisions += int(bool(getattr(decision, "blocked", False)))

            selected = tuple(str(item) for item in (self._selection_manager.selected_ids or ()))
            selected_text = ", ".join(selected[:3]) if selected else "None"
            if len(selected) > 3:
                selected_text += f" (+{len(selected) - 3} more)"
            decision_count = sum(
                len(tuple(getattr(relay, "element_decisions", ()) or ()))
                or int(getattr(relay, "decision", None) is not None)
                for relay in protection.relays
            )
            summary = (
                f"Project: {scope[0]}\n"
                f"Relays: {len(protection.relays)} · Configured: {len(configured)} · "
                f"Not configured: {max(0, len(protection.relays) - len(configured))}\n"
                f"Projected decisions: {decision_count}\n"
                f"Trip requests: {trip_requests} · Invalid: {invalid_decisions} · Blocked: {blocked_decisions}\n"
                f"Selection: {selected_text}"
            )
            if not _project_scope_is_current(self._application, scope):
                return
            self._summary.setText(summary)
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            if _project_scope_is_current(self._application, scope):
                self._summary.setText(f"Protection status unavailable: {type(exc).__name__}: {exc}")


__all__ = ["ProtectionDiagnosticsPanel", "ProtectionStatusPanel"]
