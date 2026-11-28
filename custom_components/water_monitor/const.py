"""Constants for Water Monitor."""

from __future__ import annotations

DOMAIN = "water_monitor"

CONF_METER_ENTITY = "meter_entity"
CONF_NOTIFY_ACTION = "notify_action"
CONF_NOTIFY_TARGET = "notify_target"
CONF_ALARM_PERCENTAGE = "alarm_percentage"
CONF_ALARM_DAYS = "alarm_days"
CONF_REFERENCE_DAYS = "reference_days"
CONF_CHECK_TIME = "check_time"
CONF_NIGHT_START = "night_start"
CONF_NIGHT_END = "night_end"
CONF_FLOW_WINDOW = "flow_window"
CONF_LEAK_DURATION = "leak_duration"
CONF_NOTIFY_ABNORMAL = "notify_abnormal"
CONF_NOTIFY_NIGHT_LEAK = "notify_night_leak"

DEFAULT_NAME = "Water Monitor"
DEFAULT_ALARM_PERCENTAGE = 25
DEFAULT_ALARM_DAYS = 3
DEFAULT_REFERENCE_DAYS = 7
DEFAULT_CHECK_TIME = "00:05:00"
DEFAULT_NIGHT_START = "00:00:00"
DEFAULT_NIGHT_END = "06:30:00"
DEFAULT_FLOW_WINDOW = 15
DEFAULT_LEAK_DURATION = 30

EVENT_ALERT = "water_monitor_alert"

STORAGE_VERSION = 1
TICK_SECONDS = 30
