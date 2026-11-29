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
    CONF_BOILER_EFFICIENCY,
    CONF_COLD_TEMP,
    CONF_GAS_METER_DELAY,
    CONF_GAS_METER_ENTITY,
    CONF_GAS_MODE,
    CONF_GAS_PRICE,
    CONF_GAS_PRICE_ENTITY,
    CONF_GAS_PRICE_MODE,
    CONF_PRICE_MODE,
    CONF_SHOWER_MIN_DURATION,
    CONF_SHOWER_MIN_HOT,
    CONF_SHOWER_MIN_VOLUME,
    CONF_SHOWER_TEMP,
    CONF_WATER_FIXED_YEARLY,
    CONF_WATER_PRICE,
    CONF_WATER_PRICE_ENTITY,
    GAS_CALCULATED,
    GAS_METER,
    PRICE_FIXED,
    PRICE_SENSOR,
    CONF_AWAY_LEAK_DURATION,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXCLUDE_GRACE,
    CONF_FROST_TEMP,
    CONF_NOTIFY_AWAY,
    CONF_NOTIFY_FROST,
    CONF_OUTDOOR_TAP_ENTITY,
    CONF_OUTDOOR_TEMP_ENTITY,
    CONF_PRESENCE_ENTITY,
    CONF_THRESHOLD_MODE,
    CONF_VACATION_REPORT,
    CONF_VALVE_ON_AWAY,
    CONF_WEEKDAY_WEEKS,
    MODE_ROLLING,
    MODE_WEEKDAY,
    CONF_ALARM_DAYS,
    CONF_ALARM_PERCENTAGE,
    CONF_CHECK_TIME,
    CONF_FLOW_ENTITY,
    CONF_FLOW_WINDOW,
    CONF_GAP_TOLERANCE,
    CONF_HEALTH_GRACE,
    CONF_HOT_WATER_ENTITY,
    CONF_LEAK_DURATION,
    CONF_METER_ENTITY,
    CONF_MIN_SESSION_VOLUME,
    CONF_NIGHT_END,
    CONF_NIGHT_START,
    CONF_NOTIFY_ABNORMAL,
    CONF_NOTIFY_ACTION,
    CONF_NOTIFY_HEALTH,
    CONF_NOTIFY_NIGHT_LEAK,
    CONF_NOTIFY_TARGET,
    CONF_NOTIFY_TOILET,
    CONF_REFERENCE_DAYS,
    CONF_TOILET_CLEAR,
    CONF_TOILET_ENABLED,
    CONF_TOILET_MAX_VOLUME,
    CONF_TOILET_MIN_VOLUME,
    CONF_TOILET_ONLY_NIGHT,
    CONF_TOILET_REPEAT,
    CONF_TOILET_TOLERANCE,
    CONF_TOILET_WINDOW,
    CONF_VALVE_ENTITY,
    CONF_VALVE_ON_LEAK,
    CONF_VALVE_ON_TOILET,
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


def _box(min_value: float, max_value: float, step: float | str = 1, unit: str | None = None):
    config = selector.NumberSelectorConfig(
        min=min_value, max=max_value, step=step, mode=selector.NumberSelectorMode.BOX
    )
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _optional_entity(key: str, defaults: dict[str, Any], config: selector.EntitySelectorConfig):
    return vol.Optional(key, description={"suggested_value": defaults.get(key) or None}), \
        selector.EntitySelector(config)


def _text(key: str, defaults: dict[str, Any]):
    return vol.Optional(key, description={"suggested_value": defaults.get(key) or None}), \
        selector.TextSelector()


def _req(key: str, defaults: dict[str, Any]) -> vol.Required:
    return vol.Required(key, default=defaults.get(key, DEFAULTS.get(key)))


def _sources(defaults: dict[str, Any]) -> dict:
    flow_key, flow_sel = _optional_entity(
        CONF_FLOW_ENTITY, defaults,
        selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.VOLUME_FLOW_RATE),
    )
    hot_key, hot_sel = _optional_entity(
        CONF_HOT_WATER_ENTITY, defaults,
        selector.EntitySelectorConfig(domain=BINARY_SENSOR_DOMAIN),
    )
    return {flow_key: flow_sel, hot_key: hot_sel}


def _notify(defaults: dict[str, Any]) -> dict:
    action_key, action_sel = _text(CONF_NOTIFY_ACTION, defaults)
    target_key, target_sel = _text(CONF_NOTIFY_TARGET, defaults)
    return {action_key: action_sel, target_key: target_sel}


def _select(options: list[str], translation_key: str) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            translation_key=translation_key,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _costs(d: dict[str, Any]) -> dict:
    price_key, price_sel = _optional_entity(
        CONF_WATER_PRICE_ENTITY, d, selector.EntitySelectorConfig(domain=["sensor", "input_number"])
    )
    return {
        _req(CONF_PRICE_MODE, d): _select([PRICE_FIXED, PRICE_SENSOR], "price_mode"),
        _req(CONF_WATER_PRICE, d): _box(0, 50, "any", "€/m³"),
        price_key: price_sel,
        _req(CONF_WATER_FIXED_YEARLY, d): _box(0, 5000, 0.01, "€"),
    }


def _shower(d: dict[str, Any]) -> dict:
    gas_key, gas_sel = _optional_entity(
        CONF_GAS_METER_ENTITY, d,
        selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.GAS),
    )
    gas_price_key, gas_price_sel = _optional_entity(
        CONF_GAS_PRICE_ENTITY, d, selector.EntitySelectorConfig(domain=["sensor", "input_number"])
    )
    return {
        _req(CONF_SHOWER_MIN_VOLUME, d): _box(0, 500, 1, "L"),
        _req(CONF_SHOWER_MIN_DURATION, d): _box(0, 60, 0.5, "min"),
        _req(CONF_SHOWER_MIN_HOT, d): _box(0, 100, 1, "%"),
        _req(CONF_GAS_MODE, d): _select([GAS_CALCULATED, GAS_METER], "gas_mode"),
        _req(CONF_COLD_TEMP, d): _box(0, 30, 0.5, "°C"),
        _req(CONF_SHOWER_TEMP, d): _box(20, 60, 0.5, "°C"),
        _req(CONF_BOILER_EFFICIENCY, d): _box(50, 110, 1, "%"),
        gas_key: gas_sel,
        _req(CONF_GAS_METER_DELAY, d): _box(0, 60, 1, "min"),
        _req(CONF_GAS_PRICE_MODE, d): _select([PRICE_FIXED, PRICE_SENSOR], "price_mode"),
        _req(CONF_GAS_PRICE, d): _box(0, 50, "any", "€/m³"),
        gas_price_key: gas_price_sel,
    }


def _options_schema(d: dict[str, Any]) -> vol.Schema:
    presence_key, presence_sel = _optional_entity(
        CONF_PRESENCE_ENTITY, d,
        selector.EntitySelectorConfig(
            domain=["person", "group", "zone", "binary_sensor", "input_boolean", "device_tracker"]
        ),
    )
    temp_key, temp_sel = _optional_entity(
        CONF_OUTDOOR_TEMP_ENTITY, d,
        selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.TEMPERATURE),
    )
    tap_key, tap_sel = _optional_entity(
        CONF_OUTDOOR_TAP_ENTITY, d,
        selector.EntitySelectorConfig(domain=["valve", "switch", "binary_sensor", "input_boolean", "sensor"]),
    )
    valve_key, valve_sel = _optional_entity(
        CONF_VALVE_ENTITY, d,
        selector.EntitySelectorConfig(domain=["valve", "switch", "input_boolean"]),
    )
    return vol.Schema(
        {
            vol.Required("bronnen"): section(vol.Schema(_sources(d)), {"collapsed": True}),
            vol.Required("meldingen"): section(
                vol.Schema(
                    {
                        **_notify(d),
                        _req(CONF_NOTIFY_NIGHT_LEAK, d): selector.BooleanSelector(),
                        _req(CONF_NOTIFY_ABNORMAL, d): selector.BooleanSelector(),
                        _req(CONF_NOTIFY_TOILET, d): selector.BooleanSelector(),
                        _req(CONF_NOTIFY_HEALTH, d): selector.BooleanSelector(),
                    }
                ),
                {"collapsed": False},
            ),
            vol.Required("verbruik"): section(
                vol.Schema(
                    {
                        _req(CONF_ALARM_PERCENTAGE, d): _box(0, 500, 1, "%"),
                        _req(CONF_ALARM_DAYS, d): _box(1, 30),
                        _req(CONF_THRESHOLD_MODE, d): selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[MODE_ROLLING, MODE_WEEKDAY],
                                translation_key="threshold_mode",
                                mode=selector.SelectSelectorMode.DROPDOWN,
                            )
                        ),
                        _req(CONF_REFERENCE_DAYS, d): _box(3, 30),
                        _req(CONF_WEEKDAY_WEEKS, d): _box(2, 12),
                        _req(CONF_CHECK_TIME, d): selector.TimeSelector(),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("afwezigheid"): section(
                vol.Schema(
                    {
                        presence_key: presence_sel,
                        _req(CONF_AWAY_LEAK_DURATION, d): _box(1, 240, 1, "min"),
                        _req(CONF_NOTIFY_AWAY, d): selector.BooleanSelector(),
                        _req(CONF_VALVE_ON_AWAY, d): selector.BooleanSelector(),
                        _req(CONF_VACATION_REPORT, d): selector.BooleanSelector(),
                    }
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
                        _req(CONF_EXCLUDE_GRACE, d): _box(0, 120, 1, "min"),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("vorst"): section(
                vol.Schema(
                    {
                        temp_key: temp_sel,
                        _req(CONF_FROST_TEMP, d): _box(-20, 10, 0.5, "°C"),
                        tap_key: tap_sel,
                        _req(CONF_NOTIFY_FROST, d): selector.BooleanSelector(),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("lekkage"): section(
                vol.Schema(
                    {
                        _req(CONF_NIGHT_START, d): selector.TimeSelector(),
                        _req(CONF_NIGHT_END, d): selector.TimeSelector(),
                        _req(CONF_FLOW_WINDOW, d): _box(1, 120, 1, "min"),
                        _req(CONF_LEAK_DURATION, d): _box(5, 720, 1, "min"),
                        _req(CONF_HEALTH_GRACE, d): _box(1, 240, 1, "min"),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("tapbeurten"): section(
                vol.Schema(
                    {
                        _req(CONF_GAP_TOLERANCE, d): _box(30, 1800, 10, "s"),
                        _req(CONF_MIN_SESSION_VOLUME, d): _box(0, 100, 0.5, "L"),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("toilet"): section(
                vol.Schema(
                    {
                        _req(CONF_TOILET_ENABLED, d): selector.BooleanSelector(),
                        _req(CONF_TOILET_ONLY_NIGHT, d): selector.BooleanSelector(),
                        _req(CONF_TOILET_MIN_VOLUME, d): _box(0, 50, 0.5, "L"),
                        _req(CONF_TOILET_MAX_VOLUME, d): _box(0.5, 50, 0.5, "L"),
                        _req(CONF_TOILET_TOLERANCE, d): _box(0, 10, 0.5, "L"),
                        _req(CONF_TOILET_REPEAT, d): _box(2, 20),
                        _req(CONF_TOILET_WINDOW, d): _box(5, 720, 5, "min"),
                        _req(CONF_TOILET_CLEAR, d): _box(10, 1440, 10, "min"),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required("kosten"): section(vol.Schema(_costs(d)), {"collapsed": True}),
            vol.Required("douche"): section(vol.Schema(_shower(d)), {"collapsed": True}),
            vol.Required("hoofdkraan"): section(
                vol.Schema(
                    {
                        valve_key: valve_sel,
                        _req(CONF_VALVE_ON_LEAK, d): selector.BooleanSelector(),
                        _req(CONF_VALVE_ON_TOILET, d): selector.BooleanSelector(),
                    }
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
