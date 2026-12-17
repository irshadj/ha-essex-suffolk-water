"""Supplier-reported leak and high consumption alerts."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EswConfigEntry
from .coordinator import EswDataUpdateCoordinator
from .entity import EswMeterEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EswConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        EswAlert(coordinator, serial, key)
        for serial in coordinator.data
        for key in ("leak_alert", "high_consumption_alert")
    )


class EswAlert(EswMeterEntity, BinarySensorEntity):
    """A supplier alert, not real-time local leak detection."""

    def __init__(self, coordinator: EswDataUpdateCoordinator, serial: str, key: str) -> None:
        super().__init__(coordinator, serial, key)
        self._key = key
        self._attr_device_class = (
            BinarySensorDeviceClass.MOISTURE
            if key == "leak_alert"
            else BinarySensorDeviceClass.PROBLEM
        )

    @property
    def is_on(self) -> bool | None:
        alerts = self.coordinator.alerts.get(self._serial)
        if alerts is None:
            return None
        return alerts.leak if self._key == "leak_alert" else alerts.high_consumption

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None
