from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.model import EndpointReference
from core.application.creation_schema import creation_contracts_from_definitions
from core.application.draft.network import DraftEndpointReference
from ui.core.qt import QPointF
from ui.core.snap_system import SnapType
from ui.tools.endpoint_identity_adapter import EndpointIdentityAdapter
from ui.tools.potential_transformer_tool import PotentialTransformerTool
from ui.tools.cvt_tool import CVTTool


class FakeSnapSystem:
    def __init__(self, results):
        self.results = list(results)

    def snap(self, *_args, **_kwargs):
        return self.results.pop(0)


class FakeApplication:
    def __init__(self, result=None):
        self.commands = []
        self.result = result or SimpleNamespace(success=True, message="", metadata={})

    def execute(self, command):
        self.commands.append(command)
        return self.result


class FakeSelection:
    def __init__(self):
        self.selected = None

    def select_single(self, identity):
        self.selected = identity


def _snap(x, y):
    return SimpleNamespace(
        snap_type=SnapType.OBJECT,
        position=QPointF(float(x), float(y)),
        draft_id=None,
    )


@pytest.mark.parametrize(
    ("tool_class", "equipment_type"),
    ((PotentialTransformerTool, "potential_transformer"), (CVTTool, "cvt")),
)
def test_pt_cvt_tool_selects_two_endpoints_and_dispatches_shunt_command(
    monkeypatch, tool_class, equipment_type
):
    first = EndpointReference.bus("BUS-1", "attachment-1")
    second = EndpointReference.bus("BUS-2", "attachment-2")
    third = EndpointReference.bus("BUS-3", "attachment-3")
    fourth = EndpointReference.bus("BUS-4", "attachment-4")
    endpoints = iter((first, second, third, fourth))
    monkeypatch.setattr(
        EndpointIdentityAdapter,
        "from_snap_result",
        staticmethod(lambda _snap_result: next(endpoints)),
    )

    app = FakeApplication()
    selection = FakeSelection()
    tool = tool_class(
        SimpleNamespace(),
        application=app,
        selection_manager=selection,
        snap_system=FakeSnapSystem((_snap(10, 20), _snap(110, 20), _snap(210, 20), _snap(310, 20))),
    )
    tool.activate()

    assert tool.mouse_press({"scene_position": (10, 20)}) is True
    assert tool.has_source_endpoint is True
    assert app.commands == []

    assert tool.mouse_press({"scene_position": (110, 20)}) is True
    assert len(app.commands) == 1
    command = app.commands[0]
    assert command.command_type == "connectivity.attach_shunt_instrument"
    assert command.payload["equipment_type"] == equipment_type
    assert command.payload["endpoint_a"] == first
    assert command.payload["endpoint_b"] == second
    assert "connection_id" not in command.payload
    assert selection.selected == command.payload["equipment_id"]
    first_equipment_id = command.payload["equipment_id"]
    assert tool.has_source_endpoint is False

    assert tool.mouse_press({"scene_position": (210, 20)}) is True
    assert tool.mouse_press({"scene_position": (310, 20)}) is True
    assert len(app.commands) == 2
    assert app.commands[1].payload["equipment_id"] != first_equipment_id


def test_pt_cvt_tool_rejects_draft_endpoint_before_dispatch(monkeypatch):
    tool = CVTTool(
        SimpleNamespace(),
        application=FakeApplication(),
        selection_manager=FakeSelection(),
        snap_system=FakeSnapSystem((_snap(0, 0),)),
    )
    draft_snap = _snap(0, 0)
    draft_snap.draft_id = "draft-network-1"
    with pytest.raises(ValueError, match="committed Core endpoints"):
        tool._canonical_core_endpoint(draft_snap)
    assert tool.application.commands == []


@pytest.mark.parametrize(
    ("tool_class", "equipment_type", "primary_roles"),
    (
        (PotentialTransformerTool, "potential_transformer", ("primary_a", "primary_b")),
        (CVTTool, "cvt", ("H1", "H2")),
    ),
)
def test_pt_cvt_tool_builds_atomic_draft_command_for_core_endpoints(
    tool_class, equipment_type, primary_roles
):
    contracts = creation_contracts_from_definitions()
    application = SimpleNamespace(
        presentation=SimpleNamespace(document_id="document-active"),
        creation_contract_registry=SimpleNamespace(resolve=lambda key: contracts[key]),
    )
    tool = tool_class(
        SimpleNamespace(active_layer_id="layer-main"),
        application=application,
        selection_manager=FakeSelection(),
        snap_system=FakeSnapSystem(()),
    )
    first = EndpointReference.bus("BUS-1", "attachment-1")
    second = EndpointReference.bus("BUS-2", "attachment-2")

    command = tool._build_draft_shunt_command(first, second, (50.0, 60.0))

    assert command.command_type == "draft.create_shunt_instrument"
    assert command.payload["document_id"] == "document-active"
    equipment = command.payload["equipment"]
    assert equipment["equipment_type"] == equipment_type
    assert equipment["terminal_contract"] == tuple(contracts[equipment_type]["terminal_contract"])
    assert equipment["required_connection_terminals"] == primary_roles
    assert equipment["placement"] == (50.0, 60.0)
    assert equipment["layer_id"] == "layer-main"
    connections = command.payload["connections"]
    assert len(connections) == 2
    assert {
        connection["target"]["terminal_role"] for connection in connections
    } == set(primary_roles)
    assert all(connection["source"]["scope"] == "core" for connection in connections)
    assert all(connection["target"]["scope"] == "draft" for connection in connections)
