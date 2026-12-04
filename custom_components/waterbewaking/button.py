"""Buttons for Waterbewaking."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMonitorConfigEntry
from .entity import WaterMonitorEntity
from .monitor import WaterMonitor


@dataclass(frozen=True, kw_only=True)
class WaterButtonDescription(ButtonEntityDescription):
    press_fn: Callable[[WaterMonitor], Awaitable[None]]


BUTTONS: tuple[WaterButtonDescription, ...] = (
    WaterButtonDescription(
        key="test_notification",
        translation_key="test_notification",
        entity_category=EntityCategory.DIAGNOSTIC,
        press_fn=lambda m: m.async_send_test(),
    ),
    WaterButtonDescription(
        key="reset_alarm",
        translation_key="reset_alarm",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda m: m.async_reset_streak(),
    ),
    WaterButtonDescription(
        key="refresh_statistics",
        translation_key="refresh_statistics",
        entity_category=EntityCategory.DIAGNOSTIC,
        press_fn=lambda m: m.async_daily_check(evaluate=False),
    ),
    WaterButtonDescription(
        key="send_report",
        translation_key="send_report",
        press_fn=lambda m: m.async_send_report(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    async_add_entities(WaterButton(monitor, d) for d in BUTTONS)


class WaterButton(WaterMonitorEntity, ButtonEntity):
    entity_description: WaterButtonDescription
    _listen = None  # a button has no state that follows the monitor

    def __init__(self, monitor: WaterMonitor, description: WaterButtonDescription) -> None:
        super().__init__(monitor, description, "button")

    async def async_press(self) -> None:
        await self.entity_description.press_fn(self.monitor)
