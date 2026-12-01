from __future__ import annotations

import pytest

from ui.core.spatial_index_2d import UniformGridSpatialIndex2D


def test_uniform_grid_returns_only_intersecting_local_bounds():
    index = UniformGridSpatialIndex2D(cell_size=100.0)
    index.insert(1, (-10.0, -10.0, 20.0, 20.0))
    index.insert(2, (500.0, 500.0, 20.0, 20.0))

    assert index.query((-5.0, -5.0, 10.0, 10.0)) == {1}
    assert index.query((490.0, 490.0, 40.0, 40.0)) == {2}
    assert index.query((1000.0, 1000.0, 10.0, 10.0)) == set()


def test_uniform_grid_handles_negative_coordinates_and_cell_boundaries():
    index = UniformGridSpatialIndex2D(cell_size=64.0)
    index.insert(1, (-64.0, -64.0, 0.0, 0.0))
    index.insert(2, (0.0, 0.0, 64.0, 64.0))

    assert index.query((-64.0, -64.0, 0.0, 0.0)) == {1}
    assert index.query((64.0, 64.0, 0.0, 0.0)) == {2}


def test_uniform_grid_replaces_and_removes_item_bounds():
    index = UniformGridSpatialIndex2D(cell_size=32.0)
    index.insert(7, (0.0, 0.0, 10.0, 10.0))
    index.insert(7, (200.0, 200.0, 10.0, 10.0))

    assert index.query((0.0, 0.0, 10.0, 10.0)) == set()
    assert index.query((200.0, 200.0, 10.0, 10.0)) == {7}
    index.remove(7)
    assert index.item_count == 0
    assert index.query((200.0, 200.0, 10.0, 10.0)) == set()


def test_uniform_grid_keeps_very_large_bounds_in_overflow_set():
    index = UniformGridSpatialIndex2D(cell_size=1.0)
    index.insert(9, (-10000.0, -10000.0, 20000.0, 20000.0))

    assert index.query((123.0, 456.0, 1.0, 1.0)) == {9}
    assert index.query((50000.0, 50000.0, 1.0, 1.0)) == set()


@pytest.mark.parametrize(
    "bounds",
    [
        (0.0, 0.0, -1.0, 1.0),
        (0.0, 0.0, 1.0, float("inf")),
        (0.0, 0.0, float("nan"), 1.0),
    ],
)
def test_uniform_grid_rejects_invalid_bounds(bounds):
    index = UniformGridSpatialIndex2D()
    with pytest.raises(ValueError):
        index.insert(1, bounds)
