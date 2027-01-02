"""Project-scoped Application authority for physical Panel Design revisions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from core.application.command import Command
from core.application.commands.panel_design_commands import (
    SET_PANEL_DESIGN_COLLECTION, SetPanelDesignCollectionCommand,
)
from core.application.results import ApplicationResult
from core.application.transaction import Transaction
from core.model.panel_design import PanelDesign, PanelEquipmentReference


EquipmentReferenceValidator = Callable[[str, PanelEquipmentReference], bool]


@dataclass(frozen=True, slots=True)
class PanelDesignServiceState:
    project_id: str | None
    activation_generation: int
    network: Any | None
    designs: tuple[PanelDesign, ...]


class PanelDesignService:
    """Own active-project Panel Design revisions and transactional replacement.

    The injected equipment-reference validator must resolve both the canonical
    equipment ID and incarnation ID against the active project's Core model.
    This service never creates or edits electrical equipment.
    """

    def __init__(self, equipment_reference_validator: EquipmentReferenceValidator) -> None:
        if not callable(equipment_reference_validator):
            raise TypeError("equipment_reference_validator must be callable.")
        self._equipment_reference_validator = equipment_reference_validator
        self._project_id: str | None = None
        self._activation_generation = 0
        self._network: Any | None = None
        self._designs: tuple[PanelDesign, ...] = ()

    @property
    def project_id(self) -> str | None:
        return self._project_id

    @property
    def activation_generation(self) -> int:
        return self._activation_generation

    @property
    def designs(self) -> tuple[PanelDesign, ...]:
        return self._designs

    def snapshot_state(self) -> PanelDesignServiceState:
        return PanelDesignServiceState(
            self._project_id, self._activation_generation, self._network, self._designs
        )

    def restore_state(self, state: PanelDesignServiceState) -> None:
        if not isinstance(state, PanelDesignServiceState):
            raise TypeError("state must be a PanelDesignServiceState.")
        self._project_id = state.project_id
        self._activation_generation = state.activation_generation
        self._network = state.network
        self._designs = state.designs

    def activate(
        self, project_id: str | None, network: Any | None, *,
        generation: int, designs: tuple[PanelDesign, ...] = (),
    ) -> PanelDesignServiceState:
        if project_id is None:
            if network is not None or designs:
                raise ValueError("Project-less activation cannot contain a Network or Panel Designs.")
            next_generation = 0
        else:
            if not isinstance(project_id, str) or not project_id.strip():
                raise ValueError("project_id must be a non-empty string.")
            if network is None:
                raise ValueError("An active project Network is required.")
            if isinstance(generation, bool) or not isinstance(generation, int) or generation < 1:
                raise ValueError("generation must be a positive integer.")
            if not isinstance(designs, tuple) or any(not isinstance(item, PanelDesign) for item in designs):
                raise TypeError("designs must be a tuple of PanelDesign records.")
            if any(item.project_id != project_id for item in designs):
                raise ValueError("Activated Panel Designs must belong to the active project.")
            if len({item.panel_id for item in designs}) != len(designs):
                raise ValueError("Activated Panel Designs contain duplicate panel IDs.")
            self._validate_equipment_references(project_id, designs)
            next_generation = generation
        previous = self.snapshot_state()
        self._project_id = project_id
        self._activation_generation = next_generation
        self._network = network
        self._designs = tuple(designs)
        return previous

    @staticmethod
    def _placement_bounds(placement):
        from math import cos, radians, sin
        angle = radians(placement.rotation_deg)
        half_width = placement.width_mm / 2.0
        half_height = placement.height_mm / 2.0
        extent_x = abs(half_width * cos(angle)) + abs(half_height * sin(angle))
        extent_y = abs(half_width * sin(angle)) + abs(half_height * cos(angle))
        centre_x = placement.x_mm + half_width
        centre_y = placement.y_mm + half_height
        return (
            centre_x - extent_x, centre_y - extent_y,
            centre_x + extent_x, centre_y + extent_y,
        )

    def _validate_equipment_references(
        self, project_id: str, designs: tuple[PanelDesign, ...]
    ) -> None:
        placed_equipment: dict[tuple[str, str], str] = {}
        for design in designs:
            for reference in design.equipment_references:
                identity = (reference.equipment_id, reference.equipment_incarnation_id)
                previous_panel = placed_equipment.get(identity)
                if previous_panel is not None and previous_panel != design.panel_id:
                    raise ValueError(
                        f"Core equipment incarnation {reference.equipment_id!r} is already placed "
                        f"in Panel Design {previous_panel!r}; one physical instance cannot occupy two panels."
                    )
                placed_equipment[identity] = design.panel_id
                if self._equipment_reference_validator(project_id, reference) is not True:
                    raise ValueError(
                        "Panel Design references an unknown or stale Core equipment incarnation: "
                        f"{reference.equipment_id!r}."
                    )
            bounds = [
                (placement.placement_id, self._placement_bounds(placement))
                for placement in design.placements
            ]
            for index, (left_id, left) in enumerate(bounds):
                for right_id, right in bounds[index + 1:]:
                    overlap_x = min(left[2], right[2]) - max(left[0], right[0])
                    overlap_y = min(left[3], right[3]) - max(left[1], right[1])
                    if overlap_x > 1e-6 and overlap_y > 1e-6:
                        raise ValueError(
                            f"Panel Design {design.panel_id!r} placements {left_id!r} and "
                            f"{right_id!r} overlap in the rotated front-elevation envelope."
                        )

    def create_replace_command(
        self, replacement: tuple[PanelDesign, ...]
    ) -> SetPanelDesignCollectionCommand:
        if self._project_id is None:
            raise RuntimeError("No active project is available for Panel Design authoring.")
        return SetPanelDesignCollectionCommand(
            project_id=self._project_id,
            expected_designs=self._designs,
            replacement_designs=tuple(replacement),
            activation_generation=self._activation_generation,
        )

    def create_design_command(self, design: PanelDesign) -> SetPanelDesignCollectionCommand:
        if not isinstance(design, PanelDesign):
            raise TypeError("design must be a PanelDesign.")
        if design.revision != 1 or design.lifecycle_status != "DRAFT":
            raise ValueError("A new Panel Design must start at revision 1 in DRAFT.")
        if any(item.panel_id == design.panel_id for item in self._designs):
            raise ValueError(f"Panel Design {design.panel_id!r} already exists.")
        return self.create_replace_command(self._designs + (design,))

    def create_revision_command(self, design: PanelDesign) -> SetPanelDesignCollectionCommand:
        if not isinstance(design, PanelDesign):
            raise TypeError("design must be a PanelDesign.")
        matches = [item for item in self._designs if item.panel_id == design.panel_id]
        if len(matches) != 1:
            raise KeyError(f"Panel Design {design.panel_id!r} does not exist uniquely.")
        current = matches[0]
        if current.lifecycle_status == "RETIRED":
            raise ValueError("A retired Panel Design cannot be revised or reactivated.")
        if design.revision != current.revision + 1:
            raise ValueError("Panel Design revision must advance exactly by one.")
        if design.project_id != current.project_id:
            raise ValueError("Panel Design revision cannot change project ownership.")
        replacement = tuple(
            design if item.panel_id == design.panel_id else item for item in self._designs
        )
        return self.create_replace_command(replacement)

    def create_retire_command(self, panel_id: str) -> SetPanelDesignCollectionCommand:
        from dataclasses import replace
        matches = [item for item in self._designs if item.panel_id == panel_id]
        if len(matches) != 1:
            raise KeyError(f"Panel Design {panel_id!r} does not exist uniquely.")
        current = matches[0]
        if current.lifecycle_status == "RETIRED":
            raise ValueError("Panel Design is already retired.")
        retired = replace(
            current, revision=current.revision + 1, lifecycle_status="RETIRED"
        )
        return self.create_revision_command(retired)

    def supports(self, command: Command) -> bool:
        return command.command_type == SET_PANEL_DESIGN_COLLECTION

    def execute(
        self, command: Command, context: Any, transaction: Transaction
    ) -> ApplicationResult[tuple[PanelDesign, ...]]:
        if not isinstance(command, SetPanelDesignCollectionCommand):
            raise TypeError("command must be SetPanelDesignCollectionCommand.")
        if not isinstance(transaction, Transaction) or not transaction.active:
            raise ValueError("Panel Design changes require an active Application transaction.")
        if self._project_id is None or getattr(context, "network", None) is not self._network:
            raise ValueError("Panel Design command does not target the active project Network.")
        if command.payload["project_id"] != self._project_id:
            raise ValueError("Panel Design command belongs to a different active project.")
        if command.payload["activation_generation"] != self._activation_generation:
            raise ValueError("Panel Design command belongs to a stale project activation generation.")
        expected = command.payload["expected_designs"]
        replacement = command.payload["replacement_designs"]
        if expected is not self._designs:
            raise ValueError("Panel Design collection changed after command preparation.")
        self._validate_equipment_references(self._project_id, replacement)

        old_by_id = {item.panel_id: item for item in expected}
        new_by_id = {item.panel_id: item for item in replacement}
        if set(old_by_id) - set(new_by_id):
            raise ValueError("Panel Designs must be retired, not physically removed.")
        for panel_id, old in old_by_id.items():
            new = new_by_id[panel_id]
            if new == old:
                continue
            if new.revision != old.revision + 1:
                raise ValueError(f"Panel Design {panel_id!r} must advance exactly one revision.")
            if old.lifecycle_status == "RETIRED":
                raise ValueError(f"Retired Panel Design {panel_id!r} is immutable.")
            allowed_transitions = {
                "DRAFT": {"DRAFT", "IN_REVIEW", "RETIRED"},
                "IN_REVIEW": {"DRAFT", "APPROVED", "RETIRED"},
                "APPROVED": {"DRAFT", "RETIRED"},
            }
            if new.lifecycle_status not in allowed_transitions.get(old.lifecycle_status, set()):
                raise ValueError(
                    f"Invalid Panel Design lifecycle transition for {panel_id!r}: "
                    f"{old.lifecycle_status} -> {new.lifecycle_status}."
                )
        for panel_id, new in new_by_id.items():
            if panel_id not in old_by_id and (new.revision != 1 or new.lifecycle_status != "DRAFT"):
                raise ValueError("New Panel Designs must start at revision 1 in DRAFT.")

        previous = self._designs
        project_id, generation, network = (
            self._project_id, self._activation_generation, self._network
        )
        self._designs = replacement

        def undo() -> None:
            if (
                self._project_id != project_id
                or self._activation_generation != generation
                or self._network is not network
                or self._designs is not replacement
            ):
                raise RuntimeError("Stale Panel Design undo rejected.")
            self._designs = previous

        try:
            transaction.record_undo(undo)
        except Exception:
            self._designs = previous
            raise
        return ApplicationResult.success_result(
            value=replacement,
            message="Project Panel Design collection updated.",
            metadata={
                "project_id": project_id,
                "activation_generation": generation,
                "panel_count": len(replacement),
                "atomic": True,
            },
        )

    def handlers(self) -> dict[str, Any]:
        return {SET_PANEL_DESIGN_COLLECTION: self.execute}


__all__ = ["PanelDesignService", "PanelDesignServiceState"]
