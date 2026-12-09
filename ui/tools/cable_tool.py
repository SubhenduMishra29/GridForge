# ============================================================
# File: ui/tools/cable_tool.py
# GridForge V2 — Cable Placement Tool
# Author: Subhendu Mishra
# ============================================================
"""Place a modeled Power Cable branch asset through the canonical draft lifecycle."""

from .model_placement_tool import ModelPlacementTool


class CableTool(ModelPlacementTool):
    """Thin specialization for the modeled Power Cable asset."""

    TOOL_ID = "cable"
    MODEL_NAME = "Cable"
    SYMBOL_ID = "cable"


__all__ = ["CableTool"]
