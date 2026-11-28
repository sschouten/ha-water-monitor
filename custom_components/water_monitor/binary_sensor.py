"""Binary sensors for Water Monitor."""

from __future__ import annotations

from collections.abc import Callable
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

    @property
    def is_on(self) -> bool:
        return self.entity_description.value_fn(self.monitor)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.monitor)
