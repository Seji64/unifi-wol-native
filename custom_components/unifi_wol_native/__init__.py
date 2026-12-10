"""UniFi native Wake-on-LAN — internes v2-API, vlanuebergreifend."""
from __future__ import annotations

import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_SITE,
    CONF_USERNAME,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["button"]
TIMEOUT = aiohttp.ClientTimeout(total=20)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up from a config entry."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = entry.data
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def wake_via_unifi(
    host: str, username: str, password: str, site: str, mac: str
) -> bool:
    """Frisch einloggen, CSRF-Token holen, Magic Packet ans Gateway schicken.

    Recipe (UniFi Network >= 11.1, internes v2-Endpoint):
    1. POST /api/auth/login -> Session-Cookies (TOKEN, JSESSIONID, ~2 h gueltig)
    2. GET /api/users/self -> Response-Header x-csrf-token
    3. POST /proxy/network/v2/api/site/<site>/wake-on-lan/<mac> (Cookies +
       X-CSRF-Token-Header, Body {})
    """
    connector = aiohttp.TCPConnector(ssl=False)  # Self-Signed-Zertifikat der Console
    async with aiohttp.ClientSession(connector=connector, timeout=TIMEOUT) as session:
        # 1) Login -> Session-Cookies
        async with session.post(
            f"https://{host}/api/auth/login",
            json={"username": username, "password": password},
        ) as resp:
            if resp.status >= 300:
                body = await resp.text()
                _LOGGER.error(
                    "UniFi-Login fehlgeschlagen: HTTP %s %s", resp.status, body[:200]
                )
                return False
            csrf = resp.headers.get("x-csrf-token")
        # 2) CSRF-Token aus Response-Header von /api/users/self
        async with session.get(f"https://{host}/api/users/self") as resp:
            csrf = resp.headers.get("x-csrf-token") or csrf
            if resp.status >= 300 or not csrf:
                _LOGGER.error(
                    "Kein x-csrf-token-Header erhalten (HTTP %s)", resp.status
                )
                return False
        # 3) Wake-Endpoint (Session-Cookies traegt die Session automatisch)
        async with session.post(
            f"https://{host}/proxy/network/v2/api/site/{site}/wake-on-lan/{mac}",
            json={},
            headers={"X-CSRF-Token": csrf},
        ) as resp:
            if resp.status == 200:
                return True
            body = await resp.text()
            _LOGGER.error("Wake fehlgeschlagen: HTTP %s %s", resp.status, body[:200])
            return False
