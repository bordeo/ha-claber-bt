# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.18] - 2026-11-30

### Changed

- Winter storage frost covers the whole card again, including the picture and the title, with the badge centered as in 0.1.16. The badge paints above the title
- Tapping the frozen card, including the badge, opens the device page. Enter does the same. Watering actions still do not run
- Options text no longer appends the old command-scope sentence after the winter storage description

## [0.1.17] - 2026-11-30

### Fixed

- Winter storage badge no longer covers the device title. On a short card such as Rain Sensor it is a strip under the header; the title stays readable and the device link still works. The frost stays on the controls underneath

## [0.1.16] - 2026-11-30

### Changed

- Winter storage (Rimessaggio invernale / Winter storage) is now a toggle in the integration options, the gear icon on each device. It still pauses BLE updates, refuses commands, and marks the other entities unavailable until a new advert arrives after it is turned off
- Existing `winter_storage` options are kept. Saving Hydro options merges with the current options instead of replacing them
- Rain Sensor has an options form with the same winter storage toggle
- Lovelace card draws a frost overlay while winter storage is on. Controls stay visible underneath and do not respond. The device-page link still works
- The card reads a diagnostic Winter storage binary sensor that stays available. The old switch entity is removed on setup

### Removed

- Winter storage switch entity (`{mac}_winter_storage`)

## [0.1.15] - 2026-11-29

### Added

- Per-device winter storage switch, Rimessaggio invernale / Winter storage, on every device (Hydro-4, Controller-4, Elettra, Rain Sensor)
- While on, that device's BLE adverts and cache reconciles are ignored, other entities become unavailable, and valve, Stop, Auto mode, program, and service commands are refused
- The flag is stored in config-entry options so a restart with winter storage on does not process adverts or send commands
- Turning it off waits for a fresh advert before entities become available again
- Lovelace card shows winter storage and hides watering controls for that device

## [0.1.14] - 2026-11-10

### Added

- Controller-4 BT (90842, model code `modulo4`) and Elettra-BT (90843, model code `elettrovalvola`) discovery and setup from the proved myClaber model table
- Elettra exposes line 1 only; Controller-4 uses lines 1-4 like Hydro-4
- Card hides missing line valves so Elettra shows a single line

### Changed

- Hydro-family command path (passive decode, valves, programs, services, options) is shared by Hydro-4, Controller-4, and Elettra
- Docs: myAquaSystem scope; Controller-4 / Elettra marked recognized but untested; myAquaSolar not supported yet

## [0.1.13] - 2026-11-09

### Added

- Public HACS repository layout (`hacs.json`, documentation, issue templates, CI)
- Lovelace `custom:claber-card` shipped inside the integration and auto-registered as a frontend module (version cache-bust)
- Card i18n: English default, Italian when Home Assistant language is `it`

### Changed

- Manifest documentation / issue tracker / codeowners point at this repository
- Service and config-flow copy clarified for public release

### Fixed

- Monotonic `irrigation_ends_at` (same remaining minutes no longer jumps forward)

## [0.1.12] - 2026-11

### Added

- Cmd 0C "start program A/B now" buttons

## [0.1.11] - 2026-11

### Changed

- Normalize MAC `unique_id` on setup; discovery no longer re-prompts configured devices

## [0.1.10] - 2026-11

### Added

- Programs A/B entities, Leggi programmi, Auto switch
- Rain `last_seen`
- Entity registry migration for hyphen unique IDs

## [0.1.9] - 2026-10

### Changed

- Rain uses the same cache reconcile as Hydro
- Hydro lines are `valve` with device class water; remaining time is a timestamp

[0.1.18]: https://github.com/bordeo/ha-claber-bt/releases/tag/v0.1.18
[0.1.17]: https://github.com/bordeo/ha-claber-bt/releases/tag/v0.1.17
[0.1.16]: https://github.com/bordeo/ha-claber-bt/releases/tag/v0.1.16
[0.1.15]: https://github.com/bordeo/ha-claber-bt/releases/tag/v0.1.15
[0.1.14]: https://github.com/bordeo/ha-claber-bt/releases/tag/v0.1.14
[0.1.13]: https://github.com/bordeo/ha-claber-bt/releases/tag/v0.1.13
