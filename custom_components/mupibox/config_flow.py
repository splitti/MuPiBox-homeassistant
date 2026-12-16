"""Config flow for MuPiBox-NG."""

from __future__ import annotations

from typing import Any
import logging
import uuid

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .classic_contract import CLASSIC_GENERATION, discovery_generation
from .pairing_contract import granted_scopes, pairing_start_error
from .discovery_label import discovery_title
from .v1_api import MuPiBoxV1Client
from .v1_trust import probe_device_key, fetch_verified_ca, normalized_fingerprint
from .api import (
    MuPiBoxApiError,
    MuPiBoxAuthenticationError,
    MuPiBoxCannotConnect,
)
from .const import (
    CONF_USE_SSL,
    DEFAULT_PORT,
    DEFAULT_USE_SSL,
    DOMAIN,
)


_LOGGER = logging.getLogger(__name__)


async def _revoke_new_pairing(client: MuPiBoxV1Client, data: dict[str, Any], token: str, client_id: str) -> None:
    """Best-effort cleanup of a rejected credential; never revoke the old grant."""
    rejected = MuPiBoxV1Client(client._session, data[CONF_HOST], data[CONF_PORT], client._ca_pem, token)
    try:
        await rejected._v1("POST", "pair/revoke", {"client_id": client_id})
    except MuPiBoxApiError:
        _LOGGER.warning("Could not revoke rejected MuPiBox pairing; remove it from the box Admin interface")


def _txt_value(properties: dict[str, Any], key: str) -> str:
    value = properties.get(key, "")
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").strip()
    return str(value).strip()


def _endpoint_unique_id(data: dict[str, Any]) -> str:
    """Return the legacy endpoint identity for older MuPiBox versions."""
    scheme = "https" if data.get(CONF_USE_SSL) else "http"
    return f"{scheme}://{str(data[CONF_HOST]).lower()}:{data[CONF_PORT]}"


class MuPiBoxConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a MuPiBox-NG config flow."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> MuPiBoxOptionsFlow:
        return MuPiBoxOptionsFlow(config_entry)

    def __init__(self) -> None:
        """Initialize the flow."""
        self._v1_data: dict[str, Any] | None = None
        self._v1_expected_id = ""
        self._v1_name = ""
        self._v1_generation = ""
        self._v1_fingerprint = ""
        self._v1_cert_digest: bytes = b""
        self._v1_ca = ""
        self._v1_client_id = str(uuid.uuid4())
        self._v1_pairing_id = ""
        self._v1_allow_power = False
        self._v1_allow_notify = False
        self._v1_allow_parental_control = False
        self._v1_allow_parental_settings = False
        self._v1_allow_user_profile_control = False
        self._v1_allow_library_refresh = False
        self._v1_allow_ui_restart = False

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle setup initiated by the user."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            self._v1_data = {
                CONF_HOST: host, CONF_PORT: port,
                CONF_USE_SSL: True, "protocol": "ha_v1",
            }
            self._v1_name = f"MuPiBox ({host})"
            try:
                self._v1_fingerprint, self._v1_cert_digest = await probe_device_key(host, port)
            except ValueError:
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_v1_trust()

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=8443): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Handle MuPiBox mDNS/Zeroconf discovery."""
        if (_txt_value(discovery_info.properties, "transport").lower() == "https"
                and _txt_value(discovery_info.properties, "api_version") == "1"):
            return await self._async_v1_discovery(discovery_info)
        # Never provision insecure/legacy NG through discovery again.
        return self.async_abort(reason="legacy_pairing_retired")

    async def _async_v1_discovery(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Start opt-in, pin-verified v1 flow without altering legacy NG."""
        host = discovery_info.host.rstrip(".")
        self._v1_expected_id = _txt_value(discovery_info.properties, "device_id")
        self._v1_generation = discovery_generation(discovery_info.properties)
        if not self._v1_expected_id or self._v1_generation not in {"ng", "classic"}:
            return self.async_abort(reason="invalid_discovery")
        await self.async_set_unique_id(self._v1_expected_id)
        existing = next(
            (entry for entry in self.hass.config_entries.async_entries(DOMAIN)
             if entry.unique_id == self._v1_expected_id),
            None,
        )
        if existing is not None:
            # Never change an existing legacy NG installation to the TLS API.
            # A paired v1 installation, however, must follow DHCP address changes.
            if existing.data.get("protocol") == "ha_v1":
                self._abort_if_unique_id_configured(
                    updates={
                        CONF_HOST: host,
                        CONF_PORT: int(discovery_info.port),
                        CONF_USE_SSL: True,
                    }
                )
            self._abort_if_unique_id_configured()
        self._v1_data = {
            CONF_HOST: host,
            CONF_PORT: int(discovery_info.port),
            CONF_USE_SSL: True,
            "protocol": "ha_v1",
        }
        # Discovery cards show context title_placeholders, not the eventual
        # config entry title; populate them before displaying the trust form.
        self._v1_name = discovery_title(
            discovery_info.properties, self._v1_generation,
            discovery_info.name, discovery_info.host,
        )
        self.context["title_placeholders"] = {"name": self._v1_name}
        try:
            self._v1_fingerprint, self._v1_cert_digest = await probe_device_key(
                host, int(discovery_info.port)
            )
        except ValueError:
            return self.async_abort(reason="cannot_connect")
        return await self.async_step_v1_trust()

    async def async_step_v1_trust(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Require user to type the SPKI fingerprint shown on the box."""
        if self._v1_data is None:
            return self.async_abort(reason="invalid_discovery")
        errors: dict[str, str] = {}
        if user_input is not None:
            self._v1_allow_power = bool(user_input.get("allow_power", False))
            self._v1_allow_notify = bool(user_input.get("allow_notify", False))
            self._v1_allow_parental_control = bool(user_input.get("allow_parental_control", False))
            self._v1_allow_parental_settings = bool(user_input.get("allow_parental_settings", False))
            self._v1_allow_user_profile_control = bool(user_input.get("allow_user_profile_control", False))
            self._v1_allow_library_refresh = bool(user_input.get("allow_library_refresh", False))
            self._v1_allow_ui_restart = bool(user_input.get("allow_ui_restart", False))
            if normalized_fingerprint(str(user_input["fingerprint"])) != self._v1_fingerprint:
                errors["base"] = "invalid_fingerprint"
            else:
                try:
                    self._v1_ca = await fetch_verified_ca(
                        async_get_clientsession(self.hass),
                        self._v1_data[CONF_HOST],
                        self._v1_data[CONF_PORT],
                        self._v1_cert_digest,
                    )
                except ValueError:
                    errors["base"] = "cannot_connect"
                else:
                    return await self.async_step_v1_start()
        return self.async_show_form(
            step_id="v1_trust",
            data_schema=vol.Schema({vol.Required("fingerprint"): str, vol.Optional("allow_power", default=False): bool, vol.Optional("allow_notify", default=False): bool, vol.Optional("allow_parental_control", default=False): bool, vol.Optional("allow_parental_settings", default=False): bool, vol.Optional("allow_user_profile_control", default=False): bool, vol.Optional("allow_library_refresh", default=False): bool, vol.Optional("allow_ui_restart", default=False): bool}),
            errors=errors,
            description_placeholders={"name": self._v1_name},
        )

    def _requested_v1_scopes(self) -> list[str]:
        return ["read", "control"] + (["power"] if self._v1_allow_power else []) + (["notify"] if self._v1_allow_notify else []) + (["parental_control"] if self._v1_allow_parental_control else []) + (["parental_settings"] if self._v1_allow_parental_settings else []) + (["user_profile_control"] if self._v1_allow_user_profile_control else []) + (["library_refresh"] if self._v1_allow_library_refresh else []) + (["ui_restart"] if self._v1_allow_ui_restart else [])

    async def async_step_v1_start(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Auto-request a code; show retry form only if box approval is missing."""
        if self._v1_data is None or not self._v1_ca:
            return self.async_abort(reason="invalid_discovery")
        errors: dict[str, str] = {}
        if self._v1_pairing_id:
            return await self.async_step_v1_confirm()
        # Automatically request a challenge after certificate confirmation.
        # The box still requires an explicit local Admin approval window.
        client = MuPiBoxV1Client(
            async_get_clientsession(self.hass),
            self._v1_data[CONF_HOST],
            self._v1_data[CONF_PORT],
            self._v1_ca,
            "",
        )
        try:
            response = await client._v1(
                "POST", "pair/start",
                {
                    "client_name": "Home Assistant",
                    "client_id": self._v1_client_id,
                    "requested_scopes": self._requested_v1_scopes(),
                },
            )
        except MuPiBoxCannotConnect:
            errors["base"] = "cannot_connect"
        except MuPiBoxApiError as err:
            errors["base"] = pairing_start_error(err.status, str(err))
        else:
            self._v1_pairing_id = str(response.get("pairing_id", ""))
            if self._v1_pairing_id:
                return await self.async_step_v1_confirm()
            errors["base"] = "unknown"
        return self.async_show_form(
            step_id="v1_start",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={"name": self._v1_name},
        )

    async def async_step_v1_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Exchange the single-use displayed code for a scoped token."""
        if self._v1_data is None or not self._v1_pairing_id:
            return self.async_abort(reason="invalid_discovery")
        errors: dict[str, str] = {}
        if user_input is not None:
            client = MuPiBoxV1Client(
                async_get_clientsession(self.hass),
                self._v1_data[CONF_HOST],
                self._v1_data[CONF_PORT],
                self._v1_ca,
                "",
            )
            code = str(user_input.get("code", "")).replace(" ", "")
            try:
                response = await client._v1("POST", "pair/confirm", {
                    "pairing_id": self._v1_pairing_id,
                    "client_id": self._v1_client_id,
                    "code": code,
                })
            except (MuPiBoxAuthenticationError, MuPiBoxApiError):
                errors["base"] = "invalid_auth"
            except MuPiBoxCannotConnect:
                errors["base"] = "cannot_connect"
            else:
                token = response.get("access_token")
                actual_id = str(response.get("device_id", ""))
                scopes = granted_scopes(response.get("scopes"), self._requested_v1_scopes(), exact=False)
                if ((self._v1_expected_id and actual_id != self._v1_expected_id)
                        or not actual_id or not isinstance(token, str) or not token or scopes is None):
                    if isinstance(token, str) and token:
                        await _revoke_new_pairing(client, self._v1_data, token, self._v1_client_id)
                    return self.async_abort(reason="invalid_discovery")
                if any(
                    other.unique_id == actual_id
                    for other in self.hass.config_entries.async_entries(DOMAIN)
                ):
                    # No orphaned remote credentials when a manually entered box
                    # is already installed through the legacy NG integration.
                    try:
                        paired = MuPiBoxV1Client(
                            async_get_clientsession(self.hass),
                            self._v1_data[CONF_HOST],
                            self._v1_data[CONF_PORT],
                            self._v1_ca,
                            token,
                        )
                        await paired._v1(
                            "POST", "pair/revoke", {"client_id": self._v1_client_id}
                        )
                    except MuPiBoxApiError:
                        pass
                    return self.async_abort(reason="already_configured")
                await self.async_set_unique_id(actual_id, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                data = dict(self._v1_data)
                data.update({
                    "access_token": token,
                    "ca_pem": self._v1_ca,
                    "generation": self._v1_generation,
                    "client_id": self._v1_client_id,
                    "scopes": scopes,
                })
                return self.async_create_entry(title=self._v1_name, data=data)
        return self.async_show_form(
            step_id="v1_confirm",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
            description_placeholders={"name": self._v1_name},
        )


class MuPiBoxOptionsFlow(config_entries.OptionsFlow):
    """Renew v1 scopes in-place without replacing the HA device or entity IDs."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._pending_id = ""
        self._client_id = str(uuid.uuid4())
        self._requested_scopes: list[str] = []

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._entry.data.get("protocol") != "ha_v1":
            return self.async_abort(reason="legacy_pairing_retired")
        errors: dict[str, str] = {}
        if user_input is not None:
            self._requested_scopes = ["read", "control"]
            if user_input.get("allow_notify"):
                self._requested_scopes.append("notify")
            if user_input.get("allow_power"):
                self._requested_scopes.append("power")
            if user_input.get("allow_parental_control"):
                self._requested_scopes.append("parental_control")
            if user_input.get("allow_parental_settings"):
                self._requested_scopes.append("parental_settings")
            if user_input.get("allow_user_profile_control"):
                self._requested_scopes.append("user_profile_control")
            if user_input.get("allow_library_refresh"):
                self._requested_scopes.append("library_refresh")
            if user_input.get("allow_ui_restart"):
                self._requested_scopes.append("ui_restart")
            return await self.async_step_approve()
        existing = self._entry.data.get("scopes", [])
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("allow_notify", default="notify" in existing): bool,
                vol.Required("allow_power", default="power" in existing): bool,
                vol.Optional("allow_parental_control", default="parental_control" in existing): bool,
                vol.Optional("allow_parental_settings", default="parental_settings" in existing): bool,
                vol.Optional("allow_user_profile_control", default="user_profile_control" in existing): bool,
                vol.Optional("allow_library_refresh", default="library_refresh" in existing): bool,
                vol.Optional("allow_ui_restart", default="ui_restart" in existing): bool,
            }),
            errors=errors,
        )

    async def async_step_approve(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self._requested_scopes:
            return self.async_abort(reason="invalid_discovery")
        if self._pending_id:
            return await self.async_step_code()
        data = self._entry.data
        client = MuPiBoxV1Client(
            async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_PORT],
            data["ca_pem"], "",
        )
        try:
            response = await client._v1("POST", "pair/start", {
                "client_name": "Home Assistant (Berechtigungen)",
                "client_id": self._client_id,
                "requested_scopes": self._requested_scopes,
            })
        except MuPiBoxCannotConnect:
            error = "cannot_connect"
        except MuPiBoxApiError as err:
            error = pairing_start_error(err.status, str(err))
        else:
            self._pending_id = str(response.get("pairing_id", ""))
            if not self._pending_id:
                return self.async_abort(reason="invalid_discovery")
            return await self.async_step_code()
        return self.async_show_form(
            step_id="approve", data_schema=vol.Schema({}), errors={"base": error},
        )

    async def async_step_code(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self._pending_id:
            return self.async_abort(reason="invalid_discovery")
        errors: dict[str, str] = {}
        if user_input is not None:
            data = self._entry.data
            client = MuPiBoxV1Client(
                async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_PORT],
                data["ca_pem"], "",
            )
            try:
                response = await client._v1("POST", "pair/confirm", {
                    "pairing_id": self._pending_id,
                    "client_id": self._client_id,
                    "code": str(user_input.get("code", "")).replace(" ", ""),
                })
            except (MuPiBoxApiError, MuPiBoxAuthenticationError):
                errors["base"] = "invalid_auth"
            except MuPiBoxCannotConnect:
                errors["base"] = "cannot_connect"
            else:
                token = response.get("access_token")
                device_id = str(response.get("device_id", ""))
                scopes = granted_scopes(response.get("scopes"), self._requested_scopes, exact=True)
                if (not isinstance(token, str) or not token
                        or device_id != self._entry.unique_id or scopes is None):
                    if isinstance(token, str) and token:
                        await _revoke_new_pairing(client, data, token, self._client_id)
                    return self.async_abort(reason="invalid_discovery")
                previous_token = data.get("access_token")
                previous_client_id = data.get("client_id")
                updated = dict(data)
                updated.update({"access_token": token, "client_id": self._client_id, "scopes": scopes})
                self.hass.config_entries.async_update_entry(self._entry, data=updated)
                # Never revoke the old token before the new token is saved.
                if previous_token and previous_client_id:
                    try:
                        old = MuPiBoxV1Client(
                            async_get_clientsession(self.hass), data[CONF_HOST],
                            data[CONF_PORT], data["ca_pem"], previous_token,
                        )
                        await old._v1("POST", "pair/revoke", {"client_id": previous_client_id})
                    except MuPiBoxApiError:
                        _LOGGER.warning("New MuPiBox grant saved but old grant could not be revoked; remove the previous pairing on the box")
                await self.hass.config_entries.async_reload(self._entry.entry_id)
                return self.async_create_entry(title="", data={})
        return self.async_show_form(
            step_id="code", data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
        )
