# ============================================================
# GridForge V2 — Line / Cable Endpoint Replacement Panel
# ============================================================

"""Engineer-facing, fail-closed paired endpoint replacement workflow."""

from __future__ import annotations

from typing import Any
from collections.abc import Mapping

from ui.core.qt import QComboBox, QFormLayout, QGroupBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget
from ui.projection.projection_state import ProjectionState
from core.model import EndpointReference, EquipmentType
from core.application.commands.connection_commands import ReplaceBranchEndpointsCommand


class BranchEndpointReplacementPanel(QWidget):
    """Select canonical Bus attachments and preview a paired branch replacement."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("BranchEndpointReplacementPanel")
        self._application: Any | None = None
        self._target: ProjectionState | None = None
        self._candidates: tuple[EndpointReference, ...] = ()
        self._awaiting_projection_refresh = False
        self._replacement_read_model: Mapping[str, Any] | None = None
        self._status = QLabel("Select a committed Line or Cable to replace its endpoints.", self)
        self._status.setWordWrap(True)
        group = QGroupBox("Line / Cable endpoint replacement", self)
        form = QFormLayout(group)
        self._from_combo = QComboBox(group)
        self._from_combo.setObjectName("BranchReplacementFromEndpoint")
        self._to_combo = QComboBox(group)
        self._to_combo.setObjectName("BranchReplacementToEndpoint")
        form.addRow("New FROM Bus attachment", self._from_combo)
        form.addRow("New TO Bus attachment", self._to_combo)
        self._preview = QLabel("Select both replacement endpoints to preview the proposed change.", group)
        self._preview.setWordWrap(True)
        self._apply = QPushButton("Review and Replace Both Endpoints", self)
        self._apply.setObjectName("ReviewBranchEndpointReplacement")
        self._apply.clicked.connect(self._confirm_replacement)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.addWidget(group)
        layout.addWidget(self._preview)
        layout.addWidget(self._apply)
        layout.addWidget(self._status)
        self._from_combo.currentIndexChanged.connect(self._refresh_preview)
        self._to_combo.currentIndexChanged.connect(self._refresh_preview)
        self.hide()

    def unbind_application(self) -> None:
        """Release the Application reference and clear project-scoped endpoint choices."""
        self._application = None
        self._replacement_read_model = None
        self.set_target(None)
        self._candidates = ()
        self._from_combo.clear()
        self._to_combo.clear()
        self._status.setText("Application is not bound.")
        self._apply.setEnabled(False)

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(getattr(application, "read_branch_endpoint_replacement", None)) or not callable(getattr(application, "execute", None)):
            raise TypeError("Application must provide read_branch_endpoint_replacement() and execute(command).")
        self._application = application
        self._refresh_candidates()

    def set_target(self, target: ProjectionState | None) -> None:
        self._target = target
        self._awaiting_projection_refresh = False
        kind = str(getattr(target, "display_type", "")).strip().lower() if target is not None else ""
        supported = target is not None and target.identity_kind == "element" and kind in {"line", "lines", "cable", "cables"}
        self.setVisible(bool(supported))
        self._apply.setEnabled(bool(supported and self._application is not None))
        if not supported:
            self._from_combo.clear()
            self._to_combo.clear()
            self._preview.setText("Select a committed Line or Cable.")
            return
        self._refresh_candidates()

    @staticmethod
    def _label(reference: EndpointReference) -> str:
        return f"Bus {reference.object_id} · {reference.attachment_id}"

    @staticmethod
    def _key(reference: EndpointReference) -> tuple[str, str]:
        return reference.object_id, str(reference.attachment_id)

    def _refresh_candidates(self) -> None:
        self._from_combo.clear()
        self._to_combo.clear()
        self._candidates = ()
        self._replacement_read_model = None
        if self._application is None or self._target is None:
            self._apply.setEnabled(False)
            return
        try:
            read_model = self._application.read_branch_endpoint_replacement(
                self._target.object_id
            )
        except (RuntimeError, TypeError, ValueError, KeyError) as exc:
            self._status.setText(f"Canonical endpoint choices unavailable: {exc}")
            self._apply.setEnabled(False)
            return
        if (
            not isinstance(read_model, Mapping)
            or read_model.get("branch_id") != self._target.object_id
            or read_model.get("branch_type") not in {"line", "cable"}
            or not isinstance(read_model.get("bus_attachment_candidates"), tuple)
        ):
            self._status.setText("Application returned an invalid branch endpoint replacement read model.")
            self._apply.setEnabled(False)
            return
        self._replacement_read_model = read_model
        candidates = {
            self._key(item): item
            for item in read_model["bus_attachment_candidates"]
            if isinstance(item, EndpointReference) and item.is_bus
        }
        self._candidates = tuple(candidates[key] for key in sorted(candidates))
        for reference in self._candidates:
            label = self._label(reference)
            self._from_combo.addItem(label, reference)
            self._to_combo.addItem(label, reference)
        enabled = len(self._candidates) >= 2 and not self._awaiting_projection_refresh
        self._apply.setEnabled(enabled)
        if len(self._candidates) < 2:
            self._status.setText(
                "At least two distinct canonical Bus attachment slots are required. "
                "No endpoint identity was inferred."
            )
        elif self._awaiting_projection_refresh:
            self._status.setText(
                "Replacement was submitted. Refresh or reselect this branch before another endpoint change."
            )
        else:
            self._status.setText(
                f"{len(self._candidates)} canonical Bus attachment slot(s) loaded "
                "from the active project's TopologySnapshot."
            )
        self._refresh_preview()

    def _refresh_preview(self, *_args: Any) -> None:
        source = self._from_combo.currentData()
        target = self._to_combo.currentData()
        if not isinstance(source, EndpointReference) or not isinstance(target, EndpointReference):
            self._preview.setText("Select both replacement endpoints to preview the proposed change.")
            return
        self._preview.setText(
            "Proposed pair:\n"
            f"FROM → {self._label(source)}\n"
            f"TO → {self._label(target)}\n"
            "Both branch endpoints will be replaced atomically; branch identity and conductor/electrical parameters remain unchanged."
        )
        self._apply.setEnabled(source != target and self._target is not None and self._application is not None and not self._awaiting_projection_refresh)

    def _confirm_replacement(self) -> None:
        target = self._target
        application = self._application
        cached = self._replacement_read_model
        if self._awaiting_projection_refresh:
            self._status.setText(
                "Replacement was submitted. Reselect the branch after the topology projection refreshes."
            )
            return
        if target is None or application is None or cached is None:
            self._status.setText(
                "Replacement is unavailable: no current branch read model or Application runtime is selected."
            )
            return
        selected_from = self._from_combo.currentData()
        selected_to = self._to_combo.currentData()
        if (
            not isinstance(selected_from, EndpointReference)
            or not isinstance(selected_to, EndpointReference)
            or not selected_from.is_bus
            or not selected_to.is_bus
            or selected_from == selected_to
        ):
            self._status.setText("Choose two distinct canonical Bus attachment references.")
            return
        try:
            current = application.read_branch_endpoint_replacement(target.object_id)
        except (RuntimeError, TypeError, ValueError, KeyError) as exc:
            self._status.setText(f"Replacement preview is stale; refresh the branch first: {exc}")
            self._apply.setEnabled(False)
            return
        scope_fields = ("project_id", "activation_generation", "topology_revision")
        if any(current.get(field) != cached.get(field) for field in scope_fields):
            self._replacement_read_model = current
            self._refresh_candidates()
            self._status.setText(
                "Project activation or topology changed after preview. Review the refreshed endpoints before retrying."
            )
            return
        if (
            current.get("expected_from_endpoint_id") != cached.get("expected_from_endpoint_id")
            or current.get("expected_to_endpoint_id") != cached.get("expected_to_endpoint_id")
            or current.get("current_from") != cached.get("current_from")
            or current.get("current_to") != cached.get("current_to")
        ):
            self._replacement_read_model = current
            self._refresh_candidates()
            self._status.setText(
                "A branch endpoint changed after preview. The replacement was not submitted; review the refreshed endpoints."
            )
            return
        if selected_from not in current.get("bus_attachment_candidates", ()) or selected_to not in current.get("bus_attachment_candidates", ()):
            self._status.setText("A selected Bus attachment is no longer present in the active TopologySnapshot.")
            self._refresh_candidates()
            return
        kind = str(current["branch_type"])
        equipment_type = EquipmentType.LINE if kind == "line" else EquipmentType.CABLE
        from_terminal = EndpointReference.terminal(
            equipment_type=equipment_type,
            equipment_id=target.object_id,
            terminal_role="FROM",
        )
        to_terminal = EndpointReference.terminal(
            equipment_type=equipment_type,
            equipment_id=target.object_id,
            terminal_role="TO",
        )
        current_from = current["current_from"]
        current_to = current["current_to"]
        if not isinstance(current_from, EndpointReference) or not isinstance(current_to, EndpointReference):
            self._status.setText("Current endpoint identities are unavailable; replacement is blocked.")
            return
        summary = (
            f"Branch: {kind.title()} {target.object_id}\n\n"
            f"Current FROM: {self._label(current_from)}\n"
            f"Proposed FROM: {self._label(selected_from)}\n\n"
            f"Current TO: {self._label(current_to)}\n"
            f"Proposed TO: {self._label(selected_to)}\n\n"
            "Both endpoints will be replaced in one Application transaction. "
            "The branch identity and electrical/conductor configuration are preserved."
        )
        answer = QMessageBox.question(
            self,
            "Confirm Line / Cable endpoint replacement",
            summary,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            self._status.setText("Endpoint replacement cancelled; no changes committed.")
            return
        try:
            command = ReplaceBranchEndpointsCommand(
                from_terminal=from_terminal,
                to_terminal=to_terminal,
                expected_from_endpoint_id=str(current["expected_from_endpoint_id"]),
                expected_to_endpoint_id=str(current["expected_to_endpoint_id"]),
                target_from=selected_from,
                target_to=selected_to,
            )
            result = application.execute(command)
        except (RuntimeError, TypeError, ValueError, KeyError) as exc:
            self._status.setText(f"Endpoint replacement rejected; no changes committed: {exc}")
            return
        if not bool(getattr(result, "success", False)):
            self._status.setText(
                "Endpoint replacement rejected; no changes committed: "
                + str(getattr(result, "message", "Application command failed."))
            )
            return
        self._awaiting_projection_refresh = True
        self._apply.setEnabled(False)
        self._status.setText(
            "Both endpoints replaced through one Application transaction. "
            "Reselect this branch after the topology projection refreshes."
        )


__all__ = ["BranchEndpointReplacementPanel"]
