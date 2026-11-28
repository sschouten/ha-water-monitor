# ha-water-monitor

Waterverbruik en lekbewaking voor Home Assistant, op basis van een **S0Tool** (huizebruin, ESPHome) op de watermeter.

Geïnspireerd door [henkhoekema/Waterverbruik-en-bewaking](https://github.com/henkhoekema/Waterverbruik-en-bewaking) (HomeWizard), opnieuw opgebouwd voor de S0Tool en als één package.

## Wat doet het?

- Registreert het verbruik per dag, week, maand en jaar (utility meters).
- Haalt elke nacht om 00:05 de dagwaarden van de laatste 8 dagen uit de recorder-statistiek van de meterstand. Er zijn dus geen aparte helpers per dag nodig.
- Berekent het gemiddelde van de 7 dagen vóór gisteren en een alarmdrempel van +25%.
- Toetst om 00:07 het verbruik van gisteren tegen die drempel. Bij 3 dagen op rij boven de drempel volgt een WhatsApp-melding.
- Nachtelijke lekdetectie: loopt er tussen 00:00 en 06:30 minstens 30 minuten onafgebroken water, dan volgt één WhatsApp-melding per nacht.

## Waarom stroming via de meterstand?

De S0Tool telt per liter en werkt de stand hooguit één keer per minuut bij. `sensor.watermeter_flow` valt ongeveer 60 seconden na de laatste puls terug naar 0. Een klein lek (minder dan 1 L/min) zie je daardoor niet als doorlopende stroming.

Daarom gaat `binary_sensor.water_stroming_recent` aan bij elke stijging van de meterstand en weer uit na 15 minuten zonder stijging. `binary_sensor.water_langdurige_stroming` gaat aan als dat 30 minuten onafgebroken zo is. Zo wordt een lek vanaf ongeveer 0,07 L/min gezien.

## Bestanden

| Bestand | Inhoud |
|---|---|
| `packages/waterverbruik.yaml` | Utility meters, helpers, templates en automations |
| `dashboard/waterverbruik.yaml` | Dashboard-kaart (vereist Mushroom) |

## Benodigd

- S0Tool met `sensor.watermeter_stand` (m³) en `sensor.watermeter_flow` (L/min)
- Recorder met long-term statistics voor `sensor.watermeter_stand`
- WhatsApp-integratie (`whatsapp.send_message`)
- Packages actief in `configuration.yaml`

## Installatie

1. Kopieer `packages/waterverbruik.yaml` naar de packages-map van Home Assistant.
2. Controleer de configuratie en herstart Home Assistant.
3. Plak `dashboard/waterverbruik.yaml` als handmatige kaart in een dashboard.

## Entiteiten

| Entiteit | Functie |
|---|---|
| `sensor.waterverbruik_dag/week/maand/jaar` | Utility meters |
| `sensor.water_dagverbruik_gisteren` | Afgesloten dagverbruik (ook voor InfluxDB) |
| `sensor.water_7_dagen_gemiddelde` | Gemiddelde van de 7 dagen vóór gisteren |
| `sensor.water_alarmdrempel` | Gemiddelde + 25% |
| `sensor.water_weekgemiddelde` / `sensor.water_maandgemiddelde` | Daggemiddelde lopende week/maand |
| `binary_sensor.water_stroming_recent` | Meterstand de afgelopen 15 min gestegen |
| `binary_sensor.water_langdurige_stroming` | 30 min onafgebroken stroming |
| `counter.water_boven_alarmdrempel_dagen` | Aantal dagen op rij boven de drempel |
| `input_boolean.water_nachtmelding_verstuurd` | Voorkomt meerdere nachtmeldingen |
