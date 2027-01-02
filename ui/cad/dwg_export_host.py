"""UI-side production composition for the optional GridForge DWG plugin.

This module is the host boundary: it may bind UI lifecycle adapters to detached
plugin DTOs, while plugins.dwg_export remains independent of UI packages.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable
from uuid import uuid4

from core.plugin_sdk import EngineeringPluginHost
from ui.canvas.sld_canvas_projection import SLDCanvasProjection
from ui.canvas.sld_export_snapshot_adapter import SLDExportSnapshotCapture
from ui.workspace.document_manager import DocumentManager

from plugins.dwg_export import (
    ControlCoordinateTransform,
    ControlDrawingEntityBuilder,
    ControlProjectionDrawingSnapshotAdapter,
    DWGExportConfiguration,
    DrawingPlan,
    DrawingPlanFactory,
    SLDCoordinateTransform,
    SLDNodeEntityBuilder,
    SLDProjectionDrawingSnapshotAdapter,
    SymbolProfile,
    SymbolRegistry,
    compose_dwg_export_workflow,
)


class ProductionDWGPlanBuilderFactory:
    """Bind reviewed production inputs to one exact Application instance."""

    def __init__(
        self, *, project_id: str, document_id: str,
        document_manager: DocumentManager, sld_projection: SLDCanvasProjection,
        symbol_registry: SymbolRegistry,
        sld_coordinate_transform: SLDCoordinateTransform,
        control_coordinate_transform: ControlCoordinateTransform,
        control_symbol_ids: dict[str, str],
        symbol_profile: SymbolProfile = SymbolProfile.ANSI_IEEE,
    ) -> None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("project_id must be a non-empty string")
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")
        if not isinstance(document_manager, DocumentManager):
            raise TypeError("document_manager must be DocumentManager")
        if not isinstance(sld_projection, SLDCanvasProjection):
            raise TypeError("sld_projection must be SLDCanvasProjection")
        if not isinstance(symbol_registry, SymbolRegistry):
            raise TypeError("symbol_registry must be SymbolRegistry")
        if not isinstance(sld_coordinate_transform, SLDCoordinateTransform):
            raise TypeError("sld_coordinate_transform must be reviewed SLDCoordinateTransform")
        if not isinstance(control_coordinate_transform, ControlCoordinateTransform):
            raise TypeError("control_coordinate_transform must be reviewed ControlCoordinateTransform")
        if not isinstance(control_symbol_ids, dict) or not control_symbol_ids:
            raise ValueError("control_symbol_ids must explicitly map Control component types to symbols")
        self.project_id, self.document_id = project_id.strip(), document_id.strip()
        self.document_manager, self.sld_projection = document_manager, sld_projection
        self.symbol_registry = symbol_registry
        self.sld_coordinate_transform = sld_coordinate_transform
        self.control_coordinate_transform = control_coordinate_transform
        self.control_symbol_ids = dict(control_symbol_ids)
        self.symbol_profile = symbol_profile if isinstance(symbol_profile, SymbolProfile) else SymbolProfile(symbol_profile)

    def __call__(self, application: Any) -> Callable[[str, SymbolProfile], DrawingPlan]:
        if application is None or not callable(getattr(application, "read_control", None)):
            raise TypeError("Application must expose callable read_control()")
        if getattr(application, "presentation", None) is None:
            raise RuntimeError("Application must have the active SLD presentation")
        if getattr(application, "project_lifecycle", None) is None:
            raise RuntimeError("Application must expose project_lifecycle")

        paired: dict[str, DrawingPlan] = {}
        delivered: set[str] = set()

        def capture_pair(profile: SymbolProfile) -> dict[str, DrawingPlan]:
            lifecycle = application.project_lifecycle
            context = lifecycle.context
            if context is None or context.project_id != self.project_id:
                raise RuntimeError("Production DWG host project is not the active Application project")
            generation, revision = lifecycle.activation_generation, application.revision

            sld_dto = SLDExportSnapshotCapture().capture(
                application, self.document_manager, self.sld_projection,
                project_id=self.project_id, document_id=self.document_id,
            )
            sld_source = SLDProjectionDrawingSnapshotAdapter().capture(
                sld_dto, coordinate_transform=self.sld_coordinate_transform,
                symbol_profile=profile,
                entity_builder=SLDNodeEntityBuilder(self.symbol_registry).build,
            )
            control_source = ControlProjectionDrawingSnapshotAdapter().capture(
                application, project_id=self.project_id,
                coordinate_transform=self.control_coordinate_transform,
                symbol_profile=profile,
                entity_builder=ControlDrawingEntityBuilder(
                    self.symbol_registry, symbol_ids=self.control_symbol_ids,
                ).build,
            )
            if (
                application.revision != revision
                or application.project_lifecycle is not lifecycle
                or lifecycle.context is not context
                or lifecycle.activation_generation != generation
                or context.project_id != self.project_id
            ):
                raise RuntimeError("Application project, activation or revision changed during DWG capture")
            if sld_source.source_revision != control_source.source_revision:
                raise RuntimeError("SLD and Control snapshots do not share one Application revision")
            if sld_source.project_id != control_source.project_id:
                raise RuntimeError("SLD and Control snapshots do not share one project identity")

            export_id = str(uuid4())
            return {
                "sld": DrawingPlanFactory.from_snapshot(replace(sld_source, export_id=export_id)),
                "control": DrawingPlanFactory.from_snapshot(replace(control_source, export_id=export_id)),
            }

        def build(drawing_type: str, profile: SymbolProfile) -> DrawingPlan:
            if drawing_type not in {"sld", "control"}:
                raise ValueError("Production DWG host supports separate 'sld' and 'control' plans only")
            profile = profile if isinstance(profile, SymbolProfile) else SymbolProfile(profile)
            if profile is not self.symbol_profile:
                raise ValueError("Requested symbol profile differs from the host-approved profile")
            if not paired or drawing_type in delivered:
                paired.clear()
                delivered.clear()
                paired.update(capture_pair(profile))
            result = paired[drawing_type]
            delivered.add(drawing_type)
            if delivered == {"sld", "control"}:
                paired.clear()
                delivered.clear()
            return result

        return build


def compose_production_dwg_export_workflow(
    host: EngineeringPluginHost, *, application: Any,
    configuration: DWGExportConfiguration,
    plan_builder_factory: ProductionDWGPlanBuilderFactory,
):
    if not isinstance(configuration, DWGExportConfiguration):
        raise TypeError("configuration must be DWGExportConfiguration")
    if not isinstance(plan_builder_factory, ProductionDWGPlanBuilderFactory):
        raise TypeError("plan_builder_factory must be ProductionDWGPlanBuilderFactory")
    if configuration.symbol_registry is not plan_builder_factory.symbol_registry:
        raise ValueError("DWG plugin and plan builder must share the exact reviewed SymbolRegistry")
    return compose_dwg_export_workflow(
        host, application=application, configuration=configuration,
        plan_builder_factory=plan_builder_factory,
    )


__all__ = ["ProductionDWGPlanBuilderFactory", "compose_production_dwg_export_workflow"]
