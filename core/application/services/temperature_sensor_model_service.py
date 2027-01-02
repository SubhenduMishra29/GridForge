"""Application lifecycle service for Core RTD and Thermocouple equipment."""
from __future__ import annotations

from core.application.services._model_service_support import ModelServiceSupport
from core.application.transaction import Transaction
from core.model.temperature_sensor import RTD, Thermocouple
from core.network.network import Network


class TemperatureSensorModelService(ModelServiceSupport):
    """Creates, updates and deletes sensor Core identities through the canonical Network."""

    def __init__(self, network: Network, *, reference_checker=None) -> None:
        if not isinstance(network, Network):
            raise TypeError("network must be a Network.")
        if reference_checker is not None and not callable(reference_checker):
            raise TypeError("reference_checker must be callable or None.")
        self._network = network
        self._reference_checker = reference_checker

    def bind_reference_checker(self, checker) -> None:
        if not callable(checker):
            raise TypeError("temperature sensor reference checker must be callable.")
        self._reference_checker = checker

    def _require_unreferenced(self, sensor_id: str, sensor_kind: str) -> None:
        if self._reference_checker is not None and self._reference_checker(sensor_id) is True:
            raise ValueError(
                f"Cannot delete {sensor_kind} {sensor_id!r}: an active temperature instrument or MeasurementChannel references it."
            )

    def create_rtd(self, *, rtd_id: str, name: str = "", wiring_configuration: str = "3_WIRE",
                   in_service: bool = True, equipment_incarnation_id: str | None | object = ...,
                   transaction: Transaction):
        self._require_transaction(transaction)
        self._require_id(rtd_id, "rtd_id")
        self._ensure_not_exists("rtd", rtd_id, "RTD")
        sensor = RTD(id=rtd_id, name=name, wiring_configuration=wiring_configuration,
                     in_service=in_service, equipment_incarnation_id=equipment_incarnation_id)
        sensor.validate_parameters()
        self._network.add_rtd(sensor)
        transaction.record_undo(lambda sensor=sensor: self._network.remove_rtd(sensor))
        return self._success(sensor, "rtd", rtd_id, f"RTD created: {rtd_id}")

    def update_rtd(self, *, rtd_id: str, name: str | None = None,
                   in_service: bool | None = None, transaction: Transaction):
        self._require_transaction(transaction)
        self._require_id(rtd_id, "rtd_id")
        sensor = self._get_required("rtd", rtd_id, "RTD")
        self._require_type(sensor, RTD, rtd_id, "RTD")
        if name is None and in_service is None:
            raise ValueError("At least one mutable RTD property must be supplied.")
        old_name, old_service = sensor.name, sensor.in_service
        try:
            if name is not None:
                sensor.name = name
            if in_service is not None:
                sensor.in_service = in_service
            sensor.validate_parameters()
        except Exception:
            sensor.name, sensor.in_service = old_name, old_service
            raise
        def restore() -> None:
            sensor.name, sensor.in_service = old_name, old_service
            sensor.validate_parameters()
        transaction.record_undo(restore)
        return self._success(sensor, "rtd", rtd_id, f"RTD updated: {rtd_id}")

    def delete_rtd(self, *, rtd_id: str, transaction: Transaction):
        self._require_transaction(transaction)
        self._require_id(rtd_id, "rtd_id")
        sensor = self._get_required("rtd", rtd_id, "RTD")
        self._require_type(sensor, RTD, rtd_id, "RTD")
        self._require_unreferenced(rtd_id, "RTD")
        self._network.remove_rtd(sensor)
        try:
            transaction.record_undo(lambda sensor=sensor: self._network.add_rtd(sensor))
        except Exception:
            self._network.add_rtd(sensor)
            raise
        return self._success(sensor, "rtd", rtd_id, f"RTD deleted: {rtd_id}")

    def create_thermocouple(self, *, thermocouple_id: str, name: str = "",
                            thermocouple_type: str = "K", in_service: bool = True,
                            equipment_incarnation_id: str | None | object = ...,
                            transaction: Transaction):
        self._require_transaction(transaction)
        self._require_id(thermocouple_id, "thermocouple_id")
        self._ensure_not_exists("thermocouple", thermocouple_id, "Thermocouple")
        sensor = Thermocouple(id=thermocouple_id, name=name,
                              thermocouple_type=thermocouple_type, in_service=in_service,
                              equipment_incarnation_id=equipment_incarnation_id)
        sensor.validate_parameters()
        self._network.add_thermocouple(sensor)
        transaction.record_undo(lambda sensor=sensor: self._network.remove_thermocouple(sensor))
        return self._success(sensor, "thermocouple", thermocouple_id,
                             f"Thermocouple created: {thermocouple_id}")

    def delete_thermocouple(self, *, thermocouple_id: str, transaction: Transaction):
        self._require_transaction(transaction)
        self._require_id(thermocouple_id, "thermocouple_id")
        sensor = self._get_required("thermocouple", thermocouple_id, "Thermocouple")
        self._require_type(sensor, Thermocouple, thermocouple_id, "Thermocouple")
        self._require_unreferenced(thermocouple_id, "Thermocouple")
        self._network.remove_thermocouple(sensor)
        try:
            transaction.record_undo(lambda sensor=sensor: self._network.add_thermocouple(sensor))
        except Exception:
            self._network.add_thermocouple(sensor)
            raise
        return self._success(sensor, "thermocouple", thermocouple_id, f"Thermocouple deleted: {thermocouple_id}")

    def update_thermocouple(self, *, thermocouple_id: str, name: str | None = None,
                            in_service: bool | None = None, transaction: Transaction):
        self._require_transaction(transaction)
        self._require_id(thermocouple_id, "thermocouple_id")
        sensor = self._get_required("thermocouple", thermocouple_id, "Thermocouple")
        self._require_type(sensor, Thermocouple, thermocouple_id, "Thermocouple")
        if name is None and in_service is None:
            raise ValueError("At least one mutable Thermocouple property must be supplied.")
        old_name, old_service = sensor.name, sensor.in_service
        try:
            if name is not None:
                sensor.name = name
            if in_service is not None:
                sensor.in_service = in_service
            sensor.validate_parameters()
        except Exception:
            sensor.name, sensor.in_service = old_name, old_service
            raise
        def restore() -> None:
            sensor.name, sensor.in_service = old_name, old_service
            sensor.validate_parameters()
        transaction.record_undo(restore)
        return self._success(sensor, "thermocouple", thermocouple_id,
                             f"Thermocouple updated: {thermocouple_id}")


__all__ = ["TemperatureSensorModelService"]
