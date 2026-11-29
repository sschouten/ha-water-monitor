# Changelog

## 1.4.0 – Insight and costs (in progress)

- New: **water costs** today, this month and this year (`sensor.waterbewaking_cost_today`, `_cost_month`, `_cost_year`). Choose a fixed price per m³ or a price sensor; the yearly fixed charge is added pro rata. `sensor.waterbewaking_water_price` shows the current price.
- New: **costs per shower**, water + gas (`sensor.waterbewaking_last_shower_cost`). A shower is a hot water session above a minimum volume, duration and hot share. Gas is calculated from litres and temperatures, or read from a gas meter; gas price fixed or from a sensor.
- New event: `waterbewaking_shower`.
- New option sections: *Costs* and *Shower costs*.

## 1.3.0 – Smarter detection

- New: **away mode**. Pick a presence entity (person, group, zone, …). While nobody is home, 5 minutes of flow already raises an alarm (any time of day). The valve can close automatically.
- New: **vacation mode** switch. It counts as away and sends a daily all-clear message.
- New: **known usage** exclusions. Water used while irrigation, a hot tub refill or similar is running does not trigger leak or toilet alarms, and is counted separately (`sensor.waterbewaking_excluded_today`).
- New: **weekday pattern**. The alarm threshold can be based on the same weekday over the last N weeks instead of the last N days.
- New: **frost warning** from an outdoor temperature sensor, with an urgent alert when the outdoor tap or garden valve is open during frost.
- New entities: `binary_sensor.waterbewaking_away`, `_excluded_usage`, `_frost`, `switch.waterbewaking_vacation`, `sensor.waterbewaking_excluded_today`.
- Events: `away_leak`, `vacation_report`, `frost`, `frost_tap_open`.

## 1.2.1

- HACS validation now runs without exceptions (topics and brand complete), ready for the HACS default store.

## 1.2.0

- New: `sensor.waterbewaking_meter_reading` and `sensor.waterbewaking_flow`. The flow is mirrored from your flow sensor, or estimated from the meter when you have none.
- New: the live hot water status is shown as the `hot_water` attribute on the current session.
- The dashboard now uses only `waterbewaking_*` entities, so it works without changes.
- New: integration icon (shown from HA 2026.3).
- New: English README, HACS install button and "Add integration" button.

## 1.1.0

- Renamed to **Waterbewaking** (domain `waterbewaking`).
- New: tap sessions with an optional flow sensor and hot water sensor.
- New: leaking toilet detection.
- New: meter health monitoring with a notification.
- New: leak test switch.
- New: optional main shut-off valve that can close automatically.
- Options are now grouped in sections.

## 1.0.0

- First version: usage per period, rolling average with alarm threshold, and night leak detection.
