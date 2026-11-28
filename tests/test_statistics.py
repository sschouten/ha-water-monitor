from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.water_monitor.const import DOMAIN

METER = "sensor.watermeter_stand"
ATTRS = {"unit_of_measurement": "m³", "device_class": "water", "state_class": "total_increasing"}


async def test_real_statistics(recorder_mock, hass: HomeAssistant) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    today = dt_util.start_of_local_day()
    rows = []
    total = 0.0
    start = today - timedelta(days=10)
    hour = start
    while hour < today:
        total += 0.4 / 24 if hour.date() != (today - timedelta(days=1)).date() else 0.6 / 24
        rows.append({"start": dt_util.as_utc(hour), "state": 100 + total, "sum": total})
        hour += timedelta(hours=1)
    async_import_statistics(
        hass,
        {
            "has_mean": False,
            "mean_type": StatisticMeanType.NONE,
            "has_sum": True,
            "name": None,
            "source": "recorder",
            "statistic_id": METER,
            "unit_of_measurement": "m³",
            "unit_class": "volume",
        },
        rows,
    )
    await async_wait_recording_done(hass)

    hass.states.async_set(METER, f"{100 + total:.3f}", ATTRS)
    entry = MockConfigEntry(domain=DOMAIN, data={"name": "W", "meter_entity": METER}, unique_id=METER)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert float(hass.states.get("sensor.water_monitor_usage_yesterday").state) == pytest.approx(0.6, abs=0.001)
    assert float(hass.states.get("sensor.water_monitor_average").state) == pytest.approx(0.4, abs=0.001)
    assert float(hass.states.get("sensor.water_monitor_threshold").state) == pytest.approx(0.5, abs=0.001)
    # Month usage derived from statistics on first start (> 0 unless today is the 1st)
    assert hass.states.get("sensor.water_monitor_usage_year").state not in ("unknown", "unavailable")
