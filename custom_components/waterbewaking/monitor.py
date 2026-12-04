"""Core logic for Waterbewaking."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import logging
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .costs import CostsMixin
from .messages import resolve_language, text
from .recognition import RecognitionMixin
from .report import ReportMixin
from .settings import SETTING_KEYS
from .util import (
    BAD_STATES,
    MAX_SHOWERS_KEPT,
    PERIODS,
    _dt,
    _iso,
    _parse_time,
    in_window,
    period_key,
    period_start,
)
from .const import (
    CUSTOM,
    PRESET_KEYS,
    PRESETS,
    CONF_REPORT_TIME,
    GAS_METER,
    CONF_AWAY_LEAK_DURATION,
    CONF_AWAY_MIN_VOLUME,
    CONF_MESSAGE_LANGUAGE,
    IDLE_TICK_SECONDS,
    SAVE_DELAY_SECONDS,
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


class WaterMonitor(CostsMixin, RecognitionMixin, ReportMixin):
    """Tracks usage, sessions, averages and leaks for one water meter."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[Callable[[], None]] = []
        self._setting_listeners: list[Callable[[], None]] = []
        self._options: dict[str, Any] | None = None
        self._tick_unsub: CALLBACK_TYPE | None = None
        self._tick_fast: bool = False
        self._today_cache: tuple[Any, list[dict[str, Any]]] | None = None
        self.notify_failed: str | None = None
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
        self.leak_liters: float = 0.0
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
        """Effective options. Cached: this is read many times on every update."""
        if self._options is None:
            opts = self._raw_options()
            for selector, levels in PRESETS.items():
                if opts.get(selector) in levels:
                    opts.update(levels[opts[selector]])
            self._options = opts
        return self._options

    @callback
    def invalidate_options(self) -> None:
        self._options = None

    def _raw_options(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.entry.data, **self.entry.options, **self.settings}

    def setting(self, key: str) -> Any:
        return self.opt(key)

    async def async_set_setting(self, key: str, value: Any) -> None:
        """Change a setting from its configuration entity; applies without a reload."""
        costs_before = (self.costs_enabled, self.gas_enabled)
        selector = PRESET_KEYS.get(key)
        if selector is not None and self.opt(selector) != CUSTOM:
            # Changing a number that a sensitivity level controls: switch to custom,
            # starting from the values of the current level
            self.settings.update(PRESETS[selector][self.opt(selector)])
            self.settings[selector] = CUSTOM
        self.settings[key] = value
        self.invalidate_options()
        await self._async_save()
        if key in ("check_time", "report_time"):
            self._register_timers()
        if (self.costs_enabled, self.gas_enabled) != costs_before:
            # Cost sensors are only created when a price is configured
            self.hass.config_entries.async_schedule_reload(self.entry.entry_id)
            return
        self._notify_setting_listeners()
        self._notify_listeners()

    def _migrate_settings(self) -> bool:
        """Take over values that earlier versions kept in the options flow."""
        legacy = {**self.entry.data, **self.entry.options}
        changed = False
        for key in SETTING_KEYS:
            if key not in self.settings and key in legacy:
                self.settings[key] = legacy[key]
                changed = True
        for selector, levels in PRESETS.items():
            if selector in self.settings:
                continue
            raw = self._raw_options()
            current = {k: float(raw[k]) for k in levels["normal"]}
            level = next(
                (name for name, values in levels.items()
                 if all(abs(current[k] - float(v)) < 1e-9 for k, v in values.items())),
                CUSTOM,
            )
            self.settings[selector] = level
            changed = True
        self.invalidate_options()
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
    def async_add_listener(
        self, update: Callable[[], None], settings: bool = False
    ) -> Callable[[], None]:
        """Register for updates. Setting entities only hear about changed settings."""
        listeners = self._setting_listeners if settings else self._listeners
        listeners.append(update)

        @callback
        def remove() -> None:
            listeners.remove(update)

        return remove

    @callback
    def _notify_listeners(self) -> None:
        for update in list(self._listeners):
            update()

    @callback
    def _notify_setting_listeners(self) -> None:
        for update in list(self._setting_listeners):
            update()

    # ------------------------------------------------------------- lifecycle
    async def async_start(self) -> None:
        stored = await self._store.async_load() or {}
        self.settings = stored.get("settings", {})
        self.invalidate_options()
        migrated = self._migrate_settings()
        if stored and CONF_MESSAGE_LANGUAGE not in self.settings:
            # Installs from before 1.6 always had Dutch messages: keep that
            self.settings[CONF_MESSAGE_LANGUAGE] = "nl"
            self.invalidate_options()
            migrated = True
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
        self.leak_liters = float(stored.get("leak_liters", 0.0))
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
        # Rarely changing sources: follow them directly so the slow tick costs nothing
        watched = {
            e
            for e in (
                self.presence_entity,
                self.valve_entity,
                self._entity(CONF_OUTDOOR_TAP_ENTITY),
                *self.exclude_entities,
            )
            if e
        }
        if watched:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, sorted(watched), self._handle_source_event
                )
            )
        self._register_timers()
        if migrated:
            await self._async_save()

        if self.reading is not None and not self.period_starts:
            await self._async_init_period_starts()

        await self.async_daily_check(evaluate=False)
        self._handle_tick(now)

    # ------------------------------------------------------------------ tick
    def _wants_fast_tick(self, now: datetime) -> bool:
        """Short interval only while something is going on; a slow one otherwise."""
        return bool(
            self.session is not None
            or self.test_active
            or self.gas_pending
            or self.flow_on
            or self.flow_recent(now)
        )

    def _schedule_tick(self, now: datetime, force_fast: bool = False) -> None:
        fast = force_fast or self._wants_fast_tick(now)
        if self._tick_unsub is not None:
            if fast == self._tick_fast or not fast:
                return
            self._tick_unsub()
        self._tick_fast = fast
        self._tick_unsub = async_call_later(
            self.hass, TICK_SECONDS if fast else IDLE_TICK_SECONDS, self._handle_tick
        )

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
        if self._tick_unsub is not None:
            self._tick_unsub()
            self._tick_unsub = None
        await self._async_save()

    async def _async_save(self) -> None:
        """Write now (alarms, settings, shutdown). Replaces a pending batched save."""
        await self._store.async_save(self._data_to_save())

    @callback
    def _data_to_save(self) -> dict[str, Any]:
        return (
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
                "leak_liters": self.leak_liters,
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
    def mark_dirty(self) -> None:
        self._schedule_save()

    def _schedule_save(self) -> None:
        """Routine changes: one write per batch instead of one per change."""
        self._store.async_delay_save(self._data_to_save, SAVE_DELAY_SECONDS)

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
        was_ok = self.meter_ok
        new = self._read_meter_state(event.data["new_state"], now)
        if new is None:
            self._notify_listeners()
            return
        if not was_ok:
            # Back after an outage: report it now, not at the next tick
            self._health_check(now)
        if old is not None and new > old:
            liters = (new - old) * 1000
            excluded = self.excluded_active(now)
            self._estimate_flow(now, liters)
            self._mark_flow(now, excluded, liters)
            self._leak_checks(now)
            self._schedule_tick(now, force_fast=True)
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
            self._schedule_tick(now, force_fast=True)
        elif self.session is not None:
            self.session["last_activity"] = now
        self._notify_listeners()

    @callback
    def _handle_source_event(self, event: Event[EventStateChangedData]) -> None:
        """Presence, valve, outdoor tap or known usage changed."""
        now = dt_util.utcnow()
        self._leak_checks(now)
        self._frost_check()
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
        self.est_flow = round(liters / minutes, 1)

    def flow_rate(self, now: datetime | None = None) -> float | None:
        """Current flow in L/min: the flow sensor when configured, else estimated."""
        if self.flow_entity:
            # One decimal: sensor jitter should not produce a new state every few seconds
            return round(self.flow_value, 1) if self.flow_value is not None else None
        now = now or dt_util.utcnow()
        if self.last_flow is None or now - self.last_flow > timedelta(minutes=3):
            return 0.0
        return self.est_flow

    def _mark_flow(self, now: datetime, excluded: bool = False, liters: float = 0.0) -> None:
        if not self.flow_recent(now):
            self.flow_since = now
        self.last_flow = now
        if excluded:
            return
        # Unexplained flow: the basis for leak detection
        if self.leak_last is None or now - self.leak_last >= self.flow_window:
            self.leak_since = now
            self.leak_liters = 0.0
        self.leak_last = now
        self.leak_liters = round(self.leak_liters + liters, 1)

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
        return (
            self.is_away
            and self.continuous_flow(now) >= self.away_leak_duration
            and self.continuous_volume(now) >= self._num(CONF_AWAY_MIN_VOLUME)
        )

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
        last = self.sessions[-1] if self.sessions else None
        key = (today, len(self.sessions), id(last))
        if self._today_cache is None or self._today_cache[0] != key:
            self._today_cache = (
                key,
                [
                    s for s in self.sessions
                    if (end := _dt(s["end"])) is not None
                    and dt_util.as_local(end).date() == today
                ],
            )
        return self._today_cache[1]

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
        # Only the span actually covered by meter steps counts. The flow window
        # bridges gaps between steps, but the quiet tail after the last step is
        # not flow: a single 1 L pulse must not grow into minutes of "flow".
        return self.leak_last - self.leak_since

    def continuous_volume(self, now: datetime | None = None) -> float:
        """Litres used during the current stretch of unexplained flow."""
        now = now or dt_util.utcnow()
        if self.test_active or self.leak_last is None:
            return 0.0 if not self.test_active else float("inf")
        if now - self.leak_last >= self.flow_window:
            return 0.0
        return self.leak_liters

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

    @callback
    def _handle_tick(self, now: datetime) -> None:
        now = dt_util.utcnow()
        self._tick_unsub = None
        try:
            self._tick(now)
        finally:
            # Always keep ticking, also when one round fails
            self._schedule_tick(now)

    def _tick(self, now: datetime) -> None:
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
        self._leak_checks(now)
        self._frost_check()
        self._notify_listeners()

    def _leak_checks(self, now: datetime) -> None:
        """Night leak and away leak; runs on every tick and on every meter step."""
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

    @property
    def language(self) -> str:
        return resolve_language(self.opt(CONF_MESSAGE_LANGUAGE), self.hass.config.language)

    def _t(self, key: str, **values: Any) -> str:
        return text(self.language, key, **values)

    def _today_liters(self) -> int:
        return round((self.usage("day") or 0) * 1000)

    async def _async_night_alert(self) -> None:
        await self._async_save()
        minutes = int(self.continuous_flow().total_seconds() // 60)
        closed = False
        if self.opt(CONF_VALVE_ON_LEAK):
            closed = await self._async_close_valve("night_leak")
        self._fire("night_leak", minutes=minutes, liters=self.leak_liters, valve_closed=closed)
        if self.opt(CONF_NOTIFY_NIGHT_LEAK):
            await self._async_send(
                self._t(
                    "night_leak",
                    minutes=minutes,
                    liters=f"{self.leak_liters:g}",
                    today=self._today_liters(),
                    reading=f"{(self.reading or 0):.3f}",
                    valve=self._t("valve_closed") if closed else "",
                )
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
                self._t(
                    "toilet_leak",
                    count=len(similar),
                    window=int(self._num(CONF_TOILET_WINDOW)),
                    volumes=volumes,
                    valve=self._t("valve_closed") if closed else "",
                )
            )

    async def _async_away_alert(self) -> None:
        await self._async_save()
        minutes = int(self.continuous_flow().total_seconds() // 60)
        closed = False
        if self.opt(CONF_VALVE_ON_AWAY):
            closed = await self._async_close_valve("away_leak")
        self._fire("away_leak", minutes=minutes, liters=self.leak_liters,
                   vacation=self.vacation, valve_closed=closed)
        if self.opt(CONF_NOTIFY_AWAY):
            await self._async_send(
                self._t(
                    "away_leak",
                    minutes=minutes,
                    liters=f"{self.leak_liters:g}",
                    reason=self._t("reason_vacation" if self.vacation else "reason_nobody"),
                    flow=f"{self.flow_rate() or 0:.1f}",
                    today=self._today_liters(),
                    valve=self._t("valve_closed") if closed else "",
                )
            )

    async def _async_vacation_report(self) -> None:
        ok = not (self.leak() or self.toilet_leak or self.abnormal)
        self._fire("vacation_report", yesterday=self.yesterday, ok=ok)
        liters = round((self.yesterday or 0) * 1000)
        await self._async_send(
            self._t("vacation_ok" if ok else "vacation_warn")
            + self._t("vacation_yesterday", liters=liters)
            + (
                self._t("vacation_known", liters=round(self.excluded_today()))
                if self.excluded_today()
                else ""
            )
            + (self._t("vacation_leak") if self.leak() else "")
            + (self._t("vacation_toilet") if self.toilet_leak else "")
        )

    async def _async_frost_alert(self, temp: float, tap_open: bool) -> None:
        await self._async_save()
        self._fire("frost_tap_open" if tap_open else "frost", temperature=temp)
        if not self.opt(CONF_NOTIFY_FROST):
            return
        await self._async_send(self._t("frost_tap" if tap_open else "frost", temp=f"{temp:.1f}"))

    async def _async_abnormal_alert(self) -> None:
        self._fire("abnormal_usage", days=self.streak, yesterday=self.yesterday,
                   threshold=self.threshold)
        if self.opt(CONF_NOTIFY_ABNORMAL):
            await self._async_send(
                self._t(
                    "abnormal",
                    days=self.streak,
                    yesterday=f"{self.yesterday:.3f}",
                    threshold=f"{self.threshold:.3f}",
                    reference_days=self.reference_days,
                    average=f"{self.average:.3f}",
                )
            )

    async def _async_health_alert(self, recovered: bool) -> None:
        await self._async_save()
        self._fire("meter_recovered" if recovered else "meter_unavailable")
        if self.opt(CONF_NOTIFY_HEALTH):
            if recovered:
                await self._async_send(self._t("meter_recovered"))
            else:
                await self._async_send(
                    self._t(
                        "meter_unavailable",
                        entity=self.meter_entity,
                        minutes=int(self._num(CONF_HEALTH_GRACE)),
                    )
                )

    async def _async_send(self, message: str) -> bool:
        """Send via the notify action. A failure is never silent: Home Assistant gets
        a repair issue and the message itself as a persistent notification."""
        action = (self.opt(CONF_NOTIFY_ACTION) or "").strip()
        target = (self.opt(CONF_NOTIFY_TARGET) or "").strip()
        if not action or "." not in action:
            return False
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
                domain, service, data, target=service_target, blocking=True
            )
        except Exception as err:  # noqa: BLE001 - any failure of a third-party action
            _LOGGER.error("Sending notification via %s failed: %s", action, err)
            await self._async_notify_failed(action, str(err) or type(err).__name__, message)
            return False
        if self.notify_failed is not None:
            self.notify_failed = None
            ir.async_delete_issue(self.hass, DOMAIN, self._notify_issue_id)
            self._notify_listeners()
        return True

    @property
    def _notify_issue_id(self) -> str:
        return f"notify_failed_{self.entry.entry_id}"

    async def _async_notify_failed(self, action: str, error: str, message: str) -> None:
        self.notify_failed = error
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._notify_issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="notify_failed",
            translation_placeholders={"action": action, "error": error},
        )
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": self._t("fallback_title"),
                    "message": self._t(
                        "fallback_body", action=action, error=error, message=message
                    ),
                    "notification_id": f"{DOMAIN}_{self.entry.entry_id}_fallback",
                },
                blocking=False,
            )
        except Exception:  # noqa: BLE001 - persistent_notification not loaded
            _LOGGER.debug("Could not create the fallback notification", exc_info=True)
        self._notify_listeners()

    # ----------------------------------------------------------------- actions
    async def async_send_test(self) -> None:
        await self._async_send(self._t("test"))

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
        await self._async_send(self._t("leak_test", minutes=TEST_DURATION_MINUTES))
        self._schedule_tick(dt_util.utcnow(), force_fast=True)
        self._notify_listeners()

    async def async_stop_leak_test(self) -> None:
        self.test_until = None
        self._notify_listeners()
