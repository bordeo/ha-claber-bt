# Claber BT

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub release](https://img.shields.io/github/release/bordeo/ha-claber-bt.svg)](https://github.com/bordeo/ha-claber-bt/releases)
[![hassfest](https://github.com/bordeo/ha-claber-bt/actions/workflows/hassfest.yml/badge.svg)](https://github.com/bordeo/ha-claber-bt/actions/workflows/hassfest.yml)
[![HACS Action](https://github.com/bordeo/ha-claber-bt/actions/workflows/hacs.yml/badge.svg)](https://github.com/bordeo/ha-claber-bt/actions/workflows/hacs.yml)
[![pytest](https://github.com/bordeo/ha-claber-bt/actions/workflows/pytest.yml/badge.svg)](https://github.com/bordeo/ha-claber-bt/actions/workflows/pytest.yml)

Home Assistant custom integration and Lovelace card for Claber myAquaSystem Bluetooth irrigation devices.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bordeo&repository=ha-claber-bt&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=claber_bt)

## Features

- Passive BLE status for Hydro-4 BT and Rain Sensor BT (no background GATT)
- Per-device winter storage (Rimessaggio invernale / Winter storage), set in the integration options, pauses BLE updates and blocks commands for that device only
- Hydro-4 line valves, manual duration, Stop, Auto mode, and Program A/B
- Batch program write (`claber_bt.write_program`) and "start program now" buttons
- Bundled Lovelace card (`custom:claber-card`) ships with the integration; no separate Lovelace resource
- Card UI in English by default; Italian when Home Assistant language is `it`

## Supported devices

This integration targets Claber's [myAquaSystem](https://www.claber.com/en/prodotti/in-evidenza/myaquasystem/) Bluetooth range, the connected family managed with the myClaber app. It should be compatible with myAquaSystem devices for that reason.

Hydro-4 BT and Rain Sensor BT are the only models tested with live hardware. Controller-4 BT and Elettra-BT are recognized from the proved myClaber model table (same hydro advert parser as Hydro-4) and reuse the Hydro command path, but those commands are untested here. myAquaSolar timers (Tempo / Dual) are a different series and are not supported yet.

| Device | Model | Notes |
| --- | --- | --- |
| Hydro-4 BT | 90840 | Tested. Status plus manual and program commands (lines 1-4) |
| Controller-4 BT | 90842 | Recognized, untested. Treated like Hydro-4 (lines 1-4) |
| Elettra-BT | 90843 | Recognized, untested. Single line only |
| Rain Sensor BT | 90844 | Tested. Temperature, rain, battery |

## Requirements

- Home Assistant 2024.8+ with Bluetooth enabled, or
- An [ESPHome Bluetooth proxy](https://esphome.io/components/bluetooth_proxy/) (or another HA Bluetooth proxy) in range of the devices

The devices advertise as local name `Claber`. Keep them powered and within radio range of the adapter or proxy.

## Install (HACS custom repository)

1. HACS → Integrations → ⋮ → Custom repositories
2. Repository: `bordeo/ha-claber-bt`, category: Integration
3. Install Claber BT, then restart Home Assistant
4. Add the integration (button above, or Settings → Devices & services → Add integration → Claber BT)

The Lovelace card registers automatically. You do not need to add a frontend resource.

## Setup

1. Power on the Hydro-4 BT and/or Rain Sensor BT near your Bluetooth adapter or proxy
2. Add Claber BT. Discovered devices appear in the config flow.
3. Optional: open the device options (gear icon) to turn on Winter storage / Rimessaggio invernale, or, on a Hydro-family device, to set a preferred Bluetooth source if you use multiple adapters or proxies
4. Add the card to a dashboard:

```yaml
type: custom:claber-card
hydro_device: hydro_4_bt_aa_bb_cc_dd_ee_ff
rain_device: rain_sensor_bt_aa_bb_cc_dd_ee_ff   # optional
```

Each `*_device` value is the entity-id prefix from Developer Tools → States. If you see `sensor.hydro_4_bt_aa_bb_cc_dd_ee_ff_battery`, use `hydro_4_bt_aa_bb_cc_dd_ee_ff`.

## Entities and services

### Hydro-4 BT

| Type | Examples | Purpose |
| --- | --- | --- |
| Sensor | Battery, Active program, Irrigation ends at, Last seen, Signal strength | Passive status |
| Binary sensor | Raining, Rain sensor connected, Reachable, Battery warning | Passive flags |
| Binary sensor | Winter storage (diagnostic) | Stays available. On while this device is in winter storage. The Lovelace card reads it; the control is the options toggle |
| Valve | Linea 1–4 | Manual open/close (uses configured duration); shows watering state |
| Number | Durata manuale; Program A/B line minutes and budget | Manual duration and program edit |
| Switch | Auto mode; Program A/B enabled, weekdays, start slots | Auto and program bits |
| Time | Program A/B start times | Program schedule |
| Button | Stop; Leggi programmi; Avvia ora Programma A/B | Explicit GATT commands |

### Rain Sensor BT

| Type | Examples | Purpose |
| --- | --- | --- |
| Sensor | Temperature, 24h min/max, Battery, Last seen, Signal strength | Passive status |
| Binary sensor | Rain, Has connected, Has scanned | Passive flags |
| Binary sensor | Winter storage (diagnostic) | Same per-device winter flag as Hydro. Turn it on or off from the Rain Sensor options |

### Services

| Service | Description |
| --- | --- |
| `claber_bt.manual_once` | One-shot manual start (line + minutes) or `stop_only`. Prefer valve and button entities for daily use. |
| `claber_bt.write_program` | One GATT session: read, merge fields for program A or B, write, then verify. Fields: `enabled`, `budget`, `days`, `lines`, `starts`. |

Program "start now" is exposed as buttons (and from the card), not as a separate service.

## Screenshots

![Main view](docs/images/card-main.png)

![Winter storage](docs/images/card-winter.png)

![Winter storage on Rain Sensor](docs/images/card-winter-rain.png)

![Pending line start](docs/images/card-main-pending.png)

![Manual irrigation](docs/images/card-manual.png)

![Program editor](docs/images/card-program.png)

## How it works

- State comes from passive BLE advertisements. Home Assistant or a Bluetooth proxy listens; the integration does not poll GATT for status.
- GATT is used only when you issue a command: open or close valves, Stop, read or write programs, start a program now, or call a service.
- Winter storage is per device, in the integration options (gear icon on the device). While it is on, that device's adverts are ignored and every command (valves, Stop, Auto mode, program read/write, `manual_once`, `write_program`, start-now) is refused. Other Claber devices are unchanged. Turn it off and wait for a new advert before status returns; cached autumn values are not shown. The Lovelace card keeps the controls on screen under a frost overlay; they do not respond until winter storage is off.
- Do not disable the Home Assistant device to store it for winter. That does not reliably stop the integration from handling adverts. Use Rimessaggio invernale / Winter storage in the device options instead.
- A house helper such as `input_boolean.impianto_invernato` ("Impianto invernato") can stay for house-level automations. This integration does not read it, set it, or sync with it.
- Hydro command auth is derived from the device MAC, same approach as the official app. There is no PIN step.

## Safety

- Valve and program commands are manual only. This integration creates no automations and does not expose entities to HomeKit or Assist by itself.
- Ambiguous command ACKs are treated as failure. A successful disconnect does not prove water is flowing. Check on-site when it matters.
- Prefer the device Auto / Program A/B schedule for routine irrigation. Use Home Assistant for status and deliberate manual actions.

## Troubleshooting

| Symptom | Things to check |
| --- | --- |
| Device not discovered | Device powered? In range of HA Bluetooth or an ESPHome proxy? Advert name should be `Claber`. |
| Entities stay unknown / unavailable | Wait for fresh adverts after restart; proxies sometimes need a moment. Check Diagnostics on the config entry. If Winter storage is on, turn it off in the device options (gear icon) and wait for a new advert. |
| Valves still show closed, or Auto mode still shows on, while the device is powered off | Turn on Rimessaggio invernale / Winter storage for that device, in its options. The Lovelace card covers that device with a frost overlay. Controls stay visible and do not respond. |
| Winter storage vs disabling the device | Disabling the Home Assistant device is not the winter path. It does not reliably stop advert handling. |
| Commands fail / proxy errors | Prefer a connectable Bluetooth path; set Preferred Bluetooth source on the Hydro entry if you have multiple radios. |
| Card missing | Restart after install; hard-refresh the browser. The module is `/claber_bt/claber-card.js` (version query cache-bust). |
| Programs empty | Press Leggi programmi (or the refresh icon on the card) once. Programs are not read in the background. |

## Disclaimer

This project is not affiliated with, endorsed by, or related to Claber S.p.A. Device protocol details were observed from public BLE behaviour and the official mobile app. Use at your own risk around water and outdoor equipment.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
