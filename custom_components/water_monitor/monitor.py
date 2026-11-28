"""Core logic for Water Monitor."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import logging
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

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
    DEFAULT_NIGHT_END,
    DEFAULT_NIGHT_START,
    DEFAULT_REFERENCE_DAYS,
    DOMAIN,
    EVENT_ALERT,
    STORAGE_VERSION,
    TICK_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

PERIODS = ("day", "week", "month", "year")


def _parse_time(value: str) -> time:
    parsed = dt_util.parse_time(value)
    if parsed is None:
        raise ValueError(f"Invalid time: {value}")
    return parsed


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
    local = dt_util.start_of_local_day(dt_util.as_local(moment))
    if period == "week":
        local = local - timedelta(days=local.weekday())
    elif period == "month":
        local = local.replace(day=1)
    elif period == "year":
        local = local.replace(month=1, day=1)
    return dt_util.start_of_local_day(local.date())


def in_window(now_time: time, start: time, end: time) -> bool:
    """Return True if now_time lies in [start, end), also across midnight."""
    if start == end:
        return False
    if start < end:
        return start <= now_time < end
    return now_time >= start or now_time < end


class WaterMonitor:
    """Tracks water usage, rolling averages and leaks for one meter."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []

        # Live values
        self.reading: float | None = None
        self.unit: str | None = None
        self.last_flow: datetime | None = None
        self.flow_since: datetime | None = None

        # Persisted values
        self.period_starts: dict[str, dict[str, Any]] = {}
        self.streak: int = 0
        self.streak_notified: bool = False
        self.last_check: str | None = None
        self.night_notified: str | None = None
        self.last_leak_alert: str | None = None

        # Daily statistics
        self.yesterday: float | None = None
        self.average: float | None = None
        self.threshold: float | None = None
        self.reference: list[float] = []
        self.history: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ config
    @property
    def options(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    @property
    def meter_entity(self) -> str:
        return self.options[CONF_METER_ENTITY]

    @property
    def alarm_percentage(self) -> float:
        return float(self.options.get(CONF_ALARM_PERCENTAGE, DEFAULT_ALARM_PERCENTAGE))

    @property
    def alarm_days(self) -> int:
        return int(self.options.get(CONF_ALARM_DAYS, DEFAULT_ALARM_DAYS))

    @property
    def reference_days(self) -> int:
        return int(self.options.get(CONF_REFERENCE_DAYS, DEFAULT_REFERENCE_DAYS))

    @property
    def flow_window(self) -> timedelta:
        return timedelta(minutes=float(self.options.get(CONF_FLOW_WINDOW, DEFAULT_FLOW_WINDOW)))

    @property
    def leak_duration(self) -> timedelta:
        return timedelta(
            minutes=float(self.options.get(CONF_LEAK_DURATION, DEFAULT_LEAK_DURATION))
        )

    @property
    def night_start(self) -> time:
        return _parse_time(self.options.get(CONF_NIGHT_START, DEFAULT_NIGHT_START))

    @property
    def night_end(self) -> time:
        return _parse_time(self.options.get(CONF_NIGHT_END, DEFAULT_NIGHT_END))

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
        self.period_starts = stored.get("period_starts", {})
        self.streak = int(stored.get("streak", 0))
        self.streak_notified = bool(stored.get("streak_notified", False))
        self.last_check = stored.get("last_check")
        self.night_notified = stored.get("night_notified")
        self.last_leak_alert = stored.get("last_leak_alert")
        if last_flow := stored.get("last_flow"):
            self.last_flow = dt_util.parse_datetime(last_flow)
        if flow_since := stored.get("flow_since"):
            self.flow_since = dt_util.parse_datetime(flow_since)

        self._read_meter_state(self.hass.states.get(self.meter_entity))

        self._unsubs.append(
            async_track_state_change_event(
                self.hass, [self.meter_entity], self._handle_meter_event
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._handle_tick, timedelta(seconds=TICK_SECONDS)
            )
        )
        check = _parse_time(self.options.get(CONF_CHECK_TIME, DEFAULT_CHECK_TIME))
        self._unsubs.append(
            async_track_time_change(
                self.hass,
                self._handle_daily_check,
                hour=check.hour,
                minute=check.minute,
                second=check.second,
            )
        )

        if self.reading is not None and not self.period_starts:
            await self._async_init_period_starts()

        await self.async_daily_check(evaluate=False)
        self._handle_tick(dt_util.utcnow())

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await self._async_save()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "period_starts": self.period_starts,
                "streak": self.streak,
                "streak_notified": self.streak_notified,
                "last_check": self.last_check,
                "night_notified": self.night_notified,
                "last_leak_alert": self.last_leak_alert,
                "last_flow": self.last_flow.isoformat() if self.last_flow else None,
                "flow_since": self.flow_since.isoformat() if self.flow_since else None,
            }
        )

    # ------------------------------------------------------------ meter data
    def _read_meter_state(self, state) -> float | None:
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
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
                _LOGGER.warning("Unknown unit %s on %s", unit, self.meter_entity)
        self.unit = unit
        self.reading = value
        return value

    @callback
    def _handle_meter_event(self, event: Event[EventStateChangedData]) -> None:
        old = self.reading
        new = self._read_meter_state(event.data["new_state"])
        if new is None:
            return
        now = dt_util.utcnow()
        if old is not None and new > old:
            if not self.flow_recent(now):
                self.flow_since = now
            self.last_flow = now
        elif old is not None and new < old:
            # Meter replaced or reset: restart all periods from the new value
            _LOGGER.info("Meter %s went down (%s -> %s), resetting periods", self.meter_entity, old, new)
            self.period_starts = {}
        self._rollover(now)
        self._notify_listeners()

    async def _async_init_period_starts(self) -> None:
        """Derive the current period usage from recorder statistics on first start."""
        now = dt_util.utcnow()
        year_start = period_start("year", now)
        usage: dict[str, float] = dict.fromkeys(PERIODS, 0.0)
        try:
            stats = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period,
                self.hass,
                dt_util.as_utc(year_start),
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

    def _rollover(self, now: datetime) -> bool:
        if self.reading is None:
            return False
        changed = False
        for period in PERIODS:
            key = period_key(period, now)
            current = self.period_starts.get(period)
            if current is None or current.get("key") != key:
                self.period_starts[period] = {"key": key, "value": self.reading}
                changed = True
        if changed:
            self.hass.async_create_task(self._async_save())
        return changed

    def usage(self, period: str) -> float | None:
        start = self.period_starts.get(period)
        if self.reading is None or start is None:
            return None
        return round(max(self.reading - start["value"], 0.0), 4)

    # ------------------------------------------------------------- flow/leak
    def flow_recent(self, now: datetime | None = None) -> bool:
        now = now or dt_util.utcnow()
        return self.last_flow is not None and now - self.last_flow < self.flow_window

    def continuous_flow(self, now: datetime | None = None) -> timedelta:
        now = now or dt_util.utcnow()
        if not self.flow_recent(now) or self.flow_since is None:
            return timedelta(0)
        return now - self.flow_since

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

    @callback
    def _handle_tick(self, now: datetime) -> None:
        now = dt_util.utcnow()
        self._rollover(now)
        if self.leak(now):
            if self.in_night(now):
                key = self._night_key(now)
                if self.night_notified != key:
                    self.night_notified = key
                    self.hass.async_create_task(self._async_night_alert())
        self._notify_listeners()

    # ---------------------------------------------------------- daily check
    @callback
    def _handle_daily_check(self, now: datetime) -> None:
        self.hass.async_create_task(self.async_daily_check(evaluate=True))

    async def async_fetch_days(self, days: int) -> list[dict[str, Any]]:
        """Return completed daily usage for the last `days` days, oldest first."""
        today = dt_util.start_of_local_day()
        start = today - timedelta(days=days)
        stats = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            dt_util.as_utc(start),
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
            days = await self.async_fetch_days(max(ref_days + 1, 31))
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Could not read statistics for %s", self.meter_entity)
            return

        self.history = days
        yesterday_date = (dt_util.start_of_local_day() - timedelta(days=1)).date().isoformat()
        last = days[-1] if days else None
        self.yesterday = last["usage"] if last and last["date"] == yesterday_date else None

        reference = [d["usage"] for d in days[:-1]][-ref_days:] if self.yesterday is not None else []
        if len(reference) == ref_days:
            self.reference = reference
            self.average = round(sum(reference) / ref_days, 4)
            self.threshold = round(self.average * (1 + self.alarm_percentage / 100), 4)
        else:
            self.reference = reference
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
            await self._async_save()

        self._notify_listeners()

    @property
    def abnormal(self) -> bool:
        return self.streak >= self.alarm_days

    # ---------------------------------------------------------- notifications
    async def _async_night_alert(self) -> None:
        await self._async_save()
        minutes = int(self.continuous_flow().total_seconds() // 60)
        today = self.usage("day")
        message = (
            f"💧🚨 Er loopt al {minutes} minuten onafgebroken water.\n\n"
            f"Vandaag verbruikt: {round((today or 0) * 1000)} L\n"
            f"Meterstand: {self.reading:.3f} m³\n\n"
            "Controleer leidingen, kranen, toilet en apparaten."
        )
        self.hass.bus.async_fire(
            EVENT_ALERT,
            {"type": "night_leak", "minutes": minutes, "entry_id": self.entry.entry_id},
        )
        if self.options.get(CONF_NOTIFY_NIGHT_LEAK, True):
            await self._async_send(message)

    async def _async_abnormal_alert(self) -> None:
        message = (
            f"💧⚠️ Waterverbruik al {self.streak} dagen achter elkaar boven de alarmdrempel.\n\n"
            f"Gisteren: {self.yesterday:.3f} m³\n"
            f"Drempel: {self.threshold:.3f} m³\n"
            f"Gemiddelde {self.reference_days} dagen: {self.average:.3f} m³\n\n"
            "Controleer op onnodig verbruik of een lekkage."
        )
        self.hass.bus.async_fire(
            EVENT_ALERT,
            {
                "type": "abnormal_usage",
                "days": self.streak,
                "yesterday": self.yesterday,
                "threshold": self.threshold,
                "entry_id": self.entry.entry_id,
            },
        )
        if self.options.get(CONF_NOTIFY_ABNORMAL, True):
            await self._async_send(message)

    async def _async_send(self, message: str) -> None:
        action = (self.options.get(CONF_NOTIFY_ACTION) or "").strip()
        target = (self.options.get(CONF_NOTIFY_TARGET) or "").strip()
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
            _LOGGER.exception("Sending water monitor notification via %s failed", action)

    async def async_send_test(self) -> None:
        await self._async_send("💧 Testmelding van Water Monitor.")

    async def async_reset_streak(self) -> None:
        self.streak = 0
        self.streak_notified = False
        await self._async_save()
        self._notify_listeners()
