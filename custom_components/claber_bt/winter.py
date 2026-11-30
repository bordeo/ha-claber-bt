"""Per-device winter storage (rimessaggio invernale).

The flag lives in config-entry options so it is known at coordinator start,
before the first advert or cache reconcile. RestoreEntity state is too late
for that. The control is the integration options flow (the gear icon), not
an entity: this is a manual twice-a-year action. Disabling the Home
Assistant device is not a substitute; it does not reliably stop listening.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from .const import DOMAIN, OPTION_WINTER_STORAGE

_LOGGER = logging.getLogger(__name__)

WINTER_COMMAND_ERROR = (
    "Claber: rimessaggio invernale attivo, comandi disabilitati "
    "(winter storage is on; commands are disabled)"
)


def _domain(hass: Any) -> dict[str, Any]:
    data = hass.data.get(DOMAIN) if hass is not None else None
    return data if isinstance(data, dict) else {}


def _existing_store(hass: Any, entry_id: str) -> dict[str, Any] | None:
    store = _domain(hass).get(entry_id)
    return store if isinstance(store, dict) else None


def _store(hass: Any, entry_id: str) -> dict[str, Any]:
    data = hass.data.setdefault(DOMAIN, {})
    store = data.setdefault(entry_id, {})
    if not isinstance(store, dict):
        store = {}
        data[entry_id] = store
    return store


def is_winter_storage(hass: Any, entry_id: str) -> bool:
    """Return True when this config entry is in winter storage.

    The runtime copy is set from options before the coordinator starts.
    Options are the fallback if the store has not been filled yet.
    """
    store = _existing_store(hass, entry_id)
    if store is not None and "winter_storage" in store:
        return bool(store["winter_storage"])
    entry = store.get("entry") if store is not None else None
    options = getattr(entry, "options", None) if entry is not None else None
    if isinstance(options, dict):
        return bool(options.get(OPTION_WINTER_STORAGE))
    return False


def resume_generation(hass: Any, entry_id: str) -> int:
    """Non-zero after winter storage has been turned off at least once."""
    store = _existing_store(hass, entry_id)
    if store is None:
        return 0
    try:
        return int(store.get("resume_generation") or 0)
    except (TypeError, ValueError):
        return 0


def device_entities_available(hass: Any, entry_id: str) -> bool:
    """Availability for entities that do not cache an advert snapshot.

    False while winter storage is on, and after it is turned off until a
    fresh trustworthy advert has been accepted.
    """
    if is_winter_storage(hass, entry_id):
        return False
    generation = resume_generation(hass, entry_id)
    if generation == 0:
        return True
    store = _existing_store(hass, entry_id) or {}
    try:
        fresh = int(store.get("fresh_generation") or 0)
    except (TypeError, ValueError):
        fresh = 0
    return fresh == generation


def advert_snapshot_available(
    hass: Any, entry_id: str, applied_generation: int
) -> bool:
    """Availability for valves and Auto mode, which keep a last snapshot.

    A fresh advert must be applied to the entity itself. Sharing the
    entry-level fresh flag would show the autumn snapshot for one update.
    """
    if is_winter_storage(hass, entry_id):
        return False
    generation = resume_generation(hass, entry_id)
    if generation == 0:
        return True
    return int(applied_generation) == generation


def gated_available(hass: Any, entry_id: str, base: bool = True) -> bool:
    """Combine the winter gate with an entity's own availability."""
    if not device_entities_available(hass, entry_id):
        return False
    return bool(base)


def ensure_commands_allowed(hass: Any, entry_id: str) -> None:
    """Refuse GATT/command entry points while winter storage is on."""
    if not is_winter_storage(hass, entry_id):
        return
    from homeassistant.exceptions import HomeAssistantError

    raise HomeAssistantError(WINTER_COMMAND_ERROR)


def advert_should_be_dropped(
    hass: Any, entry_id: str, device_data: Any, service_info: Any
) -> bool:
    """True when this advert must not be parsed or pushed."""
    if is_winter_storage(hass, entry_id):
        return True
    checker = getattr(device_data, "should_ignore_service_info", None)
    return bool(callable(checker) and checker(service_info))


def ignored_advert_update(device_data: Any, service_info: Any = None) -> Any:
    """Update object that does not publish values."""
    from .parser import ClaberUpdate

    return ClaberUpdate(
        address=getattr(service_info, "address", "") or "",
        device_kind=getattr(device_data, "expected_kind", ""),
        name=getattr(service_info, "name", None) if service_info is not None else None,
        rssi=getattr(service_info, "rssi", None) if service_info is not None else None,
        fields={},
        values_updated=False,
        trustworthy=False,
    )


def mark_fresh_advert(hass: Any, entry_id: str) -> None:
    """Record that a trustworthy advert arrived after winter storage ended."""
    generation = resume_generation(hass, entry_id)
    if generation == 0:
        return
    store = _store(hass, entry_id)
    try:
        fresh = int(store.get("fresh_generation") or 0)
    except (TypeError, ValueError):
        fresh = 0
    if fresh == generation:
        return
    store["fresh_generation"] = generation
    notify_availability(hass, entry_id)


def track_availability(
    hass: Any, entry_id: str, listener: Callable[[], None]
) -> Callable[[], None]:
    """Refresh an entity when winter storage or a fresh advert changes."""
    store = _store(hass, entry_id)
    listeners: list[Callable[[], None]] = store.setdefault("availability_listeners", [])
    listeners.append(listener)

    def _unsub() -> None:
        try:
            listeners.remove(listener)
        except ValueError:
            pass

    return _unsub


def notify_availability(hass: Any, entry_id: str) -> None:
    store = _existing_store(hass, entry_id)
    if store is None:
        return
    for listener in list(store.get("availability_listeners") or []):
        try:
            listener()
        except Exception:  # noqa: BLE001 — one entity must not block the rest
            _LOGGER.exception("claber_bt availability listener failed")


def entry_id_for_coordinator(hass: Any, coordinator: Any) -> str | None:
    if coordinator is None or hass is None:
        return None
    for entry_id, payload in _domain(hass).items():
        if isinstance(payload, dict) and payload.get("coordinator") is coordinator:
            return entry_id
    return None


class WinterAvailability:
    """Mixin: unavailable during winter storage and until a fresh advert.

    Not for the diagnostic winter-storage binary sensor, and not for
    entities that cache advert snapshots (valves, Auto mode). Those
    override ``available``.
    """

    def _winter_entry_id(self) -> str:
        return self._entry.entry_id

    @property
    def available(self) -> bool:
        try:
            base = super().available  # type: ignore[misc]
        except AttributeError:
            base = True
        return gated_available(self.hass, self._winter_entry_id(), bool(base))

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()  # type: ignore[misc]
        unsub = track_availability(
            self.hass, self._winter_entry_id(), self.async_write_ha_state
        )
        remover = getattr(self, "async_on_remove", None)
        if callable(remover):
            remover(unsub)


def _persist_winter_option(hass: Any, entry: Any, enabled: bool) -> None:
    options = dict(getattr(entry, "options", None) or {})
    options[OPTION_WINTER_STORAGE] = bool(enabled)
    updater = getattr(getattr(hass, "config_entries", None), "async_update_entry", None)
    if callable(updater):
        updater(entry, options=options)
    else:
        entry.options = options


def apply_winter_runtime(hass: Any, entry: Any, enabled: bool) -> bool:
    """Apply the flag in memory. Return True when the state changed.

    No-op when the store already matches, so an options-update listener can
    run after ``async_set_winter_storage`` without arming the fresh-advert
    gate twice. Turning the flag off only waits for a fresh advert when it
    was previously on.
    """
    enabled = bool(enabled)
    store = _store(hass, entry.entry_id)
    store["entry"] = entry
    had_previous = "winter_storage" in store
    previous = bool(store.get("winter_storage")) if had_previous else None
    if previous is enabled:
        return False

    store["winter_storage"] = enabled
    device_data = store.get("device_data")
    address = getattr(entry, "unique_id", None)

    if enabled:
        if device_data is not None and hasattr(device_data, "clear_cached_trustworthy"):
            device_data.clear_cached_trustworthy()
        from .sensor import clear_irrigation_ends_cache

        clear_irrigation_ends_cache(address)
        stop = store.get("stop_ble_listener")
        if callable(stop):
            stop()
        _LOGGER.info(
            "claber_bt winter storage on for %s; BLE adverts and commands paused",
            address,
        )
    elif previous:
        store["resume_generation"] = resume_generation(hass, entry.entry_id) + 1
        store["fresh_generation"] = 0
        if device_data is not None and hasattr(device_data, "arm_fresh_advert_gate"):
            device_data.arm_fresh_advert_gate()
        start = store.get("start_ble_listener")
        if callable(start):
            start()
        _LOGGER.info(
            "claber_bt winter storage off for %s; waiting for a fresh advert",
            address,
        )
    notify_availability(hass, entry.entry_id)
    return True


async def async_apply_winter_option(hass: Any, entry: Any) -> None:
    """Apply ``options.winter_storage`` without reloading the config entry.

    A reload would drop the in-memory fresh-advert gate and show the last
    autumn snapshot. ``preferred_bluetooth_source`` is read from options
    when a command runs, so it does not need a reload either.
    """
    enabled = bool((getattr(entry, "options", None) or {}).get(OPTION_WINTER_STORAGE))
    apply_winter_runtime(hass, entry, enabled)


async def async_set_winter_storage(hass: Any, entry: Any, enabled: bool) -> None:
    """Persist the flag and apply it immediately (no entry reload).

    Runtime is updated before options so a synchronous update listener sees
    the store already matching and does not apply the transition twice.
    """
    enabled = bool(enabled)
    apply_winter_runtime(hass, entry, enabled)
    _persist_winter_option(hass, entry, enabled)
