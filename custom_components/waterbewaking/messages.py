"""Notification and report texts, in the language of Home Assistant (nl or en)."""

from __future__ import annotations

LANG_AUTO = "auto"
LANGUAGES = (LANG_AUTO, "nl", "en")

MESSAGES: dict[str, dict[str, str]] = {
    "nl": {
        "valve_closed": "🔒 Hoofdkraan is automatisch dichtgezet.\n",
        "night_leak": (
            "💧🚨 Er loopt al {minutes} minuten onafgebroken water ({liters} L).\n\n"
            "Vandaag verbruikt: {today} L\n"
            "Meterstand: {reading} m³\n"
            "{valve}"
            "\nControleer leidingen, kranen, toilet en apparaten."
        ),
        "toilet_leak": (
            "🚽💧 Mogelijk lekkend toilet: {count} gelijke kleine bijvullingen "
            "binnen {window} minuten ({volumes} L).\n"
            "{valve}"
            "\nControleer de vlotter en de spoelklep."
        ),
        "away_leak": (
            "🏠💧 Er loopt al {minutes} minuten water ({liters} L) terwijl er {reason} is.\n\n"
            "Stroming: {flow} L/min\n"
            "Vandaag verbruikt: {today} L\n"
            "{valve}"
            "\nControleer of dit klopt."
        ),
        "reason_vacation": "vakantie",
        "reason_nobody": "niemand thuis",
        "vacation_ok": "🏖️✅ Vakantiecheck: alles in orde.",
        "vacation_warn": "🏖️⚠️ Vakantiecheck: let op!",
        "vacation_yesterday": "\nGisteren verbruikt: {liters} L",
        "vacation_known": " (waarvan {liters} L bekend verbruik vandaag)",
        "vacation_leak": "\n🚨 Lek actief",
        "vacation_toilet": "\n🚽 Toilet lekt mogelijk",
        "frost_tap": (
            "🥶🚰 Het vriest ({temp} °C) en de buitenkraan staat open! "
            "Zet hem dicht en tap de leiding af om bevriezen te voorkomen."
        ),
        "frost": "🥶 Het gaat vriezen ({temp} °C). Denk aan de buitenkraan: dicht en aftappen.",
        "abnormal": (
            "💧⚠️ Waterverbruik al {days} dagen achter elkaar boven de alarmdrempel.\n\n"
            "Gisteren: {yesterday} m³\n"
            "Drempel: {threshold} m³\n"
            "Gemiddelde {reference_days} dagen: {average} m³\n\n"
            "Controleer op onnodig verbruik of een lekkage."
        ),
        "meter_recovered": "✅ Watermeter is weer bereikbaar, lekbewaking werkt weer.",
        "meter_unavailable": (
            "📡⚠️ Watermeter ({entity}) is al {minutes} minuten niet bereikbaar. "
            "Lekbewaking werkt niet tot de meter terug is."
        ),
        "test": "💧 Testmelding van Waterbewaking.",
        "leak_test": (
            "🧪💧 TEST lekalarm: zo ziet een melding van onafgebroken stroming eruit. "
            "De lek-sensor staat {minutes} minuten aan; de hoofdkraan wordt niet bediend."
        ),
        "fallback_title": "Waterbewaking: melding niet verstuurd",
        "fallback_body": "De meldactie `{action}` is mislukt ({error}). De melding was:\n\n{message}",
        # Weekly report
        "report_title": "📊 Weekrapport water ({first} t/m {last})",
        "report_usage": "💧 Verbruik: {total} L (gem. {average} L/dag)",
        "report_usage_prev": "\n    Week ervoor: {total} L ({pct}%)",
        "report_usage_none": "💧 Verbruik: nog geen gegevens",
        "report_costs": "💶 Kosten: {amount}",
        "report_costs_days": " (over {days} dagen)",
        "report_costs_showers": " · douches {amount}",
        "report_costs_none": "💶 Kosten: nog geen volledige dag",
        "report_sessions": "🚿 Tapbeurten:",
        "report_sessions_none": "🚿 Tapbeurten: geen",
        "report_alerts": "🔔 Meldingen: {items}",
        "report_alerts_none": "🔔 Meldingen: geen ✅",
        "type_shower": "Douche",
        "type_toilet": "Toilet",
        "type_washer": "Wasmachine",
        "type_dishwasher": "Vaatwasser",
        "type_known": "Bekend verbruik",
        "type_tap": "Kraan/overig",
        "alert_night_leak": "Lek 's nachts",
        "alert_toilet_leak": "Lekkend toilet",
        "alert_abnormal_usage": "Afwijkend verbruik",
        "alert_meter_unavailable": "Meter offline",
        "alert_away_leak": "Lek bij afwezigheid",
        "alert_frost": "Vorst",
        "alert_frost_tap_open": "Buitenkraan open bij vorst",
    },
    "en": {
        "valve_closed": "🔒 The main valve was closed automatically.\n",
        "night_leak": (
            "💧🚨 Water has been running non-stop for {minutes} minutes ({liters} L).\n\n"
            "Used today: {today} L\n"
            "Meter reading: {reading} m³\n"
            "{valve}"
            "\nCheck pipes, taps, toilet and appliances."
        ),
        "toilet_leak": (
            "🚽💧 Possibly a leaking toilet: {count} similar small refills "
            "within {window} minutes ({volumes} L).\n"
            "{valve}"
            "\nCheck the float and the flush valve."
        ),
        "away_leak": (
            "🏠💧 Water has been running for {minutes} minutes ({liters} L) while {reason}.\n\n"
            "Flow: {flow} L/min\n"
            "Used today: {today} L\n"
            "{valve}"
            "\nCheck whether this is right."
        ),
        "reason_vacation": "vacation mode is on",
        "reason_nobody": "nobody is home",
        "vacation_ok": "🏖️✅ Vacation check: all fine.",
        "vacation_warn": "🏖️⚠️ Vacation check: attention!",
        "vacation_yesterday": "\nUsed yesterday: {liters} L",
        "vacation_known": " ({liters} L of known usage today)",
        "vacation_leak": "\n🚨 Leak active",
        "vacation_toilet": "\n🚽 Toilet may be leaking",
        "frost_tap": (
            "🥶🚰 It is freezing ({temp} °C) and the outdoor tap is open! "
            "Close it and drain the pipe to prevent freezing."
        ),
        "frost": "🥶 Frost is coming ({temp} °C). Remember the outdoor tap: close and drain it.",
        "abnormal": (
            "💧⚠️ Water usage has been above the alarm threshold for {days} days in a row.\n\n"
            "Yesterday: {yesterday} m³\n"
            "Threshold: {threshold} m³\n"
            "Average over {reference_days} days: {average} m³\n\n"
            "Check for unnecessary usage or a leak."
        ),
        "meter_recovered": "✅ The water meter is reachable again, leak monitoring works again.",
        "meter_unavailable": (
            "📡⚠️ The water meter ({entity}) has been unreachable for {minutes} minutes. "
            "Leak monitoring does not work until the meter is back."
        ),
        "test": "💧 Test notification from Waterbewaking.",
        "leak_test": (
            "🧪💧 TEST leak alarm: this is what a continuous flow notification looks like. "
            "The leak sensor stays on for {minutes} minutes; the main valve is not operated."
        ),
        "fallback_title": "Waterbewaking: notification not sent",
        "fallback_body": "The notify action `{action}` failed ({error}). The message was:\n\n{message}",
        # Weekly report
        "report_title": "📊 Weekly water report ({first} to {last})",
        "report_usage": "💧 Usage: {total} L (avg. {average} L/day)",
        "report_usage_prev": "\n    Week before: {total} L ({pct}%)",
        "report_usage_none": "💧 Usage: no data yet",
        "report_costs": "💶 Costs: {amount}",
        "report_costs_days": " (over {days} days)",
        "report_costs_showers": " · showers {amount}",
        "report_costs_none": "💶 Costs: no complete day yet",
        "report_sessions": "🚿 Sessions:",
        "report_sessions_none": "🚿 Sessions: none",
        "report_alerts": "🔔 Alerts: {items}",
        "report_alerts_none": "🔔 Alerts: none ✅",
        "type_shower": "Shower",
        "type_toilet": "Toilet",
        "type_washer": "Washing machine",
        "type_dishwasher": "Dishwasher",
        "type_known": "Known usage",
        "type_tap": "Tap/other",
        "alert_night_leak": "Night leak",
        "alert_toilet_leak": "Leaking toilet",
        "alert_abnormal_usage": "Abnormal usage",
        "alert_meter_unavailable": "Meter offline",
        "alert_away_leak": "Leak while away",
        "alert_frost": "Frost",
        "alert_frost_tap_open": "Outdoor tap open during frost",
    },
}


def resolve_language(setting: str | None, ha_language: str | None) -> str:
    """Language for messages: the setting, or Home Assistant's language when automatic."""
    if setting in MESSAGES:
        return setting
    return "nl" if (ha_language or "").lower().startswith("nl") else "en"


def text(lang: str, key: str, **values: object) -> str:
    template = MESSAGES.get(lang, MESSAGES["en"]).get(key) or MESSAGES["en"][key]
    return template.format(**values) if values else template


def fmt_int(lang: str, value: float) -> str:
    """Whole number with thousands separator."""
    out = f"{value:,.0f}"
    return out.replace(",", ".") if lang == "nl" else out


def fmt_money(lang: str, value: float) -> str:
    out = f"{value:,.2f}"
    if lang == "nl":
        return out.replace(",", " ").replace(".", ",").replace(" ", ".")
    return out
