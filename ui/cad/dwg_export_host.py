"""Application-host composition for the existing DWG export plugin.

The UI host supplies its canonical DocumentManager and SLD projection. GridForge
engineering identity and revision remain owned by Application; this module only
captures detached drawing snapshots and builds immutable export plans.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable
from uuid import uuid4

from core.application import Application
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
    """Build only the requested SLD/Control plans from the active workspace."""

    _DRAWING_TYPES = frozenset({"sld", "control"})

    def __init__(
        self,
        *,
        document_manager: DocumentManager,
        sld_projection: SLDCanvasProjection,
        symbol_registry: SymbolRegistry,
        sld_coordinate_transform: SLDCoordinateTransform | None = None,
        control_coordinate_transform: ControlCoordinateTransform | None = None,
        control_symbol_ids: dict[str, str] | None = None,
        symbol_profile: SymbolProfile = SymbolProfile.ANSI_IEEE,
    ) -> None:
        if not isinstance(document_manager, DocumentManager):
            raise TypeError("document_manager must be DocumentManager")
        if not isinstance(sld_projection, SLDCanvasProjection):
            raise TypeError("sld_projection must be SLDCanvasProjection")
        if not isinstance(symbol_registry, SymbolRegistry):
            raise TypeError("symbol_registry must be SymbolRegistry")
        if sld_coordinate_transform is not None and not isinstance(
            sld_coordinate_transform, SLDCoordinateTransform
        ):
            raise TypeError("sld_coordinate_transform must be a reviewed SLDCoordinateTransform or None")
        if control_coordinate_transform is not None and not isinstance(
            control_coordinate_transform, ControlCoordinateTransform
        ):
            raise TypeError(
                "control_coordinate_transform must be a reviewed ControlCoordinateTransform or None"
            )
        if control_symbol_ids is not None:
            if (
                not isinstance(control_symbol_ids, dict)
                or not control_symbol_ids
                or any(
                    not isinstance(key, str) or not key.strip()
                    or not isinstance(value, str) or not value.strip()
                    for key, value in control_symbol_ids.items()
                )
            ):
                raise ValueError("control_symbol_ids must be a non-empty explicit string-to-string mapping or None")
        self.document_manager = document_manager
        self.sld_projection = sld_projection
        self.symbol_registry = symbol_registry
        self.sld_coordinate_transform = sld_coordinate_transform
        self.control_coordinate_transform = control_coordinate_transform
        self.control_symbol_ids = None if control_symbol_ids is None else dict(control_symbol_ids)
        self.symbol_profile = (
            symbol_profile if isinstance(symbol_profile, SymbolProfile)
            else SymbolProfile(symbol_profile)
        )

    def __call__(self, application: Application) -> Callable[[str, SymbolProfile], DrawingPlan]:
        if not isinstance(application, Application):
            raise TypeError("application must be the canonical Application")

        paired: dict[str, DrawingPlan] = {}
        delivered: set[str] = set()
        active_profile: SymbolProfile | None = None

        def capture_requested(
            profile: SymbolProfile, requested_types: tuple[str, ...]
        ) -> dict[str, DrawingPlan]:
            lifecycle = application.project_lifecycle
            context = lifecycle.context
            project_id = getattr(context, "project_id", None)
            if not isinstance(project_id, str) or not project_id:
                raise RuntimeError("Open an Application project before exporting DWG.")
            generation, revision = lifecycle.activation_generation, application.revision
            document_id: str | None = None
            sources: dict[str, Any] = {}

            if "sld" in requested_types:
                if self.sld_coordinate_transform is None:
                    raise RuntimeError("A reviewed SLD coordinate transform is required for SLD export.")
                document_id = self.document_manager.active_document_id
                if not isinstance(document_id, str) or not document_id:
                    raise RuntimeError("Activate an SLD document before exporting its DWG.")
                sld_dto = SLDExportSnapshotCapture().capture(
                    application, self.document_manager, self.sld_projection,
                    project_id=project_id, document_id=document_id,
                )
                sources["sld"] = SLDProjectionDrawingSnapshotAdapter().capture(
                    sld_dto,
                    coordinate_transform=self.sld_coordinate_transform,
                    symbol_profile=profile,
                    entity_builder=SLDNodeEntityBuilder(self.symbol_registry).build,
                )

            if "control" in requested_types:
                if self.control_coordinate_transform is None or self.control_symbol_ids is None:
                    raise RuntimeError(
                        "A reviewed Control coordinate transform and explicit Control symbol mapping "
                        "are required for Control export."
                    )
                sources["control"] = ControlProjectionDrawingSnapshotAdapter().capture(
                    application,
                    project_id=project_id,
                    coordinate_transform=self.control_coordinate_transform,
                    symbol_profile=profile,
                    entity_builder=ControlDrawingEntityBuilder(
                        self.symbol_registry, symbol_ids=self.control_symbol_ids,
                    ).build,
                )

            if (
                application.project_lifecycle is not lifecycle
                or lifecycle.context is not context
                or lifecycle.activation_generation != generation
                or application.revision != revision
                or (
                    document_id is not None
                    and self.document_manager.active_document_id != document_id
                )
            ):
                raise RuntimeError(
                    "Project, document, activation or Application revision changed during DWG capture."
                )
            if len({(source.project_id, source.source_revision) for source in sources.values()}) != 1:
                raise RuntimeError(
                    "Requested SLD and Control snapshots do not share one project and Application revision."
                )

            export_id = str(uuid4())
            return {
                kind: DrawingPlanFactory.from_snapshot(replace(source, export_id=export_id))
                for kind, source in sources.items()
            }

        def begin_export(profile: SymbolProfile, drawing_types: tuple[str, ...]) -> None:
            nonlocal active_profile
            if paired or delivered or active_profile is not None:
                raise RuntimeError("A DWG export snapshot is already active.")
            requested = tuple(drawing_types)
            if (
                not requested
                or len(set(requested)) != len(requested)
                or any(kind not in self._DRAWING_TYPES for kind in requested)
            ):
                raise ValueError("DWG export request must select SLD, Control, or both without duplicates.")
            selected_profile = profile if isinstance(profile, SymbolProfile) else SymbolProfile(profile)
            reviewed_profiles = {
                item.profile
                for item in self.symbol_registry.definitions()
                if item.review_status == "reviewed"
            }
            if selected_profile not in reviewed_profiles:
                raise ValueError(
                    f"No reviewed symbol definitions are available for profile {selected_profile.value!r}."
                )
            captured = capture_requested(selected_profile, requested)
            if set(captured) != set(requested):
                raise RuntimeError("Production DWG capture did not return exactly the requested drawing types.")
            paired.update(captured)
            active_profile = selected_profile

        def build(drawing_type: str, profile: SymbolProfile) -> DrawingPlan:
            if drawing_type not in self._DRAWING_TYPES:
                raise ValueError("Production DWG host supports separate 'sld' and 'control' plans only.")
            selected_profile = profile if isinstance(profile, SymbolProfile) else SymbolProfile(profile)
            if active_profile is None or selected_profile is not active_profile or drawing_type not in paired:
                raise RuntimeError("DWG plan builder must be called inside one active export transaction.")
            if drawing_type in delivered:
                raise ValueError(f"Duplicate {drawing_type!r} plan request in one DWG export.")
            delivered.add(drawing_type)
            return paired[drawing_type]

        def end_export() -> None:
            nonlocal active_profile
            paired.clear()
            delivered.clear()
            active_profile = None

        setattr(build, "begin_export", begin_export)
        setattr(build, "end_export", end_export)
        return build


def make_production_dwg_host_composition_factory(
    *,
    configuration: DWGExportConfiguration,
    sld_coordinate_transform: SLDCoordinateTransform | None = None,
    control_coordinate_transform: ControlCoordinateTransform | None = None,
    control_symbol_ids: dict[str, str] | None = None,
    symbol_profile: SymbolProfile = SymbolProfile.ANSI_IEEE,
):
    """Create the callback accepted by main.build_application(dw...).

    Reviewed catalogue, coordinate mappings and Control symbol associations
    remain explicit caller-supplied inputs; no default or guessed values exist.
    Only the requested drawing's mapping is required at export time.
    """
    if not isinstance(configuration, DWGExportConfiguration):
        raise TypeError("configuration must be DWGExportConfiguration")
    registry = configuration.symbol_registry
    if not isinstance(registry, SymbolRegistry):
        raise TypeError("configuration must contain a SymbolRegistry")

    def compose(
        application: Application,
        document_manager: DocumentManager,
        sld_projection: SLDCanvasProjection,
    ):
        factory = ProductionDWGPlanBuilderFactory(
            document_manager=document_manager,
            sld_projection=sld_projection,
            symbol_registry=registry,
            sld_coordinate_transform=sld_coordinate_transform,
            control_coordinate_transform=control_coordinate_transform,
            control_symbol_ids=control_symbol_ids,
            symbol_profile=symbol_profile,
        )
        return configuration, factory

    return compose


__all__ = [
    "ProductionDWGPlanBuilderFactory",
    "make_production_dwg_host_composition_factory",
]
