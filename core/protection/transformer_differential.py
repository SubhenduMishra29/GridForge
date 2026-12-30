"""Explicit transformer ANSI 87 winding-to-CT association contracts.

These immutable records describe the HV/LV current inputs that an equipment-
specific transformer differential adapter must consume. They do not calculate
compensation, infer topology, normalize current, or enable protection.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Mapping, Any

from core.model import CurrentTransformer, EndpointReference, EquipmentType
from core.model.transformer import Transformer
from core.network.connectivity import ConnectivityResolver
from core.network.topology_endpoint_reference import TopologyEndpointReference
from core.network.network import Network
from core.model.transformer_zero_sequence_contracts import TransformerVectorGroupConfiguration


@dataclass(frozen=True, slots=True)
class TransformerDifferentialWindingAssociation:
    """One declared transformer winding's exact differential CT input."""

    winding: str
    measurement_binding_id: str
    ct_id: str
    ct_primary_side: str
    current_direction: str

    def __post_init__(self) -> None:
        winding = str(self.winding).strip().upper()
        side = str(self.ct_primary_side).strip().upper()
        direction = str(self.current_direction).strip().upper()
        if winding not in {"HV", "LV"}:
            raise ValueError("Transformer differential winding must be HV or LV.")
        if side not in {"P1_SIDE", "P2_SIDE"}:
            raise ValueError("CT primary side must be explicitly P1_SIDE or P2_SIDE.")
        if direction not in {"INTO_ZONE", "OUT_OF_ZONE"}:
            raise ValueError("Current direction must be explicitly INTO_ZONE or OUT_OF_ZONE.")
        for name in ("measurement_binding_id", "ct_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
            object.__setattr__(self, name, value.strip())
        object.__setattr__(self, "winding", winding)
        object.__setattr__(self, "ct_primary_side", side)
        object.__setattr__(self, "current_direction", direction)

    def to_dict(self) -> dict[str, str]:
        return {
            "winding": self.winding,
            "measurement_binding_id": self.measurement_binding_id,
            "ct_id": self.ct_id,
            "ct_primary_side": self.ct_primary_side,
            "current_direction": self.current_direction,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TransformerDifferentialWindingAssociation":
        if not isinstance(data, Mapping):
            raise TypeError("Transformer winding association must be a mapping.")
        return cls(
            winding=data["winding"],
            measurement_binding_id=data["measurement_binding_id"],
            ct_id=data["ct_id"],
            ct_primary_side=data["ct_primary_side"],
            current_direction=data["current_direction"],
        )


@dataclass(frozen=True, slots=True)
class TransformerDifferentialWindingContract:
    """Complete explicit two-winding HV/LV CT membership for one transformer."""

    transformer_id: str
    associations: tuple[TransformerDifferentialWindingAssociation, ...]
    vector_group: TransformerVectorGroupConfiguration

    def __post_init__(self) -> None:
        if not isinstance(self.transformer_id, str) or not self.transformer_id.strip():
            raise ValueError("transformer_id must be a non-empty string.")
        object.__setattr__(self, "transformer_id", self.transformer_id.strip())
        if not isinstance(self.associations, (tuple, list)):
            raise TypeError("associations must be a tuple or list.")
        associations = tuple(self.associations)
        if len(associations) != 2 or any(
            not isinstance(item, TransformerDifferentialWindingAssociation)
            for item in associations
        ):
            raise ValueError("Transformer differential contract requires exactly two typed winding associations.")
        if {item.winding for item in associations} != {"HV", "LV"}:
            raise ValueError("Transformer differential contract requires exactly one HV and one LV association.")
        if len({item.measurement_binding_id for item in associations}) != 2:
            raise ValueError("HV and LV must use distinct measurement bindings.")
        if len({item.ct_id for item in associations}) != 2:
            raise ValueError("HV and LV must use distinct physical CT identities.")
        if not isinstance(self.vector_group, TransformerVectorGroupConfiguration):
            raise TypeError("An explicit TransformerVectorGroupConfiguration is required.")
        object.__setattr__(self, "associations", tuple(sorted(associations, key=lambda item: item.winding)))

    def validate_against(
        self,
        transformer: Transformer,
        binding_to_ct_id: Mapping[str, str],
    ) -> tuple[str, ...]:
        """Validate declared identity and vector-group compatibility without inference."""
        diagnostics: list[str] = []
        if not isinstance(transformer, Transformer):
            return ("protected object is not an authoritative Core Transformer.",)
        if transformer.id != self.transformer_id:
            diagnostics.append("contract transformer identity does not match the active Core Transformer.")
        if not isinstance(binding_to_ct_id, Mapping):
            return tuple(diagnostics + ["binding_to_ct_id must be an authoritative mapping."])
        for association in self.associations:
            actual_ct_id = binding_to_ct_id.get(association.measurement_binding_id)
            if actual_ct_id != association.ct_id:
                diagnostics.append(
                    f"{association.winding} winding binding {association.measurement_binding_id!r} "
                    "does not resolve to its declared CT identity."
                )
        vector_group = transformer.vector_group_configuration
        if vector_group is None:
            diagnostics.append("active transformer has no explicit nameplate vector-group configuration.")
        elif vector_group != self.vector_group:
            diagnostics.append("contract vector group does not match the active transformer nameplate configuration.")
        hv = transformer.hv_winding_connection
        lv = transformer.lv_winding_connection
        if hv is None or lv is None:
            diagnostics.append("active transformer HV/LV winding connections are incomplete.")
        else:
            try:
                self.vector_group.validate_winding_connections(hv, lv)
            except (TypeError, ValueError) as exc:
                diagnostics.append(f"vector-group/winding connection mismatch: {exc}")
        return tuple(diagnostics)

    def validate_live_topology(
        self,
        transformer: Transformer,
        network: Network,
        bindings_by_id: Mapping[str, Any],
    ) -> tuple[str, ...]:
        """Reconcile each declared winding CT against authoritative live topology.

        A passing result proves only physical CT-to-winding membership and the
        persisted P1/P2 component identity. It does not prove commissioning,
        CT ratio/polarity correctness, relay-zone direction, or compensation.
        """
        diagnostics: list[str] = []
        if not isinstance(transformer, Transformer):
            return ("protected object is not an authoritative Core Transformer.",)
        if not isinstance(network, Network):
            return ("authoritative Core Network is unavailable.",)
        if transformer.id != self.transformer_id:
            diagnostics.append("contract transformer identity does not match the active Core Transformer.")
            return tuple(diagnostics)
        if not isinstance(bindings_by_id, Mapping):
            return ("bindings_by_id must be an authoritative binding mapping.",)

        resolver = ConnectivityResolver(network)
        for association in self.associations:
            prefix = f"{association.winding} winding CT {association.ct_id!r}"
            binding = bindings_by_id.get(association.measurement_binding_id)
            if binding is None:
                diagnostics.append(f"{prefix}: declared measurement binding is missing.")
                continue
            if getattr(binding, "instrument_id", None) != association.ct_id:
                diagnostics.append(f"{prefix}: measurement binding resolves to a different instrument identity.")
                continue
            if str(getattr(binding, "measurement_type", "")).strip().lower() != "current":
                diagnostics.append(f"{prefix}: measurement binding is not a current input.")
                continue
            try:
                instrument = network.get_by_identity(association.ct_id)
                if not isinstance(instrument, CurrentTransformer):
                    raise ValueError("declared instrument is not an authoritative Core CurrentTransformer")
                if not instrument.in_service:
                    raise ValueError("declared CT is out of service")
                terminal_role = (
                    transformer.hv_terminal_role if association.winding == "HV"
                    else transformer.lv_terminal_role
                )
                if not isinstance(terminal_role, str) or not terminal_role.strip():
                    raise ValueError(f"transformer {association.winding} terminal role is not explicitly configured")
                winding_endpoint = TopologyEndpointReference.from_terminal(
                    EndpointReference.terminal(
                        equipment_type=EquipmentType("transformer"),
                        equipment_id=transformer.id,
                        terminal_role=terminal_role,
                    )
                )
                primary_references = {
                    role: TopologyEndpointReference.from_terminal(
                        EndpointReference.terminal(
                            equipment_type=EquipmentType("ct"),
                            equipment_id=instrument.id,
                            terminal_role=role,
                        )
                    )
                    for role in ("P1", "P2")
                }
                components = {
                    role: resolver.topology_component(reference)
                    for role, reference in primary_references.items()
                }
                if set(components["P1"]) == set(components["P2"]):
                    raise ValueError("CT P1 and P2 resolve to the same topology component")
                matching_roles = tuple(
                    role for role, component in components.items()
                    if winding_endpoint in component
                )
                expected_role = association.ct_primary_side.removesuffix("_SIDE")
                if len(matching_roles) != 1:
                    raise ValueError(
                        f"transformer {association.winding} terminal belongs to {len(matching_roles)} CT primary components"
                    )
                if matching_roles[0] != expected_role:
                    raise ValueError(
                        f"transformer {association.winding} terminal is on {matching_roles[0]}, "
                        f"not declared {expected_role}"
                    )
                component = components[expected_role]
                identities = []
                for reference in component:
                    if reference.is_terminal:
                        endpoint = reference.terminal_reference
                        identities.append(("terminal", endpoint.equipment_type.value, endpoint.object_id, endpoint.terminal_role))
                    elif reference.is_bus:
                        endpoint = reference.bus_reference
                        identities.append(("bus", endpoint.object_id, endpoint.attachment_id))
                    elif reference.is_junction:
                        identities.append(("junction", reference.junction_id))
                    else:
                        raise ValueError("CT primary component contains an unsupported topology endpoint kind")
                payload = json.dumps(sorted(identities), ensure_ascii=True, separators=(",", ":"))
                fingerprint = "ct-primary-component:v1:" + sha256(payload.encode("ascii")).hexdigest()
                persisted_side = getattr(binding, "instrument_primary_side", None)
                persisted_fingerprint = getattr(binding, "instrument_primary_component_fingerprint", None)
                if persisted_side != expected_role:
                    diagnostics.append(f"{prefix}: binding persisted primary side is missing or differs from live topology.")
                if persisted_fingerprint != fingerprint:
                    diagnostics.append(f"{prefix}: binding P1/P2 component fingerprint is stale or missing.")
            except (TypeError, ValueError, KeyError, AttributeError) as exc:
                diagnostics.append(f"{prefix}: live topology reconciliation failed closed: {exc}.")
        return tuple(diagnostics)

    def to_dict(self) -> dict[str, Any]:
        return {
            "transformer_id": self.transformer_id,
            "associations": [item.to_dict() for item in self.associations],
            "vector_group": {
                "connection": self.vector_group.connection.value,
                "clock_number": self.vector_group.clock_number,
                "hv_polarity": self.vector_group.hv_polarity.value,
                "lv_polarity": self.vector_group.lv_polarity.value,
            },
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TransformerDifferentialWindingContract":
        if not isinstance(data, Mapping):
            raise TypeError("Transformer differential winding contract must be a mapping.")
        return cls(
            transformer_id=data["transformer_id"],
            associations=tuple(
                TransformerDifferentialWindingAssociation.from_dict(item)
                for item in data["associations"]
            ),
            vector_group=TransformerVectorGroupConfiguration(**data["vector_group"]),
        )


__all__ = [
    "TransformerDifferentialWindingAssociation",
    "TransformerDifferentialWindingContract",
]
