"""SLD CVT primary shunt attachment tool."""

from .shunt_instrument_attachment_tool import ShuntInstrumentAttachmentTool


class CVTTool(ShuntInstrumentAttachmentTool):
    TOOL_ID = "cvt"

    def __init__(self, controller, *, application, selection_manager, snap_system,
                 preview_layer=None, symbol_registry=None, creation_parameters=None):
        super().__init__(
            controller,
            application=application,
            selection_manager=selection_manager,
            snap_system=snap_system,
            equipment_type="cvt",
            symbol_id="cvt",
            preview_layer=preview_layer,
            symbol_registry=symbol_registry,
            creation_parameters=creation_parameters,
        )


__all__ = ["CVTTool"]
