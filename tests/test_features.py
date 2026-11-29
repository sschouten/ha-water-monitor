from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from homeassistant.core import HomeAssistant

from custom_components.waterbewaking.const import DOMAIN

from .test_integration import ATTRS, METER, _days, _init_zero

FLOW = "sensor.watermeter_flow"
HOT = "binary_sensor.boiler_hot_water_tap"


async def _setup(hass, data=None, options=None):
    hass.states.async_set(METER, "100.000", ATTRS)
    hass.states.async_set(FLOW, "0.0", {"unit_of_measurement": "L/min"})
    hass.states.async_set(HOT, "off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "name": "Waterbewaking",
            "meter_entity": METER,
            "flow_entity": FLOW,
            "hot_water_entity": HOT,
            "notify_action": "whatsapp.send_message",
            "notify_target": "123@g.us",
            **(data or {}),
        },
        options=options or {},
        unique_id=METER,
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.waterbewaking.monitor.WaterMonitor.async_fetch_days",
        return_value=_days([0.3] * 8),
    ), patch(
        "custom_components.waterbewaking.monitor.WaterMonitor._async_init_period_starts",
        autospec=True,
        side_effect=_init_zero,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def _step(hass, freezer, seconds, meter=None, flow=None, hot=None):
    freezer.tick(timedelta(seconds=seconds))
    if meter is not None:
        hass.states.async_set(METER, f"{meter:.3f}", ATTRS)
    if flow is not None:
        hass.states.async_set(FLOW, str(flow), {"unit_of_measurement": "L/min"})
    if hot is not None:
        hass.states.async_set(HOT, hot)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_session_with_hot_water(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 08:00:00+01:00")
    await _setup(hass)
    # Shower: 6 L/min for 4 minutes, hot water the last 2 minutes
    await _step(hass, freezer, 1, flow=6.0)
    assert hass.states.get("sensor.waterbewaking_current_session").attributes["active"] is True
    await _step(hass, freezer, 60, meter=100.006)
    await _step(hass, freezer, 60, meter=100.012, hot="on")
    await _step(hass, freezer, 60, meter=100.018)
    await _step(hass, freezer, 60, meter=100.024, flow=0.0, hot="off")
    assert float(hass.states.get("sensor.waterbewaking_current_session").state) == 24
    # Gap tolerance (150 s) passes
    for _ in range(12):
        await _step(hass, freezer, 15)
    assert float(hass.states.get("sensor.waterbewaking_last_session").state) == 24
    assert float(hass.states.get("sensor.waterbewaking_current_session").state) == 0
    duration = float(hass.states.get("sensor.waterbewaking_last_session_duration").state)
    assert 3.9 <= duration <= 4.1  # minutes
    assert 5.5 <= float(hass.states.get("sensor.waterbewaking_last_session_flow").state) <= 6.5
    hot = float(hass.states.get("sensor.waterbewaking_last_session_hot_water").state)
    assert 45 <= hot <= 55
    assert hass.states.get("sensor.waterbewaking_sessions_today").state == "1"


async def test_toilet_leak(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 01:00:00+01:00")
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"leak_duration": 300})
    value = 100.0
    for _ in range(4):  # 4 refills of 1 L, every 12 minutes
        value += 0.001
        await _step(hass, freezer, 1, flow=1.5)
        await _step(hass, freezer, 40, meter=value, flow=0.0)
        for _ in range(48):
            await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_toilet_leak").state == "on"
    assert len(calls) == 1
    assert "toilet" in calls[0].data["message"]
    # Clears after 2 h without refills
    for _ in range(8 * 60):
        freezer.tick(timedelta(seconds=15))
        async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.waterbewaking_toilet_leak").state == "off"


async def test_toilet_ignored_during_day(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 12:00:00+01:00")
    await _setup(hass)
    value = 100.0
    for _ in range(5):
        value += 0.001
        await _step(hass, freezer, 1, flow=1.5)
        await _step(hass, freezer, 40, meter=value, flow=0.0)
        for _ in range(20):
            await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_toilet_leak").state == "off"


async def test_meter_health(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass)
    assert hass.states.get("binary_sensor.waterbewaking_meter_ok").state == "on"
    hass.states.async_set(METER, "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.waterbewaking_meter_ok").state == "off"
    for _ in range(45):
        await _step(hass, freezer, 15)
    assert len(calls) == 1
    assert "niet bereikbaar" in calls[0].data["message"]
    await _step(hass, freezer, 15, meter=100.0)
    await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_meter_ok").state == "on"
    assert len(calls) == 2
    # Usage keeps working after outage
    assert hass.states.get("sensor.waterbewaking_usage_today").state == "0.0"


async def test_leak_test_switch(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass)
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.waterbewaking_leak_test"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.waterbewaking_leak").state == "on"
    assert hass.states.get("switch.waterbewaking_leak_test").state == "on"
    assert len(calls) == 1 and "TEST" in calls[0].data["message"]
    for _ in range(25):
        await _step(hass, freezer, 15)
    assert hass.states.get("binary_sensor.waterbewaking_leak").state == "off"
    assert hass.states.get("switch.waterbewaking_leak_test").state == "off"
    assert len(calls) == 1


async def test_valve_closes_on_night_leak(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 02:00:00+01:00")
    hass.states.async_set("switch.hoofdkraan", "on")
    async_mock_service(hass, "whatsapp", "send_message")
    await _setup(hass, options={"valve_entity": "switch.hoofdkraan", "valve_on_leak": True})
    # Mock after setup: loading the switch platform registers the real switch services
    off_calls = async_mock_service(hass, "switch", "turn_off")
    value = 100.0
    for _ in range(35):
        value += 0.001
        await _step(hass, freezer, 60, meter=value)
    assert hass.states.get("binary_sensor.waterbewaking_leak").state == "on"
    assert len(off_calls) == 1
    assert off_calls[0].data["entity_id"] == "switch.hoofdkraan"


async def test_options_flow_sections(recorder_mock, hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    with patch(
        "custom_components.waterbewaking.monitor.WaterMonitor.async_fetch_days",
        return_value=_days([0.3] * 8),
    ):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                "bronnen": {"flow_entity": FLOW},
                "meldingen": {
                    "notify_action": "whatsapp.send_message",
                    "notify_target": "999@g.us",
                    "notify_night_leak": True,
                    "notify_abnormal": True,
                    "notify_toilet": False,
                    "notify_health": True,
                },
                "lekkage": {"night_start": "23:00:00", "night_end": "06:00:00", "flow_window": 15, "leak_duration": 45, "health_grace": 10},
                "tapbeurten": {"gap_tolerance": 150, "min_session_volume": 1},
                "toilet": {"toilet_enabled": True, "toilet_only_night": True, "toilet_min_volume": 0.5, "toilet_max_volume": 3, "toilet_tolerance": 1, "toilet_repeat": 4, "toilet_window": 60, "toilet_clear": 120},
                "hoofdkraan": {"valve_on_leak": False, "valve_on_toilet": False},
                "afwezigheid": {"presence_entity": "group.presence_home", "away_leak_duration": 5, "notify_away": True, "valve_on_away": False, "vacation_report": True},
                "uitsluiten": {"exclude_entities": ["valve.gras"], "exclude_grace": 5},
                "vorst": {"frost_temp": 0, "notify_frost": True},
                "verbruik": {"alarm_percentage": 30, "alarm_days": 3, "threshold_mode": "weekday", "reference_days": 7, "weekday_weeks": 4, "check_time": "00:05:00"},
                "kosten": {"price_mode": "fixed", "water_price": 1.85, "water_fixed_yearly": 60},
                "douche": {"shower_min_volume": 15, "shower_min_duration": 2, "shower_min_hot": 50, "gas_mode": "calculated", "cold_temp": 10, "shower_temp": 40, "boiler_efficiency": 90, "gas_meter_delay": 5, "gas_price_mode": "fixed", "gas_price": 1.2},
            },
        )
        await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert entry.options["notify_target"] == "999@g.us"
    assert entry.options["hot_water_entity"] == ""
    assert entry.options["leak_duration"] == 45
    assert entry.runtime_data.night_start.hour == 23
    assert entry.options["exclude_entities"] == ["valve.gras"]
    assert entry.options["outdoor_temp_entity"] == ""
    assert entry.options["water_price"] == 1.85
    assert entry.options["water_price_entity"] == ""
    assert hass.states.get("sensor.waterbewaking_cost_today") is not None
    # Hot water sensor removed -> entity no longer created after reload
    assert entry.runtime_data.hot_water_entity is None



async def test_liter_meter_without_flow_sensor(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A meter in liters, no flow and no hot water sensor (e.g. other brands)."""
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 09:00:00+01:00")
    meter = "sensor.other_meter"
    lattrs = {"unit_of_measurement": "L", "device_class": "water", "state_class": "total_increasing"}
    hass.states.async_set(meter, "50000", lattrs)
    entry = MockConfigEntry(domain=DOMAIN, data={"name": "W", "meter_entity": meter}, unique_id=meter)
    entry.add_to_hass(hass)
    with patch(
        "custom_components.waterbewaking.monitor.WaterMonitor.async_fetch_days",
        return_value=_days([0.3] * 8),
    ), patch(
        "custom_components.waterbewaking.monitor.WaterMonitor._async_init_period_starts",
        autospec=True,
        side_effect=_init_zero,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert float(hass.states.get("sensor.waterbewaking_meter_reading").state) == 50.0
    assert hass.states.get("sensor.waterbewaking_last_session_hot_water") is None
    value = 50000
    for _ in range(3):  # 8 L per minute for 3 minutes
        value += 8
        freezer.tick(timedelta(minutes=1))
        hass.states.async_set(meter, str(value), lattrs)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert float(hass.states.get("sensor.waterbewaking_flow").state) == 8.0
    assert float(hass.states.get("sensor.waterbewaking_usage_today").state) == 0.024
    for _ in range(16):
        freezer.tick(timedelta(seconds=15))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert float(hass.states.get("sensor.waterbewaking_last_session").state) == 24
    for _ in range(12):
        freezer.tick(timedelta(seconds=15))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert float(hass.states.get("sensor.waterbewaking_flow").state) == 0.0


async def test_flow_mirror_and_hot_water_live(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await _setup(hass)
    await _step(hass, freezer, 1, flow=6.5, hot="on")
    assert float(hass.states.get("sensor.waterbewaking_flow").state) == 6.5
    cur = hass.states.get("sensor.waterbewaking_current_session")
    assert cur.attributes["active"] is True
    assert cur.attributes["hot_water"] is True
