"""Sensors for Water Monitor."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMonitorConfigEntry
from .entity import WaterMonitorEntity
from .monitor import WaterMonitor


@dataclass(frozen=True, kw_only=True)
class WaterSensorDescription(SensorEntityDescription):
    value_fn: Callable[[WaterMonitor], Any]
    attrs_fn: Callable[[WaterMonitor], dict[str, Any]] | None = None


def _usage(period: str, key: str) -> WaterSensorDescription:
    return WaterSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
        value_fn=lambda m: m.usage(period),
    )


def _volume(key: str, fn: Callable[[WaterMonitor], Any], attrs=None, icon=None) -> WaterSensorDescription:
    return WaterSensorDescription(
        key=key,
        translation_key=key,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
        value_fn=fn,
        attrs_fn=attrs,
    )


SENSORS: tuple[WaterSensorDescription, ...] = (
    _usage("day", "usage_today"),
    _usage("week", "usage_week"),
    _usage("month", "usage_month"),
    _usage("year", "usage_year"),
    _volume(
        "usage_yesterday",
        lambda m: m.yesterday,
        attrs=lambda m: {"history": m.history[-31:]},
    ),
    _volume(
        "average",
        lambda m: m.average,
        attrs=lambda m: {"reference_days": m.reference_days, "values": m.reference},
    ),
    _volume(
        "threshold",
        lambda m: m.threshold,
        attrs=lambda m: {"percentage": m.alarm_percentage},
    ),
    WaterSensorDescription(
        key="days_above_threshold",
        translation_key="days_above_threshold",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        value_fn=lambda m: m.streak,
        attrs_fn=lambda m: {"alarm_days": m.alarm_days, "notified": m.streak_notified},
    ),
    WaterSensorDescription(
        key="continuous_flow",
        translation_key="continuous_flow",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda m: round(m.continuous_flow().total_seconds() / 60, 1),
        attrs_fn=lambda m: {"leak_after_minutes": m.leak_duration.total_seconds() / 60},
    ),
    WaterSensorDescription(
        key="last_flow",
        translation_key="last_flow",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda m: m.last_flow,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    async_add_entities(WaterSensor(monitor, d) for d in SENSORS)


class WaterSensor(WaterMonitorEntity, SensorEntity):
    entity_description: WaterSensorDescription

    def __init__(self, monitor: WaterMonitor, description: WaterSensorDescription) -> None:
        super().__init__(monitor, description, "sensor")

    @property
    def native_value(self) -> float | int | datetime | None:
        return self.entity_description.value_fn(self.monitor)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.monitor)
