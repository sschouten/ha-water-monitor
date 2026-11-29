# Waterbewaking

🇬🇧 [English](README.md) · 🇳🇱 Nederlands

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/github/v/release/sschouten/ha-water-monitor)
![License](https://img.shields.io/badge/license-MIT-green)

Waterverbruik, tapbeurten en lekbewaking voor Home Assistant. Werkt met elke watermeter-sensor met een totale meterstand, zoals een S0Tool, een HomeWizard-watermeter of een ESPHome-pulsteller. Ook meters met 1 liter per puls die eens per minuut bijwerken worden ondersteund.

![Dashboard overzicht](docs/images/dashboard-overzicht.png)

## Functies

- **Verbruik per periode:** vandaag, deze week, deze maand en dit jaar. Bij de eerste start worden deze waarden uit de recorder-statistiek opgebouwd.
- **Afwijkend verbruik:** het gemiddelde van de 7 dagen vóór gisteren, plus 25%, is de drempel. Na 3 dagen op rij boven de drempel volgt één melding. Alles is instelbaar.
- **Lekkage (onafgebroken stroming):** na 30 minuten onafgebroken stroming. In het nachtvenster (00:00–06:30) volgt één melding per nacht.
- **Tapbeurten:** liters, duur en gemiddelde stroming per tapbeurt, ook live tijdens het tappen. Korte pauzes tellen niet als nieuwe tapbeurt.
- **Warm water per tapbeurt:** met een optionele binary sensor, bijvoorbeeld de warmwatertap van een Intergas-ketel.
- **Lekkend toilet:** herkent herhaalde, gelijke kleine bijvullingen binnen korte tijd (een lekkende vlotter of spoelklep). Standaard alleen 's nachts.
- **Meter bereikbaar:** een melding als de watermeter offline is, want dan werkt de lekbewaking niet.
- **Lektest:** een schakelaar die 5 minuten een lek simuleert en een TEST-melding stuurt, zonder water te verspillen.
- **Afwezigheid & vakantie:** als niemand thuis is (aanwezigheidsentiteit) of de vakantiemodus aan staat, geeft 5 minuten stroming al een alarm. In de vakantiemodus krijg je ook dagelijks een "alles ok"-bericht.
- **Bekend verbruik:** sproeiers, het bijvullen van de jacuzzi en dergelijke geven geen lekalarm en worden apart geteld.
- **Weekdagpatroon:** de drempel kan zaterdag vergelijken met eerdere zaterdagen, in plaats van met de laatste 7 dagen.
- **Vorstwaarschuwing:** bij vorst, met een dringende melding als de buitenkraan open staat.
- **Waterkosten:** kosten vandaag, deze maand en dit jaar, met een vaste prijs per m³ of een prijs-sensor, plus het vastrecht per jaar naar rato.
- **Kosten per douchebeurt:** water plus gas. Het gas wordt berekend uit liters en temperaturen, of uitgelezen van je gasmeter. Gasprijs vast of via een sensor.
- **Herkenning van tapbeurten:** elke tapbeurt krijgt een soort: douche, toilet, wasmachine, vaatwasser, bekend verbruik of kraan/overig. Wasmachine en vaatwasser worden herkend aan de vermogenssensor van hun slimme stekker, te kiezen uit een lijst met alle vermogenssensoren.
- **Weekrapport** via je meldingsactie: verbruik t.o.v. de week ervoor, kosten, tapbeurten per soort en meldingen. Dag, tijd en elk onderdeel stel je in op de Config-tab (standaard maandag 09:00).
- **Hoofdkraan (optioneel):** de kraan automatisch dichtzetten bij een nachtelijk lek en/of een lekkend toilet. Ondersteunt `valve`, `switch` en `input_boolean`.
- **Meldingen via elke actie,** bijvoorbeeld `whatsapp.send_message`, `notify.mobile_app_x` of `notify.send_message`, plus events voor eigen automations.
- **Dashboard** in de map `dashboards/`.

## Installatie via HACS

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sschouten&repository=ha-water-monitor&category=integration)

1. Klik op de knop hierboven, of voeg in HACS via ⋮ › **Custom repositories** de repo `https://github.com/sschouten/ha-water-monitor` toe als **Integration**.
2. Installeer **Waterbewaking** en herstart Home Assistant.
3. Klik op de knop hieronder, of ga naar **Instellingen › Apparaten en diensten › Integratie toevoegen › Waterbewaking**.

   [![Integratie toevoegen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=waterbewaking)

4. Kies de meterstand-sensor (device class `water`, in m³ of L). De stromingssensor, de warmwatersensor en de meldingsactie zijn optioneel.

Onder **Configureren** staan alleen de bronnen: stroming-, warmwater- en gasmeter-sensor, meldingsactie, aanwezigheid, entiteiten voor bekend verbruik, buitentemperatuur en buitenkraan, prijs-sensoren en de hoofdkraan.

Alle andere instellingen (getallen, tijden, aan/uit-schakelaars en keuzes) zijn **configuratie-entiteiten** van het apparaat Waterbewaking: `number.waterbewaking_*`, `time.waterbewaking_*`, `switch.waterbewaking_*` en `select.waterbewaking_*`. Je past ze aan op de apparaatpagina of op een dashboard (het meegeleverde dashboard heeft een Config-tab). Wijzigingen werken direct, zonder herladen. Instellingen uit de opties van een eerdere versie worden automatisch overgenomen.

- **Gevoeligheid in plaats van getallen:** lekdetectie en toiletlekdetectie hebben elk één keuze: laag, normaal, hoog of eigen. Alleen bij *eigen* stel je de minuten en aantallen zelf in; pas je een van die getallen aan, dan springt de keuze vanzelf op *eigen*.
- **Geavanceerde instellingen** (zo'n 30, zoals marges, pauzes, temperaturen en ketelrendement) zijn verborgen op de apparaatpagina, maar werken gewoon op dashboards.
- **Prijzen:** stel je onder Configureren › Prijs-sensoren een prijs-sensor in, dan wordt die gebruikt; anders de vaste prijs uit de instellingen.

### Voorbeelden van meldingen

| Actie | Doel |
|---|---|
| `whatsapp.send_message` | `120363...@g.us` (groeps-id) |
| `notify.mobile_app_iphone` | *(leeg)* |
| `notify.send_message` | `notify.mijn_notifier` (entiteit) |

## Vereisten

- Recorder met long-term statistics voor de meter-sensor (`state_class: total_increasing`)
- Home Assistant 2025.6 of nieuwer (het icoon is zichtbaar vanaf 2026.3)

## Entiteiten

| Entiteit | Beschrijving |
|---|---|
| `sensor.waterbewaking_meter_reading` | Meterstand (m³), kopie van je meter-sensor |
| `sensor.waterbewaking_flow` | Stroming (L/min): van je stromingssensor, of berekend uit de meterstand |
| `sensor.waterbewaking_usage_today` / `_week` / `_month` / `_year` | Verbruik in de lopende periode (m³) |
| `sensor.waterbewaking_usage_yesterday` | Verbruik gisteren; attribuut `history` (31 dagen) |
| `sensor.waterbewaking_average` / `_threshold` | Voortschrijdend gemiddelde en alarmdrempel |
| `sensor.waterbewaking_days_above_threshold` | Aantal dagen op rij boven de drempel |
| `sensor.waterbewaking_current_session` | Liters van de lopende tapbeurt |
| `sensor.waterbewaking_last_session` | Liters van de laatste tapbeurt; attribuut `recent` (10 tapbeurten) |
| `sensor.waterbewaking_last_session_duration` / `_flow` / `_hot_water` | Duur, gemiddelde stroming en % warm water (standaard uit; staan ook als attribuut bij `last_session`) |
| `sensor.waterbewaking_sessions_today` | Aantal tapbeurten vandaag; attribuut `by_type` met aantal en liters per soort |
| `sensor.waterbewaking_continuous_flow` / `_last_flow` | Minuten onafgebroken stroming en tijdstip van de laatste stroming |
| `binary_sensor.waterbewaking_water_running` | Water loopt |
| `binary_sensor.waterbewaking_leak` | Lekkage (onafgebroken stroming) |
| `binary_sensor.waterbewaking_toilet_leak` | Lekkend toilet |
| `binary_sensor.waterbewaking_abnormal_usage` | Afwijkend dagverbruik |
| `binary_sensor.waterbewaking_meter_ok` | Watermeter bereikbaar |
| `binary_sensor.waterbewaking_night_window` | Nachtbewaking actief |
| `binary_sensor.waterbewaking_away` | Niemand thuis / vakantie (strenge bewaking) |
| `binary_sensor.waterbewaking_excluded_usage` | Bekend verbruik actief (sproeiers, jacuzzi, …) |
| `sensor.waterbewaking_excluded_today` | Liters bekend verbruik vandaag |
| `binary_sensor.waterbewaking_frost` | Vorst (buitentemperatuur) |
| `sensor.waterbewaking_cost_today` / `_month` / `_year` | Waterkosten incl. vastrecht naar rato (attributen `usage_cost`, `fixed_cost`, `price`). Alleen als er een prijs is ingesteld |
| `sensor.waterbewaking_water_price` | Actuele waterprijs per m³ (bruikbaar in het Energie-dashboard) |
| `sensor.waterbewaking_last_shower_cost` | Kosten van de laatste douchebeurt, water + gas (attributen `water_cost`, `gas_cost`, `gas_m3`, `recent`). Vereist de warmwater-sensor |
| `switch.waterbewaking_vacation` | Vakantiemodus |
| `button.waterbewaking_send_report` | Weekrapport nu sturen |
| `number.` / `time.` / `switch.` / `select.waterbewaking_<instelling>` | Instellingen (categorie Configuratie), bijv. `select.waterbewaking_washer_entity`, `time.waterbewaking_report_time` |
| `switch.waterbewaking_leak_test` | Lektest (5 minuten) |
| `button.waterbewaking_test_notification` / `_reset_alarm` / `_refresh_statistics` | Bediening |

### Events

- `waterbewaking_alert` met een `type`:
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
- `waterbewaking_session` na elke tapbeurt, met `volume`, `duration`, `avg_flow` en `hot_water_pct`.
- `waterbewaking_report` met de `message` van het weekrapport.
- Elke tapbeurt in `waterbewaking_session` en `recent` heeft een `type`: `shower`, `toilet`, `washer`, `dishwasher`, `known` of `tap`.
- `waterbewaking_shower` na elke douchebeurt, met `volume`, `gas_m3`, `water_cost`, `gas_cost` en `cost`.

## Energie-dashboard

- **Waterverbruik:** voeg `sensor.waterbewaking_meter_reading` toe onder *Instellingen › Dashboards › Energie › Waterverbruik* (device class `water`, state class `total_increasing`). Je eigen meter-sensor kan ook.
- **Waterprijs:** kies *Gebruik een entiteit met de actuele prijs* en selecteer `sensor.waterbewaking_water_price` (per m³). Die volgt de vaste prijs of je prijs-sensor. Het Energie-dashboard telt het vastrecht niet mee; `sensor.waterbewaking_cost_*` wel.

## InfluxDB / Grafana

Alle sensoren zijn gewone Home Assistant-entiteiten, dus de InfluxDB-integratie neemt ze mee. Voorbeeld om alleen de nuttige te bewaren:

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

Wil je één regel per tapbeurt? Sla het event `waterbewaking_session` op met een eigen automation.

## Dashboard

`dashboards/water-dashboard.yaml` is een compleet dashboard in donkere tablet-stijl, verdeeld over tabs:
- **Water:** het overzicht met statustegels; tik op een tegel voor een pop-up met details
- **Grafieken:** dag-, uur- en maandverbruik, stroming met lekalarm en de laatste 7 dagen
- **Tapbeurten:** tapbeurten per soort, de laatste tapbeurten en douchebeurten
- **Kosten:** kosten per dag, maand en jaar, met grafieken
- **Config:** alle instellingen, elk met korte uitleg en een ⓘ-pop-up per groep; onderdelen klappen open als een functie aan staat

Het dashboard gebruikt alleen `waterbewaking_*`-entiteiten, dus aanpassen is niet nodig. Vereist (HACS): button-card, Mushroom, Bubble Card, layout-card, card-mod, apexcharts-card en fold-entity-row.

De grafieken gebruiken de statistiek van `sensor.waterbewaking_meter_reading`, die begint bij de installatie. Wil je oudere historie zien? Vervang die sensor dan in de grafieken door je eigen meter-sensor.

| Overzicht | Grafieken | Bewaking |
|---|---|---|
| ![Overzicht](docs/images/dashboard-overzicht.png) | ![Grafieken](docs/images/dashboard-grafieken.png) | ![Bewaking](docs/images/dashboard-bewaking.png) |

## Hoe het werkt

- **Stroming:** het water "loopt" zolang de meterstand in de laatste *n* minuten (standaard 15) is gestegen. Daardoor worden ook kleine lekken op pulsmeters gezien, vanaf ongeveer 0,07 L/min bij 1 L per puls.
- **Tapbeurten:** een tapbeurt begint bij stroming en eindigt na een pauze van 150 s (instelbaar). Met een stromingssensor telt alleen de tijd met stroming mee voor de duur.
- **Lekkend toilet:** tapbeurten van 0,5–3 L die binnen 1 L van elkaar liggen. Bij 4 stuks binnen 60 minuten gaat het alarm aan. Na 2 uur zonder zulke bijvullingen wist het weer. Is er die nacht al een lekmelding verstuurd, dan volgt geen tweede melding.
- **Kosten:** elke stijging van de meter wordt geprijsd tegen de prijs van dat moment, dus een wisselende (dynamische) prijs klopt ook. Verbruik terwijl Home Assistant uit stond, krijgt de eerste prijs daarna. Het vastrecht telt per begonnen dag een dagdeel mee (jaarbedrag ÷ dagen in het jaar).
- **Douchebeurt:** een tapbeurt waarbij de warmwater-sensor minstens 50% van de tijd aan stond, met minstens 15 L en 2 minuten (instelbaar). Berekend gas: liters × warm aandeel × (40 − 10 °C) × 4,186 kJ ÷ (35,17 MJ/m³ × 90% rendement); temperaturen en rendement zijn instelbaar. Bij de methode gasmeter wordt de meter 5 minuten na de douchebeurt uitgelezen; verwarming die tegelijk brandt, telt dan mee.
- **Herkenning:** eerst bekend verbruik, dan wasmachine / vaatwasser (vermogen boven 5 W tijdens de tapbeurt, korte pauzes tot 5 min toegestaan), dan douche, dan toiletspoeling (3–9 L, hooguit 120 s, minder dan 10% warm water). De rest is *kraan/overig*. Alle grenzen zijn instellingen.
- **Weekrapport:** over de laatste 7 volledige dagen. De kosten komen uit de bewaarde dagtotalen, dus het eerste rapport na installatie kan over minder dagen gaan.
- **Dagwaarden:** komen uit de recorder-statistiek (`change` per dag). Er zijn geen helpers nodig.

## Disclaimer

Deze integratie vervangt geen lekdetectoren bij apparaten. Een plotseling lek dat alleen ontstaat terwijl je tapt, valt niet op als onafgebroken stroming. Test je instellingen, bijvoorbeeld met de lektest.

## Tests

```
pip install pytest-homeassistant-custom-component
pytest tests
```

## Credits

- Idee voor de dagbewaking: [henkhoekema/Waterverbruik-en-bewaking](https://github.com/henkhoekema/Waterverbruik-en-bewaking)
- Ideeën voor tapbeurten, toilet-lek, sensorgezondheid en hoofdkraan: [markaggar/Water-Monitor](https://github.com/markaggar/Water-Monitor)

## Licentie

MIT, zie [LICENSE](LICENSE).
