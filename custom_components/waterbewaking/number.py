"""Number settings for Waterbewaking."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMonitorConfigEntry
from .setting_entity import WaterSettingEntity
from .settings import SETTINGS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    async_add_entities(
        WaterNumber(monitor, s, "number") for s in SETTINGS if s.kind == "number"
    )


class WaterNumber(WaterSettingEntity, NumberEntity):
    _attr_mode = NumberMode.BOX

    def __init__(self, monitor, setting, platform) -> None:
        super().__init__(monitor, setting, platform)
        self._attr_native_min_value = setting.min
        self._attr_native_max_value = setting.max
        self._attr_native_step = setting.step
        self._attr_native_unit_of_measurement = self._unit()

    @property
    def native_value(self) -> float | None:
        try:
            return float(self.value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        await self.async_set(value)
