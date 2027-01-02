"""Application-owned transformer profile revision aggregate and commands."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping
from uuid import uuid4

from core.network import Network
from .command import Command
from plugins.transformer.profile import TransformerProfile, validate_transformer_profile_windings
from plugins.transformer.measurement_binding import (
    TransformerMeasurementBinding, resolve_transformer_measurement_bindings,
)
from plugins.transformer.telemetry import build_transformer_channel_catalogue_for_core

TRANSFORMER_PROFILE_COLLECTION_SCHEMA = 1
PUT_TRANSFORMER_PROFILE = "transformer_profile.put"
REMOVE_TRANSFORMER_PROFILE = "transformer_profile.remove"
SET_TRANSFORMER_MEASUREMENT_BINDINGS = "transformer_profile.set_measurement_bindings"


@dataclass(frozen=True, slots=True)
class TransformerProfileRecord:
    project_id: str
    profile: TransformerProfile
    revision: int
    activation_generation: int
    measurement_bindings: tuple[TransformerMeasurementBinding, ...] = ()

    def __post_init__(self):
        if not isinstance(self.project_id, str) or not self.project_id or self.project_id != self.project_id.strip():
            raise ValueError("project_id must be canonical non-empty text.")
        if not isinstance(self.profile, TransformerProfile):
            raise TypeError("profile must be a TransformerProfile.")
        for name in ("revision", "activation_generation"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer.")
        bindings = tuple(self.measurement_bindings)
        if any(not isinstance(item, TransformerMeasurementBinding) for item in bindings):
            raise TypeError("measurement_bindings must contain TransformerMeasurementBinding values.")
        if any(item.equipment_id != self.profile.transformer_id for item in bindings):
            raise ValueError("Transformer measurement binding belongs to a different equipment identity.")
        point_ids = [item.telemetry_channel_id for item in bindings]
        core_ids = [item.measurement_channel_id for item in bindings]
        if len(point_ids) != len(set(point_ids)) or len(core_ids) != len(set(core_ids)):
            raise ValueError("Transformer measurement bindings must have unique telemetry and Core channel identities.")
        object.__setattr__(self, "measurement_bindings", tuple(sorted(bindings, key=lambda item: item.telemetry_channel_id)))

    def to_mapping(self):
        return {
            "project_id": self.project_id, "profile_revision": self.revision,
            "profile": self.profile.to_mapping(),
            "measurement_bindings": [
                {
                    "equipment_id": item.equipment_id,
                    "telemetry_channel_id": item.telemetry_channel_id,
                    "measurement_channel_id": item.measurement_channel_id,
                }
                for item in self.measurement_bindings
            ],
        }

    @classmethod
    def from_mapping(cls, data: Mapping[str, object], *, project_id: str, activation_generation: int):
        if not isinstance(data, Mapping) or set(data) != {"project_id", "profile_revision", "profile", "measurement_bindings"}:
            raise ValueError("Transformer profile record fields are not canonical.")
        if data["project_id"] != project_id:
            raise ValueError("Transformer profile record belongs to a different project.")
        raw_bindings = data["measurement_bindings"]
        if not isinstance(raw_bindings, list):
            raise TypeError("Transformer measurement_bindings must be an array.")
        bindings = []
        for item in raw_bindings:
            if not isinstance(item, Mapping) or set(item) != {"equipment_id", "telemetry_channel_id", "measurement_channel_id"}:
                raise ValueError("Transformer measurement binding fields are not canonical.")
            bindings.append(TransformerMeasurementBinding(**dict(item)))
        return cls(
            project_id, TransformerProfile.from_mapping(data["profile"]),
            data["profile_revision"], activation_generation, tuple(bindings)
        )


@dataclass(frozen=True, slots=True)
class TransformerProfileCollection:
    project_id: str
    activation_generation: int
    records: tuple[TransformerProfileRecord, ...] = ()
    revision_history: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        if not isinstance(self.project_id, str) or not self.project_id or self.project_id != self.project_id.strip():
            raise ValueError("project_id must be canonical non-empty text.")
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        records = tuple(self.records)
        if any(not isinstance(item, TransformerProfileRecord) for item in records):
            raise TypeError("records must contain TransformerProfileRecord values.")
        ids = [item.profile.transformer_id for item in records]
        if len(ids) != len(set(ids)):
            raise ValueError("Transformer profile collection contains duplicate transformer identities.")
        bound_channel_ids = [
            binding.measurement_channel_id
            for item in records for binding in item.measurement_bindings
        ]
        telemetry_point_ids = [
            binding.telemetry_channel_id
            for item in records for binding in item.measurement_bindings
        ]
        if len(bound_channel_ids) != len(set(bound_channel_ids)):
            raise ValueError("A Core MeasurementChannel cannot be bound to more than one transformer telemetry point.")
        if len(telemetry_point_ids) != len(set(telemetry_point_ids)):
            raise ValueError("A transformer telemetry point cannot be bound more than once in the project.")
        if any(item.project_id != self.project_id or item.activation_generation != self.activation_generation for item in records):
            raise ValueError("Transformer profile record project or activation identity is stale.")
        history = tuple(self.revision_history)
        seen = set()
        for item in history:
            if not isinstance(item, tuple) or len(item) != 2:
                raise TypeError("revision_history must contain (transformer_id, revision) pairs.")
            key, value = item
            if not isinstance(key, str) or not key or key != key.strip() or key in seen:
                raise ValueError("revision_history transformer identities must be unique canonical strings.")
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError("revision_history values must be positive integers.")
            seen.add(key)
        highwater = dict(history)
        for item in records:
            if highwater.get(item.profile.transformer_id) != item.revision:
                raise ValueError("Active transformer profile revision must equal its persisted high-water mark.")
        object.__setattr__(self, "records", tuple(sorted(records, key=lambda item: item.profile.transformer_id)))
        object.__setattr__(self, "revision_history", tuple(sorted(history)))

    @classmethod
    def empty(cls, project_id: str, activation_generation: int):
        return cls(project_id, activation_generation, (), ())

    def get(self, transformer_id: str):
        return next((item for item in self.records if item.profile.transformer_id == transformer_id), None)

    def put(self, profile: TransformerProfile, *, expected_revision: int | None,
            activation_generation: int, network: Network):
        if activation_generation != self.activation_generation:
            raise RuntimeError("Stale transformer profile command activation rejected.")
        if not isinstance(network, Network):
            raise TypeError("network must be the active Core Network.")
        transformer = network.get_by_identity(profile.transformer_id)
        validate_transformer_profile_windings(profile, transformer)
        if expected_revision is not None and (
            isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1
        ):
            raise ValueError("expected_revision must be a positive integer or None.")
        current = self.get(profile.transformer_id)
        if (current is not None and current.measurement_bindings and current.profile != profile):
            raise ValueError(
                "Remove or revalidate persisted MeasurementChannel bindings before changing the transformer profile."
            )
        if (current is not None and current.revision != expected_revision):
            raise RuntimeError("Transformer profile changed since command preparation.")
        if current is None and expected_revision is not None:
            raise RuntimeError("Transformer profile changed since command preparation.")
        highwater = dict(self.revision_history)
        revision = highwater.get(profile.transformer_id, 0) + 1
        bindings = current.measurement_bindings if current is not None else ()
        record = TransformerProfileRecord(self.project_id, profile, revision, self.activation_generation, bindings)
        records = tuple(item for item in self.records if item.profile.transformer_id != profile.transformer_id) + (record,)
        highwater[profile.transformer_id] = revision
        return TransformerProfileCollection(self.project_id, self.activation_generation, records, tuple(highwater.items()))

    def remove(self, transformer_id: str, *, expected_revision: int, activation_generation: int):
        if not isinstance(transformer_id, str) or not transformer_id or transformer_id != transformer_id.strip():
            raise ValueError("transformer_id must be canonical non-empty text.")
        if activation_generation != self.activation_generation:
            raise RuntimeError("Stale transformer profile command activation rejected.")
        current = self.get(transformer_id)
        if current is None or current.revision != expected_revision:
            raise RuntimeError("Transformer profile changed since command preparation.")
        if current.measurement_bindings:
            raise ValueError("Remove transformer MeasurementChannel bindings before removing its profile.")
        return TransformerProfileCollection(self.project_id, self.activation_generation,
            tuple(item for item in self.records if item.profile.transformer_id != transformer_id), self.revision_history)

    def set_measurement_bindings(
        self, transformer_id: str, bindings: tuple[TransformerMeasurementBinding, ...], *,
        expected_revision: int, activation_generation: int, network: Network,
        measurement_channels: Mapping[str, Any], instrumentation: Any,
    ):
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        if activation_generation != self.activation_generation:
            raise RuntimeError("Stale transformer binding command activation rejected.")
        current = self.get(transformer_id)
        if current is None or current.revision != expected_revision:
            raise RuntimeError("Transformer profile changed since binding command preparation.")
        transformer = network.get_by_identity(transformer_id)
        catalogue = build_transformer_channel_catalogue_for_core(transformer, current.profile)
        candidate = tuple(bindings)
        resolve_transformer_measurement_bindings(
            catalogue, candidate, measurement_channels, instrumentation=instrumentation
        )
        highwater = dict(self.revision_history)
        revision = highwater.get(transformer_id, 0) + 1
        record = TransformerProfileRecord(
            self.project_id, current.profile, revision, self.activation_generation, candidate
        )
        records = tuple(item for item in self.records if item.profile.transformer_id != transformer_id) + (record,)
        highwater[transformer_id] = revision
        return TransformerProfileCollection(
            self.project_id, self.activation_generation, records, tuple(highwater.items())
        )

    def validate_network(self, network: Network):
        if not isinstance(network, Network):
            raise TypeError("network must be the active Core Network.")
        for item in self.records:
            transformer = network.get_by_identity(item.profile.transformer_id)
            validate_transformer_profile_windings(item.profile, transformer)

    def validate_bindings(
        self, network: Network, measurement_channels: Mapping[str, Any], instrumentation: Any
    ) -> None:
        """Revalidate persisted bindings against the candidate project's active authorities."""
        self.validate_network(network)
        for item in self.records:
            transformer = network.get_by_identity(item.profile.transformer_id)
            catalogue = build_transformer_channel_catalogue_for_core(transformer, item.profile)
            resolve_transformer_measurement_bindings(
                catalogue, item.measurement_bindings, measurement_channels,
                instrumentation=instrumentation,
            )

    def rebind(self, activation_generation: int):
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        records = tuple(TransformerProfileRecord(
            self.project_id, item.profile, item.revision, activation_generation, item.measurement_bindings
        ) for item in self.records)
        return TransformerProfileCollection(self.project_id, activation_generation, records, self.revision_history)

    def to_mapping(self):
        return {"schema": TRANSFORMER_PROFILE_COLLECTION_SCHEMA, "project_id": self.project_id,
                "records": [item.to_mapping() for item in self.records],
                "revision_history": [{"transformer_id": key, "revision": revision} for key, revision in self.revision_history]}

    @classmethod
    def from_mapping(cls, data: Mapping[str, object], *, project_id: str, activation_generation: int):
        if not isinstance(data, Mapping) or set(data) != {"schema", "project_id", "records", "revision_history"}:
            raise ValueError("Transformer profile collection fields are not canonical.")
        if isinstance(data["schema"], bool) or not isinstance(data["schema"], int) or data["schema"] != TRANSFORMER_PROFILE_COLLECTION_SCHEMA:
            raise ValueError("Unsupported transformer profile collection schema.")
        if data["project_id"] != project_id:
            raise ValueError("Transformer profile collection belongs to a different project.")
        raw, raw_history = data["records"], data["revision_history"]
        if not isinstance(raw, list) or not isinstance(raw_history, list):
            raise TypeError("Transformer profile records and revision_history must be arrays.")
        records = tuple(TransformerProfileRecord.from_mapping(item, project_id=project_id,
            activation_generation=activation_generation) for item in raw)
        history = []
        for item in raw_history:
            if not isinstance(item, Mapping) or set(item) != {"transformer_id", "revision"}:
                raise ValueError("Transformer profile revision history entry is not canonical.")
            history.append((item["transformer_id"], item["revision"]))
        return cls(project_id, activation_generation, records, tuple(history))


class PutTransformerProfileCommand(Command):
    def __init__(self, *, profile: TransformerProfile, expected_revision: int | None,
                 project_id: str, activation_generation: int):
        if not isinstance(profile, TransformerProfile):
            raise TypeError("profile must be a TransformerProfile.")
        if not isinstance(project_id, str) or not project_id or project_id != project_id.strip():
            raise ValueError("project_id must be canonical non-empty text.")
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        super().__init__(command_type=PUT_TRANSFORMER_PROFILE, payload={
            "profile": profile, "expected_revision": expected_revision,
            "project_id": project_id, "activation_generation": activation_generation,
        }, command_id=uuid4())


class RemoveTransformerProfileCommand(Command):
    def __init__(self, *, transformer_id: str, expected_revision: int,
                 project_id: str, activation_generation: int):
        if not isinstance(transformer_id, str) or not transformer_id or transformer_id != transformer_id.strip():
            raise ValueError("transformer_id must be canonical non-empty text.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        if not isinstance(project_id, str) or not project_id or project_id != project_id.strip():
            raise ValueError("project_id must be canonical non-empty text.")
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        super().__init__(command_type=REMOVE_TRANSFORMER_PROFILE, payload={
            "transformer_id": transformer_id, "expected_revision": expected_revision,
            "project_id": project_id, "activation_generation": activation_generation,
        }, command_id=uuid4())


class SetTransformerMeasurementBindingsCommand(Command):
    def __init__(
        self, *, transformer_id: str, bindings: tuple[TransformerMeasurementBinding, ...],
        expected_revision: int, project_id: str, activation_generation: int,
    ):
        if not isinstance(transformer_id, str) or not transformer_id or transformer_id != transformer_id.strip():
            raise ValueError("transformer_id must be canonical non-empty text.")
        candidate = tuple(bindings)
        if any(not isinstance(item, TransformerMeasurementBinding) for item in candidate):
            raise TypeError("bindings must contain TransformerMeasurementBinding values.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        if not isinstance(project_id, str) or not project_id or project_id != project_id.strip():
            raise ValueError("project_id must be canonical non-empty text.")
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        super().__init__(command_type=SET_TRANSFORMER_MEASUREMENT_BINDINGS, payload={
            "transformer_id": transformer_id, "bindings": candidate,
            "expected_revision": expected_revision, "project_id": project_id,
            "activation_generation": activation_generation,
        }, command_id=uuid4())


class TransformerProfileCommandHandlers:
    def __init__(self, application):
        self._application = application

    def handlers(self):
        return {
            PUT_TRANSFORMER_PROFILE: self.put,
            REMOVE_TRANSFORMER_PROFILE: self.remove,
            SET_TRANSFORMER_MEASUREMENT_BINDINGS: self.set_bindings,
        }

    def _replace(self, replacement, transaction):
        app = self._application
        lifecycle = app.project_lifecycle
        current = app._transformer_profile_collection
        if lifecycle.context is None:
            raise RuntimeError("Transformer profile mutation requires an active project.")
        project_id, generation, network = lifecycle.context.project_id, lifecycle.activation_generation, lifecycle.network
        if current is None or current.project_id != project_id or current.activation_generation != generation:
            raise RuntimeError("Transformer profile aggregate is outside the active project scope.")
        app._transformer_profile_collection = replacement
        def undo():
            if (app.project_lifecycle.context is None
                or app.project_lifecycle.context.project_id != project_id
                or app.project_lifecycle.activation_generation != generation
                or app.project_lifecycle.network is not network
                or app._transformer_profile_collection is not replacement):
                raise RuntimeError("Stale transformer profile undo rejected.")
            app._transformer_profile_collection = current
        try:
            transaction.record_undo(undo)
        except BaseException:
            app._transformer_profile_collection = current
            raise
        return replacement

    def put(self, command, _context, transaction):
        app = self._application
        payload = command.payload
        lifecycle = app.project_lifecycle
        if lifecycle.context is None or payload["project_id"] != lifecycle.context.project_id or payload["activation_generation"] != lifecycle.activation_generation:
            raise RuntimeError("Transformer profile command belongs to a stale project activation.")
        replacement = app._transformer_profile_collection.put(
            payload["profile"], expected_revision=payload["expected_revision"],
            activation_generation=lifecycle.activation_generation, network=lifecycle.network)
        self._replace(replacement, transaction)
        record = replacement.get(payload["profile"].transformer_id)
        from .events import TransformerProfileChanged
        app.event_bus.publish(TransformerProfileChanged(
            operation="put", transformer_id=record.profile.transformer_id,
            profile_revision=record.revision, project_id=record.project_id,
            activation_generation=record.activation_generation,
            correlation_id=getattr(command, "correlation_id", None),
            causation_id=getattr(command, "causation_id", None),
        ))
        from .results import ApplicationResult
        return ApplicationResult.success_result(message="Transformer profile revision committed.",
            metadata={"transformer_id": payload["profile"].transformer_id,
                      "profile_revision": replacement.get(payload["profile"].transformer_id).revision})

    def set_bindings(self, command, _context, transaction):
        app = self._application
        payload = command.payload
        lifecycle = app.project_lifecycle
        if lifecycle.context is None or payload["project_id"] != lifecycle.context.project_id or payload["activation_generation"] != lifecycle.activation_generation:
            raise RuntimeError("Transformer binding command belongs to a stale project activation.")
        replacement = app._transformer_profile_collection.set_measurement_bindings(
            payload["transformer_id"], payload["bindings"],
            expected_revision=payload["expected_revision"],
            activation_generation=lifecycle.activation_generation,
            network=lifecycle.network,
            measurement_channels=app.measurement_channel_service.channels,
            instrumentation=app.project_instrumentation,
        )
        self._replace(replacement, transaction)
        record = replacement.get(payload["transformer_id"])
        from .events import TransformerProfileChanged
        app.event_bus.publish(TransformerProfileChanged(
            operation="bindings", transformer_id=payload["transformer_id"],
            profile_revision=record.revision, project_id=record.project_id,
            activation_generation=record.activation_generation,
            correlation_id=getattr(command, "correlation_id", None),
            causation_id=getattr(command, "causation_id", None),
        ))
        from .results import ApplicationResult
        return ApplicationResult.success_result(
            message="Transformer MeasurementChannel bindings committed.",
            metadata={"transformer_id": payload["transformer_id"], "binding_count": len(record.measurement_bindings),
                      "profile_revision": record.revision},
        )


    def remove(self, command, _context, transaction):
        app = self._application
        payload = command.payload
        lifecycle = app.project_lifecycle
        if lifecycle.context is None or payload["project_id"] != lifecycle.context.project_id or payload["activation_generation"] != lifecycle.activation_generation:
            raise RuntimeError("Transformer profile command belongs to a stale project activation.")
        current = app._transformer_profile_collection.get(payload["transformer_id"])
        replacement = app._transformer_profile_collection.remove(
            payload["transformer_id"], expected_revision=payload["expected_revision"],
            activation_generation=lifecycle.activation_generation)
        self._replace(replacement, transaction)
        from .events import TransformerProfileChanged
        app.event_bus.publish(TransformerProfileChanged(
            operation="remove", transformer_id=payload["transformer_id"],
            profile_revision=current.revision, project_id=current.project_id,
            activation_generation=current.activation_generation,
            correlation_id=getattr(command, "correlation_id", None),
            causation_id=getattr(command, "causation_id", None),
        ))
        from .results import ApplicationResult
        return ApplicationResult.success_result(message="Transformer profile removed.",
            metadata={"transformer_id": payload["transformer_id"]})


class TransformerProfileApplicationService:
    def __init__(self, application):
        self._application = application

    @property
    def collection(self):
        return self._application._transformer_profile_collection

    def put(self, profile: TransformerProfile, *, expected_revision: int | None):
        lifecycle = self._application.project_lifecycle
        if lifecycle.context is None:
            raise RuntimeError("Transformer profile authoring requires an active project.")
        return self._application.execute(PutTransformerProfileCommand(
            profile=profile, expected_revision=expected_revision,
            project_id=lifecycle.context.project_id,
            activation_generation=lifecycle.activation_generation))

    def set_measurement_bindings(
        self, transformer_id: str, bindings: tuple[TransformerMeasurementBinding, ...], *,
        expected_revision: int,
    ):
        lifecycle = self._application.project_lifecycle
        if lifecycle.context is None:
            raise RuntimeError("Transformer measurement binding requires an active project.")
        return self._application.execute(SetTransformerMeasurementBindingsCommand(
            transformer_id=transformer_id, bindings=bindings,
            expected_revision=expected_revision, project_id=lifecycle.context.project_id,
            activation_generation=lifecycle.activation_generation,
        ))

    def remove(self, transformer_id: str, *, expected_revision: int):
        lifecycle = self._application.project_lifecycle
        if lifecycle.context is None:
            raise RuntimeError("Transformer profile authoring requires an active project.")
        return self._application.execute(RemoveTransformerProfileCommand(
            transformer_id=transformer_id, expected_revision=expected_revision,
            project_id=lifecycle.context.project_id,
            activation_generation=lifecycle.activation_generation))
