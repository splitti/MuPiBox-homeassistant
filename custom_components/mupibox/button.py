"""Administrative buttons for MuPiBox-NG."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MuPiBoxConfigEntry
from .entity import MuPiBoxEntity, box_call
from .maintenance_contract import ACTIONS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MuPiBoxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up MuPiBox admin buttons."""
    if entry.data.get("protocol") == "ha_v1":
        if "power" in entry.data.get("scopes", []):
            async_add_entities([MuPiBoxV1PowerButton(entry, "reboot"), MuPiBoxV1PowerButton(entry, "poweroff")])
        if ("parental_control" in entry.data.get("scopes", [])
                and "parental_app_time" in entry.runtime_data.coordinator.data.info.get("capabilities", [])):
            async_add_entities([MuPiBoxAppTimeButton(entry, minutes) for minutes in (15, 30, 0)])
        caps = entry.runtime_data.coordinator.data.info.get("capabilities", [])
        async_add_entities([MuPiBoxMaintenanceButton(entry, action) for action, scope in ACTIONS.items() if scope in caps and scope in entry.data.get("scopes", [])])
        return
    async_add_entities(
        [
            MuPiBoxRescanLibraryButton(entry),
            MuPiBoxRestartUIButton(entry),
            MuPiBoxRebootButton(entry),
            MuPiBoxPowerOffButton(entry),
        ]
    )


class MuPiBoxAdminButton(MuPiBoxEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def available(self) -> bool:
        auth = self.coordinator.data.auth
        protected_without_password = bool(auth.get("protected")) and not self.api.has_admin_password
        return super().available and not protected_without_password


class MuPiBoxRescanLibraryButton(MuPiBoxAdminButton):
    _attr_translation_key = "rescan_library"
    _attr_has_entity_name = True

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "rescan_library")

    async def async_press(self) -> None:
        await box_call(self.api.async_admin_post("/api/admin/library/rescan"))
        await self.coordinator.async_refresh_library()


class MuPiBoxRestartUIButton(MuPiBoxAdminButton):
    _attr_translation_key = "restart_ui"
    _attr_has_entity_name = True
    _attr_device_class = ButtonDeviceClass.RESTART

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "restart_ui")

    async def async_press(self) -> None:
        await box_call(self.api.async_admin_post("/api/admin/ui/restart"))
        await self.coordinator.async_request_refresh()


class MuPiBoxRebootButton(MuPiBoxAdminButton):
    _attr_translation_key = "reboot"
    _attr_has_entity_name = True
    _attr_device_class = ButtonDeviceClass.RESTART

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "reboot")

    async def async_press(self) -> None:
        await box_call(self.api.async_admin_post(
            "/api/admin/system/power", {"action": "reboot"}
        ))


class MuPiBoxPowerOffButton(MuPiBoxAdminButton):
    _attr_translation_key = "power_off"
    _attr_has_entity_name = True

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        super().__init__(entry, "power_off")

    async def async_press(self) -> None:
        await box_call(self.api.async_admin_post(
            "/api/admin/system/power", {"action": "poweroff"}
        ))


class MuPiBoxV1PowerButton(MuPiBoxEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: MuPiBoxConfigEntry, action: str) -> None:
        super().__init__(entry, "reboot" if action == "reboot" else "power_off")
        self._action = action
        self._attr_name = "Box neu starten" if action == "reboot" else "Box ausschalten"
        if action == "reboot":
            self._attr_device_class = ButtonDeviceClass.RESTART

    async def async_press(self) -> None:
        await box_call(self.api.async_power(self._action))


class MuPiBoxAppTimeButton(MuPiBoxEntity, ButtonEntity):
    """Explicitly authorized parent actions; never exposed on old firmware."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_visible_default = False

    def __init__(self, entry: MuPiBoxConfigEntry, minutes: int) -> None:
        key = f"extend_{minutes}" if minutes else "reset"
        super().__init__(entry, f"app_time_{key}")
        self._attr_translation_key = f"app_time_{key}"
        self._minutes = minutes

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data.parental_app_time)

    async def async_press(self) -> None:
        action = "extend_games_today" if self._minutes else "reset_games_today"
        await box_call(self.api.async_parental_app_time_action(action, self._minutes))
        await self.coordinator.async_request_refresh()


class MuPiBoxMaintenanceButton(MuPiBoxEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_visible_default = False
    _attr_has_entity_name = True

    def __init__(self, entry: MuPiBoxConfigEntry, action: str) -> None:
        key = "rescan_library" if action == "refresh_library" else "restart_ui"
        super().__init__(entry, key)
        self._action = action
        self._attr_translation_key = key
        if action == "restart_ui":
            self._attr_device_class = ButtonDeviceClass.RESTART

    @property
    def available(self) -> bool:
        return (super().available and self._action in self.coordinator.data.maintenance
                and ACTIONS[self._action] in self.entry.data.get("scopes", [])
                and ACTIONS[self._action] in self.coordinator.data.info.get("capabilities", [])
                and not any(job.get("state") == "running" for job in self.coordinator.data.maintenance.values()))

    async def async_press(self) -> None:
        await box_call(self.api.async_maintenance(self._action))
        await self.coordinator.async_request_refresh()
