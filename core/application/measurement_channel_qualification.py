"""Shared classification for MeasurementChannels requiring instrument qualification."""
from __future__ import annotations

from typing import Any


INSTRUMENT_BACKED_MEASUREMENT_SOURCE_TYPES = frozenset({
    "ct", "current_transformer", "current_transformers",
    "pt", "potential_transformer", "potential_transformers",
    "cvt", "capacitive_voltage_transformer", "capacitive_voltage_transformers",
    "rtd", "resistance_temperature_detector", "thermocouple",
    "temperature_sensor", "temperature_instrument", "temperature_interface",
    "temperature_transmitter", "temperature_monitor", "temperature_indicator",
    "temperature_probe", "temperature_detector", "thermal_sensor", "infrared_sensor",
    "thermal_image", "thermal_image_sensor", "thermal_camera", "thermal_imager",
})


def is_instrument_backed_measurement_source_type(value: Any) -> bool:
    normalized = str(getattr(value, "value", value) or "").strip().casefold()
    return normalized in INSTRUMENT_BACKED_MEASUREMENT_SOURCE_TYPES


__all__ = [
    "INSTRUMENT_BACKED_MEASUREMENT_SOURCE_TYPES",
    "is_instrument_backed_measurement_source_type",
]
