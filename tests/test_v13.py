from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .test_features import FLOW, _setup, _step
from .test_integration import ATTRS, METER, _days


async def _flow_minutes(hass, freezer, minutes, start=100.0, step=0.001):
    value = start
    for _ in range(minutes):
        value += step
        await _step(hass, freezer, 60, meter=value)
    return value


async def test_away_leak_any_time(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    hass.states.async_set("group.presence_home", "not_home")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"presence_entity": "group.presence_home"})
    assert hass.states.get("binary_sensor.waterbewaking_away").state == "on"
    await _flow_minutes(hass, freezer, 6)
    assert len(calls) == 1
    assert "niemand thuis" in calls[0].data["message"]
    # Coming home and leaving again starts a new away period
    hass.states.async_set("group.presence_home", "home")
    await _step(hass, freezer, 60 * 20)
    assert hass.states.get("binary_sensor.waterbewaking_away").state == "off"


async def test_home_daytime_no_alert(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    hass.states.async_set("group.presence_home", "home")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"presence_entity": "group.presence_home"})
    await _flow_minutes(hass, freezer, 10)
    assert len(calls) == 0


async def test_vacation_mode_and_report(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    entry = await _setup(hass)
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.waterbewaking_vacation"}, blocking=True
    )
    assert hass.states.get("binary_sensor.waterbewaking_away").state == "on"
    monitor = entry.runtime_data
    with patch.object(monitor, "async_fetch_days", return_value=_days([0.3] * 8)):
        monitor.last_check = None
        await monitor.async_daily_check(evaluate=True)
    await hass.async_block_till_done()
    assert any("Vakantiecheck" in c.data["message"] for c in calls)


async def test_excluded_usage_no_leak(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 01:00:00+01:00")
    hass.states.async_set("valve.gras", "open")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"exclude_entities": ["valve.gras"]})
    value = await _flow_minutes(hass, freezer, 40, step=0.005)
    assert hass.states.get("binary_sensor.waterbewaking_leak").state == "off"
    assert hass.states.get("binary_sensor.waterbewaking_water_running").state == "on"
    assert hass.states.get("binary_sensor.waterbewaking_excluded_usage").state == "on"
    assert float(hass.states.get("sensor.waterbewaking_excluded_today").state) == 200
    assert len(calls) == 0
    # Irrigation stops, but water keeps running: after grace + 30 min it is a leak
    hass.states.async_set("valve.gras", "closed")
    await _flow_minutes(hass, freezer, 40, start=value)
    assert hass.states.get("binary_sensor.waterbewaking_leak").state == "on"
    assert len(calls) == 1


async def test_weekday_threshold(recorder_mock, hass: HomeAssistant) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    entry = await _setup(hass, options={"threshold_mode": "weekday", "weekday_weeks": 4})
    monitor = entry.runtime_data
    # 29 days: yesterday's weekday was always 0.6, other days 0.2
    days = _days([0.2] * 29)
    yday = (dt_util.start_of_local_day() - timedelta(days=1)).date()
    for d in days:
        if (yday - __import__("datetime").date.fromisoformat(d["date"])).days % 7 == 0:
            d["usage"] = 0.6
    with patch.object(monitor, "async_fetch_days", return_value=days):
        await monitor.async_daily_check(evaluate=False)
    assert monitor.reference == [0.6, 0.6, 0.6, 0.6]
    assert monitor.average == 0.6
    assert monitor.threshold == 0.75


async def test_frost_alerts(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set("sensor.buiten", "3.0", {"unit_of_measurement": "°C", "device_class": "temperature"})
    hass.states.async_set("valve.buitenkraan", "closed")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"outdoor_temp_entity": "sensor.buiten", "outdoor_tap_entity": "valve.buitenkraan"})
    hass.states.async_set("sensor.buiten", "-1.5", {"unit_of_measurement": "°C"})
    await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_frost").state == "on"
    assert len(calls) == 1 and "vriezen" in calls[0].data["message"]
    hass.states.async_set("valve.buitenkraan", "open")
    await _step(hass, freezer, 15)
    await _step(hass, freezer, 15)
    assert len(calls) == 2 and "buitenkraan staat open" in calls[1].data["message"]
    hass.states.async_set("sensor.buiten", "0.5", {"unit_of_measurement": "°C"})
    await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_frost").state == "on"  # hysteresis
    hass.states.async_set("sensor.buiten", "2.0", {"unit_of_measurement": "°C"})
    await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_frost").state == "off"


async def test_away_single_pulse_no_alert(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    hass.states.async_set("group.presence_home", "not_home")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"presence_entity": "group.presence_home"})
    # One meter step (1 L), then nothing: the flow window keeps "water running"
    # on for a while, but that is no continuous flow and no away alarm.
    await _step(hass, freezer, 60, meter=100.001)
    for _ in range(14):
        await _step(hass, freezer, 60, meter=100.001)
    assert len(calls) == 0
    assert hass.states.get("binary_sensor.waterbewaking_leak").state == "off"
