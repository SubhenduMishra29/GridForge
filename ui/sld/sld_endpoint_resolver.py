# ============================================================
# GridForge V2 — SLD semantic endpoint resolver
# ============================================================
"""Resolve semantic SLD endpoints into transient scene coordinates."""

from __future__ import annotations

import math
from typing import Any, Mapping

from ui.core.qt import QPointF
from ui.sld.sld_model import SLDEndpoint


class SLDEndpointResolver:
    """Resolve presentation endpoint identity through the realized graphics items."""

    def resolve(self, endpoint: SLDEndpoint, items: Mapping[str, Any]) -> QPointF:
        if not isinstance(endpoint, SLDEndpoint):
            raise TypeError("endpoint must be an SLDEndpoint")
        item = items.get(endpoint.node_id)
        if item is None:
            raise KeyError(f"No realized SLD item for node {endpoint.node_id!r}")
        candidates = tuple(getattr(item, "snap_points", lambda: ())())
        if endpoint.kind.value == "equipment":
            if str(getattr(item, "object_id", "")) != str(endpoint.equipment_id):
                raise ValueError(
                    f"Equipment endpoint identity {endpoint.equipment_id!r} does not match "
                    f"realized node object {getattr(item, 'object_id', None)!r}"
                )
            matches = tuple(
                candidate for candidate in candidates
                if str(candidate.get("object_id", "")) == str(endpoint.equipment_id)
                and candidate.get("terminal_name") == endpoint.terminal_role
            )
        else:
            if str(getattr(item, "object_id", "")) != str(endpoint.bus_id):
                raise ValueError(
                    f"Bus endpoint identity {endpoint.bus_id!r} does not match "
                    f"realized node object {getattr(item, 'object_id', None)!r}"
                )
            matches = tuple(
                candidate for candidate in candidates
                if str(candidate.get("object_id", "")) == str(endpoint.bus_id)
                and str(candidate.get("bus_id", "")) == str(endpoint.bus_id)
                and candidate.get("attachment_id") == endpoint.attachment_id
            )
        if len(matches) != 1:
            raise ValueError(
                f"SLD endpoint {endpoint.to_dict()!r} resolved to {len(matches)} candidates"
            )
        position = matches[0].get("position")
        if position is None or not callable(getattr(position, "x", None)) or not callable(getattr(position, "y", None)):
            raise ValueError("Resolved SLD endpoint has no valid scene position")
        x, y = position.x(), position.y()
        if (
            isinstance(x, bool)
            or isinstance(y, bool)
            or not isinstance(x, (int, float))
            or not isinstance(y, (int, float))
            or not math.isfinite(float(x))
            or not math.isfinite(float(y))
        ):
            raise ValueError("Resolved SLD endpoint scene coordinates must be finite numbers")
        # snap_points() are expressed in document/scene coordinates. Never
        # apply viewport zoom or device-pixel scaling here: doing so would
        # make electrical attachment move as the engineer zooms the canvas.
        return QPointF(float(x), float(y))


__all__ = ["SLDEndpointResolver"]
