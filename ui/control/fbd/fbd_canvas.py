"""Passive graphical projection for Function Block Diagram documents."""

from __future__ import annotations

from typing import Any

from ui.canvas.grid_scene import GridScene
from ui.core.qt import (
    QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsRectItem,
    QGraphicsTextItem, QRectF,
)
from ui.styling.presentation_style import VisualState, visual_brush, visual_font, visual_pen


class FBDCanvas(GridScene):
    """Render an Application FBD read model without owning engineering state."""

    NODE_WIDTH = 190.0
    NODE_MIN_HEIGHT = 88.0
    PORT_ROW_HEIGHT = 24.0

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._read_model = None
        self._page_id: str | None = None

    @property
    def read_model(self):
        return self._read_model

    @property
    def page_id(self) -> str | None:
        return self._page_id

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

        nodes = {node.node_id: node for node in selected.nodes}
        port_positions: dict[tuple[str, str, str], tuple[float, float]] = {}
        max_x = 900.0
        max_y = 620.0

        for node in selected.nodes:
            input_count = len(node.input_ports)
            output_count = len(node.output_ports)
            rows = max(input_count, output_count, 1)
            height = max(self.NODE_MIN_HEIGHT, 58.0 + rows * self.PORT_ROW_HEIGHT)
            x, y = float(node.x), float(node.y)
            max_x = max(max_x, x + self.NODE_WIDTH + 100.0)
            max_y = max(max_y, y + height + 100.0)

            body = QGraphicsRectItem(QRectF(x, y, self.NODE_WIDTH, height))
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
            heading = QGraphicsTextItem(
                f"{node.instance_name}  [{node.function_block_type}]{version_marker}"
            )
            heading.setFont(visual_font("engineering"))
            heading.setPos(x + 9.0, y + 6.0)
            heading.setZValue(2.0)
            self.addItem(heading)

            for index, (port_name, data_type) in enumerate(node.input_ports.items()):
                py = y + 48.0 + index * self.PORT_ROW_HEIGHT
                marker = QGraphicsEllipseItem(x - 5.0, py - 4.0, 9.0, 9.0)
                marker.setPen(visual_pen("control", VisualState.NORMAL, width=1.2))
                marker.setBrush(visual_brush("control", VisualState.NORMAL))
                marker.setZValue(3.0)
                self.addItem(marker)
                label = QGraphicsTextItem(f"{port_name} : {data_type}")
                label.setFont(visual_font("engineering"))
                label.setPos(x + 7.0, py - 10.0)
                label.setZValue(2.0)
                self.addItem(label)
                port_positions[(node.node_id, "input", port_name)] = (x, py)

            for index, (port_name, data_type) in enumerate(node.output_ports.items()):
                py = y + 48.0 + index * self.PORT_ROW_HEIGHT
                marker = QGraphicsEllipseItem(x + self.NODE_WIDTH - 4.0, py - 4.0, 9.0, 9.0)
                marker.setPen(visual_pen("control", VisualState.NORMAL, width=1.2))
                marker.setBrush(visual_brush("control", VisualState.NORMAL))
                marker.setZValue(3.0)
                self.addItem(marker)
                label = QGraphicsTextItem(f"{port_name} : {data_type}")
                label.setFont(visual_font("engineering"))
                label.setPos(x + self.NODE_WIDTH - 7.0 - 88.0, py - 10.0)
                label.setZValue(2.0)
                self.addItem(label)
                port_positions[(node.node_id, "output", port_name)] = (x + self.NODE_WIDTH, py)

        for connection in selected.connections:
            source = port_positions.get(
                (connection.source_node_id, "output", connection.source_port)
            )
            target = port_positions.get(
                (connection.target_node_id, "input", connection.target_port)
            )
            if source is None or target is None:
                continue
            line = QGraphicsLineItem(source[0], source[1], target[0], target[1])
            line.setPen(visual_pen("control", VisualState.CONNECTED, width=1.7))
            line.setZValue(0.0)
            self.addItem(line)

        self.set_canvas_rect(QRectF(-80.0, -60.0, max_x, max_y))


__all__ = ["FBDCanvas"]
