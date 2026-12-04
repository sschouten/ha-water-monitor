"""Constants for Waterbewaking."""

from __future__ import annotations

DOMAIN = "waterbewaking"

# Sources
CONF_METER_ENTITY = "meter_entity"
CONF_FLOW_ENTITY = "flow_entity"
CONF_HOT_WATER_ENTITY = "hot_water_entity"

# Notifications
CONF_NOTIFY_ACTION = "notify_action"
CONF_NOTIFY_TARGET = "notify_target"
CONF_NOTIFY_ABNORMAL = "notify_abnormal"
CONF_NOTIFY_NIGHT_LEAK = "notify_night_leak"
CONF_NOTIFY_TOILET = "notify_toilet"
CONF_NOTIFY_HEALTH = "notify_health"

# Daily usage
CONF_ALARM_PERCENTAGE = "alarm_percentage"
CONF_ALARM_DAYS = "alarm_days"
CONF_REFERENCE_DAYS = "reference_days"
CONF_CHECK_TIME = "check_time"

# Continuous flow / leak
CONF_NIGHT_START = "night_start"
CONF_NIGHT_END = "night_end"
CONF_FLOW_WINDOW = "flow_window"
CONF_LEAK_DURATION = "leak_duration"

# Sessions
CONF_GAP_TOLERANCE = "gap_tolerance"
CONF_MIN_SESSION_VOLUME = "min_session_volume"

# Toilet refill leak
CONF_TOILET_ENABLED = "toilet_enabled"
CONF_TOILET_ONLY_NIGHT = "toilet_only_night"
CONF_TOILET_MIN_VOLUME = "toilet_min_volume"
CONF_TOILET_MAX_VOLUME = "toilet_max_volume"
CONF_TOILET_TOLERANCE = "toilet_tolerance"
CONF_TOILET_REPEAT = "toilet_repeat"
CONF_TOILET_WINDOW = "toilet_window"
CONF_TOILET_CLEAR = "toilet_clear"

# Health
CONF_HEALTH_GRACE = "health_grace"

# Away / vacation
CONF_PRESENCE_ENTITY = "presence_entity"
CONF_AWAY_LEAK_DURATION = "away_leak_duration"
CONF_AWAY_MIN_VOLUME = "away_min_volume"
CONF_MESSAGE_LANGUAGE = "message_language"
CONF_NOTIFY_AWAY = "notify_away"
CONF_VALVE_ON_AWAY = "valve_on_away"
CONF_VACATION_REPORT = "vacation_report"

# Excluded (known) usage
CONF_EXCLUDE_ENTITIES = "exclude_entities"
CONF_EXCLUDE_GRACE = "exclude_grace"

# Threshold mode
CONF_THRESHOLD_MODE = "threshold_mode"
CONF_WEEKDAY_WEEKS = "weekday_weeks"
MODE_ROLLING = "rolling"
MODE_WEEKDAY = "weekday"

# Frost
CONF_OUTDOOR_TEMP_ENTITY = "outdoor_temp_entity"
CONF_FROST_TEMP = "frost_temp"
CONF_OUTDOOR_TAP_ENTITY = "outdoor_tap_entity"
CONF_NOTIFY_FROST = "notify_frost"

# Shut-off valve
CONF_VALVE_ENTITY = "valve_entity"
CONF_VALVE_ON_LEAK = "valve_on_leak"
CONF_VALVE_ON_TOILET = "valve_on_toilet"

# Costs (water)
CONF_PRICE_MODE = "price_mode"
CONF_WATER_PRICE = "water_price"
CONF_WATER_PRICE_ENTITY = "water_price_entity"
CONF_WATER_FIXED_YEARLY = "water_fixed_yearly"
PRICE_FIXED = "fixed"
PRICE_SENSOR = "sensor"

# Shower costs
CONF_SHOWER_MIN_VOLUME = "shower_min_volume"
CONF_SHOWER_MIN_DURATION = "shower_min_duration"
CONF_SHOWER_MIN_HOT = "shower_min_hot"
CONF_GAS_MODE = "gas_mode"
GAS_CALCULATED = "calculated"
GAS_METER = "meter"
CONF_COLD_TEMP = "cold_temp"
CONF_SHOWER_TEMP = "shower_temp"
CONF_BOILER_EFFICIENCY = "boiler_efficiency"
CONF_GAS_METER_ENTITY = "gas_meter_entity"
CONF_GAS_METER_DELAY = "gas_meter_delay"
CONF_GAS_PRICE_MODE = "gas_price_mode"
CONF_GAS_PRICE = "gas_price"
CONF_GAS_PRICE_ENTITY = "gas_price_entity"

# Tap session recognition
CONF_FLUSH_MIN_VOLUME = "flush_min_volume"
CONF_FLUSH_MAX_VOLUME = "flush_max_volume"
CONF_FLUSH_MAX_DURATION = "flush_max_duration"
CONF_WASHER_ENTITY = "washer_entity"
CONF_WASHER_POWER = "washer_power"
CONF_DISHWASHER_ENTITY = "dishwasher_entity"
CONF_DISHWASHER_POWER = "dishwasher_power"
CONF_APPLIANCE_GRACE = "appliance_grace"
NO_ENTITY = "none"
SESSION_TYPES = ("shower", "toilet", "washer", "dishwasher", "known", "tap")

# Weekly report
CONF_REPORT_ENABLED = "report_enabled"
CONF_REPORT_WEEKDAY = "report_weekday"
CONF_REPORT_TIME = "report_time"
CONF_REPORT_USAGE = "report_usage"
CONF_REPORT_COSTS = "report_costs"
CONF_REPORT_SESSIONS = "report_sessions"
CONF_REPORT_ALERTS = "report_alerts"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

# Sensitivity presets: one choice instead of several numbers
CONF_LEAK_SENSITIVITY = "leak_sensitivity"
CONF_TOILET_SENSITIVITY = "toilet_sensitivity"
CUSTOM = "custom"
SENSITIVITIES = ("low", "normal", "high", CUSTOM)
PRESETS: dict[str, dict[str, dict[str, float]]] = {
    CONF_LEAK_SENSITIVITY: {
        "low": {"leak_duration": 60, "away_leak_duration": 15},
        "normal": {"leak_duration": 30, "away_leak_duration": 5},
        "high": {"leak_duration": 15, "away_leak_duration": 3},
    },
    CONF_TOILET_SENSITIVITY: {
        "low": {"toilet_repeat": 6, "toilet_window": 45, "toilet_tolerance": 0.5},
        "normal": {"toilet_repeat": 4, "toilet_window": 60, "toilet_tolerance": 1.0},
        "high": {"toilet_repeat": 3, "toilet_window": 90, "toilet_tolerance": 1.5},
    },
}
PRESET_KEYS = {key: sel for sel, levels in PRESETS.items() for key in levels["normal"]}

# Physics for the calculated gas use of a shower
WATER_HEAT_KJ_PER_L_K = 4.186
GAS_MJ_PER_M3 = 35.17  # Dutch natural gas, gross calorific value (bovenwaarde)

DEFAULTS: dict[str, object] = {
    CONF_NOTIFY_ACTION: "",
    CONF_NOTIFY_TARGET: "",
    CONF_NOTIFY_ABNORMAL: True,
    CONF_NOTIFY_NIGHT_LEAK: True,
    CONF_NOTIFY_TOILET: True,
    CONF_NOTIFY_HEALTH: True,
    CONF_ALARM_PERCENTAGE: 25,
    CONF_ALARM_DAYS: 3,
    CONF_REFERENCE_DAYS: 7,
    CONF_CHECK_TIME: "00:05:00",
    CONF_NIGHT_START: "00:00:00",
    CONF_NIGHT_END: "06:30:00",
    CONF_FLOW_WINDOW: 15,
    CONF_LEAK_DURATION: 30,
    CONF_GAP_TOLERANCE: 150,
    CONF_MIN_SESSION_VOLUME: 1.0,
    CONF_TOILET_ENABLED: True,
    CONF_TOILET_ONLY_NIGHT: True,
    CONF_TOILET_MIN_VOLUME: 0.5,
    CONF_TOILET_MAX_VOLUME: 3.0,
    CONF_TOILET_TOLERANCE: 1.0,
    CONF_TOILET_REPEAT: 4,
    CONF_TOILET_WINDOW: 60,
    CONF_TOILET_CLEAR: 120,
    CONF_HEALTH_GRACE: 10,
    CONF_PRESENCE_ENTITY: "",
    CONF_AWAY_LEAK_DURATION: 5,
    CONF_AWAY_MIN_VOLUME: 5.0,
    CONF_MESSAGE_LANGUAGE: "auto",
    CONF_NOTIFY_AWAY: True,
    CONF_VALVE_ON_AWAY: False,
    CONF_VACATION_REPORT: True,
    CONF_EXCLUDE_ENTITIES: [],
    CONF_EXCLUDE_GRACE: 5,
    CONF_THRESHOLD_MODE: "rolling",
    CONF_WEEKDAY_WEEKS: 4,
    CONF_OUTDOOR_TEMP_ENTITY: "",
    CONF_FROST_TEMP: 0.0,
    CONF_OUTDOOR_TAP_ENTITY: "",
    CONF_NOTIFY_FROST: True,
    CONF_VALVE_ENTITY: "",
    CONF_VALVE_ON_LEAK: False,
    CONF_VALVE_ON_TOILET: False,
    CONF_PRICE_MODE: PRICE_FIXED,
    CONF_WATER_PRICE: 0.0,
    CONF_WATER_PRICE_ENTITY: "",
    CONF_WATER_FIXED_YEARLY: 0.0,
    CONF_SHOWER_MIN_VOLUME: 15.0,
    CONF_SHOWER_MIN_DURATION: 2.0,
    CONF_SHOWER_MIN_HOT: 50,
    CONF_GAS_MODE: GAS_CALCULATED,
    CONF_COLD_TEMP: 10.0,
    CONF_SHOWER_TEMP: 40.0,
    CONF_BOILER_EFFICIENCY: 90,
    CONF_GAS_METER_ENTITY: "",
    CONF_GAS_METER_DELAY: 5,
    CONF_GAS_PRICE_MODE: PRICE_FIXED,
    CONF_GAS_PRICE: 0.0,
    CONF_GAS_PRICE_ENTITY: "",
    CONF_FLUSH_MIN_VOLUME: 3.0,
    CONF_FLUSH_MAX_VOLUME: 9.0,
    CONF_FLUSH_MAX_DURATION: 120,
    CONF_WASHER_ENTITY: NO_ENTITY,
    CONF_WASHER_POWER: 5,
    CONF_DISHWASHER_ENTITY: NO_ENTITY,
    CONF_DISHWASHER_POWER: 5,
    CONF_APPLIANCE_GRACE: 5,
    CONF_REPORT_ENABLED: True,
    CONF_REPORT_WEEKDAY: "mon",
    CONF_REPORT_TIME: "09:00:00",
    CONF_REPORT_USAGE: True,
    CONF_REPORT_COSTS: True,
    CONF_REPORT_SESSIONS: True,
    CONF_REPORT_ALERTS: True,
    CONF_LEAK_SENSITIVITY: "normal",
    CONF_TOILET_SENSITIVITY: "normal",
}

DEFAULT_NAME = "Waterbewaking"
EVENT_ALERT = "waterbewaking_alert"
STORAGE_VERSION = 1
TICK_SECONDS = 15  # while water runs or a session is open
IDLE_TICK_SECONDS = 60  # otherwise
SAVE_DELAY_SECONDS = 30  # routine state is written in batches
TEST_DURATION_MINUTES = 5
MAX_SESSIONS_KEPT = 100
INACTIVE_STATES = {"off", "closed", "closing", "idle", "standby", "unavailable", "unknown", "", "0", "false", "none", "not_home"}
