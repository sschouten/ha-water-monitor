"""Waterbewaking: water usage and leak detection for any water meter sensor."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .monitor import WaterMonitor

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.TIME,
    Platform.SELECT,
]

type WaterMonitorConfigEntry = ConfigEntry[WaterMonitor]


async def async_setup_entry(hass: HomeAssistant, entry: WaterMonitorConfigEntry) -> bool:
    """Set up Waterbewaking from a config entry."""
    monitor = WaterMonitor(hass, entry)
    await monitor.async_start()
    entry.runtime_data = monitor
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WaterMonitorConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded


async def _async_update_listener(hass: HomeAssistant, entry: WaterMonitorConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
