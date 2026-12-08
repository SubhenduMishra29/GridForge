"""Validation gate for detached project merge candidates.

A candidate is validated without activating it or mutating the live Network.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from core.application.project import ProjectContext
from core.application.control_signal_mapping import ControlSignalMapping
from core.application.configuration_review import ConfigurationReviewRecord
from core.application.draft import DraftNetworkCollection
from core.analysis.dynamic_model_association import DynamicMachineModelAssociation
from core.control.configuration import ControlConfiguration
from core.model.instrument_wiring import InstrumentationWiringInventory
from core.model.temperature_instrument import TemperatureInstrumentInventory
from core.persistence.network_serializer import deserialize_network, serialize_network
from core.persistence.project_persistence import (
    LoadedProject,
    ProjectPersistenceError,
    ProjectPersistenceService,
)
from core.persistence.instrument_wiring_serializer import deserialize_instrumentation_wiring
from core.persistence.temperature_instrument_serializer import deserialize_temperature_instruments
from core.persistence.acquisition_profile_serializer import deserialize_acquisition_profiles
from core.protection.project_configuration import ProtectionProjectConfiguration
from .project_merge import ProjectMergeResolvedCandidate


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_thaw(item) for item in value]
    return value


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class ValidatedProjectMergeCandidate:
    """Canonical immutable snapshot plus a detached, validated Core Network."""

    project_id: str
    schema_version: int
    snapshot: Mapping[str, Any]
    network: Any
    loaded_project: LoadedProject
    merge_base_revision_id: str
    baseline_revision_id: str
    incoming_revision_id: str


class ProjectMergeCandidateValidator:
    """Run canonical persistence and Core validation before a merge can commit."""

    @classmethod
    def validate(
        cls,
        candidate: ProjectMergeResolvedCandidate,
    ) -> ValidatedProjectMergeCandidate:
        if not isinstance(candidate, ProjectMergeResolvedCandidate):
            raise TypeError("candidate must be a ProjectMergeResolvedCandidate.")
        provenance = (
            candidate.merge_base_revision_id,
            candidate.baseline_revision_id,
            candidate.incoming_revision_id,
        )
        if any(not isinstance(item, str) or not item.strip() for item in provenance):
            raise ProjectPersistenceError(
                "Merge candidate has no revision-DAG provenance; compare selected heads "
                "through ProjectMergeRevisionGraph before resolving and validating."
            )
        if candidate.baseline_revision_id == candidate.incoming_revision_id:
            raise ProjectPersistenceError("A merge candidate must identify two distinct source heads.")
        if candidate.merge_base_revision_id in {
            candidate.baseline_revision_id, candidate.incoming_revision_id
        }:
            raise ProjectPersistenceError("Merge base must be an ancestor distinct from both selected heads.")
        snapshot = _thaw(candidate.candidate)
        if not isinstance(snapshot, dict):
            raise ProjectPersistenceError("Resolved merge candidate must be a canonical project object.")
        ProjectPersistenceService._validate_canonical_project_data(snapshot)

        metadata = snapshot["project"]
        if metadata["project_id"] != candidate.project_id:
            raise ProjectPersistenceError("Resolved candidate project identity changed after comparison.")
        if snapshot["schema"] != candidate.schema_version:
            raise ProjectPersistenceError("Resolved candidate schema changed after comparison.")

        network = deserialize_network(snapshot["network"])
        network.validate()
        # Re-serialization must preserve the complete Core DTO. This catches
        # candidate payloads that deserialize only by dropping unknown state.
        if serialize_network(network) != snapshot["network"]:
            raise ProjectPersistenceError(
                "Resolved candidate Network does not round-trip through canonical Core serialization."
            )

        context = ProjectContext(
            project_id=metadata["project_id"],
            name=metadata["name"],
            path=None,
        )
        persistence = ProjectPersistenceService()
        presentation_collection = persistence._normalize_presentation_collection(
            snapshot["presentations"], context.project_id
        )
        active_id = presentation_collection["active_document_id"]
        documents = presentation_collection["documents"]
        presentation = next(
            (item for item in documents if item["document_id"] == active_id),
            documents[0] if documents else None,
        )
        dynamic_models = tuple(
            DynamicMachineModelAssociation.from_dict(item, project_id=context.project_id)
            for item in snapshot["dynamic_models"]
        )
        measurement_definitions = snapshot["measurement"]["channels"]

        control_data = snapshot.get("control")
        control_configuration = (
            ControlConfiguration.from_dict(control_data)
            if control_data is not None
            else ControlConfiguration.empty(context.project_id)
        )
        control_configuration.validate()
        protection_data = snapshot.get("protection")
        protection_configuration = (
            ProtectionProjectConfiguration.from_dict(protection_data)
            if protection_data is not None else None
        )
        persistence._validate_project_state(
            context,
            network,
            presentation,
            presentation_collection,
            dynamic_models,
            protection_configuration,
            control_configuration,
            measurement_definitions,
        )

        wiring_data = deserialize_instrumentation_wiring(snapshot["instrumentation_wiring"])
        if not isinstance(wiring_data, InstrumentationWiringInventory):
            raise ProjectPersistenceError("Instrumentation wiring did not reconstruct to its Core inventory.")
        temperature_inventory = deserialize_temperature_instruments(snapshot["temperature_instruments"])
        if not isinstance(temperature_inventory, TemperatureInstrumentInventory):
            raise ProjectPersistenceError("Temperature instruments did not reconstruct to their Core inventory.")
        persistence._validate_temperature_instrument_channels(
            temperature_inventory, measurement_definitions
        )
        acquisition_profiles = deserialize_acquisition_profiles(snapshot["acquisition_profiles"])
        persistence._validate_acquisition_profile_channels(
            acquisition_profiles["profiles"], measurement_definitions
        )
        study_cases = tuple(
            persistence._deserialize_study_case(
                item, project_id=context.project_id, network=network
            )
            for item in snapshot.get("study_cases", ())
        )
        if len({item.study_id for item in study_cases}) != len(study_cases):
            raise ProjectPersistenceError("Resolved candidate contains duplicate Study Case identities.")

        mapping_data = snapshot.get("control_signal_mapping")
        if mapping_data is not None:
            ControlSignalMapping.from_dict(mapping_data)

        document_ids = tuple(
            item["document_id"] for item in documents
        )
        draft_collection_data = snapshot.get("draft_networks")
        legacy_draft_data = snapshot.get("draft_network")
        if draft_collection_data is not None and legacy_draft_data is not None:
            raise ProjectPersistenceError("Candidate cannot contain both draft_network and draft_networks.")
        draft_collection = DraftNetworkCollection.from_dict(
            draft_collection_data if draft_collection_data is not None else legacy_draft_data,
            project_id=context.project_id,
            activation_generation=1,
            document_ids=document_ids,
            legacy_document_id=active_id,
        )
        reviews = tuple(
            ConfigurationReviewRecord.from_dict(item)
            for item in snapshot.get("configuration_reviews", ())
        )
        if any(item.project_id != context.project_id for item in reviews):
            raise ProjectPersistenceError("Configuration review record belongs to a different project.")
        if len({item.record_id for item in reviews}) != len(reviews):
            raise ProjectPersistenceError("Configuration review register contains duplicate record identities.")
        if len({item.element_id for item in reviews}) != len(reviews):
            raise ProjectPersistenceError("Configuration review register contains duplicate element identities.")

        # Materialize the entire detached activation payload, not just the
        # Network. The lifecycle can now activate one coherent project state
        # through its existing rollback-capable transaction boundary.
        loaded_project = LoadedProject(
            context=context,
            network=network,
            presentation=presentation,
            presentation_collection=presentation_collection,
            dynamic_models=dynamic_models,
            protection_configuration=protection_configuration,
            measurement_definitions=tuple(dict(item) for item in measurement_definitions),
            control_configuration=control_configuration,
            control_signal_mapping=(
                ControlSignalMapping.from_dict(mapping_data)
                if mapping_data is not None else None
            ),
            draft_network=draft_collection.get(active_id),
            draft_network_collection=draft_collection,
            protection_presentation=snapshot.get("protection_presentation"),
            study_cases=study_cases,
            instrumentation_wiring=wiring_data,
            temperature_instruments=temperature_inventory,
            configuration_reviews=reviews,
            acquisition_profiles=tuple(dict(item) for item in acquisition_profiles["profiles"]),
        )
        return ValidatedProjectMergeCandidate(
            project_id=candidate.project_id,
            schema_version=candidate.schema_version,
            snapshot=_freeze(snapshot),
            network=network,
            loaded_project=loaded_project,
            merge_base_revision_id=candidate.merge_base_revision_id,
            baseline_revision_id=candidate.baseline_revision_id,
            incoming_revision_id=candidate.incoming_revision_id,
        )


__all__ = [
    "ProjectMergeCandidateValidator",
    "ValidatedProjectMergeCandidate",
]
