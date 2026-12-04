"""Base entity for Waterbewaking."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from .const import DOMAIN
from .monitor import WaterMonitor


class WaterMonitorEntity(Entity):
    """Common base: one service device per config entry, pushed updates."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    # Which monitor updates this entity follows: live values, settings only, or none
    _listen: str | None = "live"

    def __init__(self, monitor: WaterMonitor, description: EntityDescription, platform: str) -> None:
        self.monitor = monitor
        self.entity_description = description
        entry = monitor.entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Waterbewaking",
            model="Waterverbruik en lekbewaking",
            entry_type=DeviceEntryType.SERVICE,
        )
        # Predictable entity ids, independent of UI language
        self.entity_id = f"{platform}.waterbewaking_{description.key}"

    async def async_added_to_hass(self) -> None:
        self._refresh()
        if self._listen is not None:
            self.async_on_remove(
                self.monitor.async_add_listener(
                    self._handle_update, settings=self._listen == "settings"
                )
            )

    def _refresh(self) -> bool:
        """Recalculate the cached state; return False when nothing changed."""
        return True

    @callback
    def _handle_update(self) -> None:
        # The monitor reports every 15-60 s; only touch the state machine on a change
        if self._refresh():
            self.async_write_ha_state()
