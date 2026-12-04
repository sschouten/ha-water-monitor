"""Settings that are exposed as configuration entities (number, switch, time, select).

These live in the integration's own storage, so they can be changed from a dashboard
without reloading. Values from the options flow of earlier versions are migrated once.
Only the sources (meter, sensors, notify action) stay in the options flow.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .const import SENSITIVITIES, WEEKDAYS
from .messages import LANGUAGES

CURRENCY = "{currency}"


@dataclass(frozen=True)
class Setting:
    key: str
    kind: str  # "number" | "switch" | "time" | "select"
    min: float = 0
    max: float = 100
    step: float = 1
    unit: str | None = None
    options: tuple[str, ...] = field(default_factory=tuple)
    icon: str | None = None
    advanced: bool = False


def _n(key, min_, max_, step=1.0, unit=None, icon=None, advanced=False) -> Setting:
    return Setting(key, "number", min_, max_, step, unit, icon=icon, advanced=advanced)


def _s(key, icon=None) -> Setting:
    return Setting(key, "switch", icon=icon)


def _t(key, icon="mdi:clock-outline", advanced=False) -> Setting:
    return Setting(key, "time", icon=icon, advanced=advanced)


def _sel(key, options, icon=None) -> Setting:
    return Setting(key, "select", options=tuple(options), icon=icon)


SETTINGS: tuple[Setting, ...] = (
    # Notifications
    _s("notify_night_leak", "mdi:bell-ring"),
    _s("notify_abnormal", "mdi:bell-ring"),
    _s("notify_toilet", "mdi:bell-ring"),
    _s("notify_health", "mdi:bell-ring"),
    _s("notify_away", "mdi:bell-ring"),
    _s("notify_frost", "mdi:bell-ring"),
    _sel("message_language", LANGUAGES, "mdi:translate"),
    # Daily usage
    _n("alarm_percentage", 0, 500, 1, "%", "mdi:percent"),
    _n("alarm_days", 1, 30, 1, "d", "mdi:calendar-alert"),
    _sel("threshold_mode", ("rolling", "weekday"), "mdi:calendar-sync"),
    _n("reference_days", 3, 30, 1, "d", "mdi:calendar-range", advanced=True),
    _n("weekday_weeks", 2, 12, 1, "wk", "mdi:calendar-week", advanced=True),
    _t("check_time", advanced=True),
    # Leak
    _t("night_start", "mdi:weather-night"),
    _t("night_end", "mdi:weather-sunset-up"),
    _n("flow_window", 1, 120, 1, "min", "mdi:timer-sand", advanced=True),
    _sel("leak_sensitivity", SENSITIVITIES, "mdi:tune-variant"),
    _n("leak_duration", 5, 720, 1, "min", "mdi:pipe-leak", advanced=True),
    _n("health_grace", 1, 240, 1, "min", "mdi:access-point-network-off", advanced=True),
    # Away / vacation
    _n("away_leak_duration", 1, 240, 1, "min", "mdi:home-export-outline", advanced=True),
    _n("away_min_volume", 0, 500, 1, "L", "mdi:home-export-outline", advanced=True),
    _s("vacation_report", "mdi:palm-tree"),
    # Known usage
    _n("exclude_grace", 0, 120, 1, "min", "mdi:sprinkler-variant", advanced=True),
    # Frost
    _n("frost_temp", -20, 10, 0.5, "°C", "mdi:snowflake-thermometer"),
    # Sessions
    _n("gap_tolerance", 30, 1800, 10, "s", "mdi:timer-pause-outline", advanced=True),
    _n("min_session_volume", 0, 100, 0.5, "L", "mdi:water-outline", advanced=True),
    # Toilet leak
    _s("toilet_enabled", "mdi:toilet"),
    _s("toilet_only_night", "mdi:weather-night"),
    _sel("toilet_sensitivity", SENSITIVITIES, "mdi:tune-variant"),
    _n("toilet_min_volume", 0, 50, 0.5, "L", "mdi:toilet", advanced=True),
    _n("toilet_max_volume", 0.5, 50, 0.5, "L", "mdi:toilet", advanced=True),
    _n("toilet_tolerance", 0, 10, 0.5, "L", "mdi:toilet", advanced=True),
    _n("toilet_repeat", 2, 20, 1, None, "mdi:repeat", advanced=True),
    _n("toilet_window", 5, 720, 5, "min", "mdi:toilet", advanced=True),
    _n("toilet_clear", 10, 1440, 10, "min", "mdi:toilet", advanced=True),
    # Shut-off valve
    _s("valve_on_leak", "mdi:valve-closed"),
    _s("valve_on_toilet", "mdi:valve-closed"),
    _s("valve_on_away", "mdi:valve-closed"),
    # Costs
    _n("water_price", 0, 50, 0.0001, f"{CURRENCY}/m³", "mdi:cash"),
    _n("water_fixed_yearly", 0, 5000, 0.01, CURRENCY, "mdi:cash-lock"),
    _n("gas_price", 0, 50, 0.0001, f"{CURRENCY}/m³", "mdi:fire"),
    # Shower
    _n("shower_min_volume", 0, 500, 1, "L", "mdi:shower-head", advanced=True),
    _n("shower_min_duration", 0, 60, 0.5, "min", "mdi:shower-head", advanced=True),
    _n("shower_min_hot", 0, 100, 1, "%", "mdi:water-thermometer", advanced=True),
    _sel("gas_mode", ("calculated", "meter"), "mdi:fire"),
    _n("cold_temp", 0, 30, 0.5, "°C", "mdi:thermometer-low", advanced=True),
    _n("shower_temp", 20, 60, 0.5, "°C", "mdi:thermometer-high", advanced=True),
    _n("boiler_efficiency", 50, 110, 1, "%", "mdi:water-boiler", advanced=True),
    _n("gas_meter_delay", 0, 60, 1, "min", "mdi:meter-gas", advanced=True),
    # Recognition
    _n("flush_min_volume", 0, 30, 0.5, "L", "mdi:toilet", advanced=True),
    _n("flush_max_volume", 0, 30, 0.5, "L", "mdi:toilet", advanced=True),
    _n("flush_max_duration", 10, 600, 5, "s", "mdi:toilet", advanced=True),
    _sel("washer_entity", (), "mdi:washing-machine"),
    _n("washer_power", 0, 500, 1, "W", "mdi:washing-machine", advanced=True),
    _sel("dishwasher_entity", (), "mdi:dishwasher"),
    _n("dishwasher_power", 0, 500, 1, "W", "mdi:dishwasher", advanced=True),
    _n("appliance_grace", 0, 60, 1, "min", "mdi:timer-outline", advanced=True),
    # Weekly report
    _s("report_enabled", "mdi:file-chart"),
    _sel("report_weekday", WEEKDAYS, "mdi:calendar"),
    _t("report_time", "mdi:clock-outline"),
    _s("report_usage", "mdi:water"),
    _s("report_costs", "mdi:cash"),
    _s("report_sessions", "mdi:shower-head"),
    _s("report_alerts", "mdi:bell"),
)

SETTING_KEYS = {s.key for s in SETTINGS}
APPLIANCE_SELECTS = ("washer_entity", "dishwasher_entity")
