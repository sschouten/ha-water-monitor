"""Water costs and shower costs."""

from __future__ import annotations

from datetime import date, datetime
import logging
from typing import Any

from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .const import (
    CONF_BOILER_EFFICIENCY,
    CONF_COLD_TEMP,
    CONF_GAS_METER_DELAY,
    CONF_GAS_METER_ENTITY,
    CONF_GAS_MODE,
    CONF_GAS_PRICE,
    CONF_GAS_PRICE_ENTITY,
    CONF_SHOWER_MIN_DURATION,
    CONF_SHOWER_MIN_HOT,
    CONF_SHOWER_MIN_VOLUME,
    CONF_SHOWER_TEMP,
    CONF_WATER_FIXED_YEARLY,
    CONF_WATER_PRICE,
    CONF_WATER_PRICE_ENTITY,
    DOMAIN,
    GAS_METER,
    GAS_MJ_PER_M3,
    WATER_HEAT_KJ_PER_L_K,
)
from .util import BAD_STATES, MAX_SHOWERS_KEPT, PERIODS, _dt, _iso, period_start

_LOGGER = logging.getLogger(__name__)


class CostsMixin:
    """Mixin for WaterMonitor."""

    # ----------------------------------------------------------------- prices
    def _price(self, fixed_key: str, entity_key: str) -> float | None:
        """Price per m³: the price sensor when one is set, otherwise the fixed price."""
        entity = self._entity(entity_key)
        if entity:
            state = self.hass.states.get(entity)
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

    def _price_configured(self, fixed_key: str, entity_key: str) -> bool:
        return bool(self._entity(entity_key)) or self._num(fixed_key) > 0

    @property
    def water_price(self) -> float | None:
        return self._price(CONF_WATER_PRICE, CONF_WATER_PRICE_ENTITY)

    @property
    def gas_price(self) -> float | None:
        return self._price(CONF_GAS_PRICE, CONF_GAS_PRICE_ENTITY)

    @property
    def costs_enabled(self) -> bool:
        return self._price_configured(CONF_WATER_PRICE, CONF_WATER_PRICE_ENTITY)

    @property
    def gas_enabled(self) -> bool:
        return self._price_configured(CONF_GAS_PRICE, CONF_GAS_PRICE_ENTITY)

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
        return self._entity(CONF_WATER_PRICE_ENTITY) or "fixed"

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
