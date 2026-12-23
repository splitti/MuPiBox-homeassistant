"""Sensors for MuPiBox-NG."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfInformation,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MuPiBoxConfigEntry
from .entity import MuPiBoxEntity
from .sleep_timer_contract import end_datetime
from .maintenance_contract import ACTIONS, METRICS


PROVIDER_NAMES = {
    "spotify": "Spotify",
    "tidal": "TIDAL",
    "audiobookshelf": "Audiobookshelf",
    "youtube-music": "YouTube Music",
    "music-assistant": "Music Assistant",
    "jellyfin": "Jellyfin",
    "audible": "Audible",
    "sendspin": "Sendspin",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MuPiBoxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up MuPiBox sensors."""
    if entry.data.get("protocol") == "ha_v1":
        entities: list[SensorEntity] = [
            MuPiBoxBatterySensor(entry),
            MuPiBoxBatteryVoltageSensor(entry),
            MuPiBoxBatteryCurrentSensor(entry),
            MuPiBoxMuPiHATTemperatureSensor(entry),
            MuPiBoxOperatingStateSensor(entry),
            MuPiBoxWiFiSignalSensor(entry),
            MuPiBoxCPUUsageSensor(entry),
            MuPiBoxCPUTemperatureSensor(entry),
            MuPiBoxRAMUsageSensor(entry),
            MuPiBoxStorageUsageSensor(entry),
            MuPiBoxActiveProviderSensor(entry),
            MuPiBoxVersionSensor(entry),
        ]
        if "sleep_timer" in entry.runtime_data.coordinator.data.info.get("capabilities", []):
            entities.append(MuPiBoxSleepTimerEndSensor(entry))
        if "playback_sleep_timer" in entry.runtime_data.coordinator.data.info.get("capabilities", []):
            entities.append(MuPiBoxPlaybackSleepTimerEndSensor(entry))
        if "parental_app_time" in entry.runtime_data.coordinator.data.info.get("capabilities", []):
            entities.extend(MuPiBoxAppTimeSensor(entry, key) for key in ("used_seconds_today", "remaining_seconds_today", "extension_minutes", "limit_minutes"))
        if "users" in entry.runtime_data.coordinator.data.info.get("capabilities", []):
            entities.append(MuPiBoxActiveUserProfileSensor(entry))
        info = entry.runtime_data.coordinator.data.info
        if "provider_status" in info.get("capabilities", []):
            names = info.get("provider_status_providers", [])
            if isinstance(names, list):
                entities.extend(MuPiBoxProviderStatusSensor(entry, provider) for provider in dict.fromkeys(p for p in names if isinstance(p, str) and p in PROVIDER_NAMES))
        if "system_diagnostics" in info.get("capabilities", []):
            entities.extend(MuPiBoxDiagnosticValueSensor(entry, key) for key in METRICS)
            entities.extend(MuPiBoxMaintenanceStatusSensor(entry, action) for action, scope in ACTIONS.items() if scope in info.get("capabilities", []))
        async_add_entities(entities)
        return
    entities: list[SensorEntity] = [
        MuPiBoxBatterySensor(entry),
        MuPiBoxBatteryVoltageSensor(entry),
        MuPiBoxBatteryCurrentSensor(entry),
        MuPiBoxMuPiHATTemperatureSensor(entry),
        MuPiBoxWiFiSignalSensor(entry),
        MuPiBoxWiFiQualitySensor(entry),
        MuPiBoxCPUUsageSensor(entry),
        MuPiBoxCPUTemperatureSensor(entry),
        MuPiBoxRAMUsageSensor(entry),
        MuPiBoxStorageUsageSensor(entry),
        MuPiBoxActiveProviderSensor(entry),
        MuPiBoxTTSProviderSensor(entry),
        MuPiBoxVersionSensor(entry),
        MuPiBoxPlaybackEngineSensor(entry),
    ]
    entities.extend(MuPiBoxProviderStatusSensor(entry, provider) for provider in ("spotify", "music-assistant", "jellyfin", "audible", "sendspin"))
    async_add_entities(entities)


class MuPiBoxBatterySensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "Battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "battery")

    @property
    def available(self) -> bool:
        hat = self.coordinator.data.mupihat
        if hat:
            return super().available and bool(hat.get("battery_present"))
        battery = self.coordinator.data.system.get("battery", {})
        return super().available and bool(battery.get("available"))

    @property
    def native_value(self) -> int | None:
        hat_value = self.coordinator.data.mupihat.get("battery_percent")
        if isinstance(hat_value, (int, float)):
            return int(hat_value)
        value = self.coordinator.data.system.get("battery", {}).get("percent")
        return int(value) if isinstance(value, (int, float)) else None


class MuPiBoxMuPiHATSensor(MuPiBoxEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        status = self.coordinator.data.mupihat
        return super().available and bool(status.get("hardware_available"))


class MuPiBoxBatteryVoltageSensor(MuPiBoxMuPiHATSensor):
    _attr_name = "Battery voltage"
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "battery_voltage")

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.mupihat.get("battery_voltage_mv")
        return round(float(value) / 1000, 3) if isinstance(value, (int, float)) else None


class MuPiBoxBatteryCurrentSensor(MuPiBoxMuPiHATSensor):
    _attr_name = "Battery current"
    _attr_device_class = SensorDeviceClass.CURRENT
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.MILLIAMPERE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "battery_current")

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.mupihat.get("battery_current_ma")
        return int(value) if isinstance(value, (int, float)) else None


class MuPiBoxMuPiHATTemperatureSensor(MuPiBoxMuPiHATSensor):
    _attr_name = "MuPiHAT temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "mupihat_temperature")

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.mupihat.get("temperature_c")
        return float(value) if isinstance(value, (int, float)) else None


class MuPiBoxWiFiSignalSensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "Wi-Fi signal"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = "dBm"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "wifi_signal")

    @property
    def available(self) -> bool:
        wifi = self.coordinator.data.system.get("wifi", {})
        return super().available and bool(wifi.get("connected"))

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.system.get("wifi", {}).get("signal_dbm")
        return int(value) if isinstance(value, (int, float)) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        wifi = self.coordinator.data.system.get("wifi", {})
        attributes: dict[str, Any] = {}
        if wifi.get("interface"):
            attributes["interface"] = wifi["interface"]
        if wifi.get("ipv4"):
            attributes["ipv4"] = wifi["ipv4"]
        return attributes


class MuPiBoxWiFiQualitySensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "Wi-Fi quality"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "wifi_quality")

    @property
    def available(self) -> bool:
        wifi = self.coordinator.data.system.get("wifi", {})
        return super().available and bool(wifi.get("connected"))

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.system.get("wifi", {}).get("quality_percent")
        return int(value) if isinstance(value, (int, float)) else None


class MuPiBoxMetricSensor(MuPiBoxEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _metric_key: str

    @property
    def available(self) -> bool:
        return super().available and self._metric_key in self.coordinator.data.metrics

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.metrics.get(self._metric_key)
        return float(value) if isinstance(value, (int, float)) else None


class MuPiBoxCPUUsageSensor(MuPiBoxMetricSensor):
    _attr_name = "CPU usage"
    _metric_key = "cpu_percent"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "cpu_usage")


class MuPiBoxCPUTemperatureSensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "CPU temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 1

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "cpu_temperature")

    @property
    def available(self) -> bool:
        return super().available and "temperature_c" in self.coordinator.data.metrics

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.metrics.get("temperature_c")
        return float(value) if isinstance(value, (int, float)) else None


class MuPiBoxRAMUsageSensor(MuPiBoxMetricSensor):
    _attr_name = "RAM usage"
    _metric_key = "ram_percent"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "ram_usage")


class MuPiBoxStorageUsageSensor(MuPiBoxMetricSensor):
    _attr_name = "Storage usage"
    _metric_key = "disk_percent"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "storage_usage")


class MuPiBoxActiveProviderSensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "Active provider"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "active_provider")

    @property
    def native_value(self) -> str:
        spotify = self.coordinator.data.spotify
        if spotify.get("connected") and (
            spotify.get("playing") or spotify.get("paused") or spotify.get("buffering")
        ):
            return "spotify"
        status = self.coordinator.data.status
        queue = status.get("queue")
        index = status.get("index", -1)
        if isinstance(queue, list) and isinstance(index, int) and 0 <= index < len(queue):
            track = queue[index]
            if isinstance(track, dict) and track.get("provider"):
                return str(track["provider"])
            return "local"
        return "idle"


class MuPiBoxTTSProviderSensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "TTS provider"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "tts_provider")

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.info.get("tts", {}).get("provider")
        return str(value) if value else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        tts = self.coordinator.data.info.get("tts", {})
        return {
            key: tts[key]
            for key in ("language", "voice_id", "quality", "pre_rendering_enabled")
            if key in tts
        }


class MuPiBoxProviderStatusSensor(MuPiBoxEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: MuPiBoxConfigEntry, provider: str) -> None:
        self._provider = provider
        self._attr_name = f"{PROVIDER_NAMES[provider]} status"
        super().__init__(entry, f"provider_{provider.replace('-', '_')}")

    @property
    def available(self) -> bool:
        return super().available and self._provider in self.coordinator.data.providers

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.providers.get(self._provider, {}).get("state")
        return str(value) if value else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.coordinator.data.providers.get(self._provider, {})
        return {
            key: state[key]
            for key in ("enabled", "configured", "connected", "active", "backend", "error")
            if key in state
        }


class MuPiBoxVersionSensor(MuPiBoxEntity, SensorEntity):
    _attr_name = "Version"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "version")

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.info.get("version")
        return str(value) if value else None


class MuPiBoxPlaybackEngineSensor(MuPiBoxEntity, SensorEntity):
    _attr_translation_key = "playback_engine"
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        # Preserve the original unique-id suffix from <=0.3.0 so an existing
        # entity is renamed in place instead of being recreated.
        super().__init__(entry, "audio_backend")

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.status.get("backend") or self.coordinator.data.info.get("backend")
        return str(value) if value else None


class MuPiBoxOperatingStateSensor(MuPiBoxEntity, SensorEntity):
    """What the box is doing: playing, in use, idle, display off or standby."""

    _attr_translation_key = "operating_state"
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["playing", "in_use", "idle", "display_off", "standby"]
    _attr_icon = "mdi:power-settings"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "operating_state")

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.system.get("power_state")
        return value if value in self._attr_options else None



class MuPiBoxSleepTimerEndSensor(MuPiBoxEntity, SensorEntity):
    """Time at which the box begins its power-off sequence."""

    _attr_translation_key = "sleep_timer_ends_at"
    _attr_icon = "mdi:clock-end"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "sleep_timer_ends_at")

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data.sleep_timer)

    @property
    def native_value(self):
        timer = self.coordinator.data.sleep_timer
        return end_datetime(timer) if timer else None


class MuPiBoxPlaybackSleepTimerEndSensor(MuPiBoxEntity, SensorEntity):
    """Time at which the sleep timer ends playback."""

    _attr_translation_key = "playback_sleep_timer_ends_at"
    _attr_icon = "mdi:sleep"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "playback_sleep_timer_ends_at")

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data.playback_sleep_timer.get("available"))

    @property
    def native_value(self):
        timer = self.coordinator.data.playback_sleep_timer
        return end_datetime(timer) if timer else None


class MuPiBoxAppTimeSensor(MuPiBoxEntity, SensorEntity):
    """Expose the authoritative box quota, without a local counter."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: MuPiBoxConfigEntry, key: str) -> None:
        super().__init__(entry, f"app_time_{key}")
        self._key = key
        self._attr_translation_key = f"app_time_{key}"
        self._attr_native_unit_of_measurement = "s" if "seconds" in key else "min"

    @property
    def available(self) -> bool:
        return super().available and self._key in self.coordinator.data.parental_app_time

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.parental_app_time.get(self._key)


class MuPiBoxActiveUserProfileSensor(MuPiBoxEntity, SensorEntity):
    _attr_translation_key = "active_user_profile"
    _attr_icon = "mdi:account"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "active_user_profile")

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.user_profiles.get("enabled") is True

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data
        return next((u["name"] for u in data.user_profiles.get("users", []) if u["id"] == data.active_profile_id), None)


class MuPiBoxDiagnosticValueSensor(MuPiBoxEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: MuPiBoxConfigEntry, key: str) -> None:
        super().__init__(entry, key)
        self._key = key
        self._attr_translation_key = key
        if key == "uptime_seconds":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.SECONDS
            self._attr_state_class = None
        elif key.endswith("_bytes"):
            self._attr_device_class = SensorDeviceClass.DATA_SIZE
            self._attr_native_unit_of_measurement = UnitOfInformation.BYTES

    @property
    def available(self) -> bool:
        return super().available and self._key in self.coordinator.data.diagnostics

    @property
    def native_value(self) -> int | float | None:
        return self.coordinator.data.diagnostics.get(self._key)


class MuPiBoxMaintenanceStatusSensor(MuPiBoxEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "running", "succeeded", "failed"]

    def __init__(self, entry: MuPiBoxConfigEntry, action: str) -> None:
        super().__init__(entry, f"maintenance_{action}")
        self._action = action
        self._attr_translation_key = f"maintenance_{action}"

    @property
    def available(self) -> bool:
        return super().available and self._action in self.coordinator.data.maintenance

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.maintenance.get(self._action, {}).get("state")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        job = self.coordinator.data.maintenance.get(self._action, {})
        return {"finished_at": job["finished_at"]} if "finished_at" in job else {}
