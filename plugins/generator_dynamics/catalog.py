"""Typed parameter contracts for conventional generator governor models.

These immutable records describe engineering inputs consumed by the continuous-time
controller blocks. They do not own simulation state, time integration, or solver lifecycle.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


def _finite(value: float, name: str, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number")
    result = float(value)
    if not isfinite(result):
        raise ValueError(f"{name} must be finite")
    if positive and result <= 0.0:
        raise ValueError(f"{name} must be greater than zero")
    return result


@dataclass(frozen=True, slots=True)
class GovernorParameters:
    """Droop-governor settings on the connected machine per-unit base.

    droop_percent is expressed as percent (for example, 5.0 for five percent).
    Valve/gate positions and gains are per-unit quantities. An optional rate
    limit bounds the absolute valve/gate movement rate in pu/s.
    """

    droop_percent: float
    governor_gain: float
    governor_time_constant_s: float
    valve_or_gate_min_pu: float
    valve_or_gate_max_pu: float
    rate_limit_pu_per_s: float | None = None

    def __post_init__(self) -> None:
        for name in ("droop_percent", "governor_gain", "governor_time_constant_s"):
            object.__setattr__(self, name, _finite(getattr(self, name), name, positive=True))
        low = _finite(self.valve_or_gate_min_pu, "valve_or_gate_min_pu")
        high = _finite(self.valve_or_gate_max_pu, "valve_or_gate_max_pu")
        if low >= high:
            raise ValueError("valve/gate limits must satisfy minimum < maximum")
        object.__setattr__(self, "valve_or_gate_min_pu", low)
        object.__setattr__(self, "valve_or_gate_max_pu", high)
        if self.rate_limit_pu_per_s is not None:
            object.__setattr__(self, "rate_limit_pu_per_s",
                               _finite(self.rate_limit_pu_per_s, "rate_limit_pu_per_s", positive=True))


@dataclass(frozen=True, slots=True)
class PrimeMoverParameters:
    """Prime-mover output limits and first-order response time.

    Output limits are per-unit on the same declared machine base used by the
    governor. response_time_s is the positive prime-mover time constant.
    """

    minimum_output_pu: float
    maximum_output_pu: float
    response_time_s: float

    def __post_init__(self) -> None:
        low = _finite(self.minimum_output_pu, "minimum_output_pu")
        high = _finite(self.maximum_output_pu, "maximum_output_pu")
        if low >= high:
            raise ValueError("prime-mover output limits must satisfy minimum < maximum")
        object.__setattr__(self, "minimum_output_pu", low)
        object.__setattr__(self, "maximum_output_pu", high)
        object.__setattr__(self, "response_time_s",
                           _finite(self.response_time_s, "response_time_s", positive=True))


__all__ = ["GovernorParameters", "PrimeMoverParameters"]
