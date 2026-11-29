"""v1.4: water costs and shower costs."""

import pytest
from freezegun.api import FrozenDateTimeFactory

from homeassistant.core import HomeAssistant

from .test_features import _setup, _step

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
    await _setup(hass, options={"price_mode": "sensor", "water_price_entity": WATER_PRICE})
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
    entry = await _setup(hass, options={"price_mode": "sensor", "water_price_entity": WATER_PRICE})
    await _step(hass, freezer, 60, meter=100.100)
    hass.states.async_set(WATER_PRICE, "3.0", {"unit_of_measurement": "€/m³"})
    await _step(hass, freezer, 60)
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.10)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    # Still 0.10, not re-priced at 3.0
    assert float(_state(hass, "cost_today").state) == pytest.approx(0.10)
