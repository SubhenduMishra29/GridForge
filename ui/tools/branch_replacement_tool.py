# ============================================================
# GridForge V2 — Draft Line/Cable Branch Replacement Interaction
# ============================================================

"""Transient SLD interaction for replacing a draft Simple Wire with Line/Cable."""

from __future__ import annotations

from math import isfinite, radians, cos, sin
from typing import Any, Mapping
from uuid import uuid4

from core.application.commands.draft_commands import ReplaceDraftConnectionWithBranchCommand
from core.application.creation_schema import creation_definition_for
from core.application.draft.network import DraftEndpointReference
from ui.canvas.symbol_preview_item import SymbolPreviewItem
from ui.core.qt import QGraphicsLineItem, QLineF, QPointF, Qt
from ui.styling.presentation_style import VisualState, visual_pen
from .electrical_insertion_tool import ElectricalInsertionTool


class BranchReplacementTool(ElectricalInsertionTool):
    """Preview and atomically replace one DraftNetwork Simple Wire."""

    TOOL_ID = "branch-replacement"

    def begin(
        self,
        equipment_type: str,
        *,
        equipment_id: str | None = None,
        connection_id: str,
        creation_parameters: Mapping[str, Any] | None = None,
        orientation: float = 0.0,
        primary_connection_arrangement: str | None = None,
        primary_conductor_role_a: str | None = None,
        primary_conductor_role_b: str | None = None,
    ) -> None:
        if any(value is not None for value in (
            primary_connection_arrangement,
            primary_conductor_role_a,
            primary_conductor_role_b,
        )):
            raise ValueError(
                "Line/Cable branch replacement does not accept PT/CVT shunt-primary settings."
            )
        kind = str(equipment_type).strip().lower()
        if kind not in {"line", "cable"}:
            raise ValueError("Branch replacement supports only Line or Cable.")
        self._equipment_type = kind
        if not isinstance(connection_id, str) or not connection_id.strip():
            raise ValueError("Branch replacement must be bound to the selected DraftNetwork Simple Wire.")
        self._captured_connection_id = connection_id.strip()
        self._equipment_id = equipment_id or f"{kind}-draft-{uuid4().hex}"
        self._creation_parameters = dict(creation_parameters or {})
        definition = creation_definition_for(kind)
        errors = definition.validate_values(self._creation_parameters)
        if errors:
            raise ValueError(
                f"{kind.title()} engineering configuration is incomplete: "
                + "; ".join(errors)
            )
        self._orientation = float(orientation)
        if not isfinite(self._orientation):
            raise ValueError("Branch replacement orientation must be finite.")
        self._clear_target()
        self._captured_document_id = getattr(
            getattr(self.application, "presentation", None), "document_id", None
        )
        if not isinstance(self._captured_document_id, str) or not self._captured_document_id.strip():
            raise RuntimeError("Branch replacement requires an active SLD document.")
        snapshot = self.application.read_draft_network_snapshot(self._captured_document_id)
        if snapshot is None:
            raise RuntimeError("Branch replacement requires an active DraftNetwork.")
        self._captured_snapshot_id = snapshot["snapshot_id"]
        self._captured_revision = snapshot["revision"]
        self._captured_draft_snapshot = snapshot["draft_network"]
        captured_connection = next(
            (
                item for item in snapshot["draft_network"].get("connections", ())
                if str(item.get("connection_id")) == self._captured_connection_id
            ),
            None,
        )
        if captured_connection is None or str(captured_connection.get("connection_kind", "")).lower() != "simple_wire":
            raise ValueError("The selected DraftNetwork Simple Wire is no longer available.")

    def _target_for_item(
        self,
        item: Any,
        position: tuple[float, float],
        *,
        set_target_item: bool = True,
    ) -> dict[str, Any] | None:
        if item is None:
            return None
        resolver = getattr(item, "insertion_target", None)
        if not callable(resolver):
            return None
        try:
            target = resolver(position)
        except (TypeError, ValueError, RuntimeError):
            return None
        if not isinstance(target, dict):
            return None
        draft_id = target.get("draft_connection_id")
        if (
            not isinstance(draft_id, str)
            or not draft_id.strip()
            or draft_id != getattr(self, "_captured_connection_id", None)
        ):
            return None
        resolved = dict(target)
        # ElectricalInsertionTool's geometric ambiguity resolver uses this
        # semantic key; for this dedicated draft-only tool it is the Draft ID,
        # never a synthesized Core connection identity.
        resolved["connection_id"] = draft_id
        resolved["_graphics_item"] = item
        return resolved

    @staticmethod
    def _branch_lead_routes(
        polyline: list[tuple[float, float]],
        segment_index: int,
        split_point: tuple[float, float],
        anchors: Mapping[str, tuple[float, float]],
    ) -> tuple[tuple[tuple[float, float], ...], tuple[tuple[float, float], ...]]:
        """Split the original route at the equipment terminals' connection point."""
        if len(polyline) < 2:
            raise ValueError("Branch replacement route requires two endpoint coordinates.")
        if segment_index < 0 or segment_index >= len(polyline) - 1:
            raise ValueError("Selected wire segment is outside the canonical route.")
        if "FROM" not in anchors or "TO" not in anchors:
            raise ValueError("Branch replacement requires FROM and TO terminal anchors.")
        if len(split_point) != 2 or not all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            and __import__("math").isfinite(float(value))
            for value in split_point
        ):
            raise ValueError("Branch replacement split point must be a finite coordinate pair.")
        # DraftConnection.route.points are interior bends only: endpoint
        # anchors are resolved from the canonical DraftEndpointReferences.
        # Preserve the split point and original bends, but never serialize
        # terminal coordinates as route bends.
        first = (*polyline[1:segment_index + 1], split_point)
        second = (split_point, *polyline[segment_index + 1:-1])
        return first, second

    @staticmethod
    def _rendered_endpoint_matches_draft(
        rendered: Mapping[str, Any],
        canonical: DraftEndpointReference,
    ) -> bool:
        """Compare the shared semantic identity across SLD and DraftNetwork schemas.

        SLD endpoints intentionally carry presentation fields (node_id and
        terminal_point_id), while DraftEndpointReference carries authority
        fields (scope and equipment_type). Their serialized dictionaries are
        not interchangeable. Compare only the identity fields represented by
        both contracts; unsupported endpoint kinds fail closed.
        """
        kind = rendered.get("kind")
        if canonical.is_terminal:
            return (
                kind == "equipment"
                and rendered.get("equipment_id") == canonical.object_id
                and rendered.get("terminal_role") == canonical.terminal_role
            )
        if canonical.is_bus:
            return (
                kind == "bus"
                and rendered.get("bus_id") == canonical.object_id
                and rendered.get("attachment_id") == canonical.attachment_id
            )
        return False

    @staticmethod
    def _validate_route_endpoint_identity(
        geometry: Mapping[str, Any],
        source: DraftEndpointReference,
        destination: DraftEndpointReference,
    ) -> None:
        """Reject a rendered route whose endpoint identities are stale or reversed.

        Matching a presentation ID and bend list is insufficient: a stale SLD
        projection can retain both while the DraftNetwork endpoint references
        have changed. Coordinates must never silently stand in for electrical
        endpoint identity. Compare semantic fields, not incompatible DTO shapes.
        """
        rendered_source = geometry.get("source_endpoint")
        rendered_target = geometry.get("target_endpoint")
        if not isinstance(rendered_source, Mapping) or not isinstance(rendered_target, Mapping):
            raise ValueError("Rendered route is missing canonical source/target endpoint identities.")
        if not BranchReplacementTool._rendered_endpoint_matches_draft(rendered_source, source):
            raise ValueError("Rendered route source endpoint identity is stale or reversed; refresh the SLD projection.")
        if not BranchReplacementTool._rendered_endpoint_matches_draft(rendered_target, destination):
            raise ValueError("Rendered route target endpoint identity is stale or reversed; refresh the SLD projection.")

    def _show_preview(self, target: dict[str, Any]) -> None:
        if self._preview_layer is None or self._equipment_type is None:
            return
        clear_owner = getattr(self._preview_layer, "clear_owner", None)
        if callable(clear_owner):
            clear_owner(self._preview_owner)
        geometry = target.get("route_geometry") or {}
        source = geometry.get("source")
        destination = geometry.get("target")
        route = tuple(tuple(point) for point in target.get("route", ()))
        position = tuple(target["closest_point"])
        anchors = self._branch_terminal_anchors(position)
        if anchors is None or source is None or destination is None:
            return
        segment = int(target["segment_index"])
        polyline = [tuple(source), *route, tuple(destination)]
        if segment < 0 or segment >= len(polyline) - 1:
            return
        try:
            first_route, second_route = self._branch_lead_routes(
                polyline, segment, position, anchors
            )
        except ValueError:
            return
        from_points = [polyline[0], *first_route, anchors["FROM"]]
        to_points = [anchors["TO"], *second_route, polyline[-1]]
        items = []
        pen = visual_pen("connection", VisualState.PREVIEW, width=2.6)
        pen.setStyle(Qt.PenStyle.SolidLine)
        for points in (from_points, to_points):
            for start, end in zip(points, points[1:]):
                line = QGraphicsLineItem(
                    QLineF(QPointF(*start), QPointF(*end))
                )
                line.setPen(pen)
                line.setOpacity(0.72)
                items.append(line)
        definition = self._symbol_definition()
        if definition is not None:
            items.append(
                SymbolPreviewItem(
                    definition,
                    position=position,
                    rotation=self._orientation,
                    terminal_names=("FROM", "TO"),
                    element_type=self._equipment_type,
                    preview_opacity=0.58,
                )
            )
        add_owned = getattr(self._preview_layer, "add_items_for_owner", None)
        if callable(add_owned):
            add_owned(self._preview_owner, items)
        else:
            add_items = getattr(self._preview_layer, "add_items", None)
            if callable(add_items):
                add_items(items)

    def _branch_terminal_anchors(
        self, position: tuple[float, float]
    ) -> dict[str, tuple[float, float]] | None:
        definition = self._symbol_definition()
        if definition is None:
            return None
        if (
            len(position) != 2
            or not all(isinstance(value, (int, float)) and isfinite(float(value)) for value in position)
            or not isfinite(self._orientation)
        ):
            return None
        result = {}
        angle = radians(self._orientation)
        cosine, sine = cos(angle), sin(angle)
        for role in ("FROM", "TO"):
            if not definition.has_terminal_anchor(role):
                return None
            x, y = definition.get_terminal_anchor(role)
            # Match SymbolPreviewItem's QGraphicsItem.setRotation() transform:
            # local symbol anchors rotate about the equipment placement origin.
            anchor = (
                float(position[0]) + float(x) * cosine - float(y) * sine,
                float(position[1]) + float(x) * sine + float(y) * cosine,
            )
            if not all(isfinite(value) for value in anchor):
                return None
            result[role] = anchor
        return result

    def on_mouse_release(self, event: Any) -> bool:
        self._ensure_active()
        if self._equipment_type not in {"line", "cable"}:
            return False
        target = self._resolve_target(event)
        if target is None or not target.get("draft_connection_id"):
            self._report_feedback(
                "Branch replacement requires one unambiguous DraftNetwork Simple Wire."
            )
            self._clear_target()
            return False
        anchors = self._branch_terminal_anchors(tuple(target["closest_point"]))
        if anchors is None:
            self._report_feedback(
                f"{self._equipment_type} symbol must define FROM and TO terminal anchors."
            )
            self._clear_target()
            return False

        try:
            snapshot = self.application.read_draft_network_snapshot(
                self._captured_document_id
            )
            if snapshot is None:
                raise RuntimeError("The active DraftNetwork is no longer available.")
            if (
                snapshot["snapshot_id"] != self._captured_snapshot_id
                or snapshot["revision"] != self._captured_revision
            ):
                raise ValueError("DraftNetwork changed during branch preview; retry the replacement.")
            network_data = snapshot["draft_network"]
            original_id = str(target["draft_connection_id"])
            original = next(
                (
                    item for item in network_data.get("connections", ())
                    if str(item.get("connection_id")) == original_id
                ),
                None,
            )
            if original is None:
                raise ValueError("Selected Draft Simple Wire no longer exists; select it again.")
            if str(original.get("connection_kind", "")).lower() != "simple_wire":
                raise ValueError("Only a Simple Wire can be replaced by a Line or Cable.")
            geometry = target.get("route_geometry")
            if not isinstance(geometry, Mapping):
                raise ValueError("Selected SLD route has no immutable geometry descriptor.")
            # The rendered path is a presentation projection. Fence it to the
            # selected DraftNetwork connection and require its route bends to
            # match the canonical authored route before using scene coordinates.
            if geometry.get("presentation_id") != original_id:
                raise ValueError("Rendered route identity does not match the selected DraftNetwork connection.")
            if geometry.get("core_connection_id") is not None:
                raise ValueError("Draft branch replacement cannot target a Core-owned connection.")
            source = DraftEndpointReference.from_value(original["source"])
            destination = DraftEndpointReference.from_value(original["target"])
            self._validate_route_endpoint_identity(geometry, source, destination)
            canonical_route = original.get("route", {})
            if not isinstance(canonical_route, Mapping):
                raise ValueError("Canonical DraftNetwork route metadata is invalid.")
            route_points = tuple(
                (float(point[0]), float(point[1]))
                for point in canonical_route.get("points", ())
            )
            projected_points = tuple(
                (float(point[0]), float(point[1]))
                for point in geometry.get("points", ())
            )
            target_points = tuple(
                (float(point[0]), float(point[1]))
                for point in target.get("route", ())
            )
            if projected_points != route_points or target_points != route_points:
                raise ValueError(
                    "Rendered route bends differ from the canonical DraftNetwork route; refresh the SLD projection."
                )
            visual_source = tuple(float(value) for value in geometry.get("source", ()))
            visual_target = tuple(float(value) for value in geometry.get("target", ()))
            if len(visual_source) != 2 or len(visual_target) != 2:
                raise ValueError("Rendered route must expose exactly two endpoint coordinates.")
            if (
                tuple(target.get("source", ())) != visual_source
                or tuple(target.get("target", ())) != visual_target
            ):
                raise ValueError("Resolved hit geometry differs from the rendered route endpoint orientation.")
            import math
            if not all(math.isfinite(value) for value in (*visual_source, *visual_target, *(v for point in route_points for v in point))):
                raise ValueError("Rendered route contains non-finite coordinates.")
            polyline = [visual_source, *route_points, visual_target]
            segment = int(target["segment_index"])
            if segment < 0 or segment >= len(polyline) - 1:
                raise ValueError("Selected wire segment is stale; select the wire again.")
            point = tuple(target["closest_point"])
            first_route, second_route = self._branch_lead_routes(
                polyline, segment, point, anchors
            )

            registry = self.application.creation_contract_registry
            contract = registry.resolve(self._equipment_type)
            equipment_id = self._equipment_id or f"{self._equipment_type}-draft-{uuid4().hex}"
            layer_id = str(original.get("layer_id", "default"))
            equipment = {
                "draft_id": equipment_id,
                "equipment_type": self._equipment_type,
                "display_name": self._equipment_type.title(),
                "terminal_contract": tuple(contract["terminal_contract"]),
                "engineering_data": dict(self._creation_parameters),
                "endpoints": {},
                "placement": point,
                "presentation": {
                    # Draft projection accepts either key; Commit Network's
                    # canonical SLD node boundary reads orientation.
                    "rotation": self._orientation,
                    "orientation": self._orientation,
                    "branch_replacement": {
                        "connection_id": original_id,
                        "route": dict(original.get("route", {})),
                        "layer_id": layer_id,
                    },
                },
                "validation_state": {},
                "command_type": contract["command_type"],
                "id_field": contract["id_field"],
                "parameter_mapping": dict(contract["parameter_mapping"]),
                "endpoint_mapping": dict(contract["endpoint_mapping"]),
                "required_connection_terminals": tuple(contract["required_connection_terminals"]),
                "parameter_contract": tuple(dict(item) for item in contract["parameter_contract"]),
                "conditional_requirements": tuple(dict(item) for item in contract["conditional_requirements"]),
                "command_field_dispositions": {
                    str(name): dict(value)
                    for name, value in contract["command_field_dispositions"].items()
                },
                "layer_id": layer_id,
            }
            from_ref = DraftEndpointReference.terminal(
                draft_id=equipment_id, equipment_type=self._equipment_type, terminal_role="FROM"
            )
            to_ref = DraftEndpointReference.terminal(
                draft_id=equipment_id, equipment_type=self._equipment_type, terminal_role="TO"
            )
            from core.application.draft.network import DraftConnection
            leads = (
                DraftConnection(
                    connection_id=f"{equipment_id}-lead-from",
                    source=source,
                    target=from_ref,
                    route={**dict(canonical_route), "points": first_route},
                    layer_id=layer_id,
                ),
                DraftConnection(
                    connection_id=f"{equipment_id}-lead-to",
                    source=to_ref,
                    target=destination,
                    route={**dict(canonical_route), "points": second_route},
                    layer_id=layer_id,
                ),
            )
            command = ReplaceDraftConnectionWithBranchCommand(
                connection_id=original_id,
                equipment=equipment,
                connections=tuple(item.to_dict() for item in leads),
                expected_snapshot_id=self._captured_snapshot_id,
                expected_revision=self._captured_revision,
                expected_draft_snapshot=self._captured_draft_snapshot,
                document_id=self._captured_document_id,
            )
            result = self.execute_command(command)
            if not getattr(result, "success", False):
                raise RuntimeError(getattr(result, "message", "Branch replacement was rejected."))
            # The Application command has committed the atomic graph change.
            # A subsequent UI selection failure must not misreport that commit
            # as rejected or imply that the original wire was restored.
            try:
                self.get_selection_manager().select_single(equipment_id)
            except (KeyError, TypeError, ValueError, RuntimeError, OverflowError) as selection_error:
                self._clear_target()
                self._report_feedback(
                    f"{self._equipment_type.title()} replacement was committed to the draft, "
                    f"but the new equipment could not be selected: {selection_error}. "
                    "Commit Network to apply the electrical model."
                )
                return True
            self._report_feedback(
                f"{self._equipment_type.title()} replaced the selected Simple Wire in the draft. "
                "Commit Network to apply the electrical model."
            )
            self._clear_target()
            return True
        except (KeyError, TypeError, ValueError, RuntimeError, OverflowError) as exc:
            self._report_feedback(f"Branch replacement rejected: {exc}")
            self._clear_target()
            return False


__all__ = ["BranchReplacementTool"]
