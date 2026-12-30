"""Explicit transformer ANSI 87 winding-to-CT association contracts.

These immutable records describe the HV/LV current inputs that an equipment-
specific transformer differential adapter must consume. They do not calculate
compensation, infer topology, normalize current, or enable protection.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Any

from core.model.transformer import Transformer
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
