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

# Shut-off valve
CONF_VALVE_ENTITY = "valve_entity"
CONF_VALVE_ON_LEAK = "valve_on_leak"
CONF_VALVE_ON_TOILET = "valve_on_toilet"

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
    CONF_VALVE_ENTITY: "",
    CONF_VALVE_ON_LEAK: False,
    CONF_VALVE_ON_TOILET: False,
}

DEFAULT_NAME = "Waterbewaking"
EVENT_ALERT = "waterbewaking_alert"
STORAGE_VERSION = 1
TICK_SECONDS = 15
TEST_DURATION_MINUTES = 5
MAX_SESSIONS_KEPT = 100
