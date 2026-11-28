from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.water_monitor.const import DOMAIN

METER = "sensor.watermeter_stand"
ATTRS = {"unit_of_measurement": "m³", "device_class": "water", "state_class": "total_increasing"}


def _days(values):
    today = dt_util.start_of_local_day()
    n = len(values)
    return [
        {"date": (today - timedelta(days=n - i)).date().isoformat(), "usage": v}
        for i, v in enumerate(values)
    ]


async def _setup(hass, days, options=None):
    hass.states.async_set(METER, "100.000", ATTRS)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Water Monitor",
        data={
            "name": "Water Monitor",
            "meter_entity": METER,
            "notify_action": "whatsapp.send_message",
            "notify_target": "123@g.us",
        },
        options=options or {},
        unique_id=METER,
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.water_monitor.monitor.WaterMonitor.async_fetch_days",
        return_value=days,
    ), patch(
        "custom_components.water_monitor.monitor.WaterMonitor._async_init_period_starts",
        autospec=True,
        side_effect=_init_zero,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def _init_zero(self):
    from custom_components.water_monitor.monitor import PERIODS, period_key

    now = dt_util.utcnow()
    for p in PERIODS:
        self.period_starts[p] = {"key": period_key(p, now), "value": self.reading}


async def test_setup_and_statistics(recorder_mock, hass: HomeAssistant) -> None:
    await _setup(hass, _days([0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.45]))
    assert hass.states.get("sensor.water_monitor_usage_yesterday").state == "0.45"
    assert float(hass.states.get("sensor.water_monitor_average").state) == pytest.approx(0.3)
    assert float(hass.states.get("sensor.water_monitor_threshold").state) == pytest.approx(0.375)
    assert hass.states.get("sensor.water_monitor_usage_today").state == "0.0"
    assert hass.states.get("binary_sensor.water_monitor_leak").state == "off"

    hass.states.async_set(METER, "100.012", ATTRS)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.water_monitor_usage_today").state) == pytest.approx(0.012)
    assert hass.states.get("binary_sensor.water_monitor_water_running").state == "on"


async def test_not_enough_days(recorder_mock, hass: HomeAssistant) -> None:
    await _setup(hass, _days([0.3, 0.3, 0.45]))
    assert hass.states.get("sensor.water_monitor_average").state == "unknown"
    assert hass.states.get("sensor.water_monitor_threshold").state == "unknown"


async def test_night_leak_notifies_once(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 01:00:00+01:00")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, _days([0.3] * 8))

    value = 100.0
    for _ in range(40):  # 40 minutes, 1 L per minute
        value += 0.001
        freezer.tick(timedelta(minutes=1))
        hass.states.async_set(METER, f"{value:.3f}", ATTRS)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.water_monitor_leak").state == "on"
    assert len(calls) == 1
    assert calls[0].data["target"] == "123@g.us"
    assert "onafgebroken" in calls[0].data["message"]

    # Flow stops: leak clears after the flow window
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.water_monitor_leak").state == "off"
    assert hass.states.get("binary_sensor.water_monitor_water_running").state == "off"

    # Second leak the same night: no second message
    for _ in range(35):
        value += 0.001
        freezer.tick(timedelta(minutes=1))
        hass.states.async_set(METER, f"{value:.3f}", ATTRS)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.water_monitor_leak").state == "on"
    assert len(calls) == 1


async def test_slow_leak_detected(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 02:00:00+01:00")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, _days([0.3] * 8))
    value = 100.0
    # 1 L every 10 minutes = 0.1 L/min for 60 minutes
    for _ in range(60):
        freezer.tick(timedelta(minutes=1))
        if _ % 10 == 0:
            value += 0.001
            hass.states.async_set(METER, f"{value:.3f}", ATTRS)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.water_monitor_leak").state == "on"
    assert len(calls) == 1


async def test_no_alert_during_day(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, _days([0.3] * 8))
    value = 100.0
    for _ in range(40):
        value += 0.005
        freezer.tick(timedelta(minutes=1))
        hass.states.async_set(METER, f"{value:.3f}", ATTRS)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.water_monitor_leak").state == "on"
    assert len(calls) == 0


async def test_abnormal_streak(recorder_mock, hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "whatsapp", "send_message")
    entry = await _setup(hass, _days([0.3] * 8))
    monitor = entry.runtime_data
    with patch.object(monitor, "async_fetch_days", return_value=_days([0.3] * 7 + [0.5])):
        for i in range(3):
            monitor.last_check = None
            await monitor.async_daily_check(evaluate=True)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.water_monitor_days_above_threshold").state == "3"
    assert hass.states.get("binary_sensor.water_monitor_abnormal_usage").state == "on"
    assert len(calls) == 1
    assert "3 dagen" in calls[0].data["message"]

    with patch.object(monitor, "async_fetch_days", return_value=_days([0.3] * 8)):
        monitor.last_check = None
        await monitor.async_daily_check(evaluate=True)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.water_monitor_days_above_threshold").state == "0"


async def test_daily_rollover(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 23:50:00+01:00")
    await _setup(hass, _days([0.3] * 8))
    hass.states.async_set(METER, "100.200", ATTRS)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.water_monitor_usage_today").state) == pytest.approx(0.2)
    freezer.move_to("2026-11-30 00:00:40+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.water_monitor_usage_today").state) == 0
    assert float(hass.states.get("sensor.water_monitor_usage_week").state) == 0  # monday
    assert float(hass.states.get("sensor.water_monitor_usage_month").state) == pytest.approx(0.2)


async def test_config_flow(recorder_mock, hass: HomeAssistant) -> None:
    hass.states.async_set(METER, "100.000", ATTRS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Water", "meter_entity": METER, "notify_action": "bad"},
    )
    assert result["errors"] == {"notify_action": "invalid_action"}
    with patch(
        "custom_components.water_monitor.monitor.WaterMonitor.async_fetch_days",
        return_value=[],
    ), patch(
        "custom_components.water_monitor.monitor.WaterMonitor._async_init_period_starts",
        autospec=True,
        side_effect=_init_zero,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"name": "Water", "meter_entity": METER, "notify_action": "whatsapp.send_message"},
        )
        await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
