from __future__ import annotations

import pytest

from core.application.errors import ValidationError
from core.application.services.sld_endpoint_geometry import transform_local_anchor
from core.application.services.sld_service import SLDService


@pytest.mark.parametrize(
    ("rotation", "scale", "mirror_x", "mirror_y", "expected"),
    [
        (0.0, 1.0, False, False, (110.0, 220.0)),
        (90.0, 1.0, False, False, (80.0, 210.0)),
        (0.0, 2.0, False, False, (120.0, 240.0)),
        (0.0, 1.0, True, False, (90.0, 220.0)),
        (0.0, 1.0, False, True, (110.0, 180.0)),
        (90.0, 2.0, True, False, (60.0, 180.0)),
    ],
)
def test_transform_local_anchor_matches_persisted_symbol_transform(
    rotation, scale, mirror_x, mirror_y, expected
):
    assert transform_local_anchor(
        (100.0, 200.0),
        (10.0, 20.0),
        rotation_deg=rotation,
        scale=scale,
        mirror_x=mirror_x,
        mirror_y=mirror_y,
    ) == pytest.approx(expected)


class _Node:
    def __init__(self, node_id):
        self.node_id = node_id


class _Endpoint:
    pass


@pytest.mark.parametrize(
    ("captured", "current", "reason"),
    [
        (((10.0, 20.0), (90.0, 20.0)), ((11.0, 20.0), (90.0, 20.0)), "source_moved"),
        (((10.0, 20.0), (90.0, 20.0)), ((10.0, 20.0), (91.0, 20.0)), "target_moved"),
    ],
)
def test_insertion_rejects_changed_live_endpoint_anchor(captured, current, reason):
    service = object.__new__(SLDService)
    service._endpoint_anchor_resolver = lambda node, endpoint: (
        current[0] if node.node_id == "source" else current[1]
    )
    route_geometry = {"source": captured[0], "target": captured[1]}

    with pytest.raises(ValidationError) as error:
        service._validate_endpoint_geometry_snapshot(
            connection_id="wire-1",
            presentation_id="sld-wire-1",
            route_geometry=route_geometry,
            source_node=_Node("source"),
            target_node=_Node("target"),
            source_endpoint=_Endpoint(),
            target_endpoint=_Endpoint(),
        )

    assert error.value.code == "INSERTION_ENDPOINT_GEOMETRY_STALE"
    assert error.value.details["connection_id"] == "wire-1"


def test_insertion_accepts_unchanged_live_endpoint_anchors():
    service = object.__new__(SLDService)
    service._endpoint_anchor_resolver = lambda node, endpoint: (
        (10.0, 20.0) if node.node_id == "source" else (90.0, 20.0)
    )

    assert service._validate_endpoint_geometry_snapshot(
        connection_id="wire-1",
        presentation_id="sld-wire-1",
        route_geometry={"source": (10.0, 20.0), "target": (90.0, 20.0)},
        source_node=_Node("source"),
        target_node=_Node("target"),
        source_endpoint=_Endpoint(),
        target_endpoint=_Endpoint(),
    ) is None



def test_insertion_fails_closed_when_endpoint_anchor_resolver_is_unavailable():
    service = object.__new__(SLDService)
    service._endpoint_anchor_resolver = None

    with pytest.raises(ValidationError) as error:
        service._validate_endpoint_geometry_snapshot(
            connection_id="wire-1",
            presentation_id="sld-wire-1",
            route_geometry={
                "source": (10.0, 20.0),
                "target": (90.0, 20.0),
            },
            source_node=_Node("source"),
            target_node=_Node("target"),
            source_endpoint=_Endpoint(),
            target_endpoint=_Endpoint(),
        )

    assert error.value.code == "INSERTION_ENDPOINT_GEOMETRY_STALE"
    assert error.value.details["reason"] == "current_endpoint_anchor_unavailable"
