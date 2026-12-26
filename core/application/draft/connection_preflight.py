"""Shared, read-only validation for Application DraftNetwork connections."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.network import TopologyEndpointReference

from .network import DraftConnection, DraftEndpointReference, DraftNetwork


@dataclass(frozen=True, slots=True)
class ConnectionCandidateFinding:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ConnectionCandidatePreflightResult:
    accepted: bool
    findings: tuple[ConnectionCandidateFinding, ...]
    document_id: str
    project_id: str
    activation_generation: int
    draft_snapshot_id: str
    draft_revision: int

    @property
    def reason(self) -> str:
        return self.findings[0].message if self.findings else ""


def _topology_reference(endpoint: DraftEndpointReference):
    reference = endpoint.to_core_reference()
    if endpoint.is_junction:
        return reference
    if endpoint.is_bus:
        return TopologyEndpointReference.from_bus(reference)
    return TopologyEndpointReference.from_terminal(reference)


def validate_connection_candidate(
    draft: DraftNetwork,
    connection: DraftConnection,
    *,
    network: Any | None,
) -> tuple[ConnectionCandidateFinding, ...]:
    """Run the same no-mutation electrical checks for preview and command commit."""
    try:
        draft.validate_connection_candidate(connection, network=network)
        # Draft endpoints must obey the same single-connection occupancy rule
        # as committed Core terminals; otherwise two previews can each pass
        # against Core while conflicting with one another in the draft layer.
        for endpoint in (connection.source, connection.target):
            if not endpoint.is_terminal:
                continue
            occupied_draft = next(
                (
                    existing
                    for existing in draft.connections
                    if any(
                        existing_endpoint == endpoint
                        for existing_endpoint in (existing.source, existing.target)
                    )
                ),
                None,
            )
            if occupied_draft is not None:
                raise ValueError(
                    f"Draft terminal {endpoint.terminal_role!r} on "
                    f"{endpoint.object_id!r} is already connected by "
                    f"{occupied_draft.connection_id!r}."
                )
        if network is not None:
            for endpoint in (connection.source, connection.target):
                if endpoint.scope != "core" or endpoint.is_junction or not endpoint.is_terminal:
                    continue
                occupied = network.connectivity.connections_for_endpoint(
                    _topology_reference(endpoint)
                )
                if occupied:
                    raise ValueError(
                        f"Core terminal {endpoint.terminal_role!r} on "
                        f"{endpoint.object_id!r} is already connected by "
                        f"{occupied[0].connection_id!r}."
                    )
    except (TypeError, ValueError, RuntimeError, KeyError) as exc:
        message = str(exc).strip() or "Connection candidate is not admissible."
        return (ConnectionCandidateFinding("connection_not_admissible", message),)
    return ()


__all__ = [
    "ConnectionCandidateFinding",
    "ConnectionCandidatePreflightResult",
    "validate_connection_candidate",
]
