"""Explicit adapter from persisted SLD schema v4 records to typed v5 records.

This adapter is deliberately detached: it never creates Core objects, mutates a
project, or infers missing terminal identity. Unresolved legacy references are
returned in quarantine for the project migration coordinator to preserve.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable, Mapping

from core.application.sld_presentation_types import (
    SLDConnectionIntent,
    SLDCoreConnectionBinding,
    SLDCoreEquipmentBinding,
    SLDEndpoint,
    SLDEndpointReference,
)


class SLDV4CompatibilityAdapter:
    """Convert v4 SLD model payloads without inventing Core identity."""

    NODE_FIELDS = {
        "node_id", "equipment_id", "x", "y", "presentation", "properties", "layer_id"
    }
    CONNECTION_FIELDS = {
        "connection_id", "source_node_id", "target_node_id", "source_endpoint",
        "target_endpoint", "route", "properties", "layer_id"
    }

    @classmethod
    def adapt_model(
        cls,
        payload: Mapping[str, Any],
        *,
        equipment_binding_resolver: Callable[[str], SLDCoreEquipmentBinding | None] | None = None,
        endpoint_reference_resolver: Callable[[SLDEndpoint], SLDEndpointReference | None] | None = None,
        connection_binding_resolver: Callable[[Mapping[str, Any]], SLDCoreConnectionBinding | None] | None = None,
    ) -> dict[str, Any]:
        """Return a v5 model payload plus explicit quarantine records.

        Resolver callbacks must consult authoritative migration inputs only.
        Returning None means identity could not be proven and the legacy record
        must remain quarantined rather than being silently rebound.
        """
        if not isinstance(payload, Mapping) or set(payload) != {"nodes", "connections"}:
            raise ValueError("v4 SLD model requires exactly nodes and connections")
        if not isinstance(payload["nodes"], list) or not isinstance(payload["connections"], list):
            raise TypeError("v4 SLD model nodes and connections must be arrays")

        quarantine: list[dict[str, Any]] = []
        nodes: list[dict[str, Any]] = []
        node_ids: set[str] = set()
        for index, source in enumerate(payload["nodes"]):
            if not isinstance(source, Mapping):
                raise TypeError(f"v4 node[{index}] must be a mapping")
            if set(source) != cls.NODE_FIELDS:
                raise ValueError(f"v4 node[{index}] has unknown or missing fields")
            node_id = source["node_id"]
            if not isinstance(node_id, str) or not node_id or node_id in node_ids:
                raise ValueError(f"v4 node[{index}] has an invalid or duplicate node_id")
            node_ids.add(node_id)
            binding = None
            equipment_id = source["equipment_id"]
            if equipment_id is not None:
                if not isinstance(equipment_id, str) or not equipment_id:
                    raise ValueError(f"v4 node[{index}] has invalid equipment_id")
                if equipment_binding_resolver is not None:
                    binding = equipment_binding_resolver(equipment_id)
                if binding is None:
                    quarantine.append({
                        "record_type": "node_core_binding",
                        "source_schema": 4,
                        "source_index": index,
                        "source_identity": node_id,
                        "reason": "CORE_EQUIPMENT_BINDING_UNRESOLVED",
                        "source_payload": deepcopy(dict(source)),
                    })
                elif binding.equipment_id != equipment_id:
                    raise ValueError(f"v4 node[{index}] resolver returned a conflicting equipment identity")
            nodes.append({
                "node_id": node_id,
                "x": source["x"],
                "y": source["y"],
                "presentation": deepcopy(source["presentation"]),
                "properties": deepcopy(source["properties"]),
                "layer_id": source["layer_id"],
                "authoring": None,
                "core_binding": None if binding is None else binding.to_dict(),
            })

        connections: list[dict[str, Any]] = []
        connection_ids: set[str] = set()
        for index, source in enumerate(payload["connections"]):
            if not isinstance(source, Mapping):
                raise TypeError(f"v4 connection[{index}] must be a mapping")
            if set(source) != cls.CONNECTION_FIELDS:
                raise ValueError(f"v4 connection[{index}] has unknown or missing fields")
            connection_id = source["connection_id"]
            if not isinstance(connection_id, str) or not connection_id or connection_id in connection_ids:
                raise ValueError(f"v4 connection[{index}] has an invalid or duplicate connection_id")
            connection_ids.add(connection_id)
            references: list[SLDEndpointReference | None] = []
            unresolved = False
            unresolved_endpoint_names: list[str] = []
            for endpoint_name in ("source_endpoint", "target_endpoint"):
                raw_endpoint = source[endpoint_name]
                if raw_endpoint is None:
                    references.append(None)
                    unresolved = True
                    continue
                endpoint = SLDEndpoint.from_dict(raw_endpoint)
                reference = None if endpoint_reference_resolver is None else endpoint_reference_resolver(endpoint)
                if reference is None:
                    unresolved_endpoint_names.append(endpoint_name)
                    unresolved = True
                references.append(reference)
            binding = None
            if connection_binding_resolver is not None:
                binding = connection_binding_resolver(source)
            if binding is not None:
                if binding.connection_id != connection_id:
                    raise ValueError(f"v4 connection[{index}] resolver returned a conflicting connection identity")
                bound_endpoints = (binding.source_endpoint, binding.target_endpoint)
                for endpoint_index, bound_endpoint in enumerate(bound_endpoints):
                    if references[endpoint_index] is not None and references[endpoint_index] != bound_endpoint:
                        raise ValueError(f"v4 connection[{index}] endpoint conflicts with authoritative Core binding")
                    references[endpoint_index] = bound_endpoint
                if binding.source_endpoint.node_id != source["source_node_id"] or binding.target_endpoint.node_id != source["target_node_id"]:
                    raise ValueError(f"v4 connection[{index}] Core binding node identities conflict with the SLD record")
                unresolved = False
            elif unresolved_endpoint_names:
                for endpoint_name in unresolved_endpoint_names:
                    quarantine.append({
                        "record_type": "connection_endpoint",
                        "source_schema": 4,
                        "source_index": index,
                        "source_identity": connection_id,
                        "endpoint": endpoint_name,
                        "reason": "ENDPOINT_IDENTITY_UNRESOLVED",
                        "source_payload": deepcopy(dict(source)),
                    })
            state = "bound" if binding is not None else ("incomplete" if unresolved else "ready")
            intent = SLDConnectionIntent(
                kind="legacy_v4_connection",
                state=state,
                provenance={"source_schema": 4, "source_connection_id": connection_id},
                validation={"migration": "v4_to_v5", "endpoint_identity_unresolved": unresolved},
            )
            connections.append({
                "connection_id": connection_id,
                "source_node_id": source["source_node_id"],
                "target_node_id": source["target_node_id"],
                "source_reference": None if references[0] is None else references[0].to_dict(),
                "target_reference": None if references[1] is None else references[1].to_dict(),
                "intent": intent.to_dict(),
                "core_binding": None if binding is None else binding.to_dict(),
                # Route is copied once, unchanged, and remains on SLDConnection.
                "route": deepcopy(source["route"]),
                "properties": deepcopy(source["properties"]),
                "layer_id": source["layer_id"],
            })

        return {
            "model": {"nodes": nodes, "connections": connections},
            "quarantine": quarantine,
        }
