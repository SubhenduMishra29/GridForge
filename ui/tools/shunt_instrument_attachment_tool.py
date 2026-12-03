"""Dedicated two-endpoint PT/CVT primary shunt attachment interaction."""

from __future__ import annotations

from typing import Any, Mapping
from uuid import uuid4

from core.application.commands.insertion_commands import AttachShuntInstrumentCommand
from core.application.commands.draft_commands import CreateDraftShuntInstrumentCommand
from core.application.draft.network import DraftEndpointReference
from ui.canvas.canvas_hit import CanvasHitKind
from ui.canvas.symbol_preview_item import SymbolPreviewItem
from ui.core.qt import QGraphicsLineItem, QLineF, QPointF
from ui.core.snap_system import SnapIntent, SnapType
from ui.styling.presentation_style import VisualState, visual_pen

from .endpoint_identity_adapter import EndpointIdentityAdapter
from .tool_base import ToolBase


class ShuntInstrumentAttachmentTool(ToolBase):
    """Attach PT/CVT primary terminals across two selected Core endpoints.

    This is deliberately not a placement tool or a series-insertion tool.
    It never accepts a Simple Wire hit and never supplies a connection_id.
    """

    TOOL_ID = "shunt-instrument-attachment"

    def __init__(
        self,
        controller: Any,
        *,
        application: Any,
        selection_manager: Any,
        snap_system: Any,
        equipment_type: str,
        symbol_id: str,
        preview_layer: Any = None,
        symbol_registry: Any = None,
        creation_parameters: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(
            controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
        )
        normalized_type = str(equipment_type).strip().lower()
        if normalized_type not in {"potential_transformer", "cvt"}:
            raise ValueError("Shunt attachment supports potential_transformer or cvt only.")
        if not isinstance(symbol_id, str) or not symbol_id.strip():
            raise ValueError("symbol_id must be a non-empty string.")
        if creation_parameters is not None and not isinstance(creation_parameters, Mapping):
            raise TypeError("creation_parameters must be a mapping or None.")
        self.equipment_type = normalized_type
        self.symbol_id = symbol_id.strip()
        self.creation_parameters = dict(creation_parameters or {})
        self.preview_layer = preview_layer or getattr(controller, "preview_layer", None)
        self.symbol_registry = symbol_registry
        self._source_endpoint = None
        self._source_snap = None
        self._target_endpoint = None
        self._target_snap = None
        self._preview_owner = f"shunt-attachment:{uuid4().hex}"
        self._equipment_id = f"{self.equipment_type}-{uuid4().hex}"

    @property
    def tool_id(self) -> str:
        return self.TOOL_ID

    @property
    def name(self) -> str:
        return "Attach PT Primary" if self.equipment_type == "potential_transformer" else "Attach CVT Primary"

    @property
    def has_source_endpoint(self) -> bool:
        return self._source_endpoint is not None

    def on_activate(self) -> None:
        self._clear_interaction()

    def on_deactivate(self) -> None:
        self._clear_interaction()

    def on_mouse_press(self, event: Any) -> bool:
        self._ensure_active()
        snap = self._snap(event)
        if snap is None:
            self._report("Select a visible electrical terminal or Bus attachment.")
            return False
        try:
            endpoint = self._canonical_core_endpoint(snap)
        except (TypeError, ValueError) as exc:
            self._report(str(exc))
            return False

        if self._source_endpoint is None:
            self._source_endpoint = endpoint
            self._source_snap = snap
            self._target_endpoint = None
            self._target_snap = None
            self._show_preview()
            self._report("First primary endpoint selected. Select the second endpoint.")
            return True

        if endpoint == self._source_endpoint:
            self._report("Choose a different endpoint for the second primary lead.")
            return False

        self._target_endpoint = endpoint
        self._target_snap = snap
        self._show_preview()
        presentation_position = self._midpoint(
            self._source_snap.position, snap.position
        )
        if isinstance(self._source_endpoint, DraftEndpointReference) or isinstance(endpoint, DraftEndpointReference):
            command = self._build_draft_shunt_command(
                self._source_endpoint, endpoint, presentation_position
            )
        else:
            command = AttachShuntInstrumentCommand(
                equipment_type=self.equipment_type,
                equipment_id=self._equipment_id,
                endpoint_a=self._source_endpoint,
                endpoint_b=endpoint,
                creation_parameters=self.creation_parameters,
                presentation_position=presentation_position,
            )
        try:
            result = self.execute_command(command)
        except Exception as exc:
            self._report(f"Shunt attachment was not committed: {exc}")
            return False
        if not getattr(result, "success", False):
            self._report(
                str(getattr(result, "message", "") or "Application rejected PT/CVT attachment.")
            )
            return False

        result_value = getattr(result, "value", None)
        selected_identity = (
            result_value.get("draft_id")
            if isinstance(result_value, Mapping) and result_value.get("draft_id")
            else self._equipment_id
        )
        self.get_selection_manager().select_single(str(selected_identity))
        self._report(
            f"{self.equipment_type.replace('_', ' ').upper()} primary attached across the selected endpoints."
        )
        # The tool remains active for repeated instrument placement; each
        # committed PT/CVT must receive a fresh Core equipment identity.
        self._equipment_id = f"{self.equipment_type}-{uuid4().hex}"
        self._clear_interaction()
        return True

    def on_mouse_move(self, event: Any) -> bool:
        self._ensure_active()
        if self._source_endpoint is None:
            return False
        snap = self._snap(event)
        if snap is None:
            self._target_endpoint = None
            self._target_snap = None
            self._clear_preview()
            return True
        try:
            endpoint = self._canonical_core_endpoint(snap)
        except (TypeError, ValueError):
            self._target_endpoint = None
            self._target_snap = None
            self._clear_preview()
            return True
        self._target_endpoint = endpoint if endpoint != self._source_endpoint else None
        self._target_snap = snap if self._target_endpoint is not None else None
        self._show_preview()
        return True

    def on_mouse_release(self, event: Any) -> bool:
        del event
        return self._source_endpoint is not None

    def on_key_press(self, event: Any) -> bool:
        if self._is_escape_event(event):
            return self.on_cancel()
        return False

    def on_cancel(self) -> bool:
        had_state = self._source_endpoint is not None
        self._clear_interaction()
        return had_state

    def _snap(self, event: Any) -> Any:
        position = self.event_position(event)
        if isinstance(position, (tuple, list)):
            position = QPointF(float(position[0]), float(position[1]))
        hit = getattr(event, "presentation_hit", None)
        if isinstance(event, dict):
            hit = event.get("presentation_hit", hit)
        if hit is not None:
            if getattr(hit, "kind", None) is CanvasHitKind.AMBIGUOUS_TERMINALS:
                return None
            if (
                getattr(hit, "kind", None) is CanvasHitKind.TERMINAL
                and getattr(hit, "terminal_kind", None) == "equipment_terminal"
            ):
                exact = getattr(self.snap_system, "snap_equipment_terminal", None)
                if not callable(exact):
                    raise TypeError("SnapSystem cannot resolve the explicitly selected terminal.")
                return exact(
                    position,
                    equipment_id=hit.equipment_id,
                    terminal_role=hit.terminal_role,
                    terminal_id=getattr(hit, "terminal_id", None),
                    object_tolerance=getattr(event, "endpoint_snap_tolerance_scene", None),
                )
        snap = getattr(self.snap_system, "snap", None)
        if not callable(snap):
            raise TypeError("SnapSystem must provide snap().")
        result = snap(
            position,
            allow_grid=False,
            allow_object=True,
            intent=SnapIntent.WIRE_TARGET if self._source_endpoint is not None else SnapIntent.WIRE_START,
            object_tolerance=getattr(event, "endpoint_snap_tolerance_scene", None),
        )
        if result is None or getattr(result, "snap_type", None) is not SnapType.OBJECT:
            return None
        return result

    @staticmethod
    def _canonical_core_endpoint(snap: Any) -> Any:
        endpoint = EndpointIdentityAdapter.from_snap_result(snap)
        draft_id = getattr(snap, "draft_id", None)
        if draft_id is not None:
            if str(draft_id).strip() != str(endpoint.object_id):
                raise ValueError("Draft snap identity does not match its canonical endpoint.")
            if getattr(endpoint, "is_bus", False):
                return DraftEndpointReference.bus(
                    bus_id=str(endpoint.object_id),
                    attachment_id=str(endpoint.attachment_id),
                    scope="draft",
                )
            if getattr(endpoint, "is_terminal", False):
                return DraftEndpointReference.terminal(
                    draft_id=str(endpoint.object_id),
                    equipment_type=str(endpoint.equipment_type.value),
                    terminal_role=str(endpoint.terminal_role),
                    scope="draft",
                )
            raise ValueError("The selected draft snap is not a supported electrical endpoint.")
        if not getattr(endpoint, "is_bus", False) and not getattr(endpoint, "is_terminal", False):
            raise ValueError("The selected snap is not a supported electrical endpoint.")
        return endpoint

    @staticmethod
    def _as_draft_endpoint(endpoint: Any) -> DraftEndpointReference:
        if isinstance(endpoint, DraftEndpointReference):
            return endpoint
        if getattr(endpoint, "is_bus", False):
            return DraftEndpointReference.bus(
                bus_id=str(endpoint.object_id),
                attachment_id=str(endpoint.attachment_id),
                scope="core",
            )
        if getattr(endpoint, "is_terminal", False):
            equipment_type = getattr(endpoint.equipment_type, "value", endpoint.equipment_type)
            return DraftEndpointReference.terminal(
                draft_id=str(endpoint.object_id),
                equipment_type=str(equipment_type),
                terminal_role=str(endpoint.terminal_role),
                scope="core",
            )
        raise ValueError("PT/CVT draft attachment requires Bus or equipment-terminal endpoints.")

    def _build_draft_shunt_command(
        self, endpoint_a: Any, endpoint_b: Any, position: tuple[float, float]
    ) -> CreateDraftShuntInstrumentCommand:
        presentation = getattr(self.application, "presentation", None)
        document_id = getattr(presentation, "document_id", None)
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("PT/CVT draft authoring requires the active SLD document identity.")
        registry = getattr(self.application, "creation_contract_registry", None)
        resolve = getattr(registry, "resolve", None)
        if not callable(resolve):
            raise RuntimeError("Application creation contract registry is unavailable for PT/CVT draft authoring.")
        contract = resolve(self.equipment_type)
        parameter_mapping = dict(contract["parameter_mapping"])
        reverse_mapping = {str(field): str(parameter_id) for parameter_id, field in parameter_mapping.items()}
        engineering_data = {
            str(item["parameter_id"]): item.get("default_value")
            for item in contract.get("parameter_contract", ())
            if item.get("default_value") is not None
        }
        for field_name, value in self.creation_parameters.items():
            parameter_id = reverse_mapping.get(str(field_name))
            if parameter_id is None:
                raise ValueError(
                    f"PT/CVT draft parameter {field_name!r} is not part of the canonical creation contract."
                )
            engineering_data[parameter_id] = value
        roles = (
            ("primary_a", "primary_b")
            if self.equipment_type == "potential_transformer" else ("H1", "H2")
        )
        draft_id = f"{self.equipment_type}-draft-{uuid4().hex}"
        equipment = {
            "draft_id": draft_id,
            "equipment_type": self.equipment_type,
            "display_name": self.equipment_type.replace("_", " ").title(),
            "terminal_contract": tuple(contract["terminal_contract"]),
            "engineering_data": engineering_data,
            "endpoints": {},
            "placement": tuple(position),
            "presentation": {},
            "validation_state": {},
            "command_type": str(contract["command_type"]),
            "id_field": str(contract["id_field"]),
            "parameter_mapping": parameter_mapping,
            "endpoint_mapping": dict(contract["endpoint_mapping"]),
            "required_connection_terminals": roles,
            "parameter_contract": tuple(dict(item) for item in contract.get("parameter_contract", ())),
            "conditional_requirements": tuple(dict(item) for item in contract.get("conditional_requirements", ())),
            "command_field_dispositions": {
                str(name): dict(value)
                for name, value in contract.get("command_field_dispositions", {}).items()
            },
            "layer_id": self._active_sld_layer_id(),
        }
        first = self._as_draft_endpoint(endpoint_a)
        second = self._as_draft_endpoint(endpoint_b)
        connections = []
        for index, (external, role) in enumerate(((first, roles[0]), (second, roles[1])), start=1):
            instrument_terminal = DraftEndpointReference.terminal(
                draft_id=draft_id,
                equipment_type=self.equipment_type,
                terminal_role=role,
            )
            connections.append({
                "connection_id": f"draft-{self.equipment_type}-primary-{uuid4().hex}-{index}",
                "source": external.to_dict(),
                "target": instrument_terminal.to_dict(),
                "connection_kind": "simple_wire",
                "route": {},
                "validation_state": {},
                "layer_id": self._active_sld_layer_id(),
            })
        return CreateDraftShuntInstrumentCommand(
            equipment=equipment,
            connections=tuple(connections),
            document_id=document_id.strip(),
        )

    def _active_sld_layer_id(self) -> str:
        controller = self.controller
        getter = getattr(controller, "get_sld_controller", None)
        layer_controller = getter() if callable(getter) else controller
        layer_id = getattr(layer_controller, "active_layer_id", "default")
        if callable(layer_id):
            layer_id = layer_id()
        if not isinstance(layer_id, str) or not layer_id.strip():
            raise ValueError("PT/CVT draft authoring requires a valid active SLD layer.")
        return layer_id.strip()

    @staticmethod
    def _midpoint(first: Any, second: Any) -> tuple[float, float]:
        return (
            (float(first.x()) + float(second.x())) / 2.0,
            (float(first.y()) + float(second.y())) / 2.0,
        )

    def _show_preview(self) -> None:
        self._clear_preview()
        if self.preview_layer is None or self._source_snap is None:
            return
        first = (float(self._source_snap.position.x()), float(self._source_snap.position.y()))
        if self._target_snap is None:
            return
        second = (float(self._target_snap.position.x()), float(self._target_snap.position.y()))
        center = ((first[0] + second[0]) / 2.0, (first[1] + second[1]) / 2.0)
        roles = ("primary_a", "primary_b") if self.equipment_type == "potential_transformer" else ("H1", "H2")
        definition = self._symbol_definition()
        items = []
        if definition is not None:
            try:
                symbol = SymbolPreviewItem(
                    definition,
                    position=center,
                    rotation=0.0,
                    terminal_names=roles,
                    element_type=self.equipment_type,
                    preview_opacity=0.55,
                )
                items.append(symbol)
            except (TypeError, ValueError, KeyError):
                pass
        pen = visual_pen("connection", VisualState.PREVIEW, width=2.2)
        if definition is not None:
            try:
                anchor_a = definition.get_terminal_anchor(roles[0])
                anchor_b = definition.get_terminal_anchor(roles[1])
                lead_ends = (
                    (first, (center[0] + float(anchor_a[0]), center[1] + float(anchor_a[1]))),
                    (second, (center[0] + float(anchor_b[0]), center[1] + float(anchor_b[1]))),
                )
            except (KeyError, TypeError, ValueError):
                lead_ends = ((first, center), (second, center))
        else:
            lead_ends = ((first, center), (second, center))
        for start, end in lead_ends:
            line = QGraphicsLineItem(QLineF(QPointF(*start), QPointF(*end)))
            line.setPen(pen)
            line.setOpacity(0.65)
            items.append(line)
        add_owned = getattr(self.preview_layer, "add_items_for_owner", None)
        if callable(add_owned):
            add_owned(self._preview_owner, items)
        else:
            add_items = getattr(self.preview_layer, "add_items", None)
            if callable(add_items):
                add_items(items)

    def _symbol_definition(self) -> Any | None:
        require = getattr(self.symbol_registry, "require", None)
        if not callable(require):
            return None
        try:
            return require(self.symbol_id)
        except KeyError:
            return None

    def _clear_preview(self) -> None:
        clear_owner = getattr(self.preview_layer, "clear_owner", None)
        if callable(clear_owner):
            clear_owner(self._preview_owner)

    def _clear_interaction(self) -> None:
        self._clear_preview()
        self._source_endpoint = None
        self._source_snap = None
        self._target_endpoint = None
        self._target_snap = None

    def _report(self, message: str) -> None:
        for name in ("show_status_message", "set_status_message", "notify_user"):
            callback = getattr(self.controller, name, None)
            if callable(callback):
                callback(message)
                return


__all__ = ["ShuntInstrumentAttachmentTool"]
