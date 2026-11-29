"""Config flow for Waterbewaking."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.binary_sensor import DOMAIN as BINARY_SENSOR_DOMAIN
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .const import (
    CONF_EXCLUDE_ENTITIES,
    CONF_FLOW_ENTITY,
    CONF_GAS_METER_ENTITY,
    CONF_GAS_PRICE_ENTITY,
    CONF_HOT_WATER_ENTITY,
    CONF_METER_ENTITY,
    CONF_NOTIFY_ACTION,
    CONF_NOTIFY_TARGET,
    CONF_OUTDOOR_TAP_ENTITY,
    CONF_OUTDOOR_TEMP_ENTITY,
    CONF_PRESENCE_ENTITY,
    CONF_VALVE_ENTITY,
    CONF_WATER_PRICE_ENTITY,
    DEFAULT_NAME,
    DEFAULTS,
    DOMAIN,
)

OPTIONAL_ENTITIES = (
    CONF_FLOW_ENTITY,
    CONF_HOT_WATER_ENTITY,
    CONF_VALVE_ENTITY,
    CONF_PRESENCE_ENTITY,
    CONF_OUTDOOR_TEMP_ENTITY,
    CONF_OUTDOOR_TAP_ENTITY,
    CONF_WATER_PRICE_ENTITY,
    CONF_GAS_METER_ENTITY,
    CONF_GAS_PRICE_ENTITY,
)
TEXT_KEYS = (CONF_NOTIFY_ACTION, CONF_NOTIFY_TARGET)


def _optional_entity(key: str, defaults: dict[str, Any], config: selector.EntitySelectorConfig):
    return vol.Optional(key, description={"suggested_value": defaults.get(key) or None}), \
        selector.EntitySelector(config)


def _text(key: str, defaults: dict[str, Any]):
    return vol.Optional(key, description={"suggested_value": defaults.get(key) or None}), \
        selector.TextSelector()


def _entities(d: dict[str, Any], *items: tuple[str, selector.EntitySelectorConfig]) -> dict:
    schema = {}
    for key, config in items:
        k, sel = _optional_entity(key, d, config)
        schema[k] = sel
    return schema


def _sources(defaults: dict[str, Any]) -> dict:
    return _entities(
        defaults,
        (CONF_FLOW_ENTITY,
         selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.VOLUME_FLOW_RATE)),
        (CONF_HOT_WATER_ENTITY, selector.EntitySelectorConfig(domain=BINARY_SENSOR_DOMAIN)),
    )


def _notify(defaults: dict[str, Any]) -> dict:
    action_key, action_sel = _text(CONF_NOTIFY_ACTION, defaults)
    target_key, target_sel = _text(CONF_NOTIFY_TARGET, defaults)
    return {action_key: action_sel, target_key: target_sel}


def _options_schema(d: dict[str, Any]) -> vol.Schema:
    """Only sources live here; all numbers, times and switches are setting entities."""
    price = selector.EntitySelectorConfig(domain=["sensor", "input_number"])
    return vol.Schema(
        {
            vol.Required("bronnen"): section(
                vol.Schema(
                    {
                        **_sources(d),
                        **_entities(
                            d,
                            (CONF_GAS_METER_ENTITY,
                             selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.GAS)),
                        ),
                    }
                ),
                {"collapsed": False},
            ),
            vol.Required("meldingen"): section(vol.Schema(_notify(d)), {"collapsed": False}),
            vol.Required("afwezigheid"): section(
                vol.Schema(
                    _entities(
                        d,
                        (CONF_PRESENCE_ENTITY, selector.EntitySelectorConfig(
                            domain=["person", "group", "zone", "binary_sensor", "input_boolean", "device_tracker"])),
                    )
                ),
                {"collapsed": True},
            ),
            vol.Required("uitsluiten"): section(
                vol.Schema(
                    {
                        vol.Optional(
                            CONF_EXCLUDE_ENTITIES,
                            description={"suggested_value": d.get(CONF_EXCLUDE_ENTITIES) or []},
                        ): selector.EntitySelector(selector.EntitySelectorConfig(multiple=True)),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("vorst"): section(
                vol.Schema(
                    _entities(
                        d,
                        (CONF_OUTDOOR_TEMP_ENTITY,
                         selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.TEMPERATURE)),
                        (CONF_OUTDOOR_TAP_ENTITY, selector.EntitySelectorConfig(
                            domain=["valve", "switch", "binary_sensor", "input_boolean", "sensor"])),
                    )
                ),
                {"collapsed": True},
            ),
            vol.Required("prijzen"): section(
                vol.Schema(
                    _entities(d, (CONF_WATER_PRICE_ENTITY, price), (CONF_GAS_PRICE_ENTITY, price))
                ),
                {"collapsed": True},
            ),
            vol.Required("hoofdkraan"): section(
                vol.Schema(
                    _entities(
                        d,
                        (CONF_VALVE_ENTITY,
                         selector.EntitySelectorConfig(domain=["valve", "switch", "input_boolean"])),
                    )
                ),
                {"collapsed": True},
            ),
        }
    )


def _flatten(user_input: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in user_input.items():
        if isinstance(value, dict):
            flat.update(value)
        else:
            flat[key] = value
    for key in (*OPTIONAL_ENTITIES, *TEXT_KEYS):
        flat.setdefault(key, "")
    flat.setdefault(CONF_EXCLUDE_ENTITIES, [])
    return flat


def _valid_action(flat: dict[str, Any]) -> bool:
    action = (flat.get(CONF_NOTIFY_ACTION) or "").strip()
    return not action or "." in action


class WaterMonitorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Waterbewaking."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_METER_ENTITY])
            self._abort_if_unique_id_configured()
            flat = _flatten(user_input)
            if not _valid_action(flat):
                errors[CONF_NOTIFY_ACTION] = "invalid_action"
            else:
                return self.async_create_entry(
                    title=flat.get(CONF_NAME) or DEFAULT_NAME, data=flat
                )

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector(),
                vol.Required(CONF_METER_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.WATER)
                ),
                **_sources(defaults),
                **_notify(defaults),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WaterMonitorOptionsFlow()


class WaterMonitorOptionsFlow(OptionsFlow):
    """Options for Waterbewaking."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            flat = _flatten(user_input)
            if not _valid_action(flat):
                errors["base"] = "invalid_action"
            else:
                return self.async_create_entry(data=flat)

        defaults = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            defaults.update(_flatten(user_input))
        return self.async_show_form(
            step_id="init", data_schema=_options_schema(defaults), errors=errors
        )
