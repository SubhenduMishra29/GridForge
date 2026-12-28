"""Application-owned operating mode for the integrated engineering workbench.

The mode is session policy, not persisted engineering data and not a tool-level
interaction mode. Application owns it because command authorization must remain
effective when callers bypass the UI action router.
"""

from enum import Enum


class WorkbenchMode(str, Enum):
    """Top-level operating policy for base engineering authoring and studies."""

    EDIT = "edit"
    STUDY = "study"


__all__ = ["WorkbenchMode"]
