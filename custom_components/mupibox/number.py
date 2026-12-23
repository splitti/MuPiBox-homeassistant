"""Power-off timer for MuPiBox Classic and NG (secure API v1 only)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.const import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MuPiBoxConfigEntry
from .entity import MuPiBoxEntity, box_call
from .sleep_timer_contract import MAX_SLEEP_TIMER_MINUTES, remaining_minutes
from .app_time_contract import WEEKDAYS, MAX_APP_TIME_MINUTES, validate_weekday_limit


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MuPiBoxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    info = entry.runtime_data.coordinator.data.info
    if (entry.data.get("protocol") == "ha_v1"
            and "sleep_timer" in info.get("capabilities", [])
            and "power" in entry.data.get("scopes", [])):
        async_add_entities([MuPiBoxSleepTimerNumber(entry)])
    if (entry.data.get("protocol") == "ha_v1"
            and "playback_sleep_timer" in info.get("capabilities", [])
            and "control" in entry.data.get("scopes", [])):
        async_add_entities([MuPiBoxPlaybackSleepTimerNumber(entry)])
    if (entry.data.get("protocol") == "ha_v1"
            and "parental_app_time_settings" in info.get("capabilities", [])
            and "parental_settings" in entry.data.get("scopes", [])):
        async_add_entities([MuPiBoxAppTimeLimitNumber(entry, day) for day in WEEKDAYS])


class MuPiBoxSleepTimerNumber(MuPiBoxEntity, NumberEntity):
    """Set minutes (1..720), replace a timer, or stop it by setting zero."""

    _attr_translation_key = "sleep_timer"
    _attr_icon = "mdi:timer-outline"
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_SLEEP_TIMER_MINUTES
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "min"
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "sleep_timer_minutes")

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data.sleep_timer)

    @property
    def native_value(self) -> int | None:
        timer = self.coordinator.data.sleep_timer
        return remaining_minutes(timer) if timer else None

    async def async_set_native_value(self, value: float) -> None:
        if type(value) not in (int, float) or int(value) != value or not 0 <= value <= MAX_SLEEP_TIMER_MINUTES:
            raise ValueError("Timer must be a whole number of minutes (0..720)")
        await box_call(self.api.async_set_sleep_timer(int(value)))
        await self.coordinator.async_request_refresh()


class MuPiBoxPlaybackSleepTimerNumber(MuPiBoxSleepTimerNumber):
    """Minutes until playback ends; the box stays on."""

    _attr_translation_key = "playback_sleep_timer"
    _attr_icon = "mdi:sleep"

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        MuPiBoxEntity.__init__(self, entry, "playback_sleep_timer_minutes")

    @property
    def available(self) -> bool:
        timer = self.coordinator.data.playback_sleep_timer
        return MuPiBoxEntity.available.fget(self) and bool(timer.get("available"))

    @property
    def native_value(self) -> int | None:
        timer = self.coordinator.data.playback_sleep_timer
        return remaining_minutes(timer) if timer else None

    async def async_set_native_value(self, value: float) -> None:
        if type(value) not in (int, float) or int(value) != value or not 0 <= value <= MAX_SLEEP_TIMER_MINUTES:
            raise ValueError("Timer must be a whole number of minutes (0..720)")
        await box_call(self.api.async_set_playback_sleep_timer(int(value)))
        await self.coordinator.async_request_refresh()


class MuPiBoxAppTimeLimitNumber(MuPiBoxEntity, NumberEntity):
    """Edit one weekday's configured base limit, never the active bonus."""
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_visible_default = False
    _attr_icon = "mdi:calendar-clock"
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_APP_TIME_MINUTES
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "min"
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: MuPiBoxConfigEntry, day: str) -> None:
        super().__init__(entry, f"app_time_limit_{day}")
        self._day = day
        self._attr_translation_key = f"app_time_limit_{day}"

    @property
    def available(self) -> bool:
        data = self.coordinator.data
        return (super().available and self._day in data.app_time_settings
                and "parental_app_time_settings" in data.info.get("capabilities", [])
                and "parental_settings" in self.entry.data.get("scopes", []))

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.app_time_settings.get(self._day)

    async def async_set_native_value(self, value: float) -> None:
        if (not self.available or type(value) not in (int, float)
                or not 0 <= value <= MAX_APP_TIME_MINUTES or int(value) != value):
            raise ValueError("App time limit must be a whole number of minutes (0..1440)")
        validate_weekday_limit(self._day, int(value))
        await box_call(self.api.async_set_app_time_limit(self._day, int(value)))
        await self.coordinator.async_request_refresh()
