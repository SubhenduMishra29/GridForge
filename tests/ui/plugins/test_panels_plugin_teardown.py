from __future__ import annotations

from types import SimpleNamespace

from ui.panels.ct_secondary_channel_editor import CTSecondaryChannelEditor
from ui.panels.default_panels import PropertiesPanelWidget
from ui.panels.voltage_transformer_secondary_circuit_panel import (
    VoltageTransformerSecondaryCircuitPanel,
)


class _EventBus:
    def __init__(self) -> None:
        self.subscriptions: list[tuple[type, object]] = []

    def subscribe(self, event_type: type, callback: object) -> None:
        self.subscriptions.append((event_type, callback))

    def unsubscribe(self, event_type: type, callback: object) -> None:
        self.subscriptions.remove((event_type, callback))


class _Signal:
    def __init__(self) -> None:
        self.callbacks: list[object] = []

    def connect(self, callback: object) -> None:
        self.callbacks.append(callback)

    def disconnect(self, callback: object) -> None:
        self.callbacks.remove(callback)


def test_ct_secondary_editor_unbinds_exact_application_callback(qapp, monkeypatch) -> None:
    editor = CTSecondaryChannelEditor()
    monkeypatch.setattr(editor, "_refresh_channels", lambda: None)
    bus = _EventBus()
    application = SimpleNamespace(
        execute=lambda command: None,
        read_measurement_channel_configurations=lambda *args: (),
        read_measurement_channels=lambda *args: (),
        event_bus=bus,
    )

    editor.bind_application(application)
    assert len(bus.subscriptions) == 1

    editor.unbind_application()

    assert bus.subscriptions == []
    assert editor._application is None
    assert editor._event_callback is None
    editor.unbind_application()


def test_pt_cvt_editor_unbinds_exact_application_callback(qapp, monkeypatch) -> None:
    editor = VoltageTransformerSecondaryCircuitPanel()
    monkeypatch.setattr(editor, "_refresh", lambda: None)
    bus = _EventBus()
    application = SimpleNamespace(
        read_instrumentation_wiring=lambda *args: (),
        add_instrumentation_wiring_record=lambda *args: None,
        update_instrumentation_wiring_record=lambda *args: None,
        event_bus=bus,
    )

    editor.bind_application(application)
    assert len(bus.subscriptions) == 1

    editor.unbind_application()

    assert bus.subscriptions == []
    assert editor._application is None
    assert editor._event_callback is None
    editor.unbind_application()


def test_properties_panel_disconnects_exact_controller_callbacks(qapp) -> None:
    panel = PropertiesPanelWidget()
    tool_changed = _Signal()
    state_changed = _Signal()
    panel._creation_controller = object()
    panel._configuration_signal_bindings = [
        (tool_changed, panel._on_tool_changed),
        (state_changed, panel._refresh_commit_network_action),
    ]
    tool_changed.connect(panel._on_tool_changed)
    state_changed.connect(panel._refresh_commit_network_action)

    panel.unbind_configuration_runtime()

    assert tool_changed.callbacks == []
    assert state_changed.callbacks == []
    assert panel._configuration_signal_bindings == []
    assert panel._creation_controller is None
    assert panel._application is None


def test_properties_panel_retains_failed_disconnect_for_retry(qapp) -> None:
    panel = PropertiesPanelWidget()

    class _RetrySignal(_Signal):
        def __init__(self) -> None:
            super().__init__()
            self.fail = True

        def disconnect(self, callback: object) -> None:
            if self.fail:
                raise ValueError("disconnect failed")
            super().disconnect(callback)

    signal = _RetrySignal()
    callback = panel._on_tool_changed
    signal.connect(callback)
    panel._configuration_signal_bindings = [(signal, callback)]

    try:
        panel.unbind_configuration_runtime()
    except ExceptionGroup as exc:
        assert "runtime observer teardown failed" in str(exc)
    else:
        raise AssertionError("Expected controller disconnect failure")

    assert panel._configuration_signal_bindings == [(signal, callback)]

    signal.fail = False
    panel.unbind_configuration_runtime()
    assert signal.callbacks == []
    assert panel._configuration_signal_bindings == []
