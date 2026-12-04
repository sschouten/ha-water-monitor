"""Binary sensors for Waterbewaking."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMonitorConfigEntry
from .entity import WaterMonitorEntity
from .monitor import WaterMonitor


@dataclass(frozen=True, kw_only=True)
class WaterBinaryDescription(BinarySensorEntityDescription):
    value_fn: Callable[[WaterMonitor], bool]
    attrs_fn: Callable[[WaterMonitor], dict[str, Any]] | None = None


BINARY_SENSORS: tuple[WaterBinaryDescription, ...] = (
    WaterBinaryDescription(
        key="water_running",
        translation_key="water_running",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda m: m.flow_recent(),
        attrs_fn=lambda m: {"window_minutes": m.flow_window.total_seconds() / 60},
    ),
    WaterBinaryDescription(
        key="leak",
        translation_key="leak",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda m: m.leak(),
        attrs_fn=lambda m: {
            "leak_after_minutes": m.leak_duration.total_seconds() / 60,
            "night": m.in_night(),
            "night_notified": m.night_notified,
            "test": m.test_active,
            "away_leak": m.away_leak(),
            "valve_closed": m.valve_closed,
            "valve_closed_by": m.valve_closed_by,
        },
    ),
    WaterBinaryDescription(
        key="abnormal_usage",
        translation_key="abnormal_usage",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda m: m.abnormal,
        attrs_fn=lambda m: {"days_above_threshold": m.streak, "alarm_days": m.alarm_days},
    ),
    WaterBinaryDescription(
        key="toilet_leak",
        translation_key="toilet_leak",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda m: m.toilet_leak,
        attrs_fn=lambda m: {
            "since": m.toilet_since.isoformat() if m.toilet_since else None,
            "events": m.toilet_events,
        },
    ),
    WaterBinaryDescription(
        key="meter_ok",
        translation_key="meter_ok",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value_fn=lambda m: m.health_ok,
        attrs_fn=lambda m: {
            "meter_entity": m.meter_entity,
            "unavailable_since": m.meter_bad_since.isoformat() if m.meter_bad_since else None,
        },
    ),
    WaterBinaryDescription(
        key="away",
        translation_key="away",
        value_fn=lambda m: m.is_away,
        attrs_fn=lambda m: {
            "presence_entity": m.presence_entity,
            "vacation": m.vacation,
            "since": m.away_since.isoformat() if m.away_since else None,
            "leak_after_minutes": m.away_leak_duration.total_seconds() / 60,
        },
    ),
    WaterBinaryDescription(
        key="excluded_usage",
        translation_key="excluded_usage",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda m: m.excluded_active(),
        attrs_fn=lambda m: {"entities": m.exclude_entities, "active": m.excluded_entities_active()},
    ),
    WaterBinaryDescription(
        key="frost",
        translation_key="frost",
        device_class=BinarySensorDeviceClass.COLD,
        value_fn=lambda m: m.frost_active,
        attrs_fn=lambda m: {"outdoor_temperature": m.outdoor_temp},
    ),
    WaterBinaryDescription(
        key="night_window",
        translation_key="night_window",
        value_fn=lambda m: m.in_night(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    async_add_entities(WaterBinarySensor(monitor, d) for d in BINARY_SENSORS)


class WaterBinarySensor(WaterMonitorEntity, BinarySensorEntity):
    entity_description: WaterBinaryDescription

    def __init__(self, monitor: WaterMonitor, description: WaterBinaryDescription) -> None:
        super().__init__(monitor, description, "binary_sensor")
        self._snapshot: tuple[Any, Any] | None = None

    def _refresh(self) -> bool:
        description = self.entity_description
        value = description.value_fn(self.monitor)
        attrs = description.attrs_fn(self.monitor) if description.attrs_fn else None
        if (value, attrs) == self._snapshot:
            return False
        self._snapshot = (value, deepcopy(attrs))
        self._attr_is_on = value
        self._attr_extra_state_attributes = attrs
        return True
