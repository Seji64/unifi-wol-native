"""Config flow for UniFi Wake-on-LAN (native)."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigFlow,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from . import validate_connection
from .const import (
    CONF_CLIENT_MAC,
    CONF_CLIENT_NAME,
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SITE,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DEFAULT_PORT,
    DEFAULT_SITE,
    DOMAIN,
)

_PORT_SCHEMA = vol.All(vol.Coerce(int), vol.Range(min=1, max=65535))


class UniFiWakeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for UniFi Wake-on-LAN (native)."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlowWithReload:
        """Provide the options flow (display name)."""
        return UniFiWakeOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors = None
        if user_input is not None:
            error = await validate_connection(
                host=user_input[CONF_HOST].strip(),
                port=user_input[CONF_PORT],
                username=user_input[CONF_USERNAME].strip(),
                password=user_input[CONF_PASSWORD],
                verify_ssl=user_input.get(CONF_VERIFY_SSL, False),
            )
            if error:
                errors = {"base": error}
            else:
                mac = user_input[CONF_CLIENT_MAC].strip().lower()
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"UniFi WOL {user_input[CONF_CLIENT_NAME].strip()}",
                    data={
                        CONF_HOST: user_input[CONF_HOST].strip(),
                        CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_PORT: user_input[CONF_PORT],
                        CONF_SITE: (user_input.get(CONF_SITE) or DEFAULT_SITE).strip(),
                        CONF_VERIFY_SSL: user_input.get(CONF_VERIFY_SSL, False),
                        CONF_CLIENT_NAME: user_input[CONF_CLIENT_NAME].strip(),
                        CONF_CLIENT_MAC: mac,
                    },
                )
        d = user_input or {}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=d.get(CONF_HOST, "10.195.0.254")): str,
                    vol.Required(CONF_USERNAME, default=d.get(CONF_USERNAME, "")): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Optional(CONF_PORT, default=d.get(CONF_PORT, DEFAULT_PORT)): _PORT_SCHEMA,
                    vol.Optional(CONF_SITE, default=d.get(CONF_SITE, DEFAULT_SITE)): str,
                    vol.Optional(CONF_VERIFY_SSL, default=d.get(CONF_VERIFY_SSL, False)): bool,
                    vol.Required(CONF_CLIENT_NAME, default=d.get(CONF_CLIENT_NAME, "Eira")): str,
                    vol.Required(CONF_CLIENT_MAC, default=d.get(CONF_CLIENT_MAC, "9c:6b:00:8b:cb:cd")): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any] | None = None
    ) -> FlowResult:
        """Reauth (e.g. password changed at the console) leads to reconfigure."""
        return await self.async_step_reconfigure()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle a reconfiguration flow (connection fields only).

        Runs for both sources — "reconfigure" (menu) and "reauth" (e.g. after
        a password change at the console, delegated above). The entry getter
        differs per source, so pick it based on self.source.
        """
        if self.source == SOURCE_RECONFIGURE:
            entry = self._get_reconfigure_entry()
        else:
            entry = self._get_reauth_entry()
        errors = None
        if user_input is not None:
            error = await validate_connection(
                host=user_input[CONF_HOST].strip(),
                port=user_input[CONF_PORT],
                username=user_input[CONF_USERNAME].strip(),
                password=user_input.get(CONF_PASSWORD) or entry.data[CONF_PASSWORD],
                verify_ssl=user_input.get(CONF_VERIFY_SSL, False),
            )
            if error:
                errors = {"base": error}
            else:
                data_updates = {
                    CONF_HOST: user_input[CONF_HOST].strip(),
                    CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                    CONF_PORT: user_input[CONF_PORT],
                    CONF_SITE: (user_input.get(CONF_SITE) or DEFAULT_SITE).strip(),
                    CONF_VERIFY_SSL: user_input.get(CONF_VERIFY_SSL, False),
                }
                new_password = (user_input.get(CONF_PASSWORD) or "").strip()
                if new_password:
                    data_updates[CONF_PASSWORD] = new_password
                return self.async_update_reload_and_abort(entry, data_updates=data_updates)
        d = user_input or {}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=d.get(CONF_HOST, entry.data.get(CONF_HOST, ""))): str,
                    vol.Required(
                        CONF_USERNAME, default=d.get(CONF_USERNAME, entry.data.get(CONF_USERNAME, ""))
                    ): str,
                    vol.Optional(CONF_PASSWORD): str,
                    vol.Optional(
                        CONF_PORT, default=d.get(CONF_PORT, entry.data.get(CONF_PORT, DEFAULT_PORT))
                    ): _PORT_SCHEMA,
                    vol.Optional(
                        CONF_SITE, default=d.get(CONF_SITE, entry.data.get(CONF_SITE, DEFAULT_SITE))
                    ): str,
                    vol.Optional(
                        CONF_VERIFY_SSL,
                        default=d.get(CONF_VERIFY_SSL, entry.data.get(CONF_VERIFY_SSL, False)),
                    ): bool,
                }
            ),
            errors=errors,
        )


class UniFiWakeOptionsFlow(OptionsFlowWithReload):
    """Let the display name be changed after setup.

    OptionsFlowWithReload reloads the entry when options change, so the
    button picks up the new name without a manual restart. (Safe here: the
    integration registers no config-entry update listeners.)
    """

    def __init__(self, config_entry) -> None:
        """Initialize the options flow."""
        self._entry = config_entry

    def _current_name(self) -> str:
        return (
            self._entry.options.get(CONF_CLIENT_NAME)
            or self._entry.data[CONF_CLIENT_NAME]
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            name = (user_input.get(CONF_CLIENT_NAME) or "").strip() or self._current_name()
            self.hass.config_entries.async_update_entry(
                self._entry, title=f"UniFi WOL {name}"
            )
            return self.async_create_entry(title="", data={CONF_CLIENT_NAME: name})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required(CONF_CLIENT_NAME, default=self._current_name()): str}
            ),
        )