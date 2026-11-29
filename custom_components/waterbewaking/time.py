"""Time settings for Waterbewaking."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import WaterMonitorConfigEntry
from .setting_entity import WaterSettingEntity
from .settings import SETTINGS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    async_add_entities(WaterTime(monitor, s, "time") for s in SETTINGS if s.kind == "time")


class WaterTime(WaterSettingEntity, TimeEntity):
    @property
    def native_value(self) -> time | None:
        return dt_util.parse_time(str(self.value)) if self.value else None

    async def async_set_value(self, value: time) -> None:
        await self.async_set(value.strftime("%H:%M:%S"))
