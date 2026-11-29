"""v1.4: water costs and shower costs."""

from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import HomeAssistant

from .test_features import _setup, _step
from .test_integration import _days

GAS = "sensor.gasmeter"
WATER_PRICE = "sensor.water_price"


def _state(hass, entity_id):
    return hass.states.get(f"sensor.waterbewaking_{entity_id}")


async def _shower(hass, freezer, minutes=5, flow=6.0, start=100.0):
    """Hot shower at `flow` L/min, then let the gap tolerance pass."""
    value = start
    await _step(hass, freezer, 1, flow=flow, hot="on")
    for _ in range(minutes):
        value += flow / 1000
        await _step(hass, freezer, 60, meter=value)
    await _step(hass, freezer, 1, flow=0.0, hot="off")
    for _ in range(12):
        await _step(hass, freezer, 15)
    return value


async def test_no_cost_sensors_without_price(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    await _setup(hass)
    assert _state(hass, "cost_today") is None
    assert _state(hass, "last_shower_cost") is None


async def test_fixed_price_with_fixed_charge(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    await _setup(hass, options={"water_price": 2.0, "water_fixed_yearly": 73.0})
    await _step(hass, freezer, 60, meter=100.100)
    # 100 L x 2 €/m³ = 0.20, fixed 73 / 365 = 0.20 per day
    today = _state(hass, "cost_today")
    assert float(today.state) == pytest.approx(0.40)
    assert today.attributes["unit_of_measurement"] == hass.config.currency
    assert today.attributes["usage_cost"] == pytest.approx(0.2)
    # 29 November: 29 days this month, day 333 of the year
    assert float(_state(hass, "cost_month").state) == pytest.approx(0.2 + 29 * 0.2)
    assert float(_state(hass, "cost_year").state) == pytest.approx(0.2 + 333 * 0.2)
    assert float(_state(hass, "water_price").state) == 2.0

    # Next day: usage costs start at 0 again, a new daily share
    freezer.move_to("2026-11-30 00:00:30+01:00")
    await _step(hass, freezer, 60, meter=100.150)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.1 + 0.2)
    assert float(_state(hass, "cost_month").state) == pytest.approx(0.3 + 30 * 0.2)


async def test_price_sensor_prices_each_increase(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    hass.states.async_set(WATER_PRICE, "1.5", {"unit_of_measurement": "€/m³"})
    await _setup(hass, options={"water_price_entity": WATER_PRICE})
    await _step(hass, freezer, 60, meter=100.100)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.15)
    hass.states.async_set(WATER_PRICE, "3.0", {"unit_of_measurement": "€/m³"})
    await _step(hass, freezer, 60, meter=100.200)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.45)
    # Price per litre is converted to per m³
    hass.states.async_set(WATER_PRICE, "0.002", {"unit_of_measurement": "€/L"})
    await _step(hass, freezer, 60, meter=100.300)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.65)
    # Price sensor unavailable: usage is priced once the price is back
    hass.states.async_set(WATER_PRICE, "unavailable")
    await _step(hass, freezer, 60, meter=100.400)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.65)
    hass.states.async_set(WATER_PRICE, "1.0", {"unit_of_measurement": "€/m³"})
    await _step(hass, freezer, 60)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.75)


async def test_shower_cost_calculated(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    events = []
    hass.bus.async_listen("waterbewaking_shower", events.append)
    await _setup(hass, options={"water_price": 2.0, "gas_price": 1.2})
    await _shower(hass, freezer)
    state = _state(hass, "last_shower_cost")
    # 30 L, all hot: 30 x 30 K x 4.186 kJ = 3.767 MJ / (35.17 x 0.9) = 0.119 m³
    assert state.attributes["volume"] == 30
    assert state.attributes["gas_m3"] == pytest.approx(0.119, abs=0.001)
    assert state.attributes["water_cost"] == pytest.approx(0.06)
    assert state.attributes["gas_cost"] == pytest.approx(0.1428, abs=0.001)
    assert float(state.state) == pytest.approx(0.20)
    assert state.attributes["gas_method"] == "calculated"
    assert len(events) == 1
    last = _state(hass, "last_session")
    assert last.attributes["shower"] is True


async def test_short_or_cold_tap_is_no_shower(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    await _setup(hass, options={"water_price": 2.0, "gas_price": 1.2})
    # Hot but only 1 minute / 6 L: below 15 L and 2 minutes
    await _shower(hass, freezer, minutes=1)
    assert _state(hass, "last_shower_cost").state == "unknown"
    # Long but cold
    value = 100.006
    await _step(hass, freezer, 1, flow=6.0)
    for _ in range(5):
        value += 0.006
        await _step(hass, freezer, 60, meter=value)
    await _step(hass, freezer, 1, flow=0.0)
    for _ in range(12):
        await _step(hass, freezer, 15)
    assert _state(hass, "last_session").attributes["volume"] == 30
    assert _state(hass, "last_shower_cost").state == "unknown"


async def test_shower_cost_from_gas_meter(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    hass.states.async_set(GAS, "1000.000", {"unit_of_measurement": "m³", "device_class": "gas"})
    await _setup(
        hass,
        options={
            "water_price": 2.0,
            "gas_price": 1.0,
            "gas_mode": "meter",
            "gas_meter_entity": GAS,
            "gas_meter_delay": 5,
        },
    )
    await _shower(hass, freezer)
    state = _state(hass, "last_shower_cost")
    assert state.attributes["gas_pending"] is True
    assert float(state.state) == pytest.approx(0.06)  # water only, gas still pending
    hass.states.async_set(GAS, "1000.150", {"unit_of_measurement": "m³", "device_class": "gas"})
    for _ in range(20):
        await _step(hass, freezer, 15)
    state = _state(hass, "last_shower_cost")
    assert state.attributes["gas_pending"] is False
    assert state.attributes["gas_m3"] == pytest.approx(0.15)
    assert float(state.state) == pytest.approx(0.21)


async def test_costs_survive_reload(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    hass.states.async_set(WATER_PRICE, "1.0", {"unit_of_measurement": "€/m³"})
    entry = await _setup(hass, options={"water_price_entity": WATER_PRICE})
    await _step(hass, freezer, 60, meter=100.100)
    hass.states.async_set(WATER_PRICE, "3.0", {"unit_of_measurement": "€/m³"})
    await _step(hass, freezer, 60)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.10)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    # Still 0.10, not re-priced at 3.0
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.10)


POWER_WASHER = "sensor.wasmachine_stekker_power"


async def test_setting_entities_apply_without_reload(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    entry = await _setup(hass)
    monitor = entry.runtime_data
    state = hass.states.get("number.waterbewaking_leak_duration")
    assert float(state.state) == 30
    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.waterbewaking_leak_duration", "value": 60},
        blocking=True,
    )
    assert monitor.leak_duration.total_seconds() == 3600
    await hass.services.async_call(
        "time", "set_value", {"entity_id": "time.waterbewaking_night_start", "time": "22:30:00"},
        blocking=True,
    )
    assert monitor.night_start.hour == 22 and monitor.night_start.minute == 30
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.waterbewaking_notify_toilet"}, blocking=True
    )
    assert monitor.opt("notify_toilet") is False
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.waterbewaking_report_weekday", "option": "fri"}, blocking=True,
    )
    assert hass.states.get("select.waterbewaking_report_weekday").state == "fri"
    # Setting a water price creates the cost sensors (reload)
    assert _state(hass, "cost_today") is None
    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.waterbewaking_water_price", "value": 1.5},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert _state(hass, "cost_today") is not None
    # Stored: survives a reload
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.leak_duration.total_seconds() == 3600
    assert float(hass.states.get("number.waterbewaking_water_price").state) == 1.5


async def test_appliance_select_lists_power_sensors(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(POWER_WASHER, "0.5", {"device_class": "power", "unit_of_measurement": "W"})
    hass.states.async_set("sensor.temp", "20", {"device_class": "temperature"})
    await _setup(hass)
    options = hass.states.get("select.waterbewaking_washer_entity").attributes["options"]
    assert options[0] == "none"
    assert POWER_WASHER in options
    assert "sensor.temp" not in options


async def test_recognition_and_weekly_report(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-27 08:00:00+01:00")
    hass.states.async_set(POWER_WASHER, "0.5", {"device_class": "power", "unit_of_measurement": "W"})
    calls = async_mock_service(hass, "whatsapp", "send_message")
    entry = await _setup(hass, options={"water_price": 2.0, "gas_price": 1.0})
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.waterbewaking_washer_entity", "option": POWER_WASHER}, blocking=True,
    )
    await hass.async_block_till_done()
    # Shower
    value = await _shower(hass, freezer)
    assert _state(hass, "last_session").attributes["type"] == "shower"
    # Toilet flush: 6 L, cold, 1 minute
    await _step(hass, freezer, 1, flow=6.0)
    value += 0.006
    await _step(hass, freezer, 60, meter=value, flow=0.0)
    for _ in range(12):
        await _step(hass, freezer, 15)
    assert _state(hass, "last_session").attributes["type"] == "toilet"
    # Washing machine running: its water intake is a washer session
    hass.states.async_set(POWER_WASHER, "40", {"device_class": "power", "unit_of_measurement": "W"})
    await _step(hass, freezer, 15)
    await _step(hass, freezer, 1, flow=8.0)
    for _ in range(2):
        value += 0.008
        await _step(hass, freezer, 60, meter=value)
    await _step(hass, freezer, 1, flow=0.0)
    for _ in range(12):
        await _step(hass, freezer, 15)
    assert _state(hass, "last_session").attributes["type"] == "washer"
    by_type = _state(hass, "sessions_today").attributes["by_type"]
    assert by_type["shower"]["count"] == 1
    assert by_type["toilet"] == {"count": 1, "liters": 6.0}
    assert by_type["washer"]["liters"] == 16.0
    # Report sent on the chosen weekday at the chosen time (default Monday 09:00)
    monitor = entry.runtime_data
    monitor.alert_log.append({"ts": "2026-11-28T03:00:00+00:00", "type": "night_leak"})
    hass.states.async_set(POWER_WASHER, "0.5", {"device_class": "power", "unit_of_measurement": "W"})
    freezer.move_to("2026-11-30 08:59:50+01:00")
    with patch.object(monitor, "async_fetch_days", return_value=_days([0.3] * 14)):
        await _step(hass, freezer, 15)
        await hass.async_block_till_done()
    reports = [c for c in calls if "Weekrapport" in c.data["message"]]
    assert len(reports) == 1
    text = reports[0].data["message"]
    assert "Verbruik: 2.100 L (gem. 300 L/dag)" in text
    assert "Week ervoor: 2.100 L (+0%)" in text
    assert "Douche: 1×" in text and "Toilet: 1× · 6 L" in text and "Wasmachine: 1×" in text
    assert "Kosten: €" in text
    assert "Lek 's nachts 1×" in text


async def test_report_parts_can_be_switched_off(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-30 08:00:00+01:00")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    entry = await _setup(hass)
    for part in ("report_usage", "report_sessions"):
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": f"switch.waterbewaking_{part}"}, blocking=True
        )
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.waterbewaking_send_report"}, blocking=True
    )
    await hass.async_block_till_done()
    text = calls[-1].data["message"]
    assert "Weekrapport" in text
    assert "Verbruik" not in text and "Tapbeurten" not in text
    assert "Meldingen: geen" in text
    assert "Kosten" not in text  # no price configured


async def test_sensitivity_presets(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup(hass)
    monitor = entry.runtime_data
    assert hass.states.get("select.waterbewaking_leak_sensitivity").state == "normal"
    assert monitor.leak_duration.total_seconds() == 30 * 60
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.waterbewaking_leak_sensitivity", "option": "high"}, blocking=True,
    )
    assert monitor.leak_duration.total_seconds() == 15 * 60
    assert monitor.away_leak_duration.total_seconds() == 3 * 60
    # Changing a number the level controls switches to custom, keeping the other values
    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.waterbewaking_leak_duration", "value": 20},
        blocking=True,
    )
    assert hass.states.get("select.waterbewaking_leak_sensitivity").state == "custom"
    assert monitor.leak_duration.total_seconds() == 20 * 60
    assert monitor.away_leak_duration.total_seconds() == 3 * 60
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.waterbewaking_toilet_sensitivity", "option": "low"}, blocking=True,
    )
    assert monitor.opt("toilet_repeat") == 6


async def test_migrated_custom_values_become_custom_level(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _setup(hass, options={"leak_duration": 45})
    assert entry.runtime_data.opt("leak_sensitivity") == "custom"
    assert entry.runtime_data.leak_duration.total_seconds() == 45 * 60
    assert entry.runtime_data.opt("toilet_sensitivity") == "normal"


async def test_price_sensor_wins_over_fixed_price(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(WATER_PRICE, "3.0", {"unit_of_measurement": "€/m³"})
    entry = await _setup(hass, options={"water_price": 2.0, "water_price_entity": WATER_PRICE})
    assert entry.runtime_data.water_price == 3.0
    assert hass.states.get("select.waterbewaking_price_mode") is None
