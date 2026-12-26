"""Compatibility exports for the Core physical instrumentation aggregate.

The collection and target validator are Core measurement-domain types; new
Application, persistence and service code should import them from
:mod:`core.measurement.project_instrumentation`.
"""
from core.measurement.project_instrumentation import (
    ProjectInstrumentationCollection,
    validate_instrumentation_targets,
)

__all__ = ["ProjectInstrumentationCollection", "validate_instrumentation_targets"]
