"""Atomic Application command for replacing project physical instrumentation."""
from __future__ import annotations

from uuid import UUID, uuid4

from core.application.command import Command
from core.application.reversible import ReversibleCommand
from core.measurement.project_instrumentation import ProjectInstrumentationCollection


SET_PROJECT_INSTRUMENTATION = "project_instrumentation.set_collection"


class SetProjectInstrumentationCommand(ReversibleCommand):
    def __init__(
        self,
        *,
        expected_collection: ProjectInstrumentationCollection,
        replacement_collection: ProjectInstrumentationCollection,
        command_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> None:
        if not isinstance(expected_collection, ProjectInstrumentationCollection):
            raise TypeError("expected_collection must be a ProjectInstrumentationCollection.")
        if not isinstance(replacement_collection, ProjectInstrumentationCollection):
            raise TypeError("replacement_collection must be a ProjectInstrumentationCollection.")
        if expected_collection == replacement_collection:
            raise ValueError("Replacement instrumentation collection must differ from expected collection.")
        if expected_collection.project_id != replacement_collection.project_id:
            raise ValueError("Instrumentation replacement cannot change project ownership.")
        super().__init__(
            command_type=SET_PROJECT_INSTRUMENTATION,
            payload={
                "expected_collection": expected_collection,
                "replacement_collection": replacement_collection,
            },
            command_id=command_id or uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
        )

    def inverse(self) -> Command:
        return SetProjectInstrumentationCommand(
            expected_collection=self.payload["replacement_collection"],
            replacement_collection=self.payload["expected_collection"],
            correlation_id=self.correlation_id,
            causation_id=self.command_id,
        )


__all__ = ["SET_PROJECT_INSTRUMENTATION", "SetProjectInstrumentationCommand"]
