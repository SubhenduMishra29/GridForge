"""Interactive FBD canvas projection; committed movement is delegated to Application."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ui.canvas.grid_scene import GridScene
from ui.connections.connection_router import ConnectionRouter, ExistingRoute
from ui.core.qt import (
    QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsRectItem,
    QGraphicsTextItem, QRectF,
)
from ui.styling.presentation_style import VisualState, token_color, visual_brush, visual_font, visual_pen


class _FBDNodeBody(QGraphicsRectItem):
    """Movable visual group root; release reports intent, never mutates a model."""

    def __init__(self, node_id: str, x: float, y: float, width: float, height: float,
                 position_committed: Callable[[str, float, float], None] | None) -> None:
        super().__init__(QRectF(0.0, 0.0, width, height))
        self._node_id = node_id
        self._position_committed = position_committed
        self._drag_start_position: tuple[float, float] | None = None
        self.setPos(x, y)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    def mousePressEvent(self, event: Any) -> None:
        position = self.pos()
        self._drag_start_position = (float(position.x()), float(position.y()))
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:
        super().mouseReleaseEvent(event)
        position = self.pos()
        current = (float(position.x()), float(position.y()))
        previous = self._drag_start_position
        self._drag_start_position = None
        if (
            self._position_committed is not None
            and previous is not None
            and current != previous
        ):
            self._position_committed(self._node_id, current[0], current[1])


class FBDCanvas(GridScene):
    """Render an Application FBD read model and emit command-bound drag intents."""

    NODE_WIDTH = 190.0
    NODE_MIN_HEIGHT = 88.0
    PORT_ROW_HEIGHT = 24.0

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._read_model = None
        self._page_id: str | None = None
        self._position_committed: Callable[[str, float, float], None] | None = None
        self._connection_router = ConnectionRouter()

    @property
    def read_model(self):
        return self._read_model

    @property
    def page_id(self) -> str | None:
        return self._page_id

    def set_position_committed_handler(
        self, handler: Callable[[str, float, float], None] | None
    ) -> None:
        """Install the workspace callback that converts drag completion to a command."""
        if handler is not None and not callable(handler):
            raise TypeError("position handler must be callable or None.")
        self._position_committed = handler

    def project(self, read_model: Any, page_id: str | None = None) -> None:
        """Replace the scene from one immutable FBD document projection."""
        self.clear()
        self._read_model = read_model
        if read_model is None:
            self._page_id = None
            self.set_canvas_rect(QRectF(-80.0, -60.0, 900.0, 620.0))
            return

        pages = tuple(read_model.pages)
        selected = next((page for page in pages if page.page_id == page_id), None)
        if selected is None and pages:
            selected = pages[0]
        if selected is None:
            self._page_id = None
            self.set_canvas_rect(QRectF(-80.0, -60.0, 900.0, 620.0))
            return
        self._page_id = selected.page_id

        port_positions: dict[tuple[str, str, str], tuple[float, float]] = {}
        node_bounds: dict[str, tuple[float, float, float, float]] = {}
        max_x = 900.0
        max_y = 620.0

        for node in selected.nodes:
            input_count = len(node.input_ports)
            output_count = len(node.output_ports)
            rows = max(input_count, output_count, 1)
            height = max(self.NODE_MIN_HEIGHT, 58.0 + rows * self.PORT_ROW_HEIGHT)
            x, y = float(node.x), float(node.y)
            node_bounds[str(node.node_id)] = (x, y, x + self.NODE_WIDTH, y + height)
            max_x = max(max_x, x + self.NODE_WIDTH + 100.0)
            max_y = max(max_y, y + height + 100.0)

            body = _FBDNodeBody(
                node.node_id, x, y, self.NODE_WIDTH, height,
                self._position_committed,
            )
            body.setPen(visual_pen("control", VisualState.NORMAL, width=1.8))
            body.setBrush(visual_brush("control", VisualState.NORMAL))
            body.setZValue(1.0)
            self.addItem(body)

            version_marker = (
                "  [DEFINITION UPDATE AVAILABLE]"
                if node.definition_status == "UPDATE_AVAILABLE"
                else "  [DEFINITION UNAVAILABLE]"
                if node.definition_status == "UNAVAILABLE"
                else ""
            )
            header = QGraphicsRectItem(0.0, 0.0, self.NODE_WIDTH, 34.0, body)
            header.setPen(visual_pen("control", VisualState.NORMAL, width=0.8))
            header.setBrush(token_color("panel_surface"))
            header.setZValue(2.0)
            heading = QGraphicsTextItem(node.instance_name, body)
            heading.setFont(visual_font("section"))
            heading.setDefaultTextColor(token_color("text_primary"))
            heading.setPos(9.0, 3.0)
            heading.setZValue(3.0)
            block_type = QGraphicsTextItem(
                f"{node.function_block_type}{version_marker}", body
            )
            block_type.setFont(visual_font("annotation"))
            block_type.setDefaultTextColor(token_color("text_secondary"))
            block_type.setPos(9.0, 18.0)
            block_type.setZValue(3.0)

            for index, (port_name, data_type) in enumerate(node.input_ports.items()):
                py = 48.0 + index * self.PORT_ROW_HEIGHT
                marker = QGraphicsEllipseItem(-5.0, py - 4.0, 9.0, 9.0, body)
                marker.setPen(visual_pen("control", VisualState.NORMAL, width=1.2))
                marker.setBrush(visual_brush("control", VisualState.NORMAL))
                marker.setZValue(3.0)
                label = QGraphicsTextItem(f"{port_name} : {data_type}", body)
                label.setFont(visual_font("engineering"))
                label.setPos(7.0, py - 10.0)
                label.setZValue(2.0)
                port_positions[(node.node_id, "input", port_name)] = (x, y + py)

            for index, (port_name, data_type) in enumerate(node.output_ports.items()):
                py = 48.0 + index * self.PORT_ROW_HEIGHT
                marker = QGraphicsEllipseItem(
                    self.NODE_WIDTH - 4.0, py - 4.0, 9.0, 9.0, body
                )
                marker.setPen(visual_pen("control", VisualState.NORMAL, width=1.2))
                marker.setBrush(visual_brush("control", VisualState.NORMAL))
                marker.setZValue(3.0)
                label = QGraphicsTextItem(f"{port_name} : {data_type}", body)
                label.setFont(visual_font("engineering"))
                label.setPos(self.NODE_WIDTH - 7.0 - 88.0, py - 10.0)
                label.setZValue(2.0)
                port_positions[(node.node_id, "output", port_name)] = (
                    x + self.NODE_WIDTH, y + py
                )

        # Route connections in a stable endpoint order so scene projection
        # does not depend on incidental read-model collection order. Each
        # route avoids intervening blocks and previously realized signal nets.
        ordered_connections = sorted(
            selected.connections,
            key=lambda connection: (
                str(connection.source_node_id),
                str(connection.source_port),
                str(connection.target_node_id),
                str(connection.target_port),
            ),
        )
        existing_routes: list[ExistingRoute] = []
        for connection in ordered_connections:
            source = port_positions.get(
                (connection.source_node_id, "output", connection.source_port)
            )
            target = port_positions.get(
                (connection.target_node_id, "input", connection.target_port)
            )
            if source is None or target is None:
                continue

            source_identity = (
                "equipment", str(connection.source_node_id),
                str(connection.source_port),
            )
            target_identity = (
                "equipment", str(connection.target_node_id),
                str(connection.target_port),
            )
            obstacles = tuple(
                bounds
                for node_id, bounds in node_bounds.items()
                if node_id not in {
                    str(connection.source_node_id),
                    str(connection.target_node_id),
                }
            )
            route_error = None
            try:
                route = self._connection_router.route(
                    source,
                    target,
                    obstacles=obstacles,
                    existing_routes=existing_routes,
                    source_endpoint_identity=source_identity,
                    target_endpoint_identity=target_identity,
                    clearance=8.0,
                    route_clearance=8.0,
                )
                route_points = route.points
                existing_routes.append(
                    ExistingRoute(
                        tuple(route_points),
                        source_endpoint_identity=source_identity,
                        target_endpoint_identity=target_identity,
                    )
                )
            except (TypeError, ValueError, RuntimeError) as exc:
                # Keep the signal visible when a dense page has no collision-
                # free route. The tooltip exposes the routing failure instead
                # of silently presenting the fallback as a clean connection.
                route_error = f"Automatic route blocked: {type(exc).__name__}: {exc}"
                mid_x = (source[0] + target[0]) / 2.0
                route_points = (
                    source,
                    (mid_x, source[1]),
                    (mid_x, target[1]),
                    target,
                )

            tooltip = (
                f"FBD connection: {connection.source_node_id}.{connection.source_port} "
                f"to {connection.target_node_id}.{connection.target_port}"
            )
            if route_error:
                tooltip = f"{tooltip}\\n{route_error}"
            for first, second in zip(route_points, route_points[1:]):
                if first == second:
                    continue
                segment = QGraphicsLineItem(
                    first[0], first[1], second[0], second[1]
                )
                segment.setPen(
                    visual_pen("control", VisualState.CONNECTED, width=1.7)
                )
                segment.setZValue(0.0)
                segment.setToolTip(tooltip)
                self.addItem(segment)

        self.set_canvas_rect(QRectF(-80.0, -60.0, max_x, max_y))


__all__ = ["FBDCanvas"]
