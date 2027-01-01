"""Transactional accepted-step protocol for sampled GGOV1 feedback.

This module defines detached immutable checkpoints and step-attempt records.
It owns no integrator, time loop, DAE state vector, persistence or scheduler.
The host creates an attempt from its committed checkpoint, evaluates the
continuous solver using that checkpoint, and commits the candidate FSR only
after the complete numerical step has been accepted. Rejection returns the
unchanged checkpoint, so intermediate RK/Newton stages cannot advance FSRA.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import struct
from collections.abc import Sequence


def ggov1_state_fingerprint(state: Sequence[float]) -> str:
    """Return a stable SHA-256 identity for one accepted global DAE state."""
    values = tuple(float(value) for value in state)
    if not values or any(not math.isfinite(value) for value in values):
        raise ValueError("GGOV1 checkpoint state must be a non-empty finite vector.")
    payload = b"".join(struct.pack("!d", value) for value in values)
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class GGOV1AcceptedStepCheckpoint:
    """Discrete controller feedback committed at one accepted solver boundary."""

    sample_index: int
    simulation_time_s: float
    selected_fuel_command_pu: float
    governor_output_feedback_pu: float = 0.0
    state_fingerprint: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.sample_index, bool) or not isinstance(self.sample_index, int) or self.sample_index < 0:
            raise ValueError("sample_index must be a non-negative integer")
        time = float(self.simulation_time_s)
        command = float(self.selected_fuel_command_pu)
        feedback = float(self.governor_output_feedback_pu)
        if not math.isfinite(feedback):
            raise ValueError("governor_output_feedback_pu must be finite")
        if not math.isfinite(time) or time < 0.0:
            raise ValueError("simulation_time_s must be finite and non-negative")
        if not math.isfinite(command):
            raise ValueError("selected_fuel_command_pu must be finite")
        object.__setattr__(self, "simulation_time_s", time)
        object.__setattr__(self, "selected_fuel_command_pu", command)
        object.__setattr__(self, "governor_output_feedback_pu", feedback)
        fingerprint = self.state_fingerprint
        if fingerprint is not None and (
            not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or any(character not in "0123456789abcdef" for character in fingerprint)
        ):
            raise ValueError("state_fingerprint must be a lowercase SHA-256 hex digest or None")


@dataclass(frozen=True, slots=True)
class GGOV1TransportDelayHistory:
    """Accepted-boundary history for the GGOV1 engine transport delay."""

    samples: tuple[tuple[float, float], ...]

    def __post_init__(self) -> None:
        samples = tuple((float(time), float(value)) for time, value in self.samples)
        if not samples:
            raise ValueError("GGOV1 transport-delay history requires an initial sample.")
        previous = None
        for time, value in samples:
            if not math.isfinite(time) or not math.isfinite(value):
                raise ValueError("GGOV1 transport-delay samples must be finite.")
            if previous is not None and time <= previous:
                raise ValueError("GGOV1 transport-delay sample times must increase strictly.")
            previous = time
        object.__setattr__(self, "samples", samples)

    def value_at(self, query_time_s: float) -> float:
        """Return linearly interpolated accepted history; pre-start uses initial steady state."""
        query = float(query_time_s)
        if not math.isfinite(query):
            raise ValueError("GGOV1 delay query time must be finite.")
        if query <= self.samples[0][0]:
            return self.samples[0][1]
        if query > self.samples[-1][0] + 1e-12:
            raise ValueError("GGOV1 delay query extends beyond the last accepted history boundary.")
        for (left_time, left_value), (right_time, right_value) in zip(
            self.samples, self.samples[1:]
        ):
            if left_time <= query <= right_time:
                fraction = (query - left_time) / (right_time - left_time)
                return left_value + fraction * (right_value - left_value)
        return self.samples[-1][1]

    def append_accepted(
        self,
        time_s: float,
        value_pu: float,
        *,
        retain_from_time_s: float | None = None,
    ) -> "GGOV1TransportDelayHistory":
        """Append an accepted sample and optionally retain only the live delay window.

        The retained prefix includes the latest sample at or before the cutoff.
        That predecessor is required to interpolate a future query at the cutoff;
        dropping it would silently change the delayed signal. With no cutoff,
        the historical unbounded behavior is preserved for compatibility.
        """
        time = float(time_s)
        value = float(value_pu)
        if not math.isfinite(time) or not math.isfinite(value):
            raise ValueError("GGOV1 accepted delay sample must be finite.")
        if time <= self.samples[-1][0]:
            raise ValueError("GGOV1 accepted delay sample must advance beyond prior history.")
        samples = (*self.samples, (time, value))
        if retain_from_time_s is not None:
            cutoff = float(retain_from_time_s)
            if not math.isfinite(cutoff) or cutoff > time:
                raise ValueError("GGOV1 delay-history retention cutoff must be finite and no later than the accepted sample.")
            predecessor_index = None
            for index, (sample_time, _sample_value) in enumerate(samples):
                if sample_time <= cutoff:
                    predecessor_index = index
                else:
                    break
            if predecessor_index is not None:
                samples = samples[predecessor_index:]
        return GGOV1TransportDelayHistory(samples)


@dataclass(frozen=True, slots=True)
class GGOV1StepAttempt:
    """One candidate accepted-step update, still detached from committed state."""

    base: GGOV1AcceptedStepCheckpoint
    candidate_time_s: float
    candidate_selected_fuel_command_pu: float
    candidate_governor_output_feedback_pu: float | None = None
    candidate_state_fingerprint: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.base, GGOV1AcceptedStepCheckpoint):
            raise TypeError("base must be GGOV1AcceptedStepCheckpoint")
        time = float(self.candidate_time_s)
        command = float(self.candidate_selected_fuel_command_pu)
        if not math.isfinite(time) or time <= self.base.simulation_time_s:
            raise ValueError("candidate_time_s must advance beyond the committed checkpoint")
        if not math.isfinite(command):
            raise ValueError("candidate_selected_fuel_command_pu must be finite")
        object.__setattr__(self, "candidate_time_s", time)
        object.__setattr__(self, "candidate_selected_fuel_command_pu", command)
        if self.base.state_fingerprint is not None and self.candidate_state_fingerprint is None:
            raise ValueError("accepted GGOV1 step must bind its candidate DAE state fingerprint")
        fingerprint = self.candidate_state_fingerprint
        if fingerprint is not None and (
            not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or any(character not in "0123456789abcdef" for character in fingerprint)
        ):
            raise ValueError("candidate_state_fingerprint must be a lowercase SHA-256 hex digest or None")
        if self.candidate_governor_output_feedback_pu is not None:
            feedback = float(self.candidate_governor_output_feedback_pu)
            if not math.isfinite(feedback):
                raise ValueError("candidate_governor_output_feedback_pu must be finite")
            object.__setattr__(self, "candidate_governor_output_feedback_pu", feedback)

    def accept(self) -> GGOV1AcceptedStepCheckpoint:
        """Commit candidate discrete feedback after host solver acceptance."""
        return GGOV1AcceptedStepCheckpoint(
            sample_index=self.base.sample_index + 1,
            simulation_time_s=self.candidate_time_s,
            selected_fuel_command_pu=self.candidate_selected_fuel_command_pu,
            governor_output_feedback_pu=(
                self.base.governor_output_feedback_pu
                if self.candidate_governor_output_feedback_pu is None
                else self.candidate_governor_output_feedback_pu
            ),
            state_fingerprint=(self.candidate_state_fingerprint or self.base.state_fingerprint),
        )

    def reject(self) -> GGOV1AcceptedStepCheckpoint:
        """Discard the candidate and preserve the exact prior checkpoint."""
        return self.base


def begin_ggov1_step_attempt(
    checkpoint: GGOV1AcceptedStepCheckpoint,
    *,
    candidate_time_s: float,
    candidate_selected_fuel_command_pu: float,
    expected_start_time_s: float,
    candidate_governor_output_feedback_pu: float | None = None,
    expected_state_fingerprint: str | None = None,
    candidate_state_fingerprint: str | None = None,
) -> GGOV1StepAttempt:
    """Create an attempt only when the host begins at the committed boundary."""
    if not isinstance(checkpoint, GGOV1AcceptedStepCheckpoint):
        raise TypeError("checkpoint must be GGOV1AcceptedStepCheckpoint")
    start = float(expected_start_time_s)
    if not math.isfinite(start) or not math.isclose(
        start, checkpoint.simulation_time_s, rel_tol=0.0, abs_tol=1e-12
    ):
        raise ValueError("solver step start does not match committed GGOV1 checkpoint time")
    if checkpoint.state_fingerprint is not None and expected_state_fingerprint != checkpoint.state_fingerprint:
        raise ValueError("solver step start state does not match the committed GGOV1 checkpoint fingerprint")
    return GGOV1StepAttempt(
        base=checkpoint,
        candidate_time_s=candidate_time_s,
        candidate_selected_fuel_command_pu=candidate_selected_fuel_command_pu,
        candidate_governor_output_feedback_pu=candidate_governor_output_feedback_pu,
        candidate_state_fingerprint=candidate_state_fingerprint,
    )


__all__ = [
    "ggov1_state_fingerprint",
    "GGOV1AcceptedStepCheckpoint",
    "GGOV1StepAttempt",
    "GGOV1TransportDelayHistory",
    "begin_ggov1_step_attempt",
]
