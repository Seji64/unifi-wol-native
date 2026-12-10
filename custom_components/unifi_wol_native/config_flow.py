from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_CLIENT_MAC,
    CONF_CLIENT_NAME,
    CONF_HOST,
    CONF_PASSWORD,
    CONF_SITE,
    CONF_USERNAME,
    DOMAIN,
)


class UniFiWakeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for UniFi Wake-on-LAN (native)."""

    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        """Handle the initial step."""
        if user_input is not None:
            mac = user_input[CONF_CLIENT_MAC].strip().lower()
            await self.async_set_unique_id(mac)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"UniFi WOL {user_input[CONF_CLIENT_NAME].strip()}",
                data={
                    CONF_HOST: user_input[CONF_HOST].strip(),
                    CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                    CONF_PASSWORD: user_input[CONF_PASSWORD],
                    CONF_SITE: user_input.get(CONF_SITE, "default").strip() or "default",
                    CONF_CLIENT_NAME: user_input[CONF_CLIENT_NAME].strip(),
                    CONF_CLIENT_MAC: mac,
                },
            )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default="10.195.0.254"): str,
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Optional(CONF_SITE, default="default"): str,
                    vol.Required(CONF_CLIENT_NAME, default="Eira"): str,
                    vol.Required(CONF_CLIENT_MAC, default="9c:6b:00:8b:cb:cd"): str,
                }
            ),
        )
