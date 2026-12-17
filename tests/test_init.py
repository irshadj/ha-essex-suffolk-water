"""Tests for setup, unload, and the sensor platform."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from custom_components.essex_suffolk_water.const import DOMAIN
from eswater import (
    AccountTransaction,
    InvalidAuth,
    MeterAlerts,
    PaymentInstalment,
    ServiceUnavailable,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from .common import MockConfigEntry
from .conftest import SERIAL

CONSUMPTION = "sensor.esw_meter_testmeter01_daily_consumption"
COST = "sensor.esw_meter_testmeter01_daily_cost"
LAST_READING = "sensor.esw_meter_testmeter01_last_reading"
METER_READ = "sensor.esw_meter_testmeter01_meter_reading"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry, client: AsyncMock) -> None:
    entry.add_to_hass(hass)
    with patch(
        "custom_components.essex_suffolk_water.coordinator.ESWaterClient",
        return_value=client,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


async def test_setup_creates_device_and_sensors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_client: AsyncMock,
    mock_stats: dict[str, MagicMock],
) -> None:
    """Setup registers a meter device with the expected sensors."""
    await _setup(hass, mock_config_entry, mock_client)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), mock_config_entry.entry_id)
    device = next((device for device in devices if (DOMAIN, SERIAL) in device.identifiers), None)
    assert device is not None
    assert device.manufacturer == "Essex & Suffolk Water"

    # Derived from the most recent day of hourly data: 1+..+24 = 300 L.
    assert hass.states.get(CONSUMPTION).state == "300.0"
    assert hass.states.get(COST).state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
    last_reading = hass.states.get(LAST_READING)
    assert last_reading is not None and last_reading.state != STATE_UNAVAILABLE
    assert hass.states.get(METER_READ).state == "231.0"


async def test_unload_entry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_client: AsyncMock,
    mock_stats: dict[str, MagicMock],
) -> None:
    """The entry unloads cleanly and tears down its entities."""
    await _setup(hass, mock_config_entry, mock_client)

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(CONSUMPTION).state == STATE_UNAVAILABLE


async def test_entry_sessions_are_isolated_and_closed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_client: AsyncMock,
    mock_stats: dict[str, MagicMock],
) -> None:
    """Cookie jars are private across entries and HA; unload closes only its session."""
    shared = async_get_clientsession(hass)
    second = MockConfigEntry(
        domain=DOMAIN, unique_id="other@example.com", data=mock_config_entry.data
    )
    sessions = []

    def make_client(session, *_args):
        sessions.append(session)
        if len(sessions) == 1:
            return mock_client
        return AsyncMock(authenticate=AsyncMock(), get_accounts=AsyncMock(return_value=[]))

    for entry in (mock_config_entry, second):
        entry.add_to_hass(hass)
        with patch(
            "custom_components.essex_suffolk_water.coordinator.ESWaterClient",
            side_effect=make_client,
        ):
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

    first, other = sessions
    portal = URL("https://www.eswater.co.uk")
    first.cookie_jar.update_cookies({"portal_session": "first"}, portal)
    assert not shared.cookie_jar.filter_cookies(portal)
    assert not other.cookie_jar.filter_cookies(portal)

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert first.closed
    assert not other.closed
    assert not shared.closed
    assert await hass.config_entries.async_unload(second.entry_id)
    await hass.async_block_till_done()
    assert other.closed


@pytest.mark.parametrize("error", [InvalidAuth("bad"), ServiceUnavailable("down")])
async def test_failed_setup_closes_private_session(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_client: AsyncMock,
    error: Exception,
) -> None:
    """Failed first refresh must release the entry's private cookie session too."""
    mock_config_entry.add_to_hass(hass)
    mock_client.authenticate.side_effect = error
    with patch(
        "custom_components.essex_suffolk_water.coordinator.ESWaterClient",
        return_value=mock_client,
    ) as factory:
        assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
    session = factory.call_args.args[0]
    assert session.closed


async def test_account_sensors_and_meter_metadata(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_client: AsyncMock,
    mock_stats: dict[str, MagicMock],
) -> None:
    """Account sensors and meter readings are independently available."""
    account = mock_client.get_accounts.return_value[0]
    account.balance = -12.5
    account.last_bill_amount = 123.45
    account.next_instalment_amount = 0.0
    account.meters[0].last_actual_read = 100.0
    account.meters[0].smart_status = "COMM"
    await _setup(hass, mock_config_entry, mock_client)
    assert hass.states.get("sensor.esw_account_account_balance").state == "-12.5"
    assert hass.states.get("sensor.esw_account_last_bill_amount").state == "123.45"
    assert float(hass.states.get("sensor.esw_account_next_instalment_amount").state) == 0
    assert hass.states.get("sensor.esw_account_next_instalment_date").state == STATE_UNAVAILABLE
    actual_read = hass.states.get("sensor.esw_meter_testmeter01_last_actual_meter_reading")
    assert actual_read is not None and float(actual_read.state) == 100
    assert hass.states.get("sensor.esw_meter_testmeter01_smart_meter_status").state == "COMM"


async def test_phase2_entities(hass, mock_config_entry, mock_client, mock_stats):
    account = mock_client.get_accounts.return_value[0]
    account.start_date = datetime(2026, 1, 1)
    mock_client.get_payment_plan.return_value = [
        PaymentInstalment(datetime(2026, 8, 8), 54.0, 54.0)
    ]
    mock_client.get_transactions.return_value = [
        AccountTransaction(datetime(2026, 6, 23), 335.6, 1, None),
        AccountTransaction(datetime(2026, 7, 8), -54, 2, "Direct Debit"),
    ]
    mock_client.get_meter_alerts.return_value = MeterAlerts((1,))
    await _setup(hass, mock_config_entry, mock_client)
    plan = hass.states.get("sensor.esw_account_payment_schedule")
    assert plan.state == "1"
    assert plan.attributes["entries"][0]["amount_due"] == 54
    bill = hass.states.get("sensor.esw_account_bill_history")
    assert bill.state == "1"
    assert bill.attributes["entries"][0]["amount"] == 335.6
    payment = hass.states.get("sensor.esw_account_payment_history")
    assert payment.state == "1"
    assert payment.attributes["entries"][0]["amount"] == 54
    assert hass.states.get("binary_sensor.esw_meter_testmeter01_supplier_leak_alert").state == "off"
    assert (
        hass.states.get("binary_sensor.esw_meter_testmeter01_supplier_high_consumption_alert").state
        == "on"
    )
    assert hass.states.get("sensor.esw_meter_testmeter01_usage_data_date").state == "2026-07-15"
    assert hass.states.get("sensor.esw_meter_testmeter01_usage_reading_quality").state == "actual"
