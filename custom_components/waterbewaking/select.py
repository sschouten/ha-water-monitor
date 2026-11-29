"""Select settings for Waterbewaking."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMonitorConfigEntry
from .const import NO_ENTITY
from .setting_entity import WaterSettingEntity
from .settings import APPLIANCE_SELECTS, SETTINGS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    async_add_entities(
        (ApplianceSelect if s.key in APPLIANCE_SELECTS else WaterSelect)(monitor, s, "select")
        for s in SETTINGS
        if s.kind == "select"
    )


class WaterSelect(WaterSettingEntity, SelectEntity):
    @property
    def options(self) -> list[str]:
        return list(self.setting.options)

    @property
    def current_option(self) -> str | None:
        value = self.value
        return value if value in self.options else None

    async def async_select_option(self, option: str) -> None:
        await self.async_set(option)


class ApplianceSelect(WaterSelect):
    """Pick the power sensor (smart plug) of an appliance from all power sensors."""

    @property
    def options(self) -> list[str]:
        power = sorted(
            state.entity_id
            for state in self.hass.states.async_all("sensor")
            if state.attributes.get("device_class") == SensorDeviceClass.POWER
        )
        current = self.value
        if current and current != NO_ENTITY and current not in power:
            power.append(current)
        return [NO_ENTITY, *power]
