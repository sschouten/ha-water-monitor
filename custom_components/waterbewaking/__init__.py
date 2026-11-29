"""Waterbewaking: water usage and leak detection for any water meter sensor."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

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
    _async_clean_registry(hass, entry, monitor)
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


# Entities that no longer exist (removed settings)
REMOVED = (("select", "price_mode"), ("select", "gas_price_mode"))
# Detail sensors that are off by default since 1.5; switched off once on upgrade
DISABLED_SINCE_15 = ("last_session_duration", "last_session_flow", "last_session_hot_water")


def _async_clean_registry(hass: HomeAssistant, entry: WaterMonitorConfigEntry, monitor: WaterMonitor) -> None:
    registry = er.async_get(hass)
    for domain, key in REMOVED:
        if entity_id := registry.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}"):
            registry.async_remove(entity_id)
    if monitor.settings.get("_disabled_extras"):
        return
    for key in DISABLED_SINCE_15:
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
        entry_reg = registry.async_get(entity_id) if entity_id else None
        if entry_reg is not None and entry_reg.disabled_by is None:
            registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    monitor.settings["_disabled_extras"] = True
    monitor.mark_dirty()
