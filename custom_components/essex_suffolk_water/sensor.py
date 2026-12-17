"""Sensor platform for Essex & Suffolk Water.

These are glanceable "current value" sensors derived from the most recent day of
hourly data. The Energy-dashboard history comes separately from the coordinator's
long-term statistics, so these sensors deliberately carry no ``state_class`` (no
cumulative statistics) to avoid competing with those statistics in the Energy
water picker.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from eswater import Account
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EswConfigEntry
from .const import DOMAIN, MANUFACTURER
from .coordinator import COST_UNIT, EswDataUpdateCoordinator, MeterData
from .entity import EswMeterEntity

# Read-only cloud data served from the coordinator; no outbound per-entity calls.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class EswSensorDescription(SensorEntityDescription):
    """Sensor description carrying the value/availability accessors."""

    value_fn: Callable[[MeterData], float | date | datetime | str | None]
    available_fn: Callable[[MeterData], bool] = lambda _data: True


SENSORS: tuple[EswSensorDescription, ...] = (
    EswSensorDescription(
        key="daily_consumption",
        translation_key="daily_consumption",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        value_fn=lambda d: d.daily_consumption,
        available_fn=lambda d: d.daily_consumption is not None,
    ),
    EswSensorDescription(
        key="daily_cost",
        translation_key="daily_cost",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=COST_UNIT,
        value_fn=lambda d: d.daily_cost,
        available_fn=lambda d: d.daily_cost is not None,
    ),
    EswSensorDescription(
        key="last_reading",
        translation_key="last_reading",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: d.last_reading,
        available_fn=lambda d: d.last_reading is not None,
    ),
    EswSensorDescription(
        key="usage_date",
        translation_key="usage_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda d: d.usage_date,
        available_fn=lambda d: d.usage_date is not None,
    ),
    EswSensorDescription(
        key="data_age_days",
        translation_key="data_age_days",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement="d",
        value_fn=lambda d: d.data_age_days,
        available_fn=lambda d: d.data_age_days is not None,
    ),
    EswSensorDescription(
        key="reading_quality",
        translation_key="reading_quality",
        value_fn=lambda d: d.reading_quality,
        available_fn=lambda d: d.reading_quality is not None,
    ),
    EswSensorDescription(
        key="actual_litres",
        translation_key="actual_litres",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement="L",
        value_fn=lambda d: d.actual_litres,
        available_fn=lambda d: d.actual_litres is not None,
    ),
    EswSensorDescription(
        key="estimated_litres",
        translation_key="estimated_litres",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement="L",
        value_fn=lambda d: d.estimated_litres,
        available_fn=lambda d: d.estimated_litres is not None,
    ),
    EswSensorDescription(
        key="hours_reported",
        translation_key="hours_reported",
        native_unit_of_measurement="h",
        value_fn=lambda d: d.hours_reported,
        available_fn=lambda d: d.hours_reported is not None,
    ),
    EswSensorDescription(
        key="meter_last_read",
        translation_key="meter_last_read",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.meter.last_read,
        available_fn=lambda d: d.meter.last_read is not None,
    ),
    EswSensorDescription(
        key="meter_read_date",
        translation_key="meter_read_date",
        device_class=SensorDeviceClass.DATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.meter.last_read_date.date() if d.meter.last_read_date else None,
        available_fn=lambda d: d.meter.last_read_date is not None,
    ),
    EswSensorDescription(
        key="meter_last_actual_read",
        translation_key="meter_last_actual_read",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        value_fn=lambda d: d.meter.last_actual_read,
        available_fn=lambda d: d.meter.last_actual_read is not None,
    ),
    EswSensorDescription(
        key="smart_status",
        translation_key="smart_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.meter.smart_status,
        available_fn=lambda d: d.meter.smart_status is not None,
    ),
    EswSensorDescription(
        key="smart_status_date",
        translation_key="smart_status_date",
        device_class=SensorDeviceClass.DATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.meter.smart_status_date.date() if d.meter.smart_status_date else None,
        available_fn=lambda d: d.meter.smart_status_date is not None,
    ),
)


@dataclass(frozen=True, kw_only=True)
class EswAccountSensorDescription(SensorEntityDescription):
    """An account-level attribute independent of individual meters."""

    value_fn: Callable[[Account], float | date | None]


ACCOUNT_SENSORS: tuple[EswAccountSensorDescription, ...] = (
    EswAccountSensorDescription(
        key="balance",
        translation_key="balance",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=COST_UNIT,
        value_fn=lambda account: account.balance,
    ),
    EswAccountSensorDescription(
        key="last_bill_amount",
        translation_key="last_bill_amount",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=COST_UNIT,
        value_fn=lambda account: account.last_bill_amount,
    ),
    EswAccountSensorDescription(
        key="outstanding_instalment_amount",
        translation_key="outstanding_instalment_amount",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=COST_UNIT,
        value_fn=lambda account: account.outstanding_instalment_amount,
    ),
    EswAccountSensorDescription(
        key="next_instalment_amount",
        translation_key="next_instalment_amount",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=COST_UNIT,
        value_fn=lambda account: account.next_instalment_amount,
    ),
    EswAccountSensorDescription(
        key="last_bill_period_start",
        translation_key="last_bill_period_start",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda account: (
            account.last_bill_period_start.date()
            if account.last_bill_period_start is not None
            else None
        ),
    ),
    EswAccountSensorDescription(
        key="last_bill_period_end",
        translation_key="last_bill_period_end",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda account: (
            account.last_bill_period_end.date()
            if account.last_bill_period_end is not None
            else None
        ),
    ),
    EswAccountSensorDescription(
        key="next_bill_due_date",
        translation_key="next_bill_due_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda account: (
            account.next_bill_due_date.date() if account.next_bill_due_date is not None else None
        ),
    ),
    EswAccountSensorDescription(
        key="next_instalment_date",
        translation_key="next_instalment_date",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda account: (
            account.next_instalment_date.date()
            if account.next_instalment_date is not None
            else None
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EswConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the ESW sensors for each discovered meter."""
    coordinator = entry.runtime_data
    async_add_entities(
        EswSensor(coordinator, serial, description)
        for serial in coordinator.data
        for description in SENSORS
    )
    async_add_entities(
        EswAccountSensor(coordinator, account_id, description)
        for account_id in coordinator.accounts
        for description in ACCOUNT_SENSORS
    )

    async_add_entities(
        EswAccountHistorySensor(coordinator, account_id, key)
        for account_id in coordinator.accounts
        for key in ("payment_schedule", "bill_history", "payment_history")
    )


class EswSensor(EswMeterEntity, SensorEntity):
    """A single ESW meter sensor."""

    entity_description: EswSensorDescription

    def __init__(
        self,
        coordinator: EswDataUpdateCoordinator,
        serial: str,
        description: EswSensorDescription,
    ) -> None:
        """Attach the sensor description to the meter entity."""
        super().__init__(coordinator, serial, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | date | datetime | str | None:
        """Return the current value from the coordinator snapshot."""
        data = self.meter_data
        if data is None:
            return None
        return self.entity_description.value_fn(data)

    @property
    def available(self) -> bool:
        """Extend base availability with the per-sensor predicate."""
        data = self.meter_data
        return super().available and data is not None and self.entity_description.available_fn(data)


class EswAccountSensor(CoordinatorEntity[EswDataUpdateCoordinator], SensorEntity):
    """Read-only financial snapshot for a single billing account."""

    _attr_has_entity_name = True
    entity_description: EswAccountSensorDescription

    def __init__(
        self,
        coordinator: EswDataUpdateCoordinator,
        account_id: str,
        description: EswAccountSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self._account_id = account_id
        self.entity_description = description
        self._attr_unique_id = f"account_{account_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"account_{account_id}")},
            manufacturer=MANUFACTURER,
            model="Billing account",
            name="ESW account",
        )

    @property
    def native_value(self) -> float | date | None:
        account = self.coordinator.accounts.get(self._account_id)
        return self.entity_description.value_fn(account) if account is not None else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class EswAccountHistorySensor(EswAccountSensor):
    """Bounded read-only history; state is row count and attributes contain rows."""

    _unrecorded_attributes = frozenset({"entries"})

    def __init__(self, coordinator: EswDataUpdateCoordinator, account_id: str, key: str) -> None:
        super().__init__(
            coordinator,
            account_id,
            EswAccountSensorDescription(
                key=key,
                translation_key=key,
                value_fn=lambda account: None,
            ),
        )
        self._key = key

    def _rows(self) -> list[dict[str, Any]] | None:
        if self._key == "payment_schedule":
            plan = self.coordinator.payment_plans.get(self._account_id)
            if plan is None:
                return None
            return [
                {
                    "date": item.due_date.date().isoformat(),
                    "amount_due": item.amount_due,
                    "amount_remaining": item.amount_remaining,
                }
                for item in sorted(plan, key=lambda item: item.due_date)
            ]
        history = self.coordinator.transactions.get(self._account_id)
        if history is None:
            return None
        return [
            {
                "date": item.date.date().isoformat(),
                "amount": item.amount if item.is_bill else -item.amount,
                "transaction_type": item.transaction_type,
                "description": item.description,
            }
            for item in sorted(history, key=lambda item: item.date, reverse=True)
            if item.is_bill == (self._key == "bill_history")
        ]

    @property
    def native_value(self) -> int | None:
        rows = self._rows()
        return len(rows) if rows is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        rows = self._rows()
        return {"entries": rows} if rows is not None else {}
