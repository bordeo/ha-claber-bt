"""0.1.15: per-device winter storage (rimessaggio invernale)."""

from __future__ import annotations

import asyncio
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
PKG_ROOT = ROOT / "custom_components"

ADDRESS = "AA:BB:CC:DD:EE:10"
RAIN_ADDRESS = "AA:BB:CC:DD:EE:11"


def _load(modname: str):
    if str(PKG_ROOT) not in sys.path:
        sys.path.insert(0, str(PKG_ROOT))
    to_drop = [
        name
        for name in sys.modules
        if name == "claber_bt" or name.startswith("claber_bt.")
    ]
    for name in to_drop:
        del sys.modules[name]
    return importlib.import_module(f"claber_bt.{modname}")


def _entry(entry_id: str, kind: str, address: str, *, winter: bool = False):
    return SimpleNamespace(
        entry_id=entry_id,
        unique_id=address,
        title=kind,
        data={"address": address, "device_kind": kind},
        options={"winter_storage": winter} if winter else {},
        unloads=[],
        runtime_data=None,
        async_on_unload=lambda cb: None,
    )


def _bind_unload(entry):
    entry.unloads = []

    def _on_unload(cb):
        entry.unloads.append(cb)

    entry.async_on_unload = _on_unload
    return entry


def _hass():
    hass = SimpleNamespace(data={}, tasks=[])

    def _update_entry(entry, **kwargs):
        if "options" in kwargs:
            entry.options = dict(kwargs["options"])

    async def _forward(_entry, _platforms):
        return None

    async def _static(_configs):
        return None

    def _create_task(coro):
        task = asyncio.ensure_future(coro)
        hass.tasks.append(task)
        return task

    hass.config_entries = SimpleNamespace(
        async_update_entry=_update_entry,
        async_forward_entry_setups=_forward,
    )
    hass.http = SimpleNamespace(async_register_static_paths=_static)
    hass.services = SimpleNamespace(
        has_service=lambda *_a, **_k: False,
        async_register=lambda *_a, **_k: None,
        async_remove=lambda *_a, **_k: None,
    )
    hass.async_create_task = _create_task
    return hass


def _bluetooth():
    return sys.modules["homeassistant.components.bluetooth"]


def test_flag_round_trips_through_config_entry_options():
    winter = _load("winter")
    const = _load("const")
    hass = _hass()
    entry = _entry("hydro", "hydro4", ADDRESS)
    entry.options = {}

    async def _run():
        await winter.async_set_winter_storage(hass, entry, True)

    asyncio.run(_run())
    assert entry.options[const.OPTION_WINTER_STORAGE] is True
    assert winter.is_winter_storage(hass, "hydro") is True

    # Options remain the source of truth if the runtime copy is absent.
    store = hass.data[const.DOMAIN]["hydro"]
    del store["winter_storage"]
    assert winter.is_winter_storage(hass, "hydro") is True

    async def _off():
        await winter.async_set_winter_storage(hass, entry, False)

    asyncio.run(_off())
    assert entry.options[const.OPTION_WINTER_STORAGE] is False
    assert winter.is_winter_storage(hass, "hydro") is False


def test_winter_on_drops_adverts_and_entities_are_unavailable():
    winter = _load("winter")
    parser = _load("parser")
    valve_mod = _load("valve")
    sensor_mod = _load("sensor")
    binary_mod = _load("binary_sensor")
    switch_mod = _load("switch")
    const = _load("const")
    hass = _hass()
    entry = _entry("hydro", "hydro4", ADDRESS, winter=True)
    device_data = parser.ClaberBluetoothDeviceData("hydro4")
    coordinator = object()
    hass.data[const.DOMAIN] = {
        "hydro": {
            "entry": entry,
            "winter_storage": True,
            "device_data": device_data,
            "coordinator": coordinator,
        }
    }
    stale = SimpleNamespace(
        address=ADDRESS, time=1.0, raw=b"\x00", name="Claber", rssi=-40, manufacturer_data={}
    )
    assert winter.advert_should_be_dropped(hass, "hydro", device_data, stale) is True
    assert device_data._callback_count == 0

    valve = valve_mod.ClaberLineValve(hass, entry, 1)
    assert valve.available is False
    sensor = sensor_mod.ClaberBluetoothSensorEntity()
    sensor.hass = hass
    sensor.processor = SimpleNamespace(coordinator=coordinator)
    assert sensor.available is False

    assert not hasattr(switch_mod, "ClaberWinterStorageSwitch")
    winter_flag = binary_mod.ClaberWinterStorageBinarySensor(hass, entry)
    assert winter_flag.available is True
    assert winter_flag.is_on is True
    assert winter_flag._attr_unique_id == f"{ADDRESS}_winter_storage"
    assert winter_flag._attr_entity_category == "diagnostic"


def test_commands_refused_without_calling_gatt():
    winter = _load("winter")
    manual = _load("manual_once")
    session = _load("hydro_program_session")
    errors = _load_homeassistant_error()
    bt = _bluetooth()
    calls = {"n": 0}

    def _gatt(*_a, **_k):
        calls["n"] += 1
        raise AssertionError("GATT should not be touched during winter storage")

    previous = (
        bt.async_last_service_info,
        bt.async_ble_device_from_address,
        bt.async_scanner_devices_by_address,
    )
    bt.async_last_service_info = _gatt
    bt.async_ble_device_from_address = _gatt
    bt.async_scanner_devices_by_address = _gatt
    try:
        hass = _hass()
        entry = _entry("hydro", "hydro4", ADDRESS)
        asyncio.run(winter.async_set_winter_storage(hass, entry, True))

        async def _commands():
            with pytest.raises(errors, match="rimessaggio invernale"):
                await manual.execute_command(
                    hass, entry_id="hydro", line=1, minutes=1
                )
            with pytest.raises(errors, match="winter storage"):
                await session.async_read_programs(hass, "hydro")
            with pytest.raises(errors, match="winter storage"):
                await session.async_set_auto_mode(hass, "hydro", on=True)
            with pytest.raises(errors, match="winter storage"):
                await session.async_apply_program_field(
                    hass, "hydro", program="A", field="enabled", value=True
                )
            with pytest.raises(errors, match="winter storage"):
                await session.async_apply_program_fields(
                    hass, "hydro", program="A", fields=[("enabled", False)]
                )

        asyncio.run(_commands())
        assert calls["n"] == 0

        # Another device on the same hass is not blocked.
        other = _entry("rain", "rain_sensor", RAIN_ADDRESS)
        hass.data["claber_bt"]["rain"] = {"entry": other, "winter_storage": False}
        winter.ensure_commands_allowed(hass, "rain")
    finally:
        (
            bt.async_last_service_info,
            bt.async_ble_device_from_address,
            bt.async_scanner_devices_by_address,
        ) = previous


def test_turning_off_waits_for_a_fresh_advert():
    winter = _load("winter")
    parser = _load("parser")
    valve_mod = _load("valve")
    sensor_mod = _load("sensor")
    binary_mod = _load("binary_sensor")
    switch_mod = _load("switch")
    const = _load("const")
    hass = _hass()
    entry = _entry("hydro", "hydro4", ADDRESS)
    device_data = parser.ClaberBluetoothDeviceData("hydro4")
    # Pretend autumn left a trustworthy snapshot.
    device_data._last_trustworthy = parser.ClaberUpdate(
        address=ADDRESS,
        device_kind="hydro4",
        name="Claber",
        rssi=-40,
        fields={"lines_watering": [False, False, False, False]},
        trustworthy=True,
    )
    coordinator = object()
    started = {"n": 0}

    def _start():
        started["n"] += 1

    hass.data[const.DOMAIN] = {
        "hydro": {
            "entry": entry,
            "winter_storage": False,
            "device_data": device_data,
            "coordinator": coordinator,
            "start_ble_listener": _start,
            "stop_ble_listener": lambda: None,
        }
    }

    async def _cycle():
        await winter.async_set_winter_storage(hass, entry, True)
        assert device_data.last_trustworthy_update is None
        valve = valve_mod.ClaberLineValve(hass, entry, 1)
        sensor = sensor_mod.ClaberBluetoothSensorEntity()
        sensor.hass = hass
        sensor.processor = SimpleNamespace(coordinator=coordinator)
        auto = switch_mod.ClaberAutoModeSwitch(hass, entry)
        assert valve.available is False
        assert sensor.available is False
        assert auto.available is False
        winter_flag = binary_mod.ClaberWinterStorageBinarySensor(hass, entry)
        assert winter_flag.available is True
        assert winter_flag.is_on is True

        await winter.async_set_winter_storage(hass, entry, False)
        assert winter_flag.available is True
        assert winter_flag.is_on is False
        assert started["n"] == 1
        assert winter.is_winter_storage(hass, "hydro") is False
        assert valve.available is False
        assert sensor.available is False
        assert device_data.should_ignore_service_info(
            SimpleNamespace(time=0.0)
        )

        await valve.async_added_to_hass()
        await auto.async_added_to_hass()
        update = parser.ClaberUpdate(
            address=ADDRESS,
            device_kind="hydro4",
            name="Claber",
            rssi=-40,
            fields={
                "lines_watering": [True, False, False, False],
                "automatic_watering_enabled": False,
            },
            trustworthy=True,
            values_updated=True,
        )
        for listener in list(hass.data[const.DOMAIN]["hydro"]["state_listeners"]):
            listener(update)
        winter.mark_fresh_advert(hass, "hydro")
        assert valve.available is True
        assert valve._attr_is_closed is False
        assert auto.available is True
        assert auto.is_on is False
        assert sensor.available is True

    asyncio.run(_cycle())


def test_setup_with_winter_on_does_not_listen_or_reconcile():
    init = _load("__init__")
    const = _load("const")
    bt = _bluetooth()
    calls = {"n": 0}

    def _gatt(*_a, **_k):
        calls["n"] += 1
        return None

    previous = bt.async_last_service_info
    bt.async_last_service_info = _gatt
    try:
        hass = _hass()

        async def _run(kind: str, address: str, entry_id: str):
            hass.loop = asyncio.get_running_loop()
            entry = _bind_unload(_entry(entry_id, kind, address, winter=True))
            assert await init.async_setup_entry(hass, entry) is True
            store = hass.data[const.DOMAIN][entry_id]
            assert store["winter_storage"] is True
            assert entry.runtime_data.start_count == 0
            store["reconcile"]()
            update_method = entry.runtime_data.kwargs["update_method"]
            update = update_method(
                SimpleNamespace(
                    address=address,
                    time=123.0,
                    raw=b"\x02\x01",
                    name="Claber",
                    rssi=-50,
                    manufacturer_data={},
                )
            )
            assert update.values_updated is False
            assert store["device_data"]._callback_count == 0
            for cb in entry.unloads:
                cb()
            for task in hass.tasks:
                task.cancel()
            if hass.tasks:
                await asyncio.gather(*hass.tasks, return_exceptions=True)
            hass.tasks.clear()

        async def _both():
            await _run("hydro4", ADDRESS, "hydro")
            await _run("rain_sensor", RAIN_ADDRESS, "rain")

        asyncio.run(_both())
        assert calls["n"] == 0
    finally:
        bt.async_last_service_info = previous


def test_switch_platform_no_longer_creates_winter_storage():
    switch_mod = _load("switch")
    const = _load("const")

    async def _setup(kind: str, address: str, entry_id: str):
        hass = _hass()
        entry = _entry(entry_id, kind, address)
        hass.data[const.DOMAIN] = {entry_id: {}}
        added = []

        def _add(entities):
            added.extend(entities)

        await switch_mod.async_setup_entry(hass, entry, _add)
        return added

    rain = asyncio.run(_setup("rain_sensor", RAIN_ADDRESS, "rain"))
    hydro = asyncio.run(_setup("hydro4", ADDRESS, "hydro"))
    assert rain == []
    assert not hasattr(switch_mod, "ClaberWinterStorageSwitch")
    winter_ids = [
        ent._attr_unique_id
        for ent in hydro
        if str(getattr(ent, "_attr_unique_id", "")).endswith("_winter_storage")
    ]
    assert winter_ids == []
    assert len(hydro) > 1


def test_cached_advert_after_resume_is_not_fresh():
    parser = _load("parser")
    data = parser.ClaberBluetoothDeviceData("hydro4")
    data.arm_fresh_advert_gate()
    assert data.should_ignore_service_info(SimpleNamespace(time=0)) is True
    assert data.should_ignore_service_info(SimpleNamespace()) is True
    later = data._resume_after + 5
    assert data.should_ignore_service_info(SimpleNamespace(time=later)) is False
    # Same timestamp twice must not become trustworthy (history replay).
    info = SimpleNamespace(
        address=ADDRESS,
        name="Claber",
        rssi=-40,
        time=later,
        raw=b"",
        manufacturer_data={},
    )
    first = data.update(info)
    second = data.update(info)
    assert first.trustworthy is False
    assert second.trustworthy is False
    assert data.last_trustworthy_update is None


def _load_homeassistant_error():
    return sys.modules["homeassistant.exceptions"].HomeAssistantError
