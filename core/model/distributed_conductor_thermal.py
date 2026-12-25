"""Distributed one-dimensional conductor thermal model.

Each axial segment has an explicit initial temperature and local environment.
The model is intentionally separate from the legacy lumped model until the
transient solver and archive can carry a complete segment profile end-to-end.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from .conductor import ConductorThermalParameters, ConductorThermalEnvironment


@dataclass(frozen=True, slots=True)
class ConductorThermalSegment:
    """One finite-volume segment and its explicit local boundary conditions."""

    length_m: float
    initial_temperature_c: float
    environment: ConductorThermalEnvironment

    def __post_init__(self) -> None:
        if isinstance(self.length_m, bool) or isinstance(self.initial_temperature_c, bool):
            raise TypeError("Thermal segment length and initial temperature must be numeric, not bool.")
        length = float(self.length_m)
        temperature = float(self.initial_temperature_c)
        if not math.isfinite(length) or length <= 0.0:
            raise ValueError("Thermal segment length must be positive and finite.")
        if not math.isfinite(temperature) or temperature <= -273.15:
            raise ValueError("Thermal segment initial temperature must exceed absolute zero.")
        if not isinstance(self.environment, ConductorThermalEnvironment):
            raise TypeError("Every thermal segment requires explicit local environmental boundary conditions.")
        object.__setattr__(self, "length_m", length)
        object.__setattr__(self, "initial_temperature_c", temperature)


@dataclass(frozen=True, slots=True)
class DistributedConductorThermalProfile:
    """Axial segmentation and material data for one physical conductor."""

    segments: tuple[ConductorThermalSegment, ...]
    axial_thermal_conductivity_w_m_k: float
    metallic_cross_section_m2: float

    def __post_init__(self) -> None:
        segments = tuple(self.segments)
        if not segments or any(not isinstance(item, ConductorThermalSegment) for item in segments):
            raise TypeError("A distributed thermal profile requires one or more explicit segments.")
        if isinstance(self.axial_thermal_conductivity_w_m_k, bool) or isinstance(self.metallic_cross_section_m2, bool):
            raise TypeError("Thermal conductivity and metallic area must be numeric, not bool.")
        conductivity = float(self.axial_thermal_conductivity_w_m_k)
        area = float(self.metallic_cross_section_m2)
        if not math.isfinite(conductivity) or conductivity <= 0.0:
            raise ValueError("Axial thermal conductivity must be positive and finite.")
        if not math.isfinite(area) or area <= 0.0:
            raise ValueError("Metallic cross-sectional area must be positive and finite.")
        object.__setattr__(self, "segments", segments)
        object.__setattr__(self, "axial_thermal_conductivity_w_m_k", conductivity)
        object.__setattr__(self, "metallic_cross_section_m2", area)

    @property
    def total_length_m(self) -> float:
        return sum(segment.length_m for segment in self.segments)


class DistributedConductorThermalModel:
    """Explicit finite-volume axial heat balance with insulated line ends.

    Joule heating, solar gain, convection and radiation act independently on
    every segment. Fourier conduction couples adjacent segment temperatures.
    A conservative explicit stability bound is applied to every substep.
    Current is the RMS current in this particular physical conductor; callers
    must not divide aggregate phase current among parallel bundles.
    """

    STEFAN_BOLTZMANN_W_M2_K4 = 5.670374419e-8

    @classmethod
    def initial_state(cls, profile: DistributedConductorThermalProfile) -> tuple[float, ...]:
        if not isinstance(profile, DistributedConductorThermalProfile):
            raise TypeError("profile must be DistributedConductorThermalProfile.")
        return tuple(segment.initial_temperature_c for segment in profile.segments)

    @classmethod
    def advance(
        cls,
        parameters: ConductorThermalParameters,
        profile: DistributedConductorThermalProfile,
        temperatures_c: Sequence[float],
        current_rms_a: float,
        duration_s: float,
    ) -> tuple[float, ...]:
        if not isinstance(parameters, ConductorThermalParameters):
            raise TypeError("parameters must be ConductorThermalParameters.")
        if not isinstance(profile, DistributedConductorThermalProfile):
            raise TypeError("profile must be DistributedConductorThermalProfile.")
        raw_temperatures = list(temperatures_c)
        if any(isinstance(value, bool) for value in raw_temperatures):
            raise TypeError("Segment temperatures must be numeric, not bool.")
        temperatures = [float(value) for value in raw_temperatures]
        if len(temperatures) != len(profile.segments):
            raise ValueError("Temperature state must contain exactly one value per configured segment.")
        if isinstance(current_rms_a, bool) or isinstance(duration_s, bool):
            raise TypeError("RMS current and integration duration must be numeric, not bool.")
        current, duration = float(current_rms_a), float(duration_s)
        if not math.isfinite(current) or current < 0.0 or not math.isfinite(duration) or duration < 0.0:
            raise ValueError("RMS current and integration duration must be finite and non-negative.")
        if any(not math.isfinite(value) or value <= -273.15 for value in temperatures):
            raise ValueError("Every segment temperature must be finite and above absolute zero.")
        if duration == 0.0:
            return tuple(temperatures)

        segments = profile.segments
        count = len(segments)
        lengths = [segment.length_m for segment in segments]
        capacities = [parameters.thermal_capacity_j_per_m_c * length for length in lengths]
        perimeter = math.pi * parameters.outside_diameter_m
        resistance_per_m = parameters.resistance_20c_ohm_per_km / 1000.0
        alpha = parameters.resistance_temp_coefficient_per_c
        conductivity_area = profile.axial_thermal_conductivity_w_m_k * profile.metallic_cross_section_m2
        interfaces = [
            0.5 * (lengths[index] + lengths[index + 1])
            for index in range(count - 1)
        ]

        remaining = duration
        while remaining > 1.0e-12:
            local_slopes = []
            for index, segment in enumerate(segments):
                t = temperatures[index]
                kelvin = t + 273.15
                env = segment.environment
                h = env.convective_heat_transfer_w_m2_c
                slope = (
                    h * perimeter * lengths[index]
                    + 4.0 * parameters.emissivity * cls.STEFAN_BOLTZMANN_W_M2_K4
                    * perimeter * lengths[index] * kelvin**3
                    + current * current * resistance_per_m * alpha * lengths[index]
                )
                if index:
                    slope += conductivity_area / interfaces[index - 1]
                if index + 1 < count:
                    slope += conductivity_area / interfaces[index]
                local_slopes.append(slope / capacities[index])
            stable_step = 0.2 / max(max(local_slopes, default=0.0), 1.0e-12)
            step = min(remaining, 0.25, stable_step)
            rates = []
            for index, segment in enumerate(segments):
                t = temperatures[index]
                kelvin = t + 273.15
                env = segment.environment
                factor = 1.0 + alpha * (t - 20.0)
                if factor <= 0.0:
                    raise ValueError("Temperature-adjusted conductor resistance became non-positive.")
                joule = current * current * resistance_per_m * factor * lengths[index]
                solar = parameters.solar_absorptivity * env.solar_irradiance_w_m2 * parameters.outside_diameter_m * lengths[index]
                convection = env.convective_heat_transfer_w_m2_c * perimeter * lengths[index] * (t - env.ambient_temperature_c)
                ambient_k = env.ambient_temperature_c + 273.15
                radiation = parameters.emissivity * cls.STEFAN_BOLTZMANN_W_M2_K4 * perimeter * lengths[index] * (kelvin**4 - ambient_k**4)
                axial = 0.0
                if index:
                    axial += conductivity_area * (temperatures[index - 1] - t) / interfaces[index - 1]
                if index + 1 < count:
                    axial += conductivity_area * (temperatures[index + 1] - t) / interfaces[index]
                rates.append((joule + solar - convection - radiation + axial) / capacities[index])
            temperatures = [value + step * rate for value, rate in zip(temperatures, rates)]
            if any(not math.isfinite(value) or value <= -273.15 for value in temperatures):
                raise ValueError("Distributed thermal integration produced a non-physical segment temperature.")
            remaining -= step
        return tuple(temperatures)


__all__ = [
    "ConductorThermalSegment",
    "DistributedConductorThermalProfile",
    "DistributedConductorThermalModel",
]
