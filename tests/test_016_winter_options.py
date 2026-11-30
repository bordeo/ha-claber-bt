"""0.1.16: winter storage moves to the options flow; the card reads a diagnostic sensor."""

from __future__ import annotations

import asyncio
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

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


def _schema_fields(schema):
    fields = {}
    for marker in schema.schema:
        key = getattr(marker, "key", marker)
        fields[key] = marker
    return fields


def _flow(kind: str, address: str, options: dict):
    flow_mod = _load("config_flow")
    entry = _entry("dev", kind, address)
    entry.options = dict(options)
    flow = flow_mod.ClaberBTOptionsFlow()
    flow.config_entry = entry
    return flow_mod, flow, entry


def test_options_flow_sets_and_clears_winter_without_dropping_other_options():
    _flow_mod, flow, entry = _flow(
        "hydro4",
        ADDRESS,
        {"preferred_bluetooth_source": "proxy-1", "extra": "keep", "winter_storage": True},
    )

    async def _run():
        form = await flow.async_step_init(None)
        assert form["type"] == "form"
        fields = _schema_fields(form["data_schema"])
        assert fields["winter_storage"].default is True
        assert "preferred_bluetooth_source" in fields
        assert "extra" not in (form.get("description_placeholders") or {})

        # A save that omits the flag must not drop an existing true value.
        kept = await flow.async_step_init({"preferred_bluetooth_source": "proxy-9"})
        assert kept["type"] == "create_entry"
        assert kept["data"]["winter_storage"] is True
        assert kept["data"]["preferred_bluetooth_source"] == "proxy-9"
        assert kept["data"]["extra"] == "keep"

        entry.options = kept["data"]
        cleared = await flow.async_step_init(
            {"winter_storage": False, "preferred_bluetooth_source": ""}
        )
        assert cleared["data"]["winter_storage"] is False
        assert "preferred_bluetooth_source" not in cleared["data"]
        assert cleared["data"]["extra"] == "keep"

        entry.options = cleared["data"]
        turned_on = await flow.async_step_init(
            {"winter_storage": True, "preferred_bluetooth_source": "proxy-2"}
        )
        assert turned_on["data"]["winter_storage"] is True
        assert turned_on["data"]["preferred_bluetooth_source"] == "proxy-2"
        assert turned_on["data"]["extra"] == "keep"

    asyncio.run(_run())


def test_rain_options_form_exposes_winter_flag():
    _flow_mod, flow, entry = _flow(
        "rain_sensor",
        RAIN_ADDRESS,
        {"winter_storage": True, "extra": "keep"},
    )

    async def _run():
        form = await flow.async_step_init(None)
        assert form["type"] == "form"
        assert form["step_id"] == "init"
        fields = _schema_fields(form["data_schema"])
        assert list(fields) == ["winter_storage"]
        assert fields["winter_storage"].default is True
        saved = await flow.async_step_init({"winter_storage": False})
        assert saved["type"] == "create_entry"
        assert saved["data"]["winter_storage"] is False
        assert saved["data"]["extra"] == "keep"
        entry.options = {"winter_storage": False}
        again = await flow.async_step_init(None)
        assert _schema_fields(again["data_schema"])["winter_storage"].default is False

    asyncio.run(_run())


def test_options_listener_applies_winter_live_and_waits_for_a_fresh_advert():
    winter = _load("winter")
    init = _load("__init__")
    parser = _load("parser")
    valve_mod = _load("valve")
    const = _load("const")
    hass = _hass()
    entry = _entry("hydro", "hydro4", ADDRESS)
    entry.options = {"preferred_bluetooth_source": "proxy-1", "winter_storage": False}
    device_data = parser.ClaberBluetoothDeviceData("hydro4")
    device_data._last_trustworthy = parser.ClaberUpdate(
        address=ADDRESS,
        device_kind="hydro4",
        name="Claber",
        rssi=-40,
        fields={"lines_watering": [True, False, False, False]},
        trustworthy=True,
    )
    stopped = {"n": 0}
    started = {"n": 0}
    hass.data[const.DOMAIN] = {
        "hydro": {
            "entry": entry,
            "winter_storage": False,
            "device_data": device_data,
            "stop_ble_listener": lambda: stopped.__setitem__("n", stopped["n"] + 1),
            "start_ble_listener": lambda: started.__setitem__("n", started["n"] + 1),
        }
    }

    async def _run():
        entry.options = {
            "preferred_bluetooth_source": "proxy-1",
            "winter_storage": True,
            "extra": "keep",
        }
        await init.async_options_updated(hass, entry)
        assert winter.is_winter_storage(hass, "hydro") is True
        assert stopped["n"] == 1
        assert device_data.last_trustworthy_update is None
        assert entry.options["extra"] == "keep"
        assert entry.options["preferred_bluetooth_source"] == "proxy-1"
        valve = valve_mod.ClaberLineValve(hass, entry, 1)
        assert valve.available is False

        # Same flag again must not arm a second resume generation.
        await init.async_options_updated(hass, entry)
        assert stopped["n"] == 1

        entry.options = {
            "preferred_bluetooth_source": "proxy-1",
            "winter_storage": False,
            "extra": "keep",
        }
        await init.async_options_updated(hass, entry)
        assert winter.is_winter_storage(hass, "hydro") is False
        assert started["n"] == 1
        assert hass.data[const.DOMAIN]["hydro"]["resume_generation"] == 1
        assert valve.available is False
        assert device_data.should_ignore_service_info(SimpleNamespace(time=0.0))

    asyncio.run(_run())


def test_winter_binary_sensor_is_created_and_stays_available():
    binary_mod = _load("binary_sensor")
    const = _load("const")

    async def _setup(kind: str, address: str, entry_id: str):
        hass = _hass()
        entry = _entry(entry_id, kind, address, winter=True)
        entry.runtime_data = SimpleNamespace(
            async_register_processor=lambda *_a, **_k: (lambda: None)
        )
        hass.data[const.DOMAIN] = {
            entry_id: {"entry": entry, "winter_storage": True}
        }
        added = []

        def _add(entities):
            added.extend(entities)

        await binary_mod.async_setup_entry(hass, entry, _add)
        return added

    for kind, address, entry_id in (
        ("hydro4", ADDRESS, "hydro"),
        ("rain_sensor", RAIN_ADDRESS, "rain"),
    ):
        added = asyncio.run(_setup(kind, address, entry_id))
        flags = [
            ent
            for ent in added
            if getattr(ent, "_attr_suggested_object_id", None) == "winter_storage"
        ]
        assert len(flags) == 1
        flag = flags[0]
        assert flag.available is True
        assert flag.is_on is True
        assert flag._attr_unique_id == f"{address}_winter_storage"
        assert flag._attr_translation_key == "winter_storage"
        assert flag._attr_entity_category == "diagnostic"


def test_setup_removes_orphan_winter_switch_and_keeps_existing_option():
    init = _load("__init__")
    const = _load("const")
    removed: list[str] = []

    class _Registry:
        def async_remove(self, entity_id: str) -> None:
            removed.append(entity_id)

    er = sys.modules["homeassistant.helpers.entity_registry"]
    er.async_get = lambda _hass: _Registry()
    er.async_entries_for_config_entry = lambda _reg, _entry_id: [
        SimpleNamespace(
            entity_id="switch.hydro_4_bt_aa_bb_cc_dd_ee_10_winter_storage",
            unique_id=f"{ADDRESS}_winter_storage",
            domain="switch",
        ),
        SimpleNamespace(
            entity_id="switch.hydro_4_bt_aa_bb_cc_dd_ee_10_rimessaggio_invernale",
            unique_id=f"{ADDRESS}-winter_storage",
        ),
        SimpleNamespace(
            entity_id="binary_sensor.hydro_4_bt_aa_bb_cc_dd_ee_10_winter_storage",
            unique_id=f"{ADDRESS}_winter_storage",
            domain="binary_sensor",
        ),
        SimpleNamespace(
            entity_id="switch.hydro_4_bt_aa_bb_cc_dd_ee_10_auto_mode",
            unique_id=f"{ADDRESS}_auto_mode",
            domain="switch",
        ),
    ]

    hass = _hass()
    listeners: list = []

    async def _run():
        hass.loop = asyncio.get_running_loop()
        entry = _bind_unload(_entry("hydro", "hydro4", ADDRESS, winter=True))
        entry.options = {
            "winter_storage": True,
            "preferred_bluetooth_source": "proxy-1",
        }

        def _add(cb):
            listeners.append(cb)
            return lambda: None

        entry.add_update_listener = _add
        assert await init.async_setup_entry(hass, entry) is True
        store = hass.data[const.DOMAIN]["hydro"]
        assert store["winter_storage"] is True
        assert entry.options["winter_storage"] is True
        assert entry.options["preferred_bluetooth_source"] == "proxy-1"
        assert entry.runtime_data.start_count == 0
        assert listeners
        for cb in entry.unloads:
            cb()
        for task in hass.tasks:
            task.cancel()
        if hass.tasks:
            await asyncio.gather(*hass.tasks, return_exceptions=True)

    asyncio.run(_run())
    assert removed == [
        "switch.hydro_4_bt_aa_bb_cc_dd_ee_10_winter_storage",
        "switch.hydro_4_bt_aa_bb_cc_dd_ee_10_rimessaggio_invernale",
    ]


def test_options_copy_has_no_leftover_command_scope():
    banned = ("linee 1-4", "linea 1, durata", "auth MAC", "nessun PIN", "{extra}")
    for rel in (
        "custom_components/claber_bt/strings.json",
        "custom_components/claber_bt/translations/en.json",
        "custom_components/claber_bt/translations/it.json",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for phrase in banned:
            assert phrase not in text, rel
        assert "Winter storage pauses" in text or "rimessaggio invernale mette in pausa" in text


def test_card_reads_winter_binary_sensor_and_draws_an_ice_overlay():
    for rel in (
        "card/claber-card.js",
        "custom_components/claber_bt/www/claber-card.js",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "binary_sensor.${dev}_${suf}" in text
        assert "switch.${dev}_${suf}" not in text
        assert 'class="pane is-winter"' in text
        assert 'class="ice"' in text
        assert 'role="link"' in text
        assert 'class="ice-hint"' in text
        assert "top:50%" in text
        assert "winter-below" not in text
        assert ".winter-content{position:relative;z-index:0;display:flex;flex-direction:column;gap:12px}" in text
        assert "z-index:5" not in text
        assert "open the device page" in text
        assert "pagina del dispositivo" in text
        overlay = text.split("_iceOverlay")[1].split("_wrapDevice")[0]
        assert 'title="' not in overlay
        assert "pointer-events:none" in text
        assert "prefers-reduced-motion" in text
        assert "winterStorage" in text
        assert "_htmlWinterBanner" not in text
        assert "Rimessaggio invernale" in text
        assert "Winter storage" in text
