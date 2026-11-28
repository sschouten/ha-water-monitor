# Water Monitor

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/badge/version-1.0.0-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Waterverbruik en lekbewaking voor Home Assistant, voor elke watermeter-sensor met een totale meterstand (bijvoorbeeld een S0Tool, HomeWizard-watermeter of ESPHome-pulsteller).

## Functies

- **Verbruik per periode:** vandaag, deze week, deze maand en dit jaar. Bij de eerste start worden deze waarden uit de recorder-statistiek opgebouwd.
- **Daggemiddelde en alarmdrempel:** het gemiddelde van de 7 dagen vóór gisteren, plus 25%. Beide zijn instelbaar.
- **Afwijkend verbruik:** zit het verbruik 3 dagen op rij boven de drempel, dan volgt één melding per reeks.
- **Lekdetectie:** bij onafgebroken stroming (standaard 30 minuten) gaat de binary sensor `Lekkage` aan. Gebeurt dat in het nachtvenster (standaard 00:00–06:30), dan volgt één melding per nacht.
- **Werkt ook bij pulstellers:** stroming wordt bepaald uit stijgingen van de meterstand. Een meter van 1 L per puls die eens per minuut bijwerkt, ziet daardoor lekken vanaf ongeveer 0,07 L/min.
- **Meldingen via elke actie,** bijvoorbeeld `whatsapp.send_message`, `notify.mobile_app_x` of `notify.send_message`. Daarnaast vuurt de integratie altijd het event `water_monitor_alert` af.
- **Knoppen:** testmelding, alarm resetten en statistiek verversen.
- **Dashboard** in de map `dashboards/`.

## Installatie via HACS

1. Open HACS, ga naar ⋮ › **Custom repositories** en voeg `https://github.com/sschouten/ha-water-monitor` toe als **Integration**.
2. Zoek **Water Monitor**, installeer het en herstart Home Assistant.
3. Ga naar **Instellingen › Apparaten en diensten › Integratie toevoegen › Water Monitor**.
4. Kies de meterstand-sensor (device class `water`, in m³ of L) en vul eventueel een meldingsactie en doel in.

De drempels en tijden pas je aan via **Configureren** op de integratie.

### Voorbeelden van meldingen

| Actie | Doel |
|---|---|
| `whatsapp.send_message` | `120363...@g.us` (groeps-id) |
| `notify.mobile_app_iphone` | *(leeg)* |
| `notify.send_message` | `notify.mijn_notifier` (entiteit) |
| `telegram_bot.send_message` | *(leeg, of chat-id via automation)* |

## Vereisten

- De recorder met long-term statistics voor de meter-sensor (`state_class: total_increasing`).
- Home Assistant 2025.6 of nieuwer.

## Entiteiten

| Entiteit | Beschrijving |
|---|---|
| `sensor.water_monitor_usage_today` / `_week` / `_month` / `_year` | Verbruik in de lopende periode (m³) |
| `sensor.water_monitor_usage_yesterday` | Verbruik gisteren; attribuut `history` bevat de laatste 31 dagen |
| `sensor.water_monitor_average` | Voortschrijdend gemiddelde; attribuut `values` |
| `sensor.water_monitor_threshold` | Alarmdrempel |
| `sensor.water_monitor_days_above_threshold` | Aantal dagen op rij boven de drempel |
| `sensor.water_monitor_continuous_flow` | Minuten onafgebroken stroming |
| `sensor.water_monitor_last_flow` | Tijdstip laatste stroming |
| `binary_sensor.water_monitor_water_running` | Water loopt |
| `binary_sensor.water_monitor_leak` | Lekkage (onafgebroken stroming ≥ ingestelde duur) |
| `binary_sensor.water_monitor_abnormal_usage` | Afwijkend verbruik (≥ ingestelde dagen boven drempel) |
| `binary_sensor.water_monitor_night_window` | Nachtbewaking actief |
| `button.water_monitor_test_notification` / `_reset_alarm` / `_refresh_statistics` | Bediening |

### Event

`water_monitor_alert` met `type: night_leak` (veld `minutes`) of `type: abnormal_usage` (velden `days`, `yesterday`, `threshold`). Hiermee kun je eigen automations bouwen, bijvoorbeeld om een hoofdkraan dicht te zetten.

## Dashboard

`dashboards/water-dashboard.yaml` is een compleet dashboard in donkere tablet-stijl, met tegels, periodecijfers, grafieken van dag-, uur- en maandverbruik, stroming met lekalarm, een tabel van de laatste 7 dagen en bedieningsknoppen.

Vereist (HACS): button-card, Mushroom, layout-card, card-mod en apexcharts-card. Pas in de YAML `sensor.watermeter_stand` en `sensor.watermeter_flow` aan naar je eigen meter.

## Hoe het werkt

- **Dagwaarden:** elke dag op de controletijd (standaard 00:05) en bij het opstarten haalt de integratie de dagelijkse `change` uit de recorder-statistiek van de meter. Er zijn geen helpers nodig.
- **Periodes:** het verbruik wordt bijgehouden ten opzichte van de meterstand aan het begin van elke periode en blijft bewaard over herstarts heen. Gaat de meterstand omlaag (bijvoorbeeld door een vervangen meter), dan beginnen de periodes opnieuw.
- **Stroming:** het water "loopt" zolang de meterstand in de laatste *n* minuten (standaard 15) is gestegen.

## Tests

```
pip install pytest-homeassistant-custom-component
pytest tests
```

## Credits

Geïnspireerd door [henkhoekema/Waterverbruik-en-bewaking](https://github.com/henkhoekema/Waterverbruik-en-bewaking).

## Licentie

MIT, zie [LICENSE](LICENSE).
