"""Regression tests for canonical SLD route geometry."""

import pytest

from ui.sld.sld_model import SLDRoute


def test_orthogonal_route_rejects_diagonal_segments():
    with pytest.raises(ValueError, match="cannot contain diagonal"):
        SLDRoute(
            routing_mode="orthogonal",
            points=((10.0, 0.0), (20.0, 15.0)),
        )


def test_orthogonal_route_accepts_axis_aligned_segments():
    route = SLDRoute(
        routing_mode="orthogonal",
        points=((10.0, 0.0), (10.0, 15.0), (20.0, 15.0)),
    )
    assert route.points == ((10.0, 0.0), (10.0, 15.0), (20.0, 15.0))


@pytest.mark.parametrize("routing_mode", ["direct", "orthogonal", "manual"])
def test_route_removes_redundant_forward_collinear_bends(routing_mode):
    route = SLDRoute(
        routing_mode=routing_mode,
        points=((10.0, 0.0), (20.0, 0.0), (30.0, 0.0), (30.0, 10.0)),
    )
    assert route.points == ((10.0, 0.0), (30.0, 0.0), (30.0, 10.0))


def test_route_preserves_collinear_reversal():
    route = SLDRoute(
        routing_mode="manual",
        points=((0.0, 0.0), (10.0, 0.0), (5.0, 0.0), (5.0, 10.0)),
    )
    assert route.points == ((0.0, 0.0), (10.0, 0.0), (5.0, 0.0), (5.0, 10.0))
