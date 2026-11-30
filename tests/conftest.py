"""Minimal Home Assistant stubs so claber_bt.sensor can be imported offline."""

from __future__ import annotations

import sys
import types
from enum import Enum, IntFlag
from typing import Any


def _ensure(name: str) -> types.ModuleType:
    if name in sys.modules:
        return sys.modules[name]
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    parent_name, _, child = name.rpartition(".")
    if parent_name:
        parent = _ensure(parent_name)
        setattr(parent, child, mod)
    return mod


def _install_voluptuous_stub() -> None:
    """Schema markers only. CI installs pytest and nothing else.

    manual_once builds a vol.Schema at import. The winter-storage tests import
    that module, and the workflow does not install voluptuous.
    """
    if "voluptuous" in sys.modules:
        return
    try:
        import voluptuous  # noqa: F401
    except ModuleNotFoundError:
        pass
    else:
        return

    vol = types.ModuleType("voluptuous")

    class _Marker:
        def __init__(self, key: Any, **kwargs: Any) -> None:
            self.key = key
            self.default = kwargs.get("default", ...)

        def __hash__(self) -> int:
            return hash((type(self).__name__, repr(self.key)))

        def __eq__(self, other: object) -> bool:
            return isinstance(other, type(self)) and self.key == other.key

    class Optional(_Marker):
        pass

    class Required(_Marker):
        pass

    class Schema:
        def __init__(self, schema: Any = None, **_kwargs: Any) -> None:
            self.schema = schema

        def __call__(self, value: Any) -> Any:
            return value

    vol.Optional = Optional
    vol.Required = Required
    vol.Schema = Schema
    vol.All = lambda *validators: validators
    vol.Coerce = lambda type_: type_
    vol.In = lambda container: container
    vol.Range = lambda **kwargs: kwargs
    vol.Invalid = type("Invalid", (Exception,), {})
    sys.modules["voluptuous"] = vol


def _install_stubs() -> None:
    _install_voluptuous_stub()
    if getattr(sys.modules.get("homeassistant"), "__claber_bt_stub__", False):
        return

    ha = _ensure("homeassistant")
    ha.__claber_bt_stub__ = True

    # --- const / core / helpers ---
    const = _ensure("homeassistant.const")

    class EntityCategory(str, Enum):
        CONFIG = "config"
        DIAGNOSTIC = "diagnostic"

    class UnitOfTemperature(str, Enum):
        CELSIUS = "°C"

    class Platform(str, Enum):
        BINARY_SENSOR = "binary_sensor"
        SENSOR = "sensor"
        NUMBER = "number"
        BUTTON = "button"
        VALVE = "valve"
        SWITCH = "switch"
        TIME = "time"

    const.PERCENTAGE = "%"
    const.SIGNAL_STRENGTH_DECIBELS_MILLIWATT = "dBm"
    const.EntityCategory = EntityCategory
    const.UnitOfTemperature = UnitOfTemperature
    const.Platform = Platform
    const.CONF_ADDRESS = "address"

    core = _ensure("homeassistant.core")

    class HomeAssistant:
        pass

    def callback(func):
        return func

    class SupportsResponse(str, Enum):
        NONE = "none"
        OPTIONAL = "optional"
        ONLY = "only"

    core.HomeAssistant = HomeAssistant
    core.callback = callback
    core.ServiceCall = object
    core.ServiceResponse = dict
    core.SupportsResponse = SupportsResponse

    entity_mod = _ensure("homeassistant.helpers.entity")

    class Entity:
        async def async_added_to_hass(self) -> None:
            return None

        async def async_will_remove_from_hass(self) -> None:
            return None

        def async_write_ha_state(self) -> None:
            self.written = getattr(self, "written", 0) + 1

        def async_on_remove(self, fn) -> None:
            self._removes = getattr(self, "_removes", [])
            self._removes.append(fn)

        @property
        def available(self) -> bool:
            return True

    entity_mod.Entity = Entity

    helpers = _ensure("homeassistant.helpers")
    device_registry = _ensure("homeassistant.helpers.device_registry")
    device_registry.CONNECTION_BLUETOOTH = "bluetooth"

    class DeviceInfo(dict):
        def __init__(self, **kwargs: Any) -> None:
            super().__init__(kwargs)
            for key, value in kwargs.items():
                setattr(self, key, value)

    device_registry.DeviceInfo = DeviceInfo

    entity_platform = _ensure("homeassistant.helpers.entity_platform")
    entity_platform.AddEntitiesCallback = object

    cv = _ensure("homeassistant.helpers.config_validation")
    cv.config_entry_only_config_schema = lambda domain: {}
    cv.empty_config_schema = lambda domain: {}
    cv.boolean = bool

    er = _ensure("homeassistant.helpers.entity_registry")

    class _Registry:
        def async_remove(self, _entity_id: str) -> None:
            return None

    er.async_get = lambda _hass: _Registry()
    er.async_entries_for_config_entry = lambda _reg, _entry_id: []

    restore = _ensure("homeassistant.helpers.restore_state")

    class RestoreEntity(Entity):
        async def async_get_last_state(self):
            return None

    restore.RestoreEntity = RestoreEntity

    typing_mod = _ensure("homeassistant.helpers.typing")
    typing_mod.ConfigType = dict

    event = _ensure("homeassistant.helpers.event")
    event.async_track_time_interval = lambda *a, **k: lambda: None

    # --- config entries ---
    config_entries = _ensure("homeassistant.config_entries")

    class ConfigEntry:
        pass

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs):
            return super().__init_subclass__()

    class _FlowResultMixin:
        def async_show_form(
            self,
            *,
            step_id,
            data_schema=None,
            errors=None,
            description_placeholders=None,
            last_step=None,
        ):
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
                "description_placeholders": description_placeholders,
                "last_step": last_step,
            }

        def async_create_entry(self, *, title, data, **kwargs):
            return {"type": "create_entry", "title": title, "data": dict(data)}

        def async_abort(self, *, reason, **kwargs):
            return {"type": "abort", "reason": reason}

    class OptionsFlow(_FlowResultMixin):
        pass

    class OptionsFlowWithReload(OptionsFlow):
        pass

    config_entries.ConfigEntry = ConfigEntry
    config_entries.ConfigFlow = ConfigFlow
    config_entries.ConfigFlowResult = dict
    config_entries.OptionsFlow = OptionsFlow
    config_entries.OptionsFlowWithReload = OptionsFlowWithReload

    # --- exceptions ---
    exceptions = _ensure("homeassistant.exceptions")
    exceptions.HomeAssistantError = Exception

    # --- bluetooth ---
    bt = _ensure("homeassistant.components.bluetooth")

    class BluetoothScanningMode(str, Enum):
        PASSIVE = "passive"
        ACTIVE = "active"

    bt.BluetoothScanningMode = BluetoothScanningMode
    bt.BluetoothServiceInfoBleak = type("BluetoothServiceInfoBleak", (), {})
    bt.async_discovered_service_info = lambda *a, **k: []
    bt.async_last_service_info = lambda *a, **k: None
    bt.async_ble_device_from_address = lambda *a, **k: None
    bt.async_scanner_devices_by_address = lambda *a, **k: []

    pup = _ensure("homeassistant.components.bluetooth.passive_update_processor")

    class _Subscriptable:
        def __class_getitem__(cls, item):
            return cls

    class PassiveBluetoothDataProcessor(_Subscriptable):
        def __init__(self, *args, **kwargs) -> None:
            self.args = args
            self.kwargs = kwargs

        def async_add_entities_listener(self, _cls, _adder):
            return lambda: None

    class PassiveBluetoothDataUpdate(dict):
        def __init__(self, *args, **kwargs):
            super().__init__()
            for key, value in kwargs.items():
                self[key] = value
                setattr(self, key, value)

    class PassiveBluetoothEntityKey:
        def __init__(self, *args, **kwargs) -> None:
            pass

    class PassiveBluetoothProcessorEntity(_Subscriptable):
        pass

    class PassiveBluetoothProcessorCoordinator(_Subscriptable):
        def __init__(self, *args, **kwargs) -> None:
            self.args = args
            self.kwargs = kwargs
            self.start_count = 0
            self.stop_count = 0

        def async_start(self):
            self.start_count += 1

            def _stop() -> None:
                self.stop_count += 1

            return _stop

        def async_register_processor(self, _processor, _description):
            return lambda: None

    pup.PassiveBluetoothDataProcessor = PassiveBluetoothDataProcessor
    pup.PassiveBluetoothDataUpdate = PassiveBluetoothDataUpdate
    pup.PassiveBluetoothEntityKey = PassiveBluetoothEntityKey
    pup.PassiveBluetoothProcessorEntity = PassiveBluetoothProcessorEntity
    pup.PassiveBluetoothProcessorCoordinator = PassiveBluetoothProcessorCoordinator

    # --- sensor ---
    sensor = _ensure("homeassistant.components.sensor")

    class SensorDeviceClass(str, Enum):
        TEMPERATURE = "temperature"
        BATTERY = "battery"
        ENUM = "enum"
        TIMESTAMP = "timestamp"
        SIGNAL_STRENGTH = "signal_strength"

    class SensorStateClass(str, Enum):
        MEASUREMENT = "measurement"

    class SensorEntity(Entity):
        pass

    class SensorEntityDescription:
        def __init__(self, **kwargs) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)

    sensor.SensorDeviceClass = SensorDeviceClass
    sensor.SensorStateClass = SensorStateClass
    sensor.SensorEntity = SensorEntity
    sensor.SensorEntityDescription = SensorEntityDescription

    # --- frontend / http (imported by __init__) ---
    frontend = _ensure("homeassistant.components.frontend")
    frontend.add_extra_js_url = lambda *a, **k: None

    http = _ensure("homeassistant.components.http")

    class StaticPathConfig:
        def __init__(self, *args, **kwargs) -> None:
            pass

    http.StaticPathConfig = StaticPathConfig

    switch = _ensure("homeassistant.components.switch")

    class SwitchEntity(Entity):
        pass

    switch.SwitchEntity = SwitchEntity

    valve = _ensure("homeassistant.components.valve")

    class ValveEntity(Entity):
        pass

    class ValveDeviceClass(str, Enum):
        WATER = "water"

    class ValveEntityFeature(IntFlag):
        OPEN = 1
        CLOSE = 2

    valve.ValveEntity = ValveEntity
    valve.ValveDeviceClass = ValveDeviceClass
    valve.ValveEntityFeature = ValveEntityFeature

    button = _ensure("homeassistant.components.button")

    class ButtonEntity(Entity):
        pass

    class ButtonEntityDescription:
        def __init__(self, **kwargs: Any) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)

    button.ButtonEntity = ButtonEntity
    button.ButtonEntityDescription = ButtonEntityDescription

    number = _ensure("homeassistant.components.number")

    class NumberEntity(Entity):
        pass

    class NumberMode(str, Enum):
        BOX = "box"
        SLIDER = "slider"

    number.NumberEntity = NumberEntity
    number.NumberMode = NumberMode

    time_mod = _ensure("homeassistant.components.time")

    class TimeEntity(Entity):
        pass

    time_mod.TimeEntity = TimeEntity

    binary = _ensure("homeassistant.components.binary_sensor")

    class BinarySensorEntity(Entity):
        pass

    class BinarySensorDeviceClass(str, Enum):
        MOISTURE = "moisture"
        CONNECTIVITY = "connectivity"
        BATTERY = "battery"

    class BinarySensorEntityDescription:
        def __init__(self, **kwargs: Any) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)

    binary.BinarySensorEntity = BinarySensorEntity
    binary.BinarySensorDeviceClass = BinarySensorDeviceClass
    binary.BinarySensorEntityDescription = BinarySensorEntityDescription


_install_stubs()
