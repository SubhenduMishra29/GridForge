# ============================================================
# File: ui/tools/default_tool_registry.py
# GridForge V2 — Default UI Tool Registry
# Author: Subhendu Mishra
# ============================================================
"""Default concrete UI tool factories for GridForge V2.

The registry provides definitions/factories only. ToolManager owns runtime
instances and lifecycle. Every concrete tool receives the same canonical
Application dependency contract.
"""

from __future__ import annotations

from typing import Any, Callable

from ui.tools.battery_tool import BatteryTool
from ui.tools.line_tool import LineTool
from ui.tools.breaker_tool import BreakerTool
from ui.tools.bus_tool import BusTool
from ui.tools.cable_tool import CableTool
from ui.tools.capacitor_tool import CapacitorTool
from ui.tools.cvt_tool import CVTTool
from ui.tools.current_transformer_tool import CurrentTransformerTool
from ui.tools.disconnector_tool import DisconnectorTool
from ui.tools.fuse_tool import FuseTool
from ui.tools.generator_tool import GeneratorTool
from ui.tools.grid_tool import GridTool
from ui.tools.wire_tool import WireTool
from ui.tools.orthogonal_routing_tool import OrthogonalRoutingTool
from ui.tools.load_tool import LoadTool
from ui.tools.motor_tool import MotorTool
from ui.tools.potential_transformer_tool import PotentialTransformerTool
from ui.tools.reactor_tool import ReactorTool
from ui.tools.relay_tool import RelayTool
from ui.tools.select_tool import SelectTool
from ui.tools.shunt_tool import ShuntTool
from ui.tools.solar_tool import SolarTool
from ui.tools.switch_tool import SwitchTool
from ui.tools.synchronous_machine_tool import SynchronousMachineTool
from ui.tools.transformer_tool import TransformerTool
from ui.tools.model_placement_tool import ModelPlacementTool
from ui.tools.electrical_insertion_tool import ElectricalInsertionTool
from ui.equipment.symbol.symbol_registry import SymbolRegistry


ToolFactory = Callable[..., Any]


def create_default_tool_factories(
    *,
    controller: Any,
    application: Any,
    selection_manager: Any,
    snap_system: Any,
    preview_layer: Any = None,
    symbol_registry: SymbolRegistry | None = None,
) -> dict[str, ToolFactory]:
    """Return the standard concrete-tool factory mapping.

    Tools are not instantiated here. ToolManager remains the sole runtime
    owner and supplies the same dependency contract to every factory.
    """

    def factory(tool_class: type[Any]) -> ToolFactory:
        if issubclass(tool_class, ModelPlacementTool):
            if symbol_registry is None:
                raise ValueError(
                    "symbol_registry is required for ModelPlacementTool factories."
                )
            return lambda **_ignored: tool_class(
                controller=controller,
                application=application,
                selection_manager=selection_manager,
                snap_system=snap_system,
                preview_layer=preview_layer,
                symbol_registry=symbol_registry,
            )
        if tool_class is SelectTool:
            return lambda **_ignored: tool_class(
                controller=controller,
                application=application,
                selection_manager=selection_manager,
                snap_system=snap_system,
                preview_layer=preview_layer,
            )
        return lambda **_ignored: tool_class(
            controller=controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
        )

    def transformer_factory(**_ignored: Any) -> TransformerTool:
        if symbol_registry is None:
            raise ValueError(
                "symbol_registry is required for TransformerTool."
            )
        return TransformerTool(
            controller=controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
            preview_layer=preview_layer,
            symbol_registry=symbol_registry,
        )

    def insertion_factory(**_ignored: Any) -> ElectricalInsertionTool:
        if symbol_registry is None:
            raise ValueError("symbol_registry is required for ElectricalInsertionTool.")
        return ElectricalInsertionTool(
            controller=controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
            preview_layer=preview_layer,
            symbol_registry=symbol_registry,
        )

    def orthogonal_routing_factory(**_ignored: Any) -> OrthogonalRoutingTool:
        return OrthogonalRoutingTool(controller=controller, application=application, selection_manager=selection_manager, snap_system=snap_system, preview_layer=preview_layer)

    def shunt_instrument_factory(tool_class: type[Any]) -> ToolFactory:
        if symbol_registry is None:
            raise ValueError("symbol_registry is required for PT/CVT shunt attachment tools.")
        return lambda **_ignored: tool_class(
            controller=controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
            preview_layer=preview_layer,
            symbol_registry=symbol_registry,
        )

    return {
        "electrical-insertion": insertion_factory,
        "orthogonal-routing": orthogonal_routing_factory,
        "select": factory(SelectTool),
        "bus": factory(BusTool),
        "wire": factory(WireTool),
        "line": factory(LineTool),
        "cable": factory(CableTool),
        "transformer": transformer_factory,
        "switch": factory(SwitchTool),
        "breaker": factory(BreakerTool),
        "disconnector": factory(DisconnectorTool),
        "fuse": factory(FuseTool),
        "load": factory(LoadTool),
        "generator": factory(GeneratorTool),
        "synchronous_machine": factory(SynchronousMachineTool),
        "motor": factory(MotorTool),
        "shunt": factory(ShuntTool),
        "capacitor": factory(CapacitorTool),
        "reactor": factory(ReactorTool),
        "solar": factory(SolarTool),
        "battery": factory(BatteryTool),
        "grid": factory(GridTool),
        "current_transformer": factory(CurrentTransformerTool),
        "potential_transformer": shunt_instrument_factory(PotentialTransformerTool),
        "cvt": shunt_instrument_factory(CVTTool),
        "relay": factory(RelayTool),
    }


__all__ = ["ToolFactory", "create_default_tool_factories"]
