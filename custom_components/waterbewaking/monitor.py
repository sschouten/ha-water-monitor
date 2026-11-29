"""Core logic for Waterbewaking."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import logging
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .settings import SETTING_KEYS
from .const import (
    CONF_APPLIANCE_GRACE,
    CONF_DISHWASHER_ENTITY,
    CONF_DISHWASHER_POWER,
    CONF_FLUSH_MAX_DURATION,
    CONF_FLUSH_MAX_VOLUME,
    CONF_FLUSH_MIN_VOLUME,
    CONF_REPORT_ALERTS,
    CONF_REPORT_COSTS,
    CONF_REPORT_ENABLED,
    CONF_REPORT_SESSIONS,
    CONF_REPORT_TIME,
    CONF_REPORT_USAGE,
    CONF_REPORT_WEEKDAY,
    CONF_WASHER_ENTITY,
    CONF_WASHER_POWER,
    NO_ENTITY,
    SESSION_TYPES,
    WEEKDAYS,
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
    GAS_METER,
    GAS_MJ_PER_M3,
    PRICE_SENSOR,
    WATER_HEAT_KJ_PER_L_K,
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
    INACTIVE_STATES,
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
    DEFAULTS,
    DOMAIN,
    EVENT_ALERT,
    MAX_SESSIONS_KEPT,
    STORAGE_VERSION,
    TEST_DURATION_MINUTES,
    TICK_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

PERIODS = ("day", "week", "month", "year")
MAX_SHOWERS_KEPT = 50
BAD_STATES = (STATE_UNKNOWN, STATE_UNAVAILABLE, None, "")


def _parse_time(value: str) -> time:
    parsed = dt_util.parse_time(value)
    if parsed is None:
        raise ValueError(f"Invalid time: {value}")
    return parsed


TYPE_LABELS = {
    "shower": "Douche",
    "toilet": "Toilet",
    "washer": "Wasmachine",
    "dishwasher": "Vaatwasser",
    "known": "Bekend verbruik",
    "tap": "Kraan/overig",
}
ALERT_LABELS = {
    "night_leak": "Lek 's nachts",
    "toilet_leak": "Lekkend toilet",
    "abnormal_usage": "Afwijkend verbruik",
    "meter_unavailable": "Meter offline",
    "away_leak": "Lek bij afwezigheid",
    "frost": "Vorst",
    "frost_tap_open": "Buitenkraan open bij vorst",
}


def _liters(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def _euro(value: float) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dt(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def period_key(period: str, moment: datetime) -> str:
    """Return a key identifying the period that contains moment (local time)."""
    local = dt_util.as_local(moment)
    if period == "day":
        return local.date().isoformat()
    if period == "week":
        iso = local.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if period == "month":
        return f"{local.year}-{local.month:02d}"
    return str(local.year)


def period_start(period: str, moment: datetime) -> datetime:
    """Return the local start of the period that contains moment."""
    local = dt_util.as_local(moment).date()
    if period == "week":
        local = local - timedelta(days=local.weekday())
    elif period == "month":
        local = local.replace(day=1)
    elif period == "year":
        local = local.replace(month=1, day=1)
    return dt_util.start_of_local_day(local)


def in_window(now_time: time, start: time, end: time) -> bool:
    """Return True if now_time lies in [start, end), also across midnight."""
    if start == end:
        return False
    if start < end:
        return start <= now_time < end
    return now_time >= start or now_time < end


class WaterMonitor:
    """Tracks usage, sessions, averages and leaks for one water meter."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []
        self._timer_unsubs: list[Callable[[], None]] = []
        self.settings: dict[str, Any] = {}
        self.appliance_on: dict[str, dict[str, datetime]] = {}

        # Live values
        self.reading: float | None = None
        self.meter_ok: bool = False
        self.meter_bad_since: datetime | None = None
        self.flow_on: bool = False
        self.flow_value: float | None = None
        self.hot_on: bool = False
        self.last_flow: datetime | None = None
        self.flow_since: datetime | None = None
        self.est_flow: float = 0.0
        self.leak_last: datetime | None = None
        self.leak_since: datetime | None = None
        self.excluded_until: datetime | None = None
        self.frost_active: bool = False
        self.session: dict[str, Any] | None = None
        self.test_until: datetime | None = None

        # Persisted values
        self.period_starts: dict[str, dict[str, Any]] = {}
        self.streak: int = 0
        self.streak_notified: bool = False
        self.last_check: str | None = None
        self.night_notified: str | None = None
        self.sessions: list[dict[str, Any]] = []
        self.toilet_events: list[dict[str, Any]] = []
        self.toilet_since: datetime | None = None
        self.health_notified: bool = False
        self.valve_closed_by: str | None = None
        self.vacation: bool = False
        self.away_since: datetime | None = None
        self.away_notified: str | None = None
        self.excluded_usage: dict[str, Any] = {"day": None, "liters": 0.0}
        self.frost_notified: bool = False
        self.tap_notified: bool = False
        self.costs: dict[str, dict[str, Any]] = {}
        self.showers: list[dict[str, Any]] = []
        self.gas_pending: list[dict[str, Any]] = []
        self.day_stats: dict[str, dict[str, Any]] = {}
        self.alert_log: list[dict[str, Any]] = []
        self.last_report: str | None = None

        # Daily statistics
        self.yesterday: float | None = None
        self.average: float | None = None
        self.threshold: float | None = None
        self.reference: list[float] = []
        self.history: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ config
    @property
    def options(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.entry.data, **self.entry.options, **self.settings}

    def setting(self, key: str) -> Any:
        return self.opt(key)

    async def async_set_setting(self, key: str, value: Any) -> None:
        """Change a setting from its configuration entity; applies without a reload."""
        costs_before = (self.costs_enabled, self.gas_enabled)
        self.settings[key] = value
        await self._async_save()
        if key in ("check_time", "report_time"):
            self._register_timers()
        if (self.costs_enabled, self.gas_enabled) != costs_before:
            # Cost sensors are only created when a price is configured
            self.hass.config_entries.async_schedule_reload(self.entry.entry_id)
            return
        self._notify_listeners()

    def _migrate_settings(self) -> bool:
        """Take over values that earlier versions kept in the options flow."""
        legacy = {**self.entry.data, **self.entry.options}
        changed = False
        for key in SETTING_KEYS:
            if key not in self.settings and key in legacy:
                self.settings[key] = legacy[key]
                changed = True
        return changed

    def opt(self, key: str) -> Any:
        return self.options.get(key, DEFAULTS.get(key))

    def _num(self, key: str) -> float:
        return float(self.opt(key))

    def _minutes(self, key: str) -> timedelta:
        return timedelta(minutes=self._num(key))

    def _entity(self, key: str) -> str | None:
        value = self.opt(key)
        return value or None

    @property
    def meter_entity(self) -> str:
        return self.options[CONF_METER_ENTITY]

    @property
    def flow_entity(self) -> str | None:
        return self._entity(CONF_FLOW_ENTITY)

    @property
    def hot_water_entity(self) -> str | None:
        return self._entity(CONF_HOT_WATER_ENTITY)

    @property
    def valve_entity(self) -> str | None:
        return self._entity(CONF_VALVE_ENTITY)

    @property
    def alarm_percentage(self) -> float:
        return self._num(CONF_ALARM_PERCENTAGE)

    @property
    def alarm_days(self) -> int:
        return int(self._num(CONF_ALARM_DAYS))

    @property
    def reference_days(self) -> int:
        return int(self._num(CONF_REFERENCE_DAYS))

    @property
    def flow_window(self) -> timedelta:
        return self._minutes(CONF_FLOW_WINDOW)

    @property
    def leak_duration(self) -> timedelta:
        return self._minutes(CONF_LEAK_DURATION)

    @property
    def gap_tolerance(self) -> timedelta:
        return timedelta(seconds=self._num(CONF_GAP_TOLERANCE))

    @property
    def night_start(self) -> time:
        return _parse_time(self.opt(CONF_NIGHT_START))

    @property
    def night_end(self) -> time:
        return _parse_time(self.opt(CONF_NIGHT_END))

    # ------------------------------------------------------------- listeners
    @callback
    def async_add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(update)

        @callback
        def remove() -> None:
            self._listeners.remove(update)

        return remove

    @callback
    def _notify_listeners(self) -> None:
        for update in list(self._listeners):
            update()

    # ------------------------------------------------------------- lifecycle
    async def async_start(self) -> None:
        stored = await self._store.async_load() or {}
        self.settings = stored.get("settings", {})
        migrated = self._migrate_settings()
        self.day_stats = stored.get("day_stats", {})
        self.alert_log = stored.get("alert_log", [])
        self.last_report = stored.get("last_report")
        self.period_starts = stored.get("period_starts", {})
        self.streak = int(stored.get("streak", 0))
        self.streak_notified = bool(stored.get("streak_notified", False))
        self.last_check = stored.get("last_check")
        self.night_notified = stored.get("night_notified")
        self.last_flow = _dt(stored.get("last_flow"))
        self.flow_since = _dt(stored.get("flow_since"))
        self.sessions = stored.get("sessions", [])
        self.toilet_events = stored.get("toilet_events", [])
        self.toilet_since = _dt(stored.get("toilet_since"))
        self.health_notified = bool(stored.get("health_notified", False))
        self.valve_closed_by = stored.get("valve_closed_by")
        self.leak_last = _dt(stored.get("leak_last"))
        self.leak_since = _dt(stored.get("leak_since"))
        self.vacation = bool(stored.get("vacation", False))
        self.away_since = _dt(stored.get("away_since"))
        self.away_notified = stored.get("away_notified")
        self.excluded_usage = stored.get("excluded_usage") or {"day": None, "liters": 0.0}
        self.frost_active = bool(stored.get("frost_active", False))
        self.frost_notified = bool(stored.get("frost_notified", False))
        self.tap_notified = bool(stored.get("tap_notified", False))
        self.costs = stored.get("costs", {})
        self.showers = stored.get("showers", [])
        self.gas_pending = stored.get("gas_pending", [])

        now = dt_util.utcnow()
        self._read_meter_state(self.hass.states.get(self.meter_entity), now)
        if self.flow_entity:
            self._read_flow_state(self.hass.states.get(self.flow_entity))
        if self.hot_water_entity:
            hot = self.hass.states.get(self.hot_water_entity)
            self.hot_on = hot is not None and hot.state == STATE_ON

        self._unsubs.append(
            async_track_state_change_event(
                self.hass, [self.meter_entity], self._handle_meter_event
            )
        )
        if self.flow_entity:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [self.flow_entity], self._handle_flow_event
                )
            )
        if self.hot_water_entity:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [self.hot_water_entity], self._handle_hot_event
                )
            )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._handle_tick, timedelta(seconds=TICK_SECONDS)
            )
        )
        self._register_timers()
        if migrated:
            await self._async_save()

        if self.reading is not None and not self.period_starts:
            await self._async_init_period_starts()

        await self.async_daily_check(evaluate=False)
        self._handle_tick(now)

    def _register_timers(self) -> None:
        for unsub in self._timer_unsubs:
            unsub()
        self._timer_unsubs.clear()
        check = _parse_time(self.opt(CONF_CHECK_TIME))
        self._timer_unsubs.append(
            async_track_time_change(
                self.hass,
                self._handle_daily_check,
                hour=check.hour,
                minute=check.minute,
                second=check.second,
            )
        )
        report = _parse_time(self.opt(CONF_REPORT_TIME))
        self._timer_unsubs.append(
            async_track_time_change(
                self.hass,
                self._handle_report_time,
                hour=report.hour,
                minute=report.minute,
                second=report.second,
            )
        )

    async def async_stop(self) -> None:
        for unsub in (*self._unsubs, *self._timer_unsubs):
            unsub()
        self._unsubs.clear()
        self._timer_unsubs.clear()
        await self._async_save()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "period_starts": self.period_starts,
                "streak": self.streak,
                "streak_notified": self.streak_notified,
                "last_check": self.last_check,
                "night_notified": self.night_notified,
                "last_flow": _iso(self.last_flow),
                "flow_since": _iso(self.flow_since),
                "sessions": self.sessions[-MAX_SESSIONS_KEPT:],
                "toilet_events": self.toilet_events,
                "toilet_since": _iso(self.toilet_since),
                "health_notified": self.health_notified,
                "valve_closed_by": self.valve_closed_by,
                "leak_last": _iso(self.leak_last),
                "leak_since": _iso(self.leak_since),
                "vacation": self.vacation,
                "away_since": _iso(self.away_since),
                "away_notified": self.away_notified,
                "excluded_usage": self.excluded_usage,
                "frost_active": self.frost_active,
                "frost_notified": self.frost_notified,
                "tap_notified": self.tap_notified,
                "costs": self.costs,
                "showers": self.showers[-MAX_SHOWERS_KEPT:],
                "gas_pending": self.gas_pending,
                "settings": self.settings,
                "day_stats": self.day_stats,
                "alert_log": self.alert_log[-200:],
                "last_report": self.last_report,
            }
        )

    @callback
    def _schedule_save(self) -> None:
        self.hass.async_create_task(self._async_save())

    # ------------------------------------------------------------ meter data
    def _read_meter_state(self, state: State | None, now: datetime) -> float | None:
        if state is None or state.state in BAD_STATES:
            self._set_meter_ok(False, now)
            return None
        try:
            value = float(state.state)
        except ValueError:
            self._set_meter_ok(False, now)
            return None
        unit = state.attributes.get("unit_of_measurement")
        if unit and unit != "m³":
            try:
                value = VolumeConverter.convert(value, unit, "m³")
            except Exception:  # noqa: BLE001 - unknown unit, keep raw value
                _LOGGER.warning("Unknown unit %s on %s", unit, self.meter_entity)
        self.reading = value
        self._set_meter_ok(True, now)
        return value

    def _set_meter_ok(self, ok: bool, now: datetime) -> None:
        if ok:
            self.meter_bad_since = None
        elif self.meter_ok or self.meter_bad_since is None:
            self.meter_bad_since = now
        self.meter_ok = ok

    def _read_flow_state(self, state: State | None) -> None:
        try:
            self.flow_value = float(state.state) if state else None
        except ValueError:
            self.flow_value = None
        self.flow_on = (self.flow_value or 0) > 0

    @callback
    def _handle_meter_event(self, event: Event[EventStateChangedData]) -> None:
        now = dt_util.utcnow()
        old = self.reading
        new = self._read_meter_state(event.data["new_state"], now)
        if new is None:
            self._notify_listeners()
            return
        if old is not None and new > old:
            liters = (new - old) * 1000
            excluded = self.excluded_active(now)
            self._estimate_flow(now, liters)
            self._mark_flow(now, excluded)
            if self.session is None:
                self._start_session(now, old)
            self.session["last_activity"] = now
            if excluded:
                self.session["excluded"] = True
                self._add_excluded_usage(now, liters)
        elif old is not None and new < old:
            _LOGGER.info(
                "Meter %s went down (%s -> %s), restarting periods", self.meter_entity, old, new
            )
            self.period_starts = {}
            self.session = None
        self._rollover(now)
        self._update_costs()
        self._notify_listeners()

    @callback
    def _handle_flow_event(self, event: Event[EventStateChangedData]) -> None:
        now = dt_util.utcnow()
        self._account(now)
        self._read_flow_state(event.data["new_state"])
        if self.flow_on:
            if self.session is None and self.reading is not None:
                self._start_session(now, self.reading)
            if self.session is not None:
                self.session["last_activity"] = now
        elif self.session is not None:
            self.session["last_activity"] = now
        self._notify_listeners()

    @callback
    def _handle_hot_event(self, event: Event[EventStateChangedData]) -> None:
        self._account(dt_util.utcnow())
        new = event.data["new_state"]
        self.hot_on = new is not None and new.state == STATE_ON
        self._notify_listeners()

    def _estimate_flow(self, now: datetime, liters: float) -> None:
        """Estimate L/min from meter steps, for meters without a flow sensor."""
        previous = self.last_flow
        if previous is None or now - previous > timedelta(minutes=5):
            minutes = 1.0
        else:
            minutes = max((now - previous).total_seconds() / 60, 1 / 6)
        self.est_flow = round(liters / minutes, 2)

    def flow_rate(self, now: datetime | None = None) -> float | None:
        """Current flow in L/min: the flow sensor when configured, else estimated."""
        if self.flow_entity:
            return self.flow_value
        now = now or dt_util.utcnow()
        if self.last_flow is None or now - self.last_flow > timedelta(minutes=3):
            return 0.0
        return self.est_flow

    def _mark_flow(self, now: datetime, excluded: bool = False) -> None:
        if not self.flow_recent(now):
            self.flow_since = now
        self.last_flow = now
        if excluded:
            return
        # Unexplained flow: the basis for leak detection
        if self.leak_last is None or now - self.leak_last >= self.flow_window:
            self.leak_since = now
        self.leak_last = now

    # ------------------------------------------------------------- exclusion
    @property
    def exclude_entities(self) -> list[str]:
        value = self.opt(CONF_EXCLUDE_ENTITIES) or []
        if isinstance(value, str):
            value = [value] if value else []
        return list(value)

    def _entity_active(self, entity_id: str | None) -> bool:
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is not None and str(state.state).lower() not in INACTIVE_STATES

    def excluded_entities_active(self) -> list[str]:
        return [e for e in self.exclude_entities if self._entity_active(e)]

    def excluded_active(self, now: datetime | None = None) -> bool:
        """Known usage (garden irrigation, hot tub refill...) is running or just stopped."""
        now = now or dt_util.utcnow()
        if self.excluded_entities_active():
            self.excluded_until = now + self._minutes(CONF_EXCLUDE_GRACE)
            return True
        return self.excluded_until is not None and now < self.excluded_until

    def _add_excluded_usage(self, now: datetime, liters: float) -> None:
        day = dt_util.as_local(now).date().isoformat()
        if self.excluded_usage.get("day") != day:
            self.excluded_usage = {"day": day, "liters": 0.0}
        self.excluded_usage["liters"] = round(self.excluded_usage["liters"] + liters, 1)

    def excluded_today(self) -> float:
        day = dt_util.now().date().isoformat()
        if self.excluded_usage.get("day") != day:
            return 0.0
        return self.excluded_usage["liters"]

    # ---------------------------------------------------------------- away
    @property
    def presence_entity(self) -> str | None:
        return self._entity(CONF_PRESENCE_ENTITY)

    @property
    def is_away(self) -> bool:
        if self.vacation:
            return True
        entity = self.presence_entity
        if not entity:
            return False
        state = self.hass.states.get(entity)
        if state is None or state.state in BAD_STATES:
            return False
        if entity.startswith("zone."):
            try:
                return float(state.state) == 0
            except ValueError:
                return False
        return state.state not in ("home", "on")

    @property
    def away_leak_duration(self) -> timedelta:
        return self._minutes(CONF_AWAY_LEAK_DURATION)

    def away_leak(self, now: datetime | None = None) -> bool:
        return self.is_away and self.continuous_flow(now) >= self.away_leak_duration

    async def async_set_vacation(self, on: bool) -> None:
        self.vacation = on
        await self._async_save()
        self._notify_listeners()

    # ---------------------------------------------------------------- frost
    @property
    def outdoor_temp(self) -> float | None:
        entity = self._entity(CONF_OUTDOOR_TEMP_ENTITY)
        if not entity:
            return None
        state = self.hass.states.get(entity)
        try:
            return float(state.state) if state else None
        except ValueError:
            return None

    def _frost_check(self) -> None:
        temp = self.outdoor_temp
        if temp is None:
            return
        limit = self._num(CONF_FROST_TEMP)
        if not self.frost_active and temp <= limit:
            self.frost_active = True
            self.frost_notified = False
            self.tap_notified = False
            self._schedule_save()
        elif self.frost_active and temp > limit + 1:
            self.frost_active = False
            self._schedule_save()
        if not self.frost_active:
            return
        tap = self._entity(CONF_OUTDOOR_TAP_ENTITY)
        if not self.frost_notified:
            self.frost_notified = True
            self.hass.async_create_task(self._async_frost_alert(temp, tap_open=False))
        if tap and self._entity_active(tap) and not self.tap_notified:
            self.tap_notified = True
            self.hass.async_create_task(self._async_frost_alert(temp, tap_open=True))

    # --------------------------------------------------------------- periods
    async def _async_init_period_starts(self) -> None:
        """Derive the current period usage from recorder statistics on first start."""
        now = dt_util.utcnow()
        usage: dict[str, float] = dict.fromkeys(PERIODS, 0.0)
        try:
            stats = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period,
                self.hass,
                dt_util.as_utc(period_start("year", now)),
                None,
                {self.meter_entity},
                "day",
                {"volume": "m³"},
                {"change"},
            )
            for row in stats.get(self.meter_entity, []):
                change = row.get("change")
                if change is None:
                    continue
                start = dt_util.utc_from_timestamp(row["start"])
                for period in PERIODS:
                    if start >= dt_util.as_utc(period_start(period, now)):
                        usage[period] += change
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Could not read statistics for %s, starting periods at 0", self.meter_entity)
            usage = dict.fromkeys(PERIODS, 0.0)
        for period in PERIODS:
            self.period_starts[period] = {
                "key": period_key(period, now),
                "value": round((self.reading or 0) - usage[period], 6),
            }
        await self._async_save()

    def _rollover(self, now: datetime) -> None:
        if self.reading is None:
            return
        changed = False
        for period in PERIODS:
            key = period_key(period, now)
            current = self.period_starts.get(period)
            if current is None or current.get("key") != key:
                self.period_starts[period] = {"key": key, "value": self.reading}
                changed = True
        if changed:
            self._schedule_save()

    def usage(self, period: str) -> float | None:
        start = self.period_starts.get(period)
        if self.reading is None or start is None:
            return None
        return round(max(self.reading - start["value"], 0.0), 4)

    # -------------------------------------------------------------- sessions
    def _start_session(self, now: datetime, start_reading: float) -> None:
        self.session = {
            "start": now,
            "start_reading": start_reading,
            "last_activity": now,
            "accounted": now,
            "active_s": 0.0,
            "hot_s": 0.0,
            "gas_start": self.gas_reading() if self.gas_mode == GAS_METER else None,
        }

    def _account(self, now: datetime) -> None:
        """Add elapsed active (and hot water) time to the open session."""
        s = self.session
        if s is None:
            return
        elapsed = (now - s["accounted"]).total_seconds()
        s["accounted"] = now
        if elapsed <= 0:
            return
        if self.flow_entity:
            active = self.flow_on
        else:
            active = (now - s["last_activity"]) <= timedelta(seconds=90)
        if active:
            s["active_s"] += elapsed
            if self.hot_on:
                s["hot_s"] += elapsed

    def current_session_volume(self) -> float:
        if self.session is None or self.reading is None:
            return 0.0
        return round(max(self.reading - self.session["start_reading"], 0.0) * 1000, 1)

    def current_session_duration(self) -> float:
        return round(self.session["active_s"], 0) if self.session else 0.0

    @property
    def last_session(self) -> dict[str, Any] | None:
        return self.sessions[-1] if self.sessions else None

    def sessions_today(self) -> list[dict[str, Any]]:
        today = dt_util.now().date()
        return [
            s for s in self.sessions
            if (end := _dt(s["end"])) is not None and dt_util.as_local(end).date() == today
        ]

    def _finish_session(self, now: datetime) -> None:
        s = self.session
        self.session = None
        if s is None or self.reading is None:
            return
        volume = round(max(self.reading - s["start_reading"], 0.0) * 1000, 1)
        if volume < self._num(CONF_MIN_SESSION_VOLUME):
            return
        duration = max(s["active_s"], 1.0)
        if not self.flow_entity:
            # Pulse meters without a flow sensor: use first to last activity, at least 1 min
            duration = max((s["last_activity"] - s["start"]).total_seconds(), 60.0)
        record = {
            "start": _iso(s["start"]),
            "end": _iso(s["last_activity"]),
            "volume": volume,
            "duration": round(duration),
            "avg_flow": round(volume / (duration / 60), 2),
            "hot_water_pct": round(100 * s["hot_s"] / duration, 1) if self.hot_water_entity else None,
            "excluded": bool(s.get("excluded")),
        }
        self._track_appliances(now)
        record["type"] = self.classify(record, s["start"], s["last_activity"])
        if record["type"] == "shower":
            self._shower(now, record, s.get("gas_start"))
        self._add_day_stats(record)
        self.sessions.append(record)
        self.sessions = self.sessions[-MAX_SESSIONS_KEPT:]
        self.hass.bus.async_fire(f"{DOMAIN}_session", {**record, "entry_id": self.entry.entry_id})
        if not record["excluded"]:
            self._toilet_check(now, record)
        self._schedule_save()

    # ----------------------------------------------------------------- prices
    def _price(self, mode_key: str, fixed_key: str, entity_key: str) -> float | None:
        """Price per m³: a fixed price (None when 0) or the state of a price sensor."""
        if self.opt(mode_key) == PRICE_SENSOR:
            entity = self._entity(entity_key)
            state = self.hass.states.get(entity) if entity else None
            if state is None:
                return None
            try:
                value = float(state.state)
            except ValueError:
                return None
            unit = str(state.attributes.get("unit_of_measurement") or "").strip().lower()
            if unit.endswith("/l"):
                value *= 1000
            return value
        value = self._num(fixed_key)
        return value if value > 0 else None

    def _price_configured(self, mode_key: str, fixed_key: str, entity_key: str) -> bool:
        if self.opt(mode_key) == PRICE_SENSOR:
            return bool(self._entity(entity_key))
        return self._num(fixed_key) > 0

    @property
    def water_price(self) -> float | None:
        return self._price(CONF_PRICE_MODE, CONF_WATER_PRICE, CONF_WATER_PRICE_ENTITY)

    @property
    def gas_price(self) -> float | None:
        return self._price(CONF_GAS_PRICE_MODE, CONF_GAS_PRICE, CONF_GAS_PRICE_ENTITY)

    @property
    def costs_enabled(self) -> bool:
        return self._price_configured(CONF_PRICE_MODE, CONF_WATER_PRICE, CONF_WATER_PRICE_ENTITY)

    @property
    def gas_enabled(self) -> bool:
        return self._price_configured(CONF_GAS_PRICE_MODE, CONF_GAS_PRICE, CONF_GAS_PRICE_ENTITY)

    @property
    def currency(self) -> str:
        return self.hass.config.currency

    # ------------------------------------------------------------------ costs
    def _update_costs(self) -> None:
        """Add the usage since the last update to each period, at the current price.

        Works the same for a fixed price and a price sensor; usage while Home Assistant
        was down is priced at the first price seen afterwards.
        """
        price = self.water_price
        if price is None or self.reading is None:
            return
        for period in PERIODS:
            used = self.usage(period)
            start = self.period_starts.get(period)
            if used is None or start is None:
                continue
            current = self.costs.get(period)
            if current is None or current.get("key") != start["key"]:
                if period == "day" and current is not None:
                    # Keep the final costs of the finished day for the weekly report
                    stats = self._day(current["key"])
                    stats["cost"] = round(current["cost"] + self.fixed_daily(), 4)
                # New period, or first time: price what was used so far
                self.costs[period] = {"key": start["key"], "cost": round(used * price, 4), "usage": used}
                continue
            delta = used - current["usage"]
            if delta > 0:
                current["cost"] = round(current["cost"] + delta * price, 4)
            current["usage"] = used

    @property
    def fixed_yearly(self) -> float:
        return self._num(CONF_WATER_FIXED_YEARLY)

    @property
    def water_price_source(self) -> str:
        if self.opt(CONF_PRICE_MODE) == PRICE_SENSOR:
            return self._entity(CONF_WATER_PRICE_ENTITY) or ""
        return "fixed"

    def fixed_daily(self, now: datetime | None = None) -> float:
        yearly = self._num(CONF_WATER_FIXED_YEARLY)
        if yearly <= 0:
            return 0.0
        year = dt_util.as_local(now or dt_util.utcnow()).year
        days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
        return yearly / days

    def fixed_cost(self, period: str, now: datetime | None = None) -> float:
        """Pro rata fixed charge: one daily share for each started day of the period."""
        now = now or dt_util.utcnow()
        local = dt_util.as_local(now).date()
        start = dt_util.as_local(period_start(period, now)).date()
        return round(self.fixed_daily(now) * ((local - start).days + 1), 4)

    def usage_cost(self, period: str) -> float | None:
        current = self.costs.get(period)
        start = self.period_starts.get(period)
        if current is None or start is None or current.get("key") != start["key"]:
            return None
        return current["cost"]

    def cost(self, period: str) -> float | None:
        if not self.costs_enabled:
            return None
        variable = self.usage_cost(period)
        if variable is None:
            return None
        return round(variable + self.fixed_cost(period), 2)

    # ---------------------------------------------------------------- showers
    @property
    def gas_mode(self) -> str:
        return self.opt(CONF_GAS_MODE)

    def gas_reading(self) -> float | None:
        entity = self._entity(CONF_GAS_METER_ENTITY)
        state = self.hass.states.get(entity) if entity else None
        if state is None or state.state in BAD_STATES:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        unit = state.attributes.get("unit_of_measurement")
        if unit and unit != "m³":
            try:
                value = VolumeConverter.convert(value, unit, "m³")
            except Exception:  # noqa: BLE001 - unknown unit, keep raw value
                pass
        return value

    def is_shower(self, record: dict[str, Any]) -> bool:
        """Hot water tap session above the minimum volume, duration and hot share."""
        hot = record.get("hot_water_pct")
        return (
            self.hot_water_entity is not None
            and hot is not None
            and not record.get("excluded")
            and hot >= self._num(CONF_SHOWER_MIN_HOT)
            and record["volume"] >= self._num(CONF_SHOWER_MIN_VOLUME)
            and record["duration"] >= self._num(CONF_SHOWER_MIN_DURATION) * 60
        )

    def calculated_gas(self, volume: float, hot_pct: float) -> float:
        """m³ gas to heat the hot share of the water from cold to shower temperature."""
        delta_t = max(self._num(CONF_SHOWER_TEMP) - self._num(CONF_COLD_TEMP), 0.0)
        mj = volume * hot_pct / 100 * delta_t * WATER_HEAT_KJ_PER_L_K / 1000
        efficiency = max(self._num(CONF_BOILER_EFFICIENCY), 1.0) / 100
        return round(mj / (GAS_MJ_PER_M3 * efficiency), 4)

    def _shower_costs(self, record: dict[str, Any]) -> None:
        water_price = self.water_price
        record["water_cost"] = (
            round(record["volume"] / 1000 * water_price, 4) if water_price is not None else None
        )
        gas_price = self.gas_price
        gas = record.get("gas_m3")
        record["gas_cost"] = round(gas * gas_price, 4) if gas is not None and gas_price is not None else None
        parts = [v for v in (record["water_cost"], record["gas_cost"]) if v is not None]
        record["cost"] = round(sum(parts), 2) if parts else None

    def _shower(self, now: datetime, record: dict[str, Any], gas_start: float | None) -> None:
        record["shower"] = True
        record["gas_method"] = self.gas_mode
        if self.gas_mode == GAS_METER:
            record["gas_m3"] = None
            record["gas_pending"] = True
            self.gas_pending.append(
                {
                    "end": record["end"],
                    "gas_start": gas_start,
                    "until": _iso(now + self._minutes(CONF_GAS_METER_DELAY)),
                }
            )
        else:
            record["gas_m3"] = self.calculated_gas(record["volume"], record["hot_water_pct"])
        self._shower_costs(record)
        self.showers.append(record)
        self.showers = self.showers[-MAX_SHOWERS_KEPT:]
        if not record.get("gas_pending"):
            self._add_shower_cost(record)
            self.hass.bus.async_fire(f"{DOMAIN}_shower", {**record, "entry_id": self.entry.entry_id})

    def _gas_pending_check(self, now: datetime) -> None:
        """Gas meters update slowly: read the meter a few minutes after the shower."""
        if not self.gas_pending:
            return
        due = [p for p in self.gas_pending if (_dt(p["until"]) or now) <= now]
        if not due:
            return
        self.gas_pending = [p for p in self.gas_pending if p not in due]
        current = self.gas_reading()
        for pending in due:
            start = pending.get("gas_start")
            gas = round(current - start, 4) if current is not None and start is not None else None
            if gas is not None and gas < 0:
                gas = None
            for record in (*self.showers, *self.sessions):
                if record.get("end") == pending["end"] and record.get("gas_pending"):
                    record["gas_m3"] = gas
                    record["gas_pending"] = False
                    self._shower_costs(record)
            shower = next((r for r in reversed(self.showers) if r.get("end") == pending["end"]), None)
            if shower is not None:
                self._add_shower_cost(shower)
                self.hass.bus.async_fire(f"{DOMAIN}_shower", {**shower, "entry_id": self.entry.entry_id})
        self._schedule_save()

    @property
    def last_shower(self) -> dict[str, Any] | None:
        return self.showers[-1] if self.showers else None

    # ------------------------------------------------------------ appliances
    def _appliance_entity(self, key: str) -> str | None:
        value = self.opt(key)
        return value if value and value != NO_ENTITY else None

    def _power(self, entity: str) -> float | None:
        state = self.hass.states.get(entity)
        try:
            return float(state.state) if state else None
        except ValueError:
            return None

    def _track_appliances(self, now: datetime) -> None:
        """Remember when washer and dishwasher draw power (start and last moment of a run)."""
        for name, entity_key, power_key in (
            ("washer", CONF_WASHER_ENTITY, CONF_WASHER_POWER),
            ("dishwasher", CONF_DISHWASHER_ENTITY, CONF_DISHWASHER_POWER),
        ):
            entity = self._appliance_entity(entity_key)
            if entity is None:
                continue
            power = self._power(entity)
            if power is None or power <= self._num(power_key):
                continue
            run = self.appliance_on.get(name)
            if run is None or now - run["last"] > self._minutes(CONF_APPLIANCE_GRACE):
                self.appliance_on[name] = {"start": now, "last": now}
            else:
                run["last"] = now

    def appliance_running(self, name: str, now: datetime | None = None) -> bool:
        run = self.appliance_on.get(name)
        now = now or dt_util.utcnow()
        return run is not None and now - run["last"] <= self._minutes(CONF_APPLIANCE_GRACE)

    def _appliance_during(self, name: str, start: datetime, end: datetime) -> bool:
        run = self.appliance_on.get(name)
        if run is None:
            return False
        grace = self._minutes(CONF_APPLIANCE_GRACE)
        return run["start"] <= end and run["last"] + grace >= start

    def classify(self, record: dict[str, Any], start: datetime, end: datetime) -> str:
        """Shower, toilet, washer, dishwasher, known usage or other tap use."""
        if record.get("excluded"):
            return "known"
        if self._appliance_during("washer", start, end):
            return "washer"
        if self._appliance_during("dishwasher", start, end):
            return "dishwasher"
        if self.is_shower(record):
            return "shower"
        hot = record.get("hot_water_pct") or 0
        if (
            hot < 10
            and self._num(CONF_FLUSH_MIN_VOLUME) <= record["volume"] <= self._num(CONF_FLUSH_MAX_VOLUME)
            and record["duration"] <= self._num(CONF_FLUSH_MAX_DURATION)
        ):
            return "toilet"
        return "tap"

    # ------------------------------------------------------------ day stats
    def _day(self, day: str) -> dict[str, Any]:
        stats = self.day_stats.setdefault(day, {"types": {}, "shower_cost": 0.0})
        if len(self.day_stats) > 62:
            for old in sorted(self.day_stats)[:-62]:
                del self.day_stats[old]
        return stats

    def _add_day_stats(self, record: dict[str, Any]) -> None:
        day = dt_util.as_local(_dt(record["end"])).date().isoformat()
        types = self._day(day)["types"]
        entry = types.setdefault(record["type"], {"count": 0, "liters": 0.0})
        entry["count"] += 1
        entry["liters"] = round(entry["liters"] + record["volume"], 1)

    def _add_shower_cost(self, record: dict[str, Any]) -> None:
        if record.get("cost") is None:
            return
        day = dt_util.as_local(_dt(record["end"])).date().isoformat()
        stats = self._day(day)
        stats["shower_cost"] = round(stats.get("shower_cost", 0.0) + record["cost"], 4)

    def types_today(self) -> dict[str, dict[str, Any]]:
        today = dt_util.now().date().isoformat()
        return self.day_stats.get(today, {}).get("types", {})

    # --------------------------------------------------------- weekly report
    @callback
    def _handle_report_time(self, now: datetime) -> None:
        if not self.opt(CONF_REPORT_ENABLED):
            return
        if WEEKDAYS[dt_util.as_local(now).weekday()] != self.opt(CONF_REPORT_WEEKDAY):
            return
        self.hass.async_create_task(self.async_send_report())

    async def async_send_report(self) -> None:
        message = await self.async_build_report()
        self.last_report = _iso(dt_util.utcnow())
        await self._async_save()
        self.hass.bus.async_fire(
            f"{DOMAIN}_report", {"entry_id": self.entry.entry_id, "message": message}
        )
        await self._async_send(message)
        self._notify_listeners()

    async def async_build_report(self) -> str:
        """Report over the last 7 complete days."""
        today = dt_util.start_of_local_day()
        first = (today - timedelta(days=7)).date()
        days = [(first + timedelta(days=i)).isoformat() for i in range(7)]
        prev_days = [(first - timedelta(days=7 - i)).isoformat() for i in range(7)]
        money = "€" if self.currency == "EUR" else f"{self.currency} "
        lines = [f"📊 Weekrapport water ({first:%d-%m} t/m {(today - timedelta(days=1)):%d-%m})"]

        if self.opt(CONF_REPORT_USAGE):
            try:
                history = {d["date"]: d["usage"] for d in await self.async_fetch_days(14)}
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Could not read statistics for the weekly report")
                history = {}
            this = [history[d] for d in days if d in history]
            prev = [history[d] for d in prev_days if d in history]
            if this:
                total = sum(this) * 1000
                line = f"💧 Verbruik: {_liters(total)} L (gem. {_liters(total / len(this))} L/dag)"
                if len(prev) == 7 and sum(prev) > 0:
                    pct = (sum(this) - sum(prev)) / sum(prev) * 100
                    line += f"\n    Week ervoor: {_liters(sum(prev) * 1000)} L ({pct:+.0f}%)"
                lines.append(line)
            else:
                lines.append("💧 Verbruik: nog geen gegevens")

        if self.opt(CONF_REPORT_COSTS) and self.costs_enabled:
            known = [self.day_stats[d]["cost"] for d in days if "cost" in self.day_stats.get(d, {})]
            showers = sum(self.day_stats.get(d, {}).get("shower_cost", 0.0) for d in days)
            if known:
                line = f"💶 Kosten: {money}{_euro(sum(known))}"
                if len(known) < 7:
                    line += f" (over {len(known)} dagen)"
                if showers:
                    line += f" · douches {money}{_euro(showers)}"
                lines.append(line)
            else:
                lines.append("💶 Kosten: nog geen volledige dag")

        if self.opt(CONF_REPORT_SESSIONS):
            totals: dict[str, dict[str, float]] = {}
            for d in days:
                for kind, value in self.day_stats.get(d, {}).get("types", {}).items():
                    t = totals.setdefault(kind, {"count": 0, "liters": 0.0})
                    t["count"] += value["count"]
                    t["liters"] += value["liters"]
            if totals:
                lines.append("🚿 Tapbeurten:")
                for kind in SESSION_TYPES:
                    if kind in totals:
                        t = totals[kind]
                        lines.append(
                            f"    {TYPE_LABELS[kind]}: {int(t['count'])}× · {_liters(t['liters'])} L"
                        )
            else:
                lines.append("🚿 Tapbeurten: geen")

        if self.opt(CONF_REPORT_ALERTS):
            start = dt_util.as_utc(today - timedelta(days=7))
            end = dt_util.as_utc(today)
            counts: dict[str, int] = {}
            for alert in self.alert_log:
                ts = _dt(alert["ts"])
                if ts is not None and start <= ts < end:
                    counts[alert["type"]] = counts.get(alert["type"], 0) + 1
            if counts:
                lines.append(
                    "🔔 Meldingen: "
                    + ", ".join(f"{ALERT_LABELS.get(k, k)} {v}×" for k, v in counts.items())
                )
            else:
                lines.append("🔔 Meldingen: geen ✅")
        return "\n".join(lines)

    # ---------------------------------------------------------------- toilet
    @property
    def toilet_leak(self) -> bool:
        return self.toilet_since is not None

    def _toilet_check(self, now: datetime, record: dict[str, Any]) -> None:
        if not self.opt(CONF_TOILET_ENABLED):
            return
        vol = record["volume"]
        if not self._num(CONF_TOILET_MIN_VOLUME) <= vol <= self._num(CONF_TOILET_MAX_VOLUME):
            return
        if self.opt(CONF_TOILET_ONLY_NIGHT) and not self.in_night(now):
            return
        window_start = now - self._minutes(CONF_TOILET_WINDOW)
        self.toilet_events = [
            e for e in self.toilet_events if _dt(e["ts"]) and _dt(e["ts"]) >= window_start
        ]
        self.toilet_events.append({"ts": _iso(now), "volume": vol})
        tol = self._num(CONF_TOILET_TOLERANCE)
        similar = [e for e in self.toilet_events if abs(e["volume"] - vol) <= tol]
        if len(similar) >= int(self._num(CONF_TOILET_REPEAT)) and not self.toilet_leak:
            self.toilet_since = now
            # A continuous leak already alerted tonight covers this: no second message
            already = self.leak(now) or self.night_notified == self._night_key(now)
            self.hass.async_create_task(self._async_toilet_alert(similar, notify=not already))

    def _toilet_clear_check(self, now: datetime) -> None:
        if not self.toilet_leak:
            return
        last = max((_dt(e["ts"]) for e in self.toilet_events), default=self.toilet_since)
        if now - last >= self._minutes(CONF_TOILET_CLEAR):
            self.toilet_since = None
            self.toilet_events = []
            self._schedule_save()

    # ------------------------------------------------------------- flow/leak
    @property
    def test_active(self) -> bool:
        return self.test_until is not None and dt_util.utcnow() < self.test_until

    def flow_recent(self, now: datetime | None = None) -> bool:
        now = now or dt_util.utcnow()
        if self.test_active:
            return True
        return self.last_flow is not None and now - self.last_flow < self.flow_window

    def continuous_flow(self, now: datetime | None = None) -> timedelta:
        now = now or dt_util.utcnow()
        if self.test_active:
            return self.leak_duration
        if self.leak_last is None or self.leak_since is None:
            return timedelta(0)
        if now - self.leak_last >= self.flow_window:
            return timedelta(0)
        return now - self.leak_since

    def leak(self, now: datetime | None = None) -> bool:
        return self.continuous_flow(now) >= self.leak_duration

    def in_night(self, now: datetime | None = None) -> bool:
        local = dt_util.as_local(now or dt_util.utcnow())
        return in_window(local.time(), self.night_start, self.night_end)

    def _night_key(self, now: datetime) -> str:
        local = dt_util.as_local(now)
        night_date: date = local.date()
        if self.night_start > self.night_end and local.time() < self.night_end:
            night_date -= timedelta(days=1)
        return night_date.isoformat()

    # ---------------------------------------------------------------- health
    @property
    def health_ok(self) -> bool:
        return self.meter_ok

    def _health_check(self, now: datetime) -> None:
        grace = self._minutes(CONF_HEALTH_GRACE)
        if not self.meter_ok and self.meter_bad_since and now - self.meter_bad_since >= grace:
            if not self.health_notified:
                self.health_notified = True
                self.hass.async_create_task(self._async_health_alert(False))
        elif self.meter_ok and self.health_notified:
            self.health_notified = False
            self.hass.async_create_task(self._async_health_alert(True))

    # ------------------------------------------------------------------ tick
    @callback
    def _handle_tick(self, now: datetime) -> None:
        now = dt_util.utcnow()
        self._rollover(now)
        self._update_costs()
        self._gas_pending_check(now)
        self._track_appliances(now)
        self._account(now)
        if (
            self.session is not None
            and not self.flow_on
            and now - self.session["last_activity"] >= self.gap_tolerance
        ):
            self._finish_session(now)
        self._toilet_clear_check(now)
        self._health_check(now)
        if self.test_until is not None and now >= self.test_until:
            self.test_until = None
        if not self.test_active and self.leak(now) and self.in_night(now):
            key = self._night_key(now)
            if self.night_notified != key:
                self.night_notified = key
                self.hass.async_create_task(self._async_night_alert())
        # Away / vacation: much stricter, any time of day
        if self.is_away:
            if self.away_since is None:
                self.away_since = now
                self._schedule_save()
            key = _iso(self.away_since)
            if not self.test_active and self.away_leak(now) and self.away_notified != key:
                self.away_notified = key
                self.hass.async_create_task(self._async_away_alert())
        elif self.away_since is not None:
            self.away_since = None
            self._schedule_save()
        self._frost_check()
        self._notify_listeners()

    # ---------------------------------------------------------- daily check
    @callback
    def _handle_daily_check(self, now: datetime) -> None:
        self.hass.async_create_task(self.async_daily_check(evaluate=True))

    async def async_fetch_days(self, days: int) -> list[dict[str, Any]]:
        """Return completed daily usage for the last `days` days, oldest first."""
        today = dt_util.start_of_local_day()
        stats = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            dt_util.as_utc(today - timedelta(days=days)),
            dt_util.as_utc(today),
            {self.meter_entity},
            "day",
            {"volume": "m³"},
            {"change"},
        )
        result = []
        for row in stats.get(self.meter_entity, []):
            end = dt_util.utc_from_timestamp(row["end"])
            if end > dt_util.as_utc(today) or row.get("change") is None:
                continue
            day = dt_util.as_local(dt_util.utc_from_timestamp(row["start"])).date()
            result.append({"date": day.isoformat(), "usage": round(row["change"], 4)})
        return result

    async def async_daily_check(self, evaluate: bool) -> None:
        """Refresh daily statistics and, once per day, evaluate the alarm streak."""
        ref_days = self.reference_days
        try:
            days = await self.async_fetch_days(
                max(ref_days + 1, int(self._num(CONF_WEEKDAY_WEEKS)) * 7 + 1, 31)
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Could not read statistics for %s", self.meter_entity)
            return

        self.history = days
        yesterday_date = (dt_util.start_of_local_day() - timedelta(days=1)).date().isoformat()
        last = days[-1] if days else None
        self.yesterday = last["usage"] if last and last["date"] == yesterday_date else None

        if self.opt(CONF_THRESHOLD_MODE) == MODE_WEEKDAY:
            ref_days = int(self._num(CONF_WEEKDAY_WEEKS))
            yday = date.fromisoformat(yesterday_date).weekday()
            same = [d["usage"] for d in days[:-1] if date.fromisoformat(d["date"]).weekday() == yday]
            reference = same[-ref_days:] if self.yesterday is not None else []
        else:
            reference = [d["usage"] for d in days[:-1]][-ref_days:] if self.yesterday is not None else []
        self.reference = reference
        if len(reference) == ref_days:
            self.average = round(sum(reference) / ref_days, 4)
            self.threshold = round(self.average * (1 + self.alarm_percentage / 100), 4)
        else:
            self.average = None
            self.threshold = None

        today_key = dt_util.now().date().isoformat()
        if evaluate and self.last_check != today_key:
            self.last_check = today_key
            if self.yesterday is not None and self.threshold is not None:
                if self.yesterday > self.threshold:
                    self.streak += 1
                else:
                    self.streak = 0
                    self.streak_notified = False
                if self.streak >= self.alarm_days and not self.streak_notified:
                    self.streak_notified = True
                    await self._async_abnormal_alert()
            if self.vacation and self.opt(CONF_VACATION_REPORT):
                await self._async_vacation_report()
            await self._async_save()

        self._notify_listeners()

    @property
    def abnormal(self) -> bool:
        return self.streak >= self.alarm_days

    # ----------------------------------------------------------------- valve
    @property
    def valve_closed(self) -> bool | None:
        if not self.valve_entity:
            return None
        state = self.hass.states.get(self.valve_entity)
        if state is None or state.state in BAD_STATES:
            return None
        return state.state in ("off", "closed", "closing")

    async def _async_close_valve(self, reason: str) -> bool:
        entity = self.valve_entity
        if not entity:
            return False
        domain = entity.split(".", 1)[0]
        if domain == "valve":
            service = ("valve", "close_valve")
        elif domain in ("switch", "input_boolean"):
            service = (domain, "turn_off")
        else:
            _LOGGER.warning("Unsupported valve entity %s", entity)
            return False
        try:
            await self.hass.services.async_call(
                service[0], service[1], {"entity_id": entity}, blocking=True
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Closing valve %s failed", entity)
            return False
        self.valve_closed_by = reason
        await self._async_save()
        return True

    # ---------------------------------------------------------- notifications
    def _fire(self, kind: str, **data: Any) -> None:
        if kind not in ("leak_test", "vacation_report", "meter_recovered"):
            self.alert_log.append({"ts": _iso(dt_util.utcnow()), "type": kind})
            self.alert_log = self.alert_log[-200:]
        self.hass.bus.async_fire(
            EVENT_ALERT, {"type": kind, "entry_id": self.entry.entry_id, **data}
        )

    async def _async_night_alert(self) -> None:
        await self._async_save()
        minutes = int(self.continuous_flow().total_seconds() // 60)
        closed = False
        if self.opt(CONF_VALVE_ON_LEAK):
            closed = await self._async_close_valve("night_leak")
        self._fire("night_leak", minutes=minutes, valve_closed=closed)
        if self.opt(CONF_NOTIFY_NIGHT_LEAK):
            await self._async_send(
                f"💧🚨 Er loopt al {minutes} minuten onafgebroken water.\n\n"
                f"Vandaag verbruikt: {round((self.usage('day') or 0) * 1000)} L\n"
                f"Meterstand: {(self.reading or 0):.3f} m³\n"
                + ("🔒 Hoofdkraan is automatisch dichtgezet.\n" if closed else "")
                + "\nControleer leidingen, kranen, toilet en apparaten."
            )

    async def _async_toilet_alert(self, similar: list[dict[str, Any]], notify: bool = True) -> None:
        await self._async_save()
        volumes = ", ".join(f"{e['volume']:g}" for e in similar)
        closed = False
        if self.opt(CONF_VALVE_ON_TOILET):
            closed = await self._async_close_valve("toilet")
        self._fire("toilet_leak", count=len(similar), volumes=[e["volume"] for e in similar],
                   valve_closed=closed)
        if notify and self.opt(CONF_NOTIFY_TOILET):
            await self._async_send(
                f"🚽💧 Mogelijk lekkend toilet: {len(similar)} gelijke kleine bijvullingen "
                f"binnen {int(self._num(CONF_TOILET_WINDOW))} minuten ({volumes} L).\n"
                + ("🔒 Hoofdkraan is automatisch dichtgezet.\n" if closed else "")
                + "\nControleer de vlotter en de spoelklep."
            )

    async def _async_away_alert(self) -> None:
        await self._async_save()
        minutes = int(self.continuous_flow().total_seconds() // 60)
        closed = False
        if self.opt(CONF_VALVE_ON_AWAY):
            closed = await self._async_close_valve("away_leak")
        reason = "vakantie" if self.vacation else "niemand thuis"
        self._fire("away_leak", minutes=minutes, vacation=self.vacation, valve_closed=closed)
        if self.opt(CONF_NOTIFY_AWAY):
            await self._async_send(
                f"🏠💧 Er loopt al {minutes} minuten water terwijl er {reason} is.\n\n"
                f"Stroming: {self.flow_rate() or 0:.1f} L/min\n"
                f"Vandaag verbruikt: {round((self.usage('day') or 0) * 1000)} L\n"
                + ("🔒 Hoofdkraan is automatisch dichtgezet.\n" if closed else "")
                + "\nControleer of dit klopt."
            )

    async def _async_vacation_report(self) -> None:
        ok = not (self.leak() or self.toilet_leak or self.abnormal)
        self._fire("vacation_report", yesterday=self.yesterday, ok=ok)
        liters = round((self.yesterday or 0) * 1000)
        await self._async_send(
            ("🏖️✅ Vakantiecheck: alles in orde." if ok else "🏖️⚠️ Vakantiecheck: let op!")
            + f"\nGisteren verbruikt: {liters} L"
            + (f" (waarvan {round(self.excluded_today())} L bekend verbruik vandaag)" if self.excluded_today() else "")
            + ("\n🚨 Lek actief" if self.leak() else "")
            + ("\n🚽 Toilet lekt mogelijk" if self.toilet_leak else "")
        )

    async def _async_frost_alert(self, temp: float, tap_open: bool) -> None:
        await self._async_save()
        self._fire("frost_tap_open" if tap_open else "frost", temperature=temp)
        if not self.opt(CONF_NOTIFY_FROST):
            return
        if tap_open:
            await self._async_send(
                f"🥶🚰 Het vriest ({temp:.1f} °C) en de buitenkraan staat open! "
                "Zet hem dicht en tap de leiding af om bevriezen te voorkomen."
            )
        else:
            await self._async_send(
                f"🥶 Het gaat vriezen ({temp:.1f} °C). Denk aan de buitenkraan: dicht en aftappen."
            )

    async def _async_abnormal_alert(self) -> None:
        self._fire("abnormal_usage", days=self.streak, yesterday=self.yesterday,
                   threshold=self.threshold)
        if self.opt(CONF_NOTIFY_ABNORMAL):
            await self._async_send(
                f"💧⚠️ Waterverbruik al {self.streak} dagen achter elkaar boven de alarmdrempel.\n\n"
                f"Gisteren: {self.yesterday:.3f} m³\n"
                f"Drempel: {self.threshold:.3f} m³\n"
                f"Gemiddelde {self.reference_days} dagen: {self.average:.3f} m³\n\n"
                "Controleer op onnodig verbruik of een lekkage."
            )

    async def _async_health_alert(self, recovered: bool) -> None:
        await self._async_save()
        self._fire("meter_recovered" if recovered else "meter_unavailable")
        if self.opt(CONF_NOTIFY_HEALTH):
            if recovered:
                await self._async_send("✅ Watermeter is weer bereikbaar, lekbewaking werkt weer.")
            else:
                await self._async_send(
                    f"📡⚠️ Watermeter ({self.meter_entity}) is al "
                    f"{int(self._num(CONF_HEALTH_GRACE))} minuten niet bereikbaar. "
                    "Lekbewaking werkt niet tot de meter terug is."
                )

    async def _async_send(self, message: str) -> None:
        action = (self.opt(CONF_NOTIFY_ACTION) or "").strip()
        target = (self.opt(CONF_NOTIFY_TARGET) or "").strip()
        if not action or "." not in action:
            return
        domain, service = action.split(".", 1)
        data: dict[str, Any] = {"message": message}
        service_target: dict[str, Any] | None = None
        if target:
            if action == "notify.send_message":
                service_target = {"entity_id": target}
            else:
                data["target"] = target
        try:
            await self.hass.services.async_call(
                domain, service, data, target=service_target, blocking=False
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Sending notification via %s failed", action)

    # ----------------------------------------------------------------- actions
    async def async_send_test(self) -> None:
        await self._async_send("💧 Testmelding van Waterbewaking.")

    async def async_reset_streak(self) -> None:
        self.streak = 0
        self.streak_notified = False
        self.toilet_since = None
        self.toilet_events = []
        self.valve_closed_by = None
        await self._async_save()
        self._notify_listeners()

    async def async_start_leak_test(self) -> None:
        """Simulate a leak for a few minutes and send the alert, without closing the valve."""
        self.test_until = dt_util.utcnow() + timedelta(minutes=TEST_DURATION_MINUTES)
        self._fire("leak_test")
        await self._async_send(
            "🧪💧 TEST lekalarm: zo ziet een melding van onafgebroken stroming eruit. "
            f"De lek-sensor staat {TEST_DURATION_MINUTES} minuten aan; de hoofdkraan wordt niet bediend."
        )
        self._notify_listeners()

    async def async_stop_leak_test(self) -> None:
        self.test_until = None
        self._notify_listeners()
