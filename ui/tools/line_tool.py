# ============================================================
# File: ui/tools/line_tool.py
# GridForge V2 — Line Placement Tool
# Author: Subhendu Mishra
# ============================================================
"""Place a modeled Transmission Line branch asset through the canonical draft lifecycle."""

from .model_placement_tool import ModelPlacementTool


class LineTool(ModelPlacementTool):
    """Thin specialization for the modeled Transmission Line asset."""

    TOOL_ID = "line"
    MODEL_NAME = "Line"
    SYMBOL_ID = "line"


__all__ = ["LineTool"]
