"""Project-scoped Application authority for physical instrument inventory."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from core.application.command import Command
from core.application.commands.project_instrumentation_commands import (
    SET_PROJECT_INSTRUMENTATION, SetProjectInstrumentationCommand,
)
from core.measurement.project_instrumentation import (
    ProjectInstrumentationCollection, validate_instrumentation_targets,
)
from core.application.results import ApplicationResult
from core.application.transaction import Transaction
from core.measurement.measurement_source import (
    MeasurementSourceInstallation, PhysicalMeasurementSource,
)


@dataclass(frozen=True, slots=True)
class ProjectInstrumentationServiceState:
    project_id: str | None
    activation_generation: int
    network: Any | None
    collection: ProjectInstrumentationCollection


class ProjectInstrumentationService:
    """Own source/installation identity, project activation and transactional edits."""

    def __init__(self) -> None:
        self._project_id: str | None = None
        self._activation_generation = 0
        self._network: Any | None = None
        self._collection = ProjectInstrumentationCollection("unbound")
        self._channel_transition_validator: Any | None = None

    @property
    def project_id(self) -> str | None:
        return self._project_id

    @property
    def activation_generation(self) -> int:
        return self._activation_generation

    @property
    def collection(self) -> ProjectInstrumentationCollection:
        return self._collection

    def bind_channel_transition_validator(self, validator: Any | None) -> None:
        """Protect active physical MeasurementChannels from orphaning edits."""
        if validator is not None and not callable(validator):
            raise TypeError("channel transition validator must be callable or None.")
        self._channel_transition_validator = validator

    def snapshot_state(self) -> ProjectInstrumentationServiceState:
        return ProjectInstrumentationServiceState(
            self._project_id, self._activation_generation, self._network, self._collection
        )

    def restore_state(self, state: ProjectInstrumentationServiceState) -> None:
        if not isinstance(state, ProjectInstrumentationServiceState):
            raise TypeError("state must be a ProjectInstrumentationServiceState.")
        self._project_id = state.project_id
        self._activation_generation = state.activation_generation
        self._network = state.network
        self._collection = state.collection

    def activate(
        self, context: Any | None, collection: ProjectInstrumentationCollection | None = None,
        *, network: Any | None = None, generation: int = 0,
    ) -> ProjectInstrumentationServiceState:
        if context is None:
            candidate = ProjectInstrumentationCollection("unbound")
            if collection is not None and collection != candidate:
                raise ValueError("A project-less activation cannot contain physical instruments.")
            next_project, next_generation, next_network = None, 0, None
        else:
            project_id = getattr(context, "project_id", None)
            if not isinstance(project_id, str) or not project_id.strip():
                raise ValueError("Project context must expose a canonical project_id.")
            candidate = collection or ProjectInstrumentationCollection(project_id)
            if not isinstance(candidate, ProjectInstrumentationCollection):
                raise TypeError("collection must be a ProjectInstrumentationCollection.")
            if candidate.project_id != project_id:
                raise ValueError("Physical instrumentation belongs to a different project.")
            if isinstance(generation, bool) or not isinstance(generation, int) or generation < 1:
                raise ValueError("generation must be a positive integer.")
            validate_instrumentation_targets(candidate, network)
            next_project, next_generation, next_network = project_id, generation, network
        previous = self.snapshot_state()
        self._project_id, self._activation_generation = next_project, next_generation
        self._network, self._collection = next_network, candidate
        return previous

    def create_replace_command(
        self, replacement: ProjectInstrumentationCollection
    ) -> SetProjectInstrumentationCommand:
        if not isinstance(replacement, ProjectInstrumentationCollection):
            raise TypeError("replacement must be a ProjectInstrumentationCollection.")
        return SetProjectInstrumentationCommand(
            expected_collection=self._collection, replacement_collection=replacement,
        )

    def create_add_record_command(self, record: Any) -> SetProjectInstrumentationCommand:
        if isinstance(record, PhysicalMeasurementSource):
            field = "sources"
            key = "source_id"
        elif isinstance(record, MeasurementSourceInstallation):
            field = "installations"
            key = "installation_id"
        else:
            raise TypeError(f"Unsupported physical instrumentation record type: {type(record)!r}.")
        records = getattr(self._collection, field)
        identity = getattr(record, key)
        if any(getattr(item, key) == identity for item in records):
            raise ValueError(f"Physical instrumentation identity {identity!r} already exists.")
        return self.create_replace_command(replace(self._collection, **{field: records + (record,)}))

    def create_update_record_command(self, record: Any) -> SetProjectInstrumentationCommand:
        if isinstance(record, PhysicalMeasurementSource):
            field, key = "sources", "source_id"
        elif isinstance(record, MeasurementSourceInstallation):
            field, key = "installations", "installation_id"
        else:
            raise TypeError(f"Unsupported physical instrumentation record type: {type(record)!r}.")
        records = list(getattr(self._collection, field))
        matches = [index for index, item in enumerate(records) if getattr(item, key) == getattr(record, key)]
        if len(matches) != 1:
            raise KeyError(f"Physical instrumentation identity {getattr(record, key)!r} does not exist uniquely.")
        records[matches[0]] = record
        return self.create_replace_command(replace(self._collection, **{field: tuple(records)}))

    def create_remove_record_command(
        self, record_type: type, record_id: str
    ) -> SetProjectInstrumentationCommand:
        fields = {
            PhysicalMeasurementSource: ("sources", "source_id"),
            MeasurementSourceInstallation: ("installations", "installation_id"),
        }
        try:
            field, key = fields[record_type]
        except KeyError as exc:
            raise TypeError(f"Unsupported physical instrumentation record type: {record_type!r}.") from exc
        records = getattr(self._collection, field)
        remaining = tuple(item for item in records if getattr(item, key) != record_id)
        if len(remaining) == len(records):
            raise KeyError(f"Physical instrumentation identity {record_id!r} does not exist.")
        # Collection construction rejects removal of a source still referenced by installations.
        return self.create_replace_command(replace(self._collection, **{field: remaining}))

    def supports(self, command: Command) -> bool:
        return command.command_type == SET_PROJECT_INSTRUMENTATION

    def execute(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        if not isinstance(command, SetProjectInstrumentationCommand):
            raise TypeError("command must be SetProjectInstrumentationCommand.")
        if not isinstance(transaction, Transaction) or not transaction.active:
            raise ValueError("Physical instrumentation mutations require an active transaction.")
        # ApplicationContext deliberately carries only the canonical Network;
        # project identity is fenced by the service's activated project scope
        # and the immutable expected/replacement collection identities below.
        network = getattr(context, "network", None)
        if self._project_id is None or network is not self._network:
            raise ValueError("Physical instrumentation command does not target the active project Network.")
        if command.payload["expected_collection"] is not self._collection:
            raise ValueError("Physical instrumentation changed since command preparation.")
        replacement = command.payload["replacement_collection"]
        if replacement.project_id != self._project_id:
            raise ValueError("Physical instrumentation replacement belongs to a different project.")
        validate_instrumentation_targets(replacement, network)
        previous = self._collection
        validator = self._channel_transition_validator
        if validator is not None:
            validator(previous, replacement)
        project_id, generation = self._project_id, self._activation_generation
        self._collection = replacement

        def undo() -> None:
            if (
                self._project_id != project_id
                or self._activation_generation != generation
                or self._network is not network
                or self._collection is not replacement
            ):
                raise RuntimeError("Stale physical instrumentation undo rejected.")
            self._collection = previous

        try:
            transaction.record_undo(undo)
        except Exception:
            self._collection = previous
            raise
        return ApplicationResult.success_result(
            value=replacement,
            message="Project physical instrumentation updated.",
            metadata={
                "project_id": project_id,
                "activation_generation": generation,
                "sources": len(replacement.sources),
                "installations": len(replacement.installations),
            },
        )

    def handlers(self) -> dict[str, Any]:
        return {SET_PROJECT_INSTRUMENTATION: self.execute}


__all__ = ["ProjectInstrumentationService", "ProjectInstrumentationServiceState"]
