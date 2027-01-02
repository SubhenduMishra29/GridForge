"""Atomic reversible Application command for project Panel Design revisions."""
from __future__ import annotations

from uuid import UUID, uuid4

from core.application.command import Command
from core.application.reversible import ReversibleCommand
from core.model.panel_design import PanelDesign

SET_PANEL_DESIGN_COLLECTION = "panel_design.set_collection"


def _validate_snapshot(value: tuple[PanelDesign, ...], field: str) -> None:
    if not isinstance(value, tuple):
        raise TypeError(f"{field} must be a tuple of PanelDesign records.")
    if any(not isinstance(item, PanelDesign) for item in value):
        raise TypeError(f"{field} must contain only PanelDesign records.")
    ids = [item.panel_id for item in value]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{field} contains duplicate panel_id values.")
    projects = {item.project_id for item in value}
    if len(projects) > 1:
        raise ValueError(f"{field} cannot mix project identities.")


class SetPanelDesignCollectionCommand(ReversibleCommand):
    """Replace the active project's immutable Panel Design snapshot atomically."""

    def __init__(
        self, *, project_id: str,
        expected_designs: tuple[PanelDesign, ...],
        replacement_designs: tuple[PanelDesign, ...],
        activation_generation: int,
        command_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("project_id must be a non-empty string.")
        project_id = project_id.strip()
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        _validate_snapshot(expected_designs, "expected_designs")
        _validate_snapshot(replacement_designs, "replacement_designs")
        if expected_designs == replacement_designs:
            raise ValueError("Panel Design replacement must change the current snapshot.")
        for snapshot_name, snapshot in (
            ("expected_designs", expected_designs),
            ("replacement_designs", replacement_designs),
        ):
            if any(item.project_id != project_id for item in snapshot):
                raise ValueError(f"{snapshot_name} contains a Panel Design from another project.")
        super().__init__(
            command_type=SET_PANEL_DESIGN_COLLECTION,
            payload={
                "project_id": project_id,
                "expected_designs": expected_designs,
                "replacement_designs": replacement_designs,
                "activation_generation": activation_generation,
            },
            command_id=command_id or uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
        )

    def inverse(self) -> Command:
        return SetPanelDesignCollectionCommand(
            project_id=self.payload["project_id"],
            expected_designs=self.payload["replacement_designs"],
            replacement_designs=self.payload["expected_designs"],
            activation_generation=self.payload["activation_generation"],
            correlation_id=self.correlation_id,
            causation_id=self.command_id,
        )


__all__ = ["SET_PANEL_DESIGN_COLLECTION", "SetPanelDesignCollectionCommand"]
