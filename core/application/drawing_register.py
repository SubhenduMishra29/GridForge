"""Compatibility exports for the Core CAD Drawing Register contract.

New Application, Persistence and plugin code should import the immutable
register records from :mod:`core.cad.drawing_register`.
"""
from core.cad.drawing_register import (
    DRAWING_REGISTER_SCHEMA_VERSION,
    DrawingRegister,
    DrawingRegisterEntry,
)

__all__ = ["DRAWING_REGISTER_SCHEMA_VERSION", "DrawingRegister", "DrawingRegisterEntry"]
