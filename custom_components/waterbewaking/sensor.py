"""Sensors for Waterbewaking."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTime, UnitOfVolume, UnitOfVolumeFlowRate
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import WaterMonitorConfigEntry
from .entity import WaterMonitorEntity
from .monitor import WaterMonitor
from .util import period_start


@dataclass(frozen=True, kw_only=True)
class WaterSensorDescription(SensorEntityDescription):
    value_fn: Callable[[WaterMonitor], Any]
    attrs_fn: Callable[[WaterMonitor], dict[str, Any]] | None = None
    unit_fn: Callable[[WaterMonitor], str] | None = None
    last_reset_fn: Callable[[WaterMonitor], datetime | None] | None = None


def _usage(period: str, key: str) -> WaterSensorDescription:
    return WaterSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
        value_fn=lambda m: m.usage(period),
    )


def _volume(key: str, fn: Callable[[WaterMonitor], Any], attrs=None, icon=None) -> WaterSensorDescription:
    return WaterSensorDescription(
        key=key,
        translation_key=key,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
        value_fn=fn,
        attrs_fn=attrs,
    )


SENSORS: tuple[WaterSensorDescription, ...] = (
    WaterSensorDescription(
        key="meter_reading",
        translation_key="meter_reading",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
        value_fn=lambda m: round(m.reading, 4) if m.reading is not None else None,
        attrs_fn=lambda m: {"source": m.meter_entity},
    ),
    WaterSensorDescription(
        key="flow",
        translation_key="flow",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolumeFlowRate.LITERS_PER_MINUTE,
        suggested_display_precision=1,
        value_fn=lambda m: m.flow_rate(),
        attrs_fn=lambda m: {"source": m.flow_entity or "estimated from meter"},
    ),
    _usage("day", "usage_today"),
    _usage("week", "usage_week"),
    _usage("month", "usage_month"),
    _usage("year", "usage_year"),
    _volume(
        "usage_yesterday",
        lambda m: m.yesterday,
        attrs=lambda m: {"history": m.history[-31:]},
    ),
    _volume(
        "average",
        lambda m: m.average,
        attrs=lambda m: {"reference_days": m.reference_days, "values": m.reference},
    ),
    _volume(
        "threshold",
        lambda m: m.threshold,
        attrs=lambda m: {"percentage": m.alarm_percentage},
    ),
    WaterSensorDescription(
        key="days_above_threshold",
        translation_key="days_above_threshold",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        value_fn=lambda m: m.streak,
        attrs_fn=lambda m: {"alarm_days": m.alarm_days, "notified": m.streak_notified},
    ),
    WaterSensorDescription(
        key="continuous_flow",
        translation_key="continuous_flow",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda m: round(m.continuous_flow().total_seconds() / 60, 1),
        attrs_fn=lambda m: {"leak_after_minutes": m.leak_duration.total_seconds() / 60},
    ),
    WaterSensorDescription(
        key="current_session",
        translation_key="current_session",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        suggested_display_precision=0,
        value_fn=lambda m: m.current_session_volume(),
        attrs_fn=lambda m: {
            "active": m.session is not None,
            "hot_water": m.hot_on if m.hot_water_entity else None,
            "duration_s": m.current_session_duration(),
            "started": m.session["start"].isoformat() if m.session else None,
        },
    ),
    WaterSensorDescription(
        key="last_session",
        translation_key="last_session",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        suggested_display_precision=0,
        value_fn=lambda m: m.last_session["volume"] if m.last_session else None,
        attrs_fn=lambda m: {**(m.last_session or {}), "recent": m.sessions[-10:][::-1]},
    ),
    WaterSensorDescription(
        key="last_session_duration",
        entity_registry_enabled_default=False,
        translation_key="last_session_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=1,
        value_fn=lambda m: m.last_session["duration"] if m.last_session else None,
    ),
    WaterSensorDescription(
        key="last_session_flow",
        entity_registry_enabled_default=False,
        translation_key="last_session_flow",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        native_unit_of_measurement=UnitOfVolumeFlowRate.LITERS_PER_MINUTE,
        suggested_display_precision=1,
        value_fn=lambda m: m.last_session["avg_flow"] if m.last_session else None,
    ),
    WaterSensorDescription(
        key="sessions_today",
        translation_key="sessions_today",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda m: len(m.sessions_today()),
        attrs_fn=lambda m: {
            "volume_l": round(sum(s["volume"] for s in m.sessions_today()), 1),
            "by_type": m.types_today(),
        },
    ),
    WaterSensorDescription(
        key="excluded_today",
        translation_key="excluded_today",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        suggested_display_precision=0,
        value_fn=lambda m: m.excluded_today(),
        attrs_fn=lambda m: {"entities": m.exclude_entities, "active": m.excluded_entities_active()},
    ),
    WaterSensorDescription(
        key="last_flow",
        translation_key="last_flow",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda m: m.last_flow,
    ),
)

def _cost(period: str, key: str) -> WaterSensorDescription:
    return WaterSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        unit_fn=lambda m: m.currency,
        value_fn=lambda m: m.cost(period),
        last_reset_fn=lambda m: period_start(period, dt_util.utcnow()),
        attrs_fn=lambda m: {
            "usage_cost": m.usage_cost(period),
            "fixed_cost": m.fixed_cost(period),
            "price": m.water_price,
        },
    )


COST_SENSORS: tuple[WaterSensorDescription, ...] = (
    _cost("day", "cost_today"),
    _cost("month", "cost_month"),
    _cost("year", "cost_year"),
    WaterSensorDescription(
        key="water_price",
        translation_key="water_price",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=4,
        unit_fn=lambda m: f"{m.currency}/m³",
        value_fn=lambda m: m.water_price,
        attrs_fn=lambda m: {"fixed_yearly": m.fixed_yearly, "source": m.water_price_source},
    ),
)

SHOWER_SENSOR = WaterSensorDescription(
    key="last_shower_cost",
    translation_key="last_shower_cost",
    device_class=SensorDeviceClass.MONETARY,
    suggested_display_precision=2,
    unit_fn=lambda m: m.currency,
    value_fn=lambda m: m.last_shower.get("cost") if m.last_shower else None,
    attrs_fn=lambda m: {
        **(m.last_shower or {}),
        "gas_price": m.gas_price,
        "recent": m.showers[-10:][::-1],
    },
)

HOT_WATER_SENSOR = WaterSensorDescription(
    key="last_session_hot_water",
    entity_registry_enabled_default=False,
    translation_key="last_session_hot_water",
    native_unit_of_measurement=PERCENTAGE,
    suggested_display_precision=0,
    value_fn=lambda m: m.last_session.get("hot_water_pct") if m.last_session else None,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    monitor = entry.runtime_data
    entities = [WaterSensor(monitor, d) for d in SENSORS]
    if monitor.hot_water_entity:
        entities.append(WaterSensor(monitor, HOT_WATER_SENSOR))
    if monitor.costs_enabled:
        entities.extend(WaterSensor(monitor, d) for d in COST_SENSORS)
    if monitor.hot_water_entity and (monitor.costs_enabled or monitor.gas_enabled):
        entities.append(WaterSensor(monitor, SHOWER_SENSOR))
    async_add_entities(entities)


class WaterSensor(WaterMonitorEntity, SensorEntity):
    entity_description: WaterSensorDescription
    # Long lists stay available on dashboards but are not written to the database
    _unrecorded_attributes = frozenset({"history", "recent", "values", "by_type"})

    def __init__(self, monitor: WaterMonitor, description: WaterSensorDescription) -> None:
        super().__init__(monitor, description, "sensor")
        if description.unit_fn is not None:
            self._attr_native_unit_of_measurement = description.unit_fn(monitor)
        self._snapshot: tuple[Any, Any, Any] | None = None

    def _refresh(self) -> bool:
        description = self.entity_description
        monitor = self.monitor
        value = description.value_fn(monitor)
        attrs = description.attrs_fn(monitor) if description.attrs_fn else None
        reset = description.last_reset_fn(monitor) if description.last_reset_fn else None
        if (value, attrs, reset) == self._snapshot:
            return False
        # Copy: session records can still change after they are listed (gas reading)
        self._snapshot = (value, deepcopy(attrs), reset)
        self._attr_native_value = value
        self._attr_extra_state_attributes = attrs
        self._attr_last_reset = reset
        return True
