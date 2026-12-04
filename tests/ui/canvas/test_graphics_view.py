from __future__ import annotations

import pytest

from ui.canvas.graphics_view import GraphicsView
from ui.canvas.grid_scene import GridScene


@pytest.fixture(scope="session")
def qapp():
    import os
    from ui.core.qt import QApplication
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    return app if app is not None else QApplication([])


class FakeController:
    pass


class FakeToolManager:
    pass


class FakeInteractionManager:
    def mouse_press(self, event): return True
    def mouse_move(self, event): return True
    def mouse_release(self, event): return True
    def mouse_double_click(self, event): return True
    def key_press(self, event): return True
    def key_release(self, event): return True


class FakeNavigationController:
    def handle_wheel(self, event): return True


@pytest.fixture
def canvas(qapp):
    return GraphicsView(FakeController(), FakeToolManager(), scene=GridScene())


def test_requires_controller(qapp):
    with pytest.raises(ValueError, match="controller must not be None"):
        GraphicsView(None, FakeToolManager(), scene=GridScene())


def test_requires_tool_manager(qapp):
    with pytest.raises(ValueError, match="tool_manager must not be None"):
        GraphicsView(FakeController(), None, scene=GridScene())


def test_requires_scene(qapp):
    with pytest.raises(ValueError, match="scene must not be None"):
        GraphicsView(FakeController(), FakeToolManager(), scene=None)


def test_initialization_uses_injected_canvas_services(canvas):
    assert canvas.controller is not None
    assert canvas.tool_manager is not None
    assert canvas.graphics_scene is canvas.scene()
    assert canvas.objectName() == "SLDCanvasView"
    assert canvas.hasMouseTracking() is True


def test_services_can_be_bound_once(canvas):
    interaction = FakeInteractionManager()
    navigation = FakeNavigationController()
    canvas.bind_services(interaction_manager=interaction, navigation_controller=navigation)
    assert canvas.interaction_manager is interaction
    assert canvas.navigation_controller is navigation


def test_service_binding_rejects_duplicate_binding(canvas):
    canvas.bind_services(interaction_manager=FakeInteractionManager(), navigation_controller=FakeNavigationController())
    with pytest.raises(RuntimeError):
        canvas.bind_services(interaction_manager=FakeInteractionManager(), navigation_controller=FakeNavigationController())


def test_service_binding_requires_both_services(canvas):
    with pytest.raises(ValueError):
        canvas.bind_services(interaction_manager=None, navigation_controller=FakeNavigationController())
    with pytest.raises(ValueError):
        canvas.bind_services(interaction_manager=FakeInteractionManager(), navigation_controller=None)


def test_dispose_releases_ui_service_references(canvas):
    canvas.bind_services(interaction_manager=FakeInteractionManager(), navigation_controller=FakeNavigationController())
    canvas.dispose()
    assert canvas.interaction_manager is None
    assert canvas.navigation_controller is None
    assert canvas.controller is None
    assert canvas.tool_manager is None


def test_view_metrics_start_empty_and_return_defensive_summaries(canvas):
    metrics = canvas.last_view_metrics
    assert metrics["paint"]["count"] == 0
    assert metrics["input_dispatch"] == {}
    metrics["paint"]["count"] = 99
    assert canvas.last_view_metrics["paint"]["count"] == 0


def test_timing_summary_reports_bounded_percentiles():
    summary = GraphicsView._summarize_timing_samples((0.001, 0.002, 0.003, 0.004, 0.005))
    assert summary["count"] == 5
    assert summary["last_ms"] == pytest.approx(5.0)
    assert summary["p50_ms"] == pytest.approx(3.0)
    assert summary["p95_ms"] == pytest.approx(5.0)
    assert summary["max_ms"] == pytest.approx(5.0)


def test_input_dispatch_samples_are_bounded(canvas):
    for index in range(600):
        canvas._record_input_dispatch("mouse_move", float(index) / 1000000.0)
    assert len(canvas._input_dispatch_samples["mouse_move"]) == 512
    assert canvas.last_view_metrics["input_dispatch"]["mouse_move"]["count"] == 512
