# Changelog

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
