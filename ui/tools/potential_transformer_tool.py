"""SLD potential-transformer primary shunt attachment tool."""

from .shunt_instrument_attachment_tool import ShuntInstrumentAttachmentTool


class PotentialTransformerTool(ShuntInstrumentAttachmentTool):
    TOOL_ID = "potential_transformer"

    def __init__(self, controller, *, application, selection_manager, snap_system,
                 preview_layer=None, symbol_registry=None, creation_parameters=None):
        super().__init__(
            controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
            equipment_type="potential_transformer",
            symbol_id="potential_transformer",
            preview_layer=preview_layer,
            symbol_registry=symbol_registry,
            creation_parameters=creation_parameters,
        )


__all__ = ["PotentialTransformerTool"]
