# Waterbewaking – Water usage & leak detection for Home Assistant

🇬🇧 English · 🇳🇱 [Nederlands](README.nl.md)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/github/v/release/sschouten/ha-water-monitor)
![License](https://img.shields.io/badge/license-MIT-green)

Water usage, tap sessions, costs and leak detection for Home Assistant. It works with any water meter sensor that reports a total meter reading, for example an S0Tool, a HomeWizard water meter or an ESPHome pulse counter. Coarse meters that count 1 litre per pulse and update once a minute work too.

![Dashboard overview](docs/images/dashboard-overzicht.png)

## Contents

- [Features](#features)
- [Installation](#installation-hacs)
- [Setup](#setup)
- [Dashboard](#dashboard)
- [Entities](#entities)
- [Events & automations](#events--automations)
- [Energy dashboard](#energy-dashboard)
- [InfluxDB / Grafana](#influxdb--grafana)
- [How it works](#how-it-works)
- [Upgrading](#upgrading)

## Features

**Usage**
- **Per period:** today, this week, this month and this year. On first start these are rebuilt from the recorder statistics.
- **Abnormal usage:** a day counts as too high when it is 25% above the average of the previous 7 days (or of the same weekday in previous weeks). After 3 such days in a row you get one notification.
- **Tap sessions:** litres, duration, average flow and share of hot water per session, also live while water is running. Short pauses do not split a session.
- **Recognition:** every session is labelled shower, toilet, washing machine, dishwasher, known usage or other tap. The washing machine and dishwasher are recognised from the power sensor of their smart plug.

**Leaks and safety**
- **Continuous flow:** an alarm after 30 minutes of uninterrupted flow during the night watch (00:00–06:30), one notification per night.
- **Leaking toilet:** detects repeated, similar small refills, such as a leaking flapper or fill valve. By default at night only.
- **Away & vacation mode:** while nobody is home or vacation mode is on, 5 minutes of flow already raises an alarm. Vacation mode also sends a daily all-clear message.
- **Simple sensitivity:** leak and toilet detection each have one choice, *low*, *normal*, *high* or *custom*, instead of a set of numbers.
- **Known usage:** irrigation, a hot tub refill and the like do not cause leak alarms and are counted separately.
- **Frost warning:** with an urgent alert if the outdoor tap is open.
- **Meter health:** a notification when the water meter goes offline.
- **Leak test:** a switch that simulates a leak for 5 minutes, without wasting water.
- **Main shut-off valve (optional):** closes automatically on a night leak, a leaking toilet and/or flow while you are away. Supports `valve`, `switch` and `input_boolean`.

**Costs**
- **Water costs** today, this month and this year, including the yearly fixed charge pro rata.
- **Costs per shower:** water plus gas, with the gas calculated from litres and temperatures or read from your gas meter.
- **Prices from a sensor or a fixed value:** a price sensor is used automatically when you set one; otherwise the fixed price.

**Reporting**
- **Weekly report** through your notification action: usage compared with the week before, costs, sessions per type and alerts. Day, time and parts are configurable (default Monday 09:00).
- **Notifications through any action,** such as `whatsapp.send_message`, `notify.mobile_app_x` or `notify.send_message`, plus events for your own automations.
- **Ready-made dashboard** with five tabs, including a Config tab with an explanation for every setting.
- **UI** in English and Dutch.

## Installation (HACS)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sschouten&repository=ha-water-monitor&category=integration)

1. Click the button above. Or open HACS › ⋮ › **Custom repositories** and add `https://github.com/sschouten/ha-water-monitor` as an **Integration**.
2. Install **Waterbewaking** and restart Home Assistant.
3. Add the integration with the button below, or via **Settings › Devices & services › Add integration › Waterbewaking**.

   [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=waterbewaking)

4. Select your meter reading sensor (device class `water`, in m³ or L). Everything else is optional.

**Requirements**
- Recorder with long-term statistics for the meter sensor (`state_class: total_increasing`).
- Home Assistant 2025.6 or newer (the integration icon shows from 2026.3).

## Setup

Settings live in two places: **Configure** for the sources, and **configuration entities** for everything else.

### 1. Sources (Configure)

Open **Settings › Devices & services › Waterbewaking › Configure**. All of these are optional:

| Section | What you set |
|---|---|
| Sources | Flow sensor (L/min), hot water sensor (binary, e.g. the Intergas hot water tap), gas meter sensor |
| Notifications | Notification action and target |
| Away | Presence entity (person, group or zone) |
| Exclude | Entities for known usage, e.g. irrigation or a hot tub pump |
| Frost | Outdoor temperature sensor and outdoor tap |
| Prices | Water price sensor and gas price sensor |
| Shut-off valve | The main valve (`valve`, `switch` or `input_boolean`) |

Notification examples:

| Action | Target |
|---|---|
| `whatsapp.send_message` | `120363...@g.us` (group id) |
| `notify.mobile_app_iphone` | *(empty)* |
| `notify.send_message` | `notify.my_notifier` (entity) |

Notification texts are in Dutch. For your own wording or language, leave the action empty and build an automation on the `waterbewaking_alert` event.

### 2. Settings (configuration entities)

All other settings are `number`, `time`, `switch` and `select` entities of the Waterbewaking device. Change them on the device page or on the **Config tab** of the included dashboard. Changes apply immediately, without a reload.

![Config tab](docs/images/dashboard-config.png)

| Group | Main settings |
|---|---|
| Notifications | Which alerts are sent, daily vacation message, notification language, test notification |
| Weekly report | On/off, day, time, and which parts (usage, costs, sessions, alerts) |
| Leak detection | Sensitivity, night watch start/end, minimum volume while away, frost temperature |
| Daily usage | Alarm threshold (%), days above threshold, average (rolling or same weekday) |
| Leaking toilet | On/off, night only, sensitivity |
| Session recognition | Washing machine plug, dishwasher plug and their power threshold |
| Costs | Water price per m³, fixed charge per year, gas price per m³ |
| Shower | Gas method (calculated or gas meter) with temperatures and boiler efficiency |
| Shut-off valve | Close on night leak, leaking toilet and/or flow while away |

**Sensitivity**

| Level | Leak (night / away) | Leaking toilet |
|---|---|---|
| Low | 60 min / 15 min | 6 similar refills within 45 min, ±0.5 L |
| Normal (default) | 30 min / 5 min | 4 similar refills within 60 min, ±1 L |
| High | 15 min / 3 min | 3 similar refills within 90 min, ±1.5 L |
| Custom | set yourself | set yourself |

Changing one of these numbers switches the level to *custom* automatically.

**Advanced settings.** About 30 settings, such as margins, pauses, detection limits and temperatures, are marked advanced. They are hidden on the device page, but still work on dashboards. On the Config tab they sit in a folded **Advanced** section per group.

**Away alarm.** While nobody is home, an alarm needs both the duration of the sensitivity level *and* a minimum volume in that stretch (default 5 L, `number.waterbewaking_away_min_volume`, 0 = off). Two unrelated litres a few minutes apart therefore do not raise an alarm. The message shows the minutes and the litres.

**Notification language.** Messages and the weekly report are sent in Dutch or English. *Automatic* follows the language of Home Assistant (Dutch when it is set to Dutch, English otherwise); `select.waterbewaking_message_language` fixes it. Installs from before 1.6 stay on Dutch until you change it.

**Failed notifications.** If the notify action fails or does not exist, Home Assistant shows a repair and the missed message as a persistent notification. The repair disappears when a notification gets through again.

**Prices.** If a price sensor is set under Configure, it is used; otherwise the fixed price. Enter prices including VAT and, for water, including the tap water tax. Sensors in €/L are converted to €/m³.

## Dashboard

[`dashboards/water-dashboard.yaml`](dashboards/water-dashboard.yaml) is a complete dark tablet-style dashboard. Create a new dashboard, open **Edit › Raw configuration editor** and paste the YAML. It uses only `waterbewaking_*` entities, so it needs no changes.

| Tab | Content |
|---|---|
| **Water** | Overview tiles; tap a tile for a pop-up with details |
| **Grafieken** | Daily, hourly and monthly usage, and flow with the leak alarm |
| **Tapbeurten** | Sessions per type today, the last session, recent sessions and showers |
| **Kosten** | Costs per day, month and year, with charts and the last showers |
| **Config** | All settings with an explanation, an ⓘ pop-up per group, and sections that only open when a feature is on |

Requires (HACS): button-card, Mushroom, Bubble Card, layout-card, card-mod, apexcharts-card and fold-entity-row.

The charts use the statistics of `sensor.waterbewaking_meter_reading`, which start at installation. For older history, replace it in the charts with your own meter sensor.

| Charts | Sessions | Costs |
|---|---|---|
| ![Charts](docs/images/dashboard-grafieken.png) | ![Sessions](docs/images/dashboard-tapbeurten.png) | ![Costs](docs/images/dashboard-kosten.png) |

## Entities

| Entity | Description |
|---|---|
| `sensor.waterbewaking_meter_reading` | Meter reading (m³), a copy of your meter sensor |
| `sensor.waterbewaking_flow` | Flow (L/min), from your flow sensor or estimated from the meter |
| `sensor.waterbewaking_usage_today` / `_week` / `_month` / `_year` | Usage in the current period (m³) |
| `sensor.waterbewaking_usage_yesterday` | Usage yesterday; attribute `history` holds 31 days |
| `sensor.waterbewaking_average` / `_threshold` | Average and alarm threshold |
| `sensor.waterbewaking_days_above_threshold` | Days in a row above the threshold |
| `sensor.waterbewaking_current_session` | Litres of the running session (attributes `active`, `duration_s`, `hot_water`) |
| `sensor.waterbewaking_last_session` | Litres of the last session; attributes `duration`, `avg_flow`, `hot_water_pct`, `type` and `recent` (10 sessions) |
| `sensor.waterbewaking_last_session_duration` / `_flow` / `_hot_water` | The same values as separate sensors (disabled by default) |
| `sensor.waterbewaking_sessions_today` | Number of sessions today; attribute `by_type` holds count and litres per type |
| `sensor.waterbewaking_continuous_flow` / `_last_flow` | Minutes of uninterrupted flow, and the time of the last flow |
| `sensor.waterbewaking_excluded_today` | Litres of known usage today |
| `sensor.waterbewaking_cost_today` / `_month` / `_year` | Water costs incl. the pro rata fixed charge (attributes `usage_cost`, `fixed_cost`, `price`). Only with a price set |
| `sensor.waterbewaking_water_price` | Current water price per m³ |
| `sensor.waterbewaking_last_shower_cost` | Costs of the last shower, water + gas (attributes `water_cost`, `gas_cost`, `gas_m3`, `recent`). Needs the hot water sensor |
| `binary_sensor.waterbewaking_water_running` | Water is running |
| `binary_sensor.waterbewaking_leak` | Leak (continuous flow) |
| `binary_sensor.waterbewaking_toilet_leak` | Leaking toilet |
| `binary_sensor.waterbewaking_abnormal_usage` | Abnormal daily usage |
| `binary_sensor.waterbewaking_meter_ok` | Water meter reachable |
| `binary_sensor.waterbewaking_night_window` | Night watch active |
| `binary_sensor.waterbewaking_away` | Nobody home / vacation (strict monitoring) |
| `binary_sensor.waterbewaking_excluded_usage` | Known usage running |
| `binary_sensor.waterbewaking_frost` | Frost (outdoor temperature) |
| `switch.waterbewaking_vacation` | Vacation mode |
| `switch.waterbewaking_leak_test` | Leak test (5 minutes) |
| `button.waterbewaking_send_report` | Send the weekly report now |
| `button.waterbewaking_test_notification` / `_reset_alarm` / `_refresh_statistics` | Controls |
| `number.` / `time.` / `switch.` / `select.waterbewaking_<setting>` | Settings (category Configuration), e.g. `select.waterbewaking_leak_sensitivity` |

## Events & automations

- `waterbewaking_alert` with a `type`: `night_leak`, `toilet_leak`, `abnormal_usage`, `meter_unavailable`, `meter_recovered`, `leak_test`, `away_leak`, `vacation_report`, `frost` or `frost_tap_open`.
- `waterbewaking_session` after every session, with `volume`, `duration`, `avg_flow`, `hot_water_pct` and `type` (`shower`, `toilet`, `washer`, `dishwasher`, `known` or `tap`).
- `waterbewaking_shower` after every shower, with `volume`, `gas_m3`, `water_cost`, `gas_cost` and `cost`.
- `waterbewaking_report` with the `message` of the weekly report.

Example: flash a light on a toilet leak.

```yaml
triggers:
  - trigger: event
    event_type: waterbewaking_alert
    event_data:
      type: toilet_leak
actions:
  - action: light.turn_on
    target:
      entity_id: light.hallway
    data:
      flash: long
```

## Energy dashboard

- **Water consumption:** add `sensor.waterbewaking_meter_reading` under *Settings › Dashboards › Energy › Water consumption*. Your own meter sensor works too.
- **Water price:** choose *Use an entity with current price* and pick `sensor.waterbewaking_water_price`. It follows the fixed price or your price sensor. The Energy dashboard does not add the fixed charge; `sensor.waterbewaking_cost_*` does.

## InfluxDB / Grafana

All sensors are normal Home Assistant entities, so the InfluxDB integration picks them up. Example to keep only the useful ones:

```yaml
influxdb:
  include:
    entity_globs:
      - sensor.waterbewaking_usage_*
      - sensor.waterbewaking_cost_*
      - sensor.waterbewaking_meter_reading
      - sensor.waterbewaking_flow
      - sensor.waterbewaking_last_session
      - sensor.waterbewaking_last_shower_cost
      - binary_sensor.waterbewaking_*
```

For one row per session, store the `waterbewaking_session` event with an automation of your own.

## How it works

- **Flow:** water counts as "running" while the meter reading has increased within the last 15 minutes (configurable). This also catches small leaks on pulse meters, from about 0.07 L/min at 1 L per pulse. Without a flow sensor the flow rate is estimated from the size of each meter step and the time between steps.
- **Continuous flow:** the time between the first and the last meter step of one stretch (steps less than the flow window apart). The quiet time after the last step does not count, so one single pulse is never a leak.
- **Light on Home Assistant:** the integration reacts to meter changes and checks every 15 s only while water runs or a session is open, otherwise every 60 s. Entities are only updated when their value changes, settings only when a setting changes, long lists (history, recent sessions) are kept out of the recorder, and routine state is saved in batches.
- **Sessions:** a session starts when flow starts and ends after a 150 s pause (configurable). With a flow sensor, only time with actual flow counts towards the duration.
- **Leaking toilet:** looks for small sessions (0.5–3 L) that are close to each other in size. With *normal* sensitivity, 4 of them within 60 minutes raise the alarm. It clears after 2 hours without such refills.
- **Recognition:** first known usage, then washing machine / dishwasher (power above 5 W during the session, short pauses up to 5 min allowed), then shower, then toilet flush (3–9 L, at most 120 s, under 10% hot water). Everything else is *other tap*. All limits are settings.
- **Shower:** a session with the hot water sensor on for at least 50% of the time, at least 15 L and at least 2 minutes. Calculated gas: litres × hot share × (40 − 10 °C) × 4.186 kJ ÷ (35.17 MJ/m³ × 90% efficiency). With the gas meter method the meter is read 5 minutes after the shower; central heating burning at the same time is counted as well.
- **Costs:** each increase of the meter is priced at the price of that moment, so a dynamic price is handled. Usage while Home Assistant was down is priced at the first price seen afterwards. The fixed charge adds one daily share (yearly ÷ days in the year) for each started day.
- **Weekly report:** covers the last 7 complete days. Costs come from the stored day totals, so the first report after installing can cover fewer days.
- **Daily values:** come from the recorder statistics (`change` per day), so no helpers are needed.

## Upgrading

- Settings made in the options of an earlier version are taken over automatically. Leak and toilet values that match a level get that level; other values become *custom*.
- 1.5.0 removed the price mode selects (the price sensor is now used automatically) and disabled the separate `last_session_duration` / `_flow` / `_hot_water` sensors; their values are attributes of `sensor.waterbewaking_last_session`. Re-enable them on the entity page if you use them.
- 1.6.0 adds a minimum volume for the away alarm (default 5 L) and a notification language (existing installs stay on Dutch). `sensor.waterbewaking_flow` is rounded to 0.1 L/min.
- See [CHANGELOG.md](CHANGELOG.md) for all changes.

## Disclaimer

This integration does not replace leak or moisture sensors at appliances. A leak that only happens while a tap is in use does not show up as continuous flow. Test your settings, for example with the leak test switch.

## Diagnostics

Settings › Devices & services › Waterbewaking › ⋮ › **Download diagnostics** gives one file with the settings and the internal counters (flow, leak, away, session). The notify target is left out. Attach it to an issue.

## Tests

The tests also run on GitHub on every push and before every release.

```
pip install pytest-homeassistant-custom-component
pytest tests
```

## Credits

- Daily monitoring idea: [henkhoekema/Waterverbruik-en-bewaking](https://github.com/henkhoekema/Waterverbruik-en-bewaking)
- Ideas for sessions, toilet leak, sensor health and valve: [markaggar/Water-Monitor](https://github.com/markaggar/Water-Monitor)

## License

MIT, see [LICENSE](LICENSE).
