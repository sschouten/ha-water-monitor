"""1.6: lighter on Home Assistant, messages in two languages, failed notifications."""

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from custom_components.waterbewaking.const import DOMAIN
from custom_components.waterbewaking.diagnostics import async_get_config_entry_diagnostics
from custom_components.waterbewaking.sensor import WaterSensor

from .test_features import FLOW, _setup, _step
from .test_integration import METER
from .test_v13 import _flow_minutes

AWAY = {"presence_entity": "group.presence_home"}


async def _away(hass, freezer, **kwargs):
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    hass.states.async_set("group.presence_home", "not_home")
    return await _setup(hass, options=AWAY, **kwargs)


# ------------------------------------------------------------------ messages
async def test_away_message_has_liters(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _away(hass, freezer)
    await _flow_minutes(hass, freezer, 6)
    assert len(calls) == 1
    assert "5 minuten water (6 L) terwijl er niemand thuis is" in calls[0].data["message"]


async def test_english_messages_follow_home_assistant(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.config.language = "en"
    calls = async_mock_service(hass, "whatsapp", "send_message")
    entry = await _away(hass, freezer)
    assert entry.runtime_data.language == "en"
    await _flow_minutes(hass, freezer, 6)
    assert "while nobody is home" in calls[0].data["message"]
    report = await entry.runtime_data.async_build_report()
    assert report.startswith("📊 Weekly water report")
    # The language can be fixed, whatever Home Assistant uses
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": "select.waterbewaking_message_language", "option": "nl"},
        blocking=True,
    )
    assert (await entry.runtime_data.async_build_report()).startswith("📊 Weekrapport water")


async def test_existing_install_keeps_dutch(
    recorder_mock, hass: HomeAssistant, hass_storage, freezer: FrozenDateTimeFactory
) -> None:
    hass.config.language = "en"
    entry = await _setup(hass)
    assert entry.runtime_data.language == "en"
    # Same install as it was before 1.6: stored data without a language setting
    await hass.config_entries.async_unload(entry.entry_id)
    stored = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    stored["settings"].pop("message_language", None)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.language == "nl"
    assert hass.states.get("select.waterbewaking_message_language").state == "nl"


# ------------------------------------------------------------- away minimum
async def test_away_minimum_volume(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _away(hass, freezer)
    # Two separate litres, 8 minutes apart: long enough, but only 2 L
    await _step(hass, freezer, 60, meter=100.001)
    await _step(hass, freezer, 8 * 60, meter=100.002)
    await _step(hass, freezer, 60)
    assert len(calls) == 0
    # More water in the same stretch does reach the minimum (5 L)
    await _flow_minutes(hass, freezer, 3, start=100.002)
    assert len(calls) == 1


async def test_away_minimum_volume_off(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await _away(hass, freezer)
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.waterbewaking_away_min_volume", "value": 0},
        blocking=True,
    )
    await _step(hass, freezer, 60, meter=100.001)
    await _step(hass, freezer, 8 * 60, meter=100.002)
    assert len(calls) == 1


# ------------------------------------------------------- failed notification
async def test_failed_notification_is_not_silent(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    fallback = async_mock_service(hass, "persistent_notification", "create")
    entry = await _setup(hass)  # whatsapp.send_message does not exist
    monitor = entry.runtime_data
    issue_id = f"notify_failed_{entry.entry_id}"
    await monitor.async_send_test()
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert len(fallback) == 1
    assert "Testmelding" in fallback[0].data["message"]
    assert monitor.notify_failed
    # As soon as a message gets through, the repair disappears
    calls = async_mock_service(hass, "whatsapp", "send_message")
    await monitor.async_send_test()
    assert len(calls) == 1
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert monitor.notify_failed is None


# --------------------------------------------------------------- diagnostics
async def test_diagnostics(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _away(hass, freezer)
    await _step(hass, freezer, 60, meter=100.001)
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["entry"]["data"]["notify_target"] == "**REDACTED**"
    assert data["flow"]["leak_liters"] == 1.0
    assert data["away"]["is_away"] is True
    assert data["meter"]["reading"] == 100.001
    assert data["listeners"]["settings"] > 50


# --------------------------------------------------------------- performance
async def test_idle_ticks_write_nothing(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    entry = await _setup(hass)
    monitor = entry.runtime_data
    await _step(hass, freezer, 60)
    number = hass.states.get("number.waterbewaking_alarm_days")
    changed: list[str] = []

    @callback
    def record(event: Event) -> None:
        if "waterbewaking" in event.data["entity_id"]:
            changed.append(event.data["entity_id"])

    hass.bus.async_listen("state_changed", record)
    for _ in range(10):
        await _step(hass, freezer, 60)
    assert changed == []
    # Settings are not even re-reported: they only follow changed settings
    assert hass.states.get("number.waterbewaking_alarm_days").last_reported == number.last_reported
    assert monitor._tick_fast is False


async def test_tick_speeds_up_while_water_runs(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-11-29 14:00:00+01:00")
    entry = await _setup(hass)
    monitor = entry.runtime_data
    assert monitor._tick_fast is False
    hass.states.async_set(METER, "100.001", {"unit_of_measurement": "m³"})
    await hass.async_block_till_done()
    assert monitor._tick_fast is True
    # Session closed and flow window passed: back to the slow tick
    for _ in range(20):
        await _step(hass, freezer, 60)
    assert monitor._tick_fast is False


async def test_flow_is_rounded(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await _setup(hass)
    await _step(hass, freezer, 5, flow=8.14390850067139)
    assert hass.states.get("sensor.waterbewaking_flow").state == "8.1"
    changed: list[Event] = []
    hass.bus.async_listen(
        "state_changed",
        callback(lambda e: changed.append(e) if e.data["entity_id"] == "sensor.waterbewaking_flow" else None),
    )
    await _step(hass, freezer, 5, flow=8.12645149230957)
    assert changed == []


async def test_routine_changes_are_saved_in_batches(
    recorder_mock, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    from unittest.mock import patch

    entry = await _setup(hass)
    monitor = entry.runtime_data
    with patch.object(monitor._store, "async_save") as direct, patch.object(
        monitor._store, "async_delay_save"
    ) as delayed:
        monitor._schedule_save()
        monitor.mark_dirty()
    assert direct.call_count == 0
    assert delayed.call_count == 2


def test_long_lists_are_not_recorded() -> None:
    assert {"history", "recent", "values", "by_type"} <= WaterSensor._unrecorded_attributes
