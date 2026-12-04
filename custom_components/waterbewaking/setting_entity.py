"""Base class for the setting (configuration) entities."""

from __future__ import annotations

from homeassistant.const import EntityCategory
from homeassistant.helpers.entity import EntityDescription

from .entity import WaterMonitorEntity
from .monitor import WaterMonitor
from .settings import CURRENCY, Setting


class WaterSettingEntity(WaterMonitorEntity):
    """A setting stored by the integration and editable from a dashboard."""

    _attr_entity_category = EntityCategory.CONFIG
    _listen = "settings"

    def __init__(self, monitor: WaterMonitor, setting: Setting, platform: str) -> None:
        super().__init__(
            monitor,
            EntityDescription(key=setting.key, translation_key=setting.key, icon=setting.icon),
            platform,
        )
        self.setting = setting
        # Advanced settings stay usable on dashboards but are hidden on the device page
        self._attr_entity_registry_visible_default = not setting.advanced

    def _unit(self) -> str | None:
        unit = self.setting.unit
        if unit and CURRENCY in unit:
            currency = self.monitor.currency
            unit = unit.replace(CURRENCY, "€" if currency == "EUR" else currency)
        return unit

    @property
    def value(self):
        return self.monitor.opt(self.setting.key)

    async def async_set(self, value) -> None:
        await self.monitor.async_set_setting(self.setting.key, value)
