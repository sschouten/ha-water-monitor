"""Diagnostics for Waterbewaking: settings and internal counters in one file."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from . import WaterMonitorConfigEntry
from .const import CONF_NOTIFY_TARGET
from .util import _iso

TO_REDACT = {CONF_NOTIFY_TARGET}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WaterMonitorConfigEntry
) -> dict[str, Any]:
    m = entry.runtime_data
    now = dt_util.utcnow()
    session = m.session
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "settings": async_redact_data(dict(m.settings), TO_REDACT),
        "effective_options": async_redact_data(dict(m.options), TO_REDACT),
        "language": m.language,
        "meter": {
            "entity": m.meter_entity,
            "reading": m.reading,
            "ok": m.meter_ok,
            "bad_since": _iso(m.meter_bad_since),
            "flow_entity": m.flow_entity,
            "flow_value": m.flow_value,
            "flow_on": m.flow_on,
            "estimated_flow": m.est_flow,
            "hot_water_entity": m.hot_water_entity,
            "hot_on": m.hot_on,
        },
        "flow": {
            "now": _iso(now),
            "last_flow": _iso(m.last_flow),
            "flow_since": _iso(m.flow_since),
            "flow_recent": m.flow_recent(now),
            "leak_since": _iso(m.leak_since),
            "leak_last": _iso(m.leak_last),
            "leak_liters": m.leak_liters,
            "continuous_flow_minutes": round(m.continuous_flow(now).total_seconds() / 60, 1),
            "leak": m.leak(now),
            "night_window": m.in_night(now),
            "night_notified": m.night_notified,
            "test_active": m.test_active,
        },
        "away": {
            "presence_entity": m.presence_entity,
            "is_away": m.is_away,
            "vacation": m.vacation,
            "away_since": _iso(m.away_since),
            "away_notified": m.away_notified,
            "away_leak": m.away_leak(now),
        },
        "session": None
        if session is None
        else {
            "start": _iso(session["start"]),
            "last_activity": _iso(session["last_activity"]),
            "start_reading": session["start_reading"],
            "active_s": session["active_s"],
            "hot_s": session["hot_s"],
            "excluded": bool(session.get("excluded")),
        },
        "sessions_kept": len(m.sessions),
        "last_sessions": m.sessions[-10:],
        "toilet": {"since": _iso(m.toilet_since), "events": m.toilet_events},
        "daily": {
            "yesterday": m.yesterday,
            "average": m.average,
            "threshold": m.threshold,
            "reference": m.reference,
            "streak": m.streak,
            "streak_notified": m.streak_notified,
            "last_check": m.last_check,
        },
        "periods": m.period_starts,
        "excluded_usage": m.excluded_usage,
        "frost": {
            "active": m.frost_active,
            "notified": m.frost_notified,
            "tap_notified": m.tap_notified,
            "outdoor_temp": m.outdoor_temp,
        },
        "valve": {"entity": m.valve_entity, "closed_by": m.valve_closed_by},
        "notify": {"failed": m.notify_failed},
        "alert_log": m.alert_log[-25:],
        "tick": {"fast": m._tick_fast},  # noqa: SLF001
        "listeners": {"live": len(m._listeners), "settings": len(m._setting_listeners)},  # noqa: SLF001
    }
