"""Config flow for Water Monitor."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_ALARM_DAYS,
    CONF_ALARM_PERCENTAGE,
    CONF_CHECK_TIME,
    CONF_FLOW_WINDOW,
    CONF_LEAK_DURATION,
    CONF_METER_ENTITY,
    CONF_NIGHT_END,
    CONF_NIGHT_START,
    CONF_NOTIFY_ABNORMAL,
    CONF_NOTIFY_ACTION,
    CONF_NOTIFY_NIGHT_LEAK,
    CONF_NOTIFY_TARGET,
    CONF_REFERENCE_DAYS,
    DEFAULT_ALARM_DAYS,
    DEFAULT_ALARM_PERCENTAGE,
    DEFAULT_CHECK_TIME,
    DEFAULT_FLOW_WINDOW,
    DEFAULT_LEAK_DURATION,
    DEFAULT_NAME,
    DEFAULT_NIGHT_END,
    DEFAULT_NIGHT_START,
    DEFAULT_REFERENCE_DAYS,
    DOMAIN,
)


def _notify_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Optional(
            CONF_NOTIFY_ACTION,
            description={"suggested_value": defaults.get(CONF_NOTIFY_ACTION, "")},
        ): selector.TextSelector(),
        vol.Optional(
            CONF_NOTIFY_TARGET,
            description={"suggested_value": defaults.get(CONF_NOTIFY_TARGET, "")},
        ): selector.TextSelector(),
    }


def _minutes(min_value: int, max_value: int) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=min_value,
            max=max_value,
            step=1,
            unit_of_measurement="min",
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _options_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            **_notify_schema(defaults),
            vol.Required(
                CONF_NOTIFY_ABNORMAL, default=defaults.get(CONF_NOTIFY_ABNORMAL, True)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_NOTIFY_NIGHT_LEAK, default=defaults.get(CONF_NOTIFY_NIGHT_LEAK, True)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_ALARM_PERCENTAGE,
                default=defaults.get(CONF_ALARM_PERCENTAGE, DEFAULT_ALARM_PERCENTAGE),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=500, step=1, unit_of_measurement="%",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_ALARM_DAYS, default=defaults.get(CONF_ALARM_DAYS, DEFAULT_ALARM_DAYS)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=30, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_REFERENCE_DAYS,
                default=defaults.get(CONF_REFERENCE_DAYS, DEFAULT_REFERENCE_DAYS),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=3, max=30, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_CHECK_TIME, default=defaults.get(CONF_CHECK_TIME, DEFAULT_CHECK_TIME)
            ): selector.TimeSelector(),
            vol.Required(
                CONF_NIGHT_START, default=defaults.get(CONF_NIGHT_START, DEFAULT_NIGHT_START)
            ): selector.TimeSelector(),
            vol.Required(
                CONF_NIGHT_END, default=defaults.get(CONF_NIGHT_END, DEFAULT_NIGHT_END)
            ): selector.TimeSelector(),
            vol.Required(
                CONF_FLOW_WINDOW, default=defaults.get(CONF_FLOW_WINDOW, DEFAULT_FLOW_WINDOW)
            ): _minutes(1, 120),
            vol.Required(
                CONF_LEAK_DURATION,
                default=defaults.get(CONF_LEAK_DURATION, DEFAULT_LEAK_DURATION),
            ): _minutes(5, 720),
        }
    )


class WaterMonitorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Water Monitor."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_METER_ENTITY])
            self._abort_if_unique_id_configured()
            action = (user_input.get(CONF_NOTIFY_ACTION) or "").strip()
            if action and "." not in action:
                errors[CONF_NOTIFY_ACTION] = "invalid_action"
            else:
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME) or DEFAULT_NAME, data=user_input
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector(),
                vol.Required(CONF_METER_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class=SensorDeviceClass.WATER
                    )
                ),
                **_notify_schema(user_input or {}),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WaterMonitorOptionsFlow()


class WaterMonitorOptionsFlow(OptionsFlow):
    """Options for Water Monitor."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            action = (user_input.get(CONF_NOTIFY_ACTION) or "").strip()
            if action and "." not in action:
                errors[CONF_NOTIFY_ACTION] = "invalid_action"
            else:
                user_input.setdefault(CONF_NOTIFY_ACTION, "")
                user_input.setdefault(CONF_NOTIFY_TARGET, "")
                return self.async_create_entry(data=user_input)

        defaults = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        return self.async_show_form(
            step_id="init", data_schema=_options_schema(defaults), errors=errors
        )
