# ============================================================
# File: core/application/services/voltage_instrument_measurement_association_service.py
# GridForge V2 — Application PT/CVT Measurement Association Service
# ============================================================

"""Project-scoped Application facade for Core PT/CVT association resolution."""

from __future__ import annotations

from typing import Any

from core.network import (
    VoltageInstrumentMeasurementAssociation,
    VoltageInstrumentMeasurementAssociationResolver,
)


class VoltageInstrumentMeasurementAssociationService:
    """Resolve PT/CVT placement against the active project's canonical Network."""

    def resolve(
        self, context: Any, instrument_id: str,
    ) -> VoltageInstrumentMeasurementAssociation:
        if context is None:
            raise ValueError("An active project context is required for PT/CVT association resolution.")
        project_id = getattr(context, "project_id", None)
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("The active project context must expose a valid project_id.")
        network = getattr(context, "network", None)
        if network is None:
            raise ValueError("The active project context does not expose its canonical Network.")
        return VoltageInstrumentMeasurementAssociationResolver(network).resolve(instrument_id)

    def resolve_all(
        self, context: Any,
    ) -> tuple[VoltageInstrumentMeasurementAssociation, ...]:
        if context is None:
            raise ValueError("An active project context is required for PT/CVT association resolution.")
        project_id = getattr(context, "project_id", None)
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("The active project context must expose a valid project_id.")
        network = getattr(context, "network", None)
        if network is None:
            raise ValueError("The active project context does not expose its canonical Network.")
        resolver = VoltageInstrumentMeasurementAssociationResolver(network)
        return tuple(
            resolver.resolve(item)
            for item in sorted(
                (*network.potential_transformers, *network.capacitive_voltage_transformers),
                key=lambda value: value.id,
            )
        )


__all__ = ["VoltageInstrumentMeasurementAssociationService"]
