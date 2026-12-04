"""Switches for Waterbewaking."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMonitorConfigEntry
from .entity import WaterMonitorEntity
from .setting_entity import WaterSettingEntity
from .settings import SETTINGS

VACATION = SwitchEntityDescription(
    key="vacation",
    translation_key="vacation",
    entity_category=EntityCategory.CONFIG,
)

LEAK_TEST = SwitchEntityDescription(
    key="leak_test",
    translation_key="leak_test",
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        [
            LeakTestSwitch(entry.runtime_data, LEAK_TEST, "switch"),
            VacationSwitch(entry.runtime_data, VACATION, "switch"),
            *(SettingSwitch(entry.runtime_data, s, "switch") for s in SETTINGS if s.kind == "switch"),
        ]
    )


class LeakTestSwitch(WaterMonitorEntity, SwitchEntity):
    """Simulates a leak for a few minutes to test notifications and dashboards."""

    def _refresh(self) -> bool:
        value = self.monitor.test_active
        changed = value != self._attr_is_on
        self._attr_is_on = value
        return changed

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.monitor.async_start_leak_test()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.monitor.async_stop_leak_test()


class VacationSwitch(WaterMonitorEntity, SwitchEntity):
    """Vacation mode: treat the house as empty and send a daily all-clear."""

    def _refresh(self) -> bool:
        value = self.monitor.vacation
        changed = value != self._attr_is_on
        self._attr_is_on = value
        return changed

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.monitor.async_set_vacation(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.monitor.async_set_vacation(False)


class SettingSwitch(WaterSettingEntity, SwitchEntity):
    """An on/off setting (notifications, valve actions, report parts)."""

    @property
    def is_on(self) -> bool:
        return bool(self.value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.async_set(False)
