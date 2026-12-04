# Changelog

## 1.6.0 – Lighter and more reliable

**Lighter on Home Assistant**

- Entities are only updated when their value or attributes change. Before, all ~100 entities were recalculated and written every 15 seconds.
- The ~65 setting entities only follow changed settings, not the tick.
- The tick is 15 s while water runs or a session is open and 60 s otherwise. Presence, valve, outdoor tap and known-usage entities are followed directly, so nothing reacts slower.
- `sensor.waterbewaking_flow` is rounded to 0.1 L/min, so sensor jitter no longer creates a new state every few seconds.
- Long attributes (`history`, `recent`, `values`, `by_type`) are no longer written to the recorder. They are still there for dashboards.
- Routine state is saved in batches of 30 s instead of on every change. Alarms, settings and shutdown still save at once.
- Options are cached instead of rebuilt on every read.

**More reliable**

- **Failed notifications are no longer silent:** Home Assistant shows a repair, and the missed message as a persistent notification.
- **Diagnostics:** download one file with settings and internal counters from the integration page.
- "Meter reachable again" is reported at once instead of at the next tick. One failed tick no longer stops the monitoring.
- The tests now run on GitHub on every push, and a release is only made when they pass.

**Notifications**

- **Language:** messages and the weekly report in Dutch or English (`select.waterbewaking_message_language`). *Automatic* follows Home Assistant. Existing installs stay on Dutch.
- **Away alarm shows litres**, for example "6 L in 5 minutes"; the night leak message too. The `waterbewaking_alert` event has a `liters` field for both.
- **Minimum volume for the away alarm** (`number.waterbewaking_away_min_volume`, default 5 L, 0 = off): two unrelated litres a few minutes apart no longer raise an alarm.
- Dashboard: both new settings are on the Config tab.

## 1.5.1 – Fix

- **Away alarm on a single pulse fixed.** One meter step (e.g. 1 L) kept "water running" on for the flow window, and that quiet tail counted as continuous flow, so the away alarm fired after 5 minutes with 0.0 L/min. Continuous flow now only counts the span actually covered by meter steps. This also applies to the night leak check.
- Leak and away checks now also run on every meter step, not only on the minute tick.

## 1.5.0 – Simpler

- **Sensitivity** for leak detection and toilet-leak detection: low, normal, high or custom (`select.waterbewaking_leak_sensitivity`, `select.waterbewaking_toilet_sensitivity`). Existing values are migrated: defaults become *normal*, anything else *custom*.
- **Price source is automatic:** a price sensor (Configure › Price sensors) is used when set, otherwise the fixed price. `select.waterbewaking_price_mode` and `select.waterbewaking_gas_price_mode` are removed.
- About 30 **advanced settings** are hidden on the device page (still usable on dashboards).
- `sensor.waterbewaking_last_session_duration`, `_flow` and `_hot_water` are **off by default** and switched off once on upgrade; the values remain attributes of `sensor.waterbewaking_last_session`.
- Dashboard: Bewaking tab removed (part of the Water tab and pop-ups). The Config tab shows a short explanation under every setting, an ⓘ pop-up per group, and parts that fold open when a feature is on. Now also requires fold-entity-row.
- Code split into smaller modules (costs, recognition, report).


## 1.4.0 – Insight and costs

- New: **water costs** today, this month and this year (`sensor.waterbewaking_cost_today`, `_cost_month`, `_cost_year`). Choose a fixed price per m³ or a price sensor; the yearly fixed charge is added pro rata. `sensor.waterbewaking_water_price` shows the current price.
- New: **costs per shower**, water + gas (`sensor.waterbewaking_last_shower_cost`). A shower is a hot water session above a minimum volume, duration and hot share. Gas is calculated from litres and temperatures, or read from a gas meter; gas price fixed or from a sensor.
- New event: `waterbewaking_shower`.
- New: **settings as entities.** All numbers, times, switches and choices are now configuration entities (`number.`, `time.`, `switch.`, `select.waterbewaking_*`) that you can change on a dashboard, without a reload. The options window keeps only the sources. Settings from earlier versions are migrated automatically.
- New: **tap session recognition**: shower, toilet, washing machine, dishwasher, known usage or other tap (`type` on every session, `by_type` on `sensor.waterbewaking_sessions_today`). Washing machine and dishwasher via the power sensor of their smart plug.
- New: **weekly report** via the notification action: usage vs. the week before, costs, sessions per type and alerts. Day, time and parts configurable (default Monday 09:00). `button.waterbewaking_send_report` sends it now; event `waterbewaking_report`.
- New: README sections for the Energy dashboard and InfluxDB/Grafana.
- Dashboard split into tabs: Water (overview with Bubble Card pop-ups), Grafieken, Tapbeurten, Kosten, Bewaking and Config (all settings). Now also requires Bubble Card.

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
