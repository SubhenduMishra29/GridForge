"""Deterministic global state layout for heterogeneous dynamic components."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType
from typing import Mapping, Sequence

from .component_contract import (
    DynamicComponent,
    DynamicComponentContractError,
    DynamicComponentEvaluation,
    validate_component_evaluation,
)


@dataclass(frozen=True, slots=True)
class DynamicComponentStateSlice:
    component_id: str
    start: int
    stop: int

    def __post_init__(self) -> None:
        if not self.component_id.strip() or self.start < 0 or self.stop <= self.start:
            raise DynamicComponentContractError("Invalid dynamic component state slice.")

    @property
    def size(self) -> int:
        return self.stop - self.start


@dataclass(frozen=True, slots=True, init=False)
class DynamicComponentStateLayout:
    """Stable input-order layout with checked state packing and derivative assembly."""

    components: tuple[DynamicComponent, ...]
    slices: tuple[DynamicComponentStateSlice, ...]
    total_state_size: int

    def __init__(self, components: Sequence[DynamicComponent]) -> None:
        ordered = tuple(components)
        if not ordered:
            raise DynamicComponentContractError("At least one dynamic component is required.")
        seen: set[str] = set()
        slices: list[DynamicComponentStateSlice] = []
        offset = 0
        for component in ordered:
            component_id = component.identity.component_id
            if component_id in seen:
                raise DynamicComponentContractError(
                    f"Duplicate dynamic component identity: {component_id}."
                )
            seen.add(component_id)
            descriptors = tuple(component.state_descriptors)
            if not descriptors:
                raise DynamicComponentContractError(
                    f"{component_id} must declare at least one dynamic state."
                )
            slices.append(
                DynamicComponentStateSlice(
                    component_id=component_id,
                    start=offset,
                    stop=offset + len(descriptors),
                )
            )
            offset += len(descriptors)
        object.__setattr__(self, "components", ordered)
        object.__setattr__(self, "slices", tuple(slices))
        object.__setattr__(self, "total_state_size", offset)

    @property
    def component_ids(self) -> tuple[str, ...]:
        return tuple(item.component_id for item in self.slices)

    def get_slice(self, component_id: str) -> DynamicComponentStateSlice:
        for item in self.slices:
            if item.component_id == component_id:
                return item
        raise DynamicComponentContractError(
            f"Unknown dynamic component identity: {component_id}."
        )

    def _values(self, state: Sequence[float]) -> tuple[float, ...]:
        values = tuple(float(value) for value in state)
        if len(values) != self.total_state_size:
            raise DynamicComponentContractError(
                f"Global state must contain {self.total_state_size} values; received {len(values)}."
            )
        if not all(isfinite(value) for value in values):
            raise DynamicComponentContractError("Global state contains non-finite values.")
        return values

    def pack_states(self, states: Mapping[str, Sequence[float]]) -> tuple[float, ...]:
        expected = set(self.component_ids)
        supplied = set(states)
        if supplied != expected:
            missing = sorted(expected - supplied)
            extra = sorted(supplied - expected)
            raise DynamicComponentContractError(
                f"Component state identities mismatch; missing={missing}, extra={extra}."
            )
        packed: list[float] = []
        for component, state_slice in zip(self.components, self.slices, strict=True):
            values = tuple(float(value) for value in states[state_slice.component_id])
            if len(values) != state_slice.size:
                raise DynamicComponentContractError(
                    f"{state_slice.component_id} requires {state_slice.size} state values; "
                    f"received {len(values)}."
                )
            if not all(isfinite(value) for value in values):
                raise DynamicComponentContractError(
                    f"{state_slice.component_id} state contains non-finite values."
                )
            packed.extend(values)
        return tuple(packed)

    def unpack_states(self, global_state: Sequence[float]) -> Mapping[str, tuple[float, ...]]:
        values = self._values(global_state)
        return MappingProxyType({
            item.component_id: values[item.start:item.stop] for item in self.slices
        })

    def assemble_derivatives(
        self,
        global_state: Sequence[float],
        evaluations: Mapping[str, DynamicComponentEvaluation],
    ) -> tuple[float, ...]:
        values = self._values(global_state)
        expected = set(self.component_ids)
        supplied = set(evaluations)
        if supplied != expected:
            missing = sorted(expected - supplied)
            extra = sorted(supplied - expected)
            raise DynamicComponentContractError(
                f"Component evaluation identities mismatch; missing={missing}, extra={extra}."
            )
        assembled: list[float] = []
        for component, state_slice in zip(self.components, self.slices, strict=True):
            local_state = values[state_slice.start:state_slice.stop]
            evaluation = evaluations[state_slice.component_id]
            if not isinstance(evaluation, DynamicComponentEvaluation):
                raise DynamicComponentContractError(
                    f"{state_slice.component_id} returned an invalid evaluation type."
                )
            validate_component_evaluation(component, local_state, evaluation)
            assembled.extend(evaluation.derivatives)
        if len(assembled) != self.total_state_size or not all(isfinite(v) for v in assembled):
            raise DynamicComponentContractError("Assembled derivative vector is invalid.")
        return tuple(assembled)


__all__ = ["DynamicComponentStateSlice", "DynamicComponentStateLayout"]
