"""Weekly report."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_REPORT_ALERTS,
    CONF_REPORT_COSTS,
    CONF_REPORT_ENABLED,
    CONF_REPORT_SESSIONS,
    CONF_REPORT_USAGE,
    CONF_REPORT_WEEKDAY,
    DOMAIN,
    SESSION_TYPES,
    WEEKDAYS,
)
from .messages import MESSAGES, fmt_int, fmt_money
from .util import _dt, _iso

_LOGGER = logging.getLogger(__name__)


class ReportMixin:
    """Mixin for WaterMonitor."""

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
        lang = self.language
        symbol = "€" if self.currency == "EUR" else f"{self.currency} "

        def liters(value: float) -> str:
            return fmt_int(lang, value)

        def money(value: float) -> str:
            return f"{symbol}{fmt_money(lang, value)}"

        lines = [
            self._t(
                "report_title",
                first=f"{first:%d-%m}",
                last=f"{(today - timedelta(days=1)):%d-%m}",
            )
        ]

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
                line = self._t(
                    "report_usage", total=liters(total), average=liters(total / len(this))
                )
                if len(prev) == 7 and sum(prev) > 0:
                    pct = (sum(this) - sum(prev)) / sum(prev) * 100
                    line += self._t(
                        "report_usage_prev", total=liters(sum(prev) * 1000), pct=f"{pct:+.0f}"
                    )
                lines.append(line)
            else:
                lines.append(self._t("report_usage_none"))

        if self.opt(CONF_REPORT_COSTS) and self.costs_enabled:
            known = [self.day_stats[d]["cost"] for d in days if "cost" in self.day_stats.get(d, {})]
            showers = sum(self.day_stats.get(d, {}).get("shower_cost", 0.0) for d in days)
            if known:
                line = self._t("report_costs", amount=money(sum(known)))
                if len(known) < 7:
                    line += self._t("report_costs_days", days=len(known))
                if showers:
                    line += self._t("report_costs_showers", amount=money(showers))
                lines.append(line)
            else:
                lines.append(self._t("report_costs_none"))

        if self.opt(CONF_REPORT_SESSIONS):
            totals: dict[str, dict[str, float]] = {}
            for d in days:
                for kind, value in self.day_stats.get(d, {}).get("types", {}).items():
                    t = totals.setdefault(kind, {"count": 0, "liters": 0.0})
                    t["count"] += value["count"]
                    t["liters"] += value["liters"]
            if totals:
                lines.append(self._t("report_sessions"))
                for kind in SESSION_TYPES:
                    if kind in totals:
                        t = totals[kind]
                        lines.append(
                            f"    {self._t('type_' + kind)}: {int(t['count'])}× · {liters(t['liters'])} L"
                        )
            else:
                lines.append(self._t("report_sessions_none"))

        if self.opt(CONF_REPORT_ALERTS):
            start = dt_util.as_utc(today - timedelta(days=7))
            end = dt_util.as_utc(today)
            counts: dict[str, int] = {}
            for alert in self.alert_log:
                ts = _dt(alert["ts"])
                if ts is not None and start <= ts < end:
                    counts[alert["type"]] = counts.get(alert["type"], 0) + 1
            if counts:
                labels = MESSAGES[lang]
                lines.append(
                    self._t(
                        "report_alerts",
                        items=", ".join(
                            f"{labels.get('alert_' + k, k)} {v}×" for k, v in counts.items()
                        ),
                    )
                )
            else:
                lines.append(self._t("report_alerts_none"))
        return "\n".join(lines)
