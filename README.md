# Waterbewaking – Water usage & leak detection for Home Assistant

🇬🇧 English · 🇳🇱 [Nederlands](README.nl.md)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/github/v/release/sschouten/ha-water-monitor)
![License](https://img.shields.io/badge/license-MIT-green)

Water usage, tap sessions and leak detection for Home Assistant. It works with any water meter sensor that reports a total meter reading, for example an S0Tool, a HomeWizard water meter or an ESPHome pulse counter. It also works with coarse meters that count 1 litre per pulse and update once a minute.

![Dashboard overview](docs/images/dashboard-overzicht.png)

## Features

- **Usage per period:** today, this week, this month and this year. On first start these are rebuilt from the recorder statistics.
- **Abnormal usage:** the threshold is the average of the 7 days before yesterday plus 25%. After 3 days in a row above the threshold you get one notification. Everything is configurable.
- **Leak detection (continuous flow):** triggers after 30 minutes of uninterrupted flow. During the night watch (00:00–06:30) you get one notification per night.
- **Tap sessions:** litres, duration and average flow per session, also live while water is running. Short pauses do not split a session.
- **Hot water per session:** shows the share of hot water per session, using an optional binary sensor such as the hot water tap sensor of an Intergas boiler.
- **Leaking toilet:** detects repeated, similar small refills within a short time, such as a leaking flapper or fill valve. By default this runs at night only.
- **Meter health:** you get a notification when the water meter goes offline, because leak detection cannot work without it.
- **Leak test:** a switch that simulates a leak for 5 minutes and sends a TEST notification, so you can test without wasting water.
- **Away & vacation mode:** while nobody is home (presence entity) or vacation mode is on, 5 minutes of flow already triggers an alarm. Vacation mode also sends a daily all-clear message.
- **Known usage:** irrigation, a hot tub refill and the like do not trigger leak alarms, and are counted separately.
- **Weekday pattern:** the threshold can compare Saturday with previous Saturdays, instead of using the last 7 days.
- **Frost warning:** when it freezes outside, with an urgent alert if the outdoor tap is open.
- **Water costs:** costs today, this month and this year, from a fixed price per m³ or a price sensor, plus the yearly fixed charge pro rata.
- **Costs per shower:** water plus gas, with the gas either calculated from litres and temperatures or read from your gas meter. Gas price fixed or from a sensor.
- **Tap session recognition:** every session is labelled shower, toilet, washing machine, dishwasher, known usage or other tap. Washing machine and dishwasher are recognised from the power sensor of their smart plug, picked from a list of all power sensors.
- **Weekly report** via your notification action: usage compared with the week before, costs, sessions per type and alerts. Day, time and each part can be switched on the Config tab (default Monday 09:00).
- **Main shut-off valve (optional):** can close automatically on a night leak and/or a leaking toilet. Supports `valve`, `switch` and `input_boolean`.
- **Notifications through any action,** such as `whatsapp.send_message`, `notify.mobile_app_x` or `notify.send_message`, plus events for your own automations.
- **Ready-made dashboard** that uses only `waterbewaking_*` entities.
- **UI** in English and Dutch.

## Installation (HACS)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sschouten&repository=ha-water-monitor&category=integration)

1. Click the button above. Or open HACS › ⋮ › **Custom repositories** and add `https://github.com/sschouten/ha-water-monitor` as an **Integration**.
2. Install **Waterbewaking** and restart Home Assistant.
3. Add the integration with the button below, or via **Settings › Devices & services › Add integration › Waterbewaking**.

   [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=waterbewaking)

4. Select your meter reading sensor (device class `water`, in m³ or L). The flow sensor, hot water sensor and notification action are optional.

**Configure** only holds the sources: flow, hot water and gas meter sensors, notification action, presence, known usage entities, outdoor temperature and tap, price sensors and the shut-off valve.

All other settings (numbers, times, on/off switches and choices) are **configuration entities** of the Waterbewaking device: `number.waterbewaking_*`, `time.waterbewaking_*`, `switch.waterbewaking_*` and `select.waterbewaking_*`. Change them on the device page or on a dashboard (the included dashboard has a Config tab). Changes apply immediately, without a reload. Settings you made in the options of an earlier version are taken over automatically.

- **Sensitivity instead of numbers:** leak detection and toilet-leak detection each have one choice: low, normal, high or custom. Only with *custom* do you set the minutes and counts yourself; changing one of those numbers switches to *custom* automatically.
- **Advanced settings** (about 30, such as margins, pauses, temperatures and boiler efficiency) are hidden on the device page but still work on dashboards.
- **Prices:** set a price sensor under Configure › Price sensors and it is used; otherwise the fixed price setting is used.

### Notification examples

| Action | Target |
|---|---|
| `whatsapp.send_message` | `120363...@g.us` (group id) |
| `notify.mobile_app_iphone` | *(empty)* |
| `notify.send_message` | `notify.my_notifier` (entity) |

Notification texts are in Dutch. If you want your own wording or language, leave the action empty and build an automation on the `waterbewaking_alert` event.

## Requirements

- Recorder with long-term statistics for the meter sensor (`state_class: total_increasing`)
- Home Assistant 2025.6 or newer (the integration icon shows from 2026.3)

## Entities

| Entity | Description |
|---|---|
| `sensor.waterbewaking_meter_reading` | Meter reading (m³), a copy of your meter sensor |
| `sensor.waterbewaking_flow` | Flow (L/min), from your flow sensor or estimated from the meter |
| `sensor.waterbewaking_usage_today` / `_week` / `_month` / `_year` | Usage in the current period (m³) |
| `sensor.waterbewaking_usage_yesterday` | Usage yesterday; attribute `history` holds 31 days |
| `sensor.waterbewaking_average` / `_threshold` | Rolling average and alarm threshold |
| `sensor.waterbewaking_days_above_threshold` | Days in a row above the threshold |
| `sensor.waterbewaking_current_session` | Litres of the running session (attributes `active`, `duration_s`, `hot_water`) |
| `sensor.waterbewaking_last_session` | Litres of the last session; attribute `recent` holds 10 sessions |
| `sensor.waterbewaking_last_session_duration` / `_flow` / `_hot_water` | Duration, average flow and % hot water (off by default; also attributes of `last_session`) |
| `sensor.waterbewaking_sessions_today` | Number of sessions today; attribute `by_type` holds count and litres per type |
| `sensor.waterbewaking_continuous_flow` / `_last_flow` | Minutes of uninterrupted flow, and the time of the last flow |
| `binary_sensor.waterbewaking_water_running` | Water is running |
| `binary_sensor.waterbewaking_leak` | Leak (continuous flow) |
| `binary_sensor.waterbewaking_toilet_leak` | Leaking toilet |
| `binary_sensor.waterbewaking_abnormal_usage` | Abnormal daily usage |
| `binary_sensor.waterbewaking_meter_ok` | Water meter reachable |
| `binary_sensor.waterbewaking_night_window` | Night watch active |
| `binary_sensor.waterbewaking_away` | Nobody home / vacation (strict monitoring) |
| `binary_sensor.waterbewaking_excluded_usage` | Known usage running (irrigation, hot tub, …) |
| `sensor.waterbewaking_excluded_today` | Litres of known usage today |
| `binary_sensor.waterbewaking_frost` | Frost (outdoor temperature) |
| `sensor.waterbewaking_cost_today` / `_month` / `_year` | Water costs incl. the pro rata fixed charge (attributes `usage_cost`, `fixed_cost`, `price`). Only with a price configured |
| `sensor.waterbewaking_water_price` | Current water price per m³ (usable in the Energy dashboard) |
| `sensor.waterbewaking_last_shower_cost` | Costs of the last shower, water + gas (attributes `water_cost`, `gas_cost`, `gas_m3`, `recent`). Needs the hot water sensor |
| `switch.waterbewaking_vacation` | Vacation mode |
| `button.waterbewaking_send_report` | Send the weekly report now |
| `number.` / `time.` / `switch.` / `select.waterbewaking_<setting>` | Settings (category Configuration), e.g. `select.waterbewaking_washer_entity`, `time.waterbewaking_report_time` |
| `switch.waterbewaking_leak_test` | Leak test (5 minutes) |
| `button.waterbewaking_test_notification` / `_reset_alarm` / `_refresh_statistics` | Controls |

### Events

- `waterbewaking_alert` with a `type`:
  - `night_leak`
  - `toilet_leak`
  - `abnormal_usage`
  - `meter_unavailable`
  - `meter_recovered`
  - `leak_test`
  - `away_leak`
  - `vacation_report`
  - `frost`
  - `frost_tap_open`
- `waterbewaking_session` after every session, with `volume`, `duration`, `avg_flow` and `hot_water_pct`.
- `waterbewaking_report` with the `message` of the weekly report.
- Every session in `waterbewaking_session` and `recent` has a `type`: `shower`, `toilet`, `washer`, `dishwasher`, `known` or `tap`.
- `waterbewaking_shower` after every shower, with `volume`, `gas_m3`, `water_cost`, `gas_cost` and `cost`.

Example: close a valve and flash a light on a toilet leak.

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

- **Water consumption:** add `sensor.waterbewaking_meter_reading` under *Settings › Dashboards › Energy › Water consumption* (device class `water`, state class `total_increasing`). Your own meter sensor works too.
- **Water price:** choose *Use an entity with current price* and pick `sensor.waterbewaking_water_price` (per m³). It follows the fixed price or your price sensor. The Energy dashboard does not add the fixed charge; `sensor.waterbewaking_cost_*` does.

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
      - sensor.waterbewaking_last_session*
      - sensor.waterbewaking_last_shower_cost
      - binary_sensor.waterbewaking_*
```

For one row per session, store the `waterbewaking_session` event with an automation of your own.

## Dashboard

[`dashboards/water-dashboard.yaml`](dashboards/water-dashboard.yaml) is a complete dark tablet-style dashboard. To use it, create a new dashboard, open **Edit › Raw configuration editor** and paste the YAML. It needs no changes.

Tabs: **Water** (overview; tap a tile to open a pop-up with details), **Grafieken** (charts), **Tapbeurten** (sessions per type), **Kosten** (costs) and **Config** (all settings, each with a short explanation and an ⓘ pop-up per group; parts fold open when a feature is on).

Requires (HACS): button-card, Mushroom, Bubble Card, layout-card, card-mod, apexcharts-card and fold-entity-row.

The charts use the statistics of `sensor.waterbewaking_meter_reading`, which start at installation. For older history, replace it in the charts with your own meter sensor.

| Overview | Charts | Monitoring |
|---|---|---|
| ![Overview](docs/images/dashboard-overzicht.png) | ![Charts](docs/images/dashboard-grafieken.png) | ![Monitoring](docs/images/dashboard-bewaking.png) |

## How it works

- **Flow:** water counts as "running" while the meter reading has increased within the last *n* minutes (default 15). This also catches small leaks on pulse meters, from about 0.07 L/min at 1 L per pulse.
- **Flow rate without a flow sensor:** estimated from the size of each meter step and the time between steps.
- **Sessions:** a session starts when flow starts and ends after a 150 s pause (configurable). With a flow sensor, only time with actual flow counts towards the duration.
- **Leaking toilet:** looks for sessions of 0.5–3 L that are within 1 L of each other. When it sees 4 of them within 60 minutes it raises the alarm. The alarm clears after 2 hours without such refills.
- **Costs:** each increase of the meter is priced at the price of that moment, so a changing (dynamic) price is handled. Usage while Home Assistant was down is priced at the first price seen afterwards. The fixed charge adds one daily share (yearly ÷ days in the year) for each started day.
- **Shower:** a session with the hot water sensor on for at least 50% of the time, at least 15 L and at least 2 minutes (configurable). Calculated gas: litres × hot share × (40 − 10 °C) × 4.186 kJ ÷ (35.17 MJ/m³ × 90% efficiency); temperatures and efficiency are configurable. With the gas meter method, the meter is read 5 minutes after the shower; central heating burning at the same time is counted as well.
- **Recognition:** first known usage, then washing machine / dishwasher (power above 5 W during the session, short pauses up to 5 min allowed), then shower, then toilet flush (3–9 L, at most 120 s, under 10% hot water). Everything else is *other tap*. All limits are settings.
- **Weekly report:** covers the last 7 complete days. Costs come from the stored day totals, so the first report after installing can cover fewer days.
- **Daily values:** come from the recorder statistics (`change` per day), so no helpers are needed.

## Disclaimer

This integration does not replace leak/moisture sensors at appliances. A leak that only happens while a tap is in use does not show up as continuous flow. Test your settings, for example with the leak test switch.

## Tests

```
pip install pytest-homeassistant-custom-component
pytest tests
```

## Credits

- Daily monitoring idea: [henkhoekema/Waterverbruik-en-bewaking](https://github.com/henkhoekema/Waterverbruik-en-bewaking)
- Ideas for sessions, toilet leak, sensor health and valve: [markaggar/Water-Monitor](https://github.com/markaggar/Water-Monitor)

## License

MIT, see [LICENSE](LICENSE).
