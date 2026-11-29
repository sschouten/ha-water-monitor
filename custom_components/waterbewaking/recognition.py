"""Tap session recognition and day statistics."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from homeassistant.util import dt as dt_util

from .const import (
    CONF_APPLIANCE_GRACE,
    CONF_DISHWASHER_ENTITY,
    CONF_DISHWASHER_POWER,
    CONF_FLUSH_MAX_DURATION,
    CONF_FLUSH_MAX_VOLUME,
    CONF_FLUSH_MIN_VOLUME,
    CONF_WASHER_ENTITY,
    CONF_WASHER_POWER,
    NO_ENTITY,
)
from .util import _dt

_LOGGER = logging.getLogger(__name__)


class RecognitionMixin:
    """Mixin for WaterMonitor."""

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
