# Waterbewaking

🇬🇧 [English](README.md) · 🇳🇱 Nederlands

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/github/v/release/sschouten/ha-water-monitor)
![License](https://img.shields.io/badge/license-MIT-green)

Waterverbruik, tapbeurten, kosten en lekbewaking voor Home Assistant. Werkt met elke watermeter-sensor met een totale meterstand, zoals een S0Tool, een HomeWizard-watermeter of een ESPHome-pulsteller. Ook meters met 1 liter per puls die eens per minuut bijwerken worden ondersteund.

![Dashboard overzicht](docs/images/dashboard-overzicht.png)

## Inhoud

- [Functies](#functies)
- [Installatie](#installatie-via-hacs)
- [Instellen](#instellen)
- [Dashboard](#dashboard)
- [Entiteiten](#entiteiten)
- [Events & automations](#events--automations)
- [Energie-dashboard](#energie-dashboard)
- [InfluxDB / Grafana](#influxdb--grafana)
- [Hoe het werkt](#hoe-het-werkt)
- [Bijwerken](#bijwerken)

## Functies

**Verbruik**
- **Per periode:** vandaag, deze week, deze maand en dit jaar. Bij de eerste start worden deze waarden uit de recorder-statistiek opgebouwd.
- **Afwijkend verbruik:** een dag telt als te hoog bij 25% boven het gemiddelde van de 7 dagen ervoor (of van dezelfde weekdag in eerdere weken). Na 3 zulke dagen op rij volgt één melding.
- **Tapbeurten:** liters, duur, gemiddelde stroming en aandeel warm water per tapbeurt, ook live tijdens het tappen. Korte pauzes tellen niet als nieuwe tapbeurt.
- **Herkenning:** elke tapbeurt krijgt een soort: douche, toilet, wasmachine, vaatwasser, bekend verbruik of kraan/overig. Wasmachine en vaatwasser worden herkend aan de vermogenssensor van hun slimme stekker.

**Lekken en veiligheid**
- **Onafgebroken stroming:** een alarm na 30 minuten onafgebroken stroming tijdens de nachtbewaking (00:00–06:30), één melding per nacht.
- **Lekkend toilet:** herkent herhaalde, gelijke kleine bijvullingen (een lekkende vlotter of spoelklep). Standaard alleen 's nachts.
- **Afwezigheid & vakantie:** als niemand thuis is of de vakantiemodus aan staat, geeft 5 minuten stroming al een alarm. In de vakantiemodus krijg je ook dagelijks een "alles ok"-bericht.
- **Eenvoudige gevoeligheid:** lek- en toiletdetectie hebben elk één keuze, *laag*, *normaal*, *hoog* of *eigen*, in plaats van een rij getallen.
- **Bekend verbruik:** sproeiers, het bijvullen van de jacuzzi en dergelijke geven geen lekalarm en worden apart geteld.
- **Vorstwaarschuwing:** met een dringende melding als de buitenkraan open staat.
- **Meter bereikbaar:** een melding als de watermeter offline is.
- **Lektest:** een schakelaar die 5 minuten een lek simuleert, zonder water te verspillen.
- **Hoofdkraan (optioneel):** gaat automatisch dicht bij een nachtelijk lek, een lekkend toilet en/of stroming als je weg bent. Ondersteunt `valve`, `switch` en `input_boolean`.

**Kosten**
- **Waterkosten** vandaag, deze maand en dit jaar, inclusief het vastrecht per jaar naar rato.
- **Kosten per douchebeurt:** water plus gas. Het gas wordt berekend uit liters en temperaturen, of uitgelezen van je gasmeter.
- **Prijs uit een sensor of vast:** stel je een prijs-sensor in, dan wordt die automatisch gebruikt; anders de vaste prijs.

**Rapportage**
- **Weekrapport** via je meldingsactie: verbruik t.o.v. de week ervoor, kosten, tapbeurten per soort en meldingen. Dag, tijd en onderdelen zijn instelbaar (standaard maandag 09:00).
- **Meldingen via elke actie,** bijvoorbeeld `whatsapp.send_message`, `notify.mobile_app_x` of `notify.send_message`, plus events voor eigen automations.
- **Kant-en-klaar dashboard** met vijf tabs, waaronder een Config-tab met uitleg bij elke instelling.
- **Interface** in het Nederlands en Engels.

## Installatie via HACS

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sschouten&repository=ha-water-monitor&category=integration)

1. Klik op de knop hierboven, of voeg in HACS via ⋮ › **Custom repositories** de repo `https://github.com/sschouten/ha-water-monitor` toe als **Integration**.
2. Installeer **Waterbewaking** en herstart Home Assistant.
3. Klik op de knop hieronder, of ga naar **Instellingen › Apparaten en diensten › Integratie toevoegen › Waterbewaking**.

   [![Integratie toevoegen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=waterbewaking)

4. Kies de meterstand-sensor (device class `water`, in m³ of L). De rest is optioneel.

**Vereisten**
- Recorder met long-term statistics voor de meter-sensor (`state_class: total_increasing`).
- Home Assistant 2025.6 of nieuwer (het icoon is zichtbaar vanaf 2026.3).

## Instellen

Instellingen staan op twee plekken: **Configureren** voor de bronnen, en **configuratie-entiteiten** voor de rest.

### 1. Bronnen (Configureren)

Ga naar **Instellingen › Apparaten en diensten › Waterbewaking › Configureren**. Alles is optioneel:

| Onderdeel | Wat stel je in |
|---|---|
| Bronnen | Stromingssensor (L/min), warmwater-sensor (binair, bijv. de warmwatertap van een Intergas-ketel), gasmeter-sensor |
| Meldingen | Meldingsactie en doel |
| Afwezigheid | Aanwezigheidsentiteit (persoon, groep of zone) |
| Uitsluiten | Entiteiten voor bekend verbruik, bijv. sproeiers of de jacuzzipomp |
| Vorst | Buitentemperatuur-sensor en buitenkraan |
| Prijzen | Waterprijs-sensor en gasprijs-sensor |
| Hoofdkraan | De hoofdkraan (`valve`, `switch` of `input_boolean`) |

Voorbeelden van meldingen:

| Actie | Doel |
|---|---|
| `whatsapp.send_message` | `120363...@g.us` (groeps-id) |
| `notify.mobile_app_iphone` | *(leeg)* |
| `notify.send_message` | `notify.mijn_notifier` (entiteit) |

### 2. Instellingen (configuratie-entiteiten)

Alle andere instellingen zijn `number`-, `time`-, `switch`- en `select`-entiteiten van het apparaat Waterbewaking. Je past ze aan op de apparaatpagina of op de **Config-tab** van het meegeleverde dashboard. Wijzigingen werken direct, zonder herladen.

![Config-tab](docs/images/dashboard-config.png)

| Groep | Belangrijkste instellingen |
|---|---|
| Meldingen | Welke meldingen je krijgt, dagelijks vakantiebericht, taal van meldingen, testmelding |
| Weekrapport | Aan/uit, dag, tijd en welke onderdelen (verbruik, kosten, tapbeurten, meldingen) |
| Lekdetectie | Gevoeligheid, start/einde nachtbewaking, minimale hoeveelheid bij afwezigheid, vorsttemperatuur |
| Dagverbruik | Alarmdrempel (%), dagen boven drempel, gemiddelde (voortschrijdend of zelfde weekdag) |
| Lekkend toilet | Aan/uit, alleen 's nachts, gevoeligheid |
| Herkenning tapbeurten | Stekker van wasmachine en vaatwasser, met hun vermogensgrens |
| Kosten | Waterprijs per m³, vastrecht per jaar, gasprijs per m³ |
| Douche | Gasmethode (berekend of gasmeter), met temperaturen en ketelrendement |
| Hoofdkraan | Dicht bij nachtelijk lek, lekkend toilet en/of stroming als je weg bent |

**Gevoeligheid**

| Niveau | Lek (nacht / afwezig) | Lekkend toilet |
|---|---|---|
| Laag | 60 min / 15 min | 6 gelijke bijvullingen binnen 45 min, ±0,5 L |
| Normaal (standaard) | 30 min / 5 min | 4 gelijke bijvullingen binnen 60 min, ±1 L |
| Hoog | 15 min / 3 min | 3 gelijke bijvullingen binnen 90 min, ±1,5 L |
| Eigen | zelf instellen | zelf instellen |

Pas je een van deze getallen aan, dan springt het niveau vanzelf op *eigen*.

**Geavanceerde instellingen.** Zo'n 30 instellingen, zoals marges, pauzes, herkenningsgrenzen en temperaturen, zijn gemarkeerd als geavanceerd. Ze zijn verborgen op de apparaatpagina, maar werken gewoon op dashboards. Op de Config-tab staan ze per groep in een ingeklapt blok **Geavanceerd**.

**Afwezigheidsalarm.** Als niemand thuis is, is voor een alarm zowel de duur van het gevoeligheidsniveau nodig *als* een minimale hoeveelheid in dat stuk (standaard 5 L, `number.waterbewaking_away_min_volume`, 0 = uit). Twee losse liters met een paar minuten ertussen geven dus geen alarm. In de melding staan de minuten en de liters.

**Taal van meldingen.** Meldingen en het weekrapport zijn Nederlands of Engels. *Automatisch* volgt de taal van Home Assistant (Nederlands als die op Nederlands staat, anders Engels); met `select.waterbewaking_message_language` zet je de taal vast. Installaties van voor 1.6 blijven op Nederlands tot je dit wijzigt.

**Mislukte meldingen.** Als de meldactie faalt of niet bestaat, toont Home Assistant een reparatie en de gemiste melding als blijvende melding. De reparatie verdwijnt zodra een melding weer aankomt.

**Prijzen.** Is er onder Configureren een prijs-sensor ingesteld, dan wordt die gebruikt; anders de vaste prijs. Vul prijzen in inclusief btw en, voor water, inclusief belasting op leidingwater. Sensoren in €/L worden omgerekend naar €/m³.

## Dashboard

[`dashboards/water-dashboard.yaml`](dashboards/water-dashboard.yaml) is een compleet dashboard in donkere tablet-stijl. Maak een nieuw dashboard, open **Bewerken › Ruwe configuratie-editor** en plak de YAML. Het gebruikt alleen `waterbewaking_*`-entiteiten, dus aanpassen is niet nodig.

| Tab | Inhoud |
|---|---|
| **Water** | Overzichtstegels; tik op een tegel voor een pop-up met details |
| **Grafieken** | Dag-, uur- en maandverbruik, en stroming met het lekalarm |
| **Tapbeurten** | Tapbeurten per soort vandaag, de laatste tapbeurt, recente tapbeurten en douchebeurten |
| **Kosten** | Kosten per dag, maand en jaar, met grafieken en de laatste douchebeurten |
| **Config** | Alle instellingen met uitleg, een ⓘ-pop-up per groep, en blokken die pas openklappen als een functie aan staat |

Vereist (HACS): button-card, Mushroom, Bubble Card, layout-card, card-mod, apexcharts-card en fold-entity-row.

De grafieken gebruiken de statistiek van `sensor.waterbewaking_meter_reading`, die begint bij de installatie. Wil je oudere historie zien? Vervang die sensor dan in de grafieken door je eigen meter-sensor.

| Grafieken | Tapbeurten | Kosten |
|---|---|---|
| ![Grafieken](docs/images/dashboard-grafieken.png) | ![Tapbeurten](docs/images/dashboard-tapbeurten.png) | ![Kosten](docs/images/dashboard-kosten.png) |

## Entiteiten

| Entiteit | Beschrijving |
|---|---|
| `sensor.waterbewaking_meter_reading` | Meterstand (m³), kopie van je meter-sensor |
| `sensor.waterbewaking_flow` | Stroming (L/min): van je stromingssensor, of berekend uit de meterstand |
| `sensor.waterbewaking_usage_today` / `_week` / `_month` / `_year` | Verbruik in de lopende periode (m³) |
| `sensor.waterbewaking_usage_yesterday` | Verbruik gisteren; attribuut `history` (31 dagen) |
| `sensor.waterbewaking_average` / `_threshold` | Gemiddelde en alarmdrempel |
| `sensor.waterbewaking_days_above_threshold` | Aantal dagen op rij boven de drempel |
| `sensor.waterbewaking_current_session` | Liters van de lopende tapbeurt (attributen `active`, `duration_s`, `hot_water`) |
| `sensor.waterbewaking_last_session` | Liters van de laatste tapbeurt; attributen `duration`, `avg_flow`, `hot_water_pct`, `type` en `recent` (10 tapbeurten) |
| `sensor.waterbewaking_last_session_duration` / `_flow` / `_hot_water` | Dezelfde waarden als losse sensoren (standaard uit) |
| `sensor.waterbewaking_sessions_today` | Aantal tapbeurten vandaag; attribuut `by_type` met aantal en liters per soort |
| `sensor.waterbewaking_continuous_flow` / `_last_flow` | Minuten onafgebroken stroming en tijdstip van de laatste stroming |
| `sensor.waterbewaking_excluded_today` | Liters bekend verbruik vandaag |
| `sensor.waterbewaking_cost_today` / `_month` / `_year` | Waterkosten incl. vastrecht naar rato (attributen `usage_cost`, `fixed_cost`, `price`). Alleen als er een prijs is ingesteld |
| `sensor.waterbewaking_water_price` | Actuele waterprijs per m³ |
| `sensor.waterbewaking_last_shower_cost` | Kosten van de laatste douchebeurt, water + gas (attributen `water_cost`, `gas_cost`, `gas_m3`, `recent`). Vereist de warmwater-sensor |
| `binary_sensor.waterbewaking_water_running` | Water loopt |
| `binary_sensor.waterbewaking_leak` | Lekkage (onafgebroken stroming) |
| `binary_sensor.waterbewaking_toilet_leak` | Lekkend toilet |
| `binary_sensor.waterbewaking_abnormal_usage` | Afwijkend dagverbruik |
| `binary_sensor.waterbewaking_meter_ok` | Watermeter bereikbaar |
| `binary_sensor.waterbewaking_night_window` | Nachtbewaking actief |
| `binary_sensor.waterbewaking_away` | Niemand thuis / vakantie (strenge bewaking) |
| `binary_sensor.waterbewaking_excluded_usage` | Bekend verbruik actief |
| `binary_sensor.waterbewaking_frost` | Vorst (buitentemperatuur) |
| `switch.waterbewaking_vacation` | Vakantiemodus |
| `switch.waterbewaking_leak_test` | Lektest (5 minuten) |
| `button.waterbewaking_send_report` | Weekrapport nu sturen |
| `button.waterbewaking_test_notification` / `_reset_alarm` / `_refresh_statistics` | Bediening |
| `number.` / `time.` / `switch.` / `select.waterbewaking_<instelling>` | Instellingen (categorie Configuratie), bijv. `select.waterbewaking_leak_sensitivity` |

## Events & automations

- `waterbewaking_alert` met een `type`: `night_leak`, `toilet_leak`, `abnormal_usage`, `meter_unavailable`, `meter_recovered`, `leak_test`, `away_leak`, `vacation_report`, `frost` of `frost_tap_open`.
- `waterbewaking_session` na elke tapbeurt, met `volume`, `duration`, `avg_flow`, `hot_water_pct` en `type` (`shower`, `toilet`, `washer`, `dishwasher`, `known` of `tap`).
- `waterbewaking_shower` na elke douchebeurt, met `volume`, `gas_m3`, `water_cost`, `gas_cost` en `cost`.
- `waterbewaking_report` met de `message` van het weekrapport.

De meldingsteksten zijn Nederlands. Wil je eigen teksten? Laat de meldingsactie leeg en maak een automation op het event `waterbewaking_alert`. Voorbeeld: een lamp laten knipperen bij een lekkend toilet.

```yaml
triggers:
  - trigger: event
    event_type: waterbewaking_alert
    event_data:
      type: toilet_leak
actions:
  - action: light.turn_on
    target:
      entity_id: light.hal
    data:
      flash: long
```

## Energie-dashboard

- **Waterverbruik:** voeg `sensor.waterbewaking_meter_reading` toe onder *Instellingen › Dashboards › Energie › Waterverbruik*. Je eigen meter-sensor kan ook.
- **Waterprijs:** kies *Gebruik een entiteit met de actuele prijs* en selecteer `sensor.waterbewaking_water_price`. Die volgt de vaste prijs of je prijs-sensor. Het Energie-dashboard telt het vastrecht niet mee; `sensor.waterbewaking_cost_*` wel.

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
      - sensor.waterbewaking_last_session
      - sensor.waterbewaking_last_shower_cost
      - binary_sensor.waterbewaking_*
```

Wil je één regel per tapbeurt? Sla het event `waterbewaking_session` op met een eigen automation.

## Hoe het werkt

- **Stroming:** het water "loopt" zolang de meterstand in de laatste 15 minuten (instelbaar) is gestegen. Daardoor worden ook kleine lekken op pulsmeters gezien, vanaf ongeveer 0,07 L/min bij 1 L per puls. Zonder stromingssensor wordt de stroming geschat uit de grootte van elke meterstap en de tijd ertussen.
- **Onafgebroken stroming:** de tijd tussen de eerste en de laatste meterstap van één stuk (stappen met minder dan het stromingsvenster ertussen). De stille tijd na de laatste stap telt niet mee, dus één losse puls is nooit een lek.
- **Licht voor Home Assistant:** de integratie reageert op meterwijzigingen en controleert alleen elke 15 s als er water loopt of een tapbeurt open staat, anders elke 60 s. Entiteiten worden alleen bijgewerkt als hun waarde verandert, instellingen alleen als een instelling verandert, lange lijsten (historie, recente tapbeurten) blijven buiten de recorder en gewone statuswijzigingen worden gebundeld opgeslagen.
- **Tapbeurten:** een tapbeurt begint bij stroming en eindigt na een pauze van 150 s (instelbaar). Met een stromingssensor telt alleen de tijd met stroming mee voor de duur.
- **Lekkend toilet:** zoekt kleine tapbeurten (0,5–3 L) die qua grootte dicht bij elkaar liggen. Bij gevoeligheid *normaal* gaat het alarm aan bij 4 stuks binnen 60 minuten. Na 2 uur zonder zulke bijvullingen wist het weer. Is er die nacht al een lekmelding verstuurd, dan volgt geen tweede.
- **Herkenning:** eerst bekend verbruik, dan wasmachine / vaatwasser (vermogen boven 5 W tijdens de tapbeurt, korte pauzes tot 5 min toegestaan), dan douche, dan toiletspoeling (3–9 L, hooguit 120 s, minder dan 10% warm water). De rest is *kraan/overig*. Alle grenzen zijn instellingen.
- **Douchebeurt:** een tapbeurt waarbij de warmwater-sensor minstens 50% van de tijd aan stond, met minstens 15 L en 2 minuten. Berekend gas: liters × warm aandeel × (40 − 10 °C) × 4,186 kJ ÷ (35,17 MJ/m³ × 90% rendement). Bij de methode gasmeter wordt de meter 5 minuten na de douchebeurt uitgelezen; verwarming die tegelijk brandt, telt dan mee.
- **Kosten:** elke stijging van de meter wordt geprijsd tegen de prijs van dat moment, dus een dynamische prijs klopt ook. Verbruik terwijl Home Assistant uit stond, krijgt de eerste prijs daarna. Het vastrecht telt per begonnen dag een dagdeel mee (jaarbedrag ÷ dagen in het jaar).
- **Weekrapport:** over de laatste 7 volledige dagen. De kosten komen uit de bewaarde dagtotalen, dus het eerste rapport na installatie kan over minder dagen gaan.
- **Dagwaarden:** komen uit de recorder-statistiek (`change` per dag). Er zijn geen helpers nodig.

## Bijwerken

- Instellingen uit de opties van een eerdere versie worden automatisch overgenomen. Lek- en toiletwaarden die bij een niveau passen, krijgen dat niveau; andere waarden worden *eigen*.
- Sinds 1.5.0 zijn de keuzes voor de prijsbron weg (de prijs-sensor wordt automatisch gebruikt) en staan de losse sensoren `last_session_duration` / `_flow` / `_hot_water` uit; hun waarden staan als attribuut bij `sensor.waterbewaking_last_session`. Gebruik je ze, zet ze dan weer aan op de entiteitpagina.
- 1.6.0 voegt een minimale hoeveelheid voor het afwezigheidsalarm toe (standaard 5 L) en een taal voor meldingen (bestaande installaties blijven Nederlands). `sensor.waterbewaking_flow` is afgerond op 0,1 L/min.
- Alle wijzigingen staan in [CHANGELOG.md](CHANGELOG.md).

## Disclaimer

Deze integratie vervangt geen lekdetectoren bij apparaten. Een lek dat alleen ontstaat terwijl je tapt, valt niet op als onafgebroken stroming. Test je instellingen, bijvoorbeeld met de lektest.

## Diagnose

Instellingen › Apparaten & diensten › Waterbewaking › ⋮ › **Diagnostische gegevens downloaden** geeft één bestand met de instellingen en de interne tellers (stroming, lek, afwezigheid, tapbeurt). Het meldingsdoel staat er niet in. Voeg het toe aan een issue.

## Tests

De tests draaien ook op GitHub bij elke push en voor elke release.

```
pip install pytest-homeassistant-custom-component
pytest tests
```

## Credits

- Idee voor de dagbewaking: [henkhoekema/Waterverbruik-en-bewaking](https://github.com/henkhoekema/Waterverbruik-en-bewaking)
- Ideeën voor tapbeurten, toilet-lek, sensorgezondheid en hoofdkraan: [markaggar/Water-Monitor](https://github.com/markaggar/Water-Monitor)

## Licentie

MIT, zie [LICENSE](LICENSE).
