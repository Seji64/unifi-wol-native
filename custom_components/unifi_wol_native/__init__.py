"""UniFi native Wake-on-LAN — internes v2-API, vlanuebergreifend."""
from __future__ import annotations

import asyncio
import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SITE,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DEFAULT_PORT,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["button"]
TIMEOUT = aiohttp.ClientTimeout(total=20)
# Browser-UA: eliminiert UA-bedingte Ablehnung als Variable (die Console-UI
# sendet eine Browser-UA; unbekannte Clients koennen sonst differenzieren).
_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up from a config entry."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = entry.data
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def wake_via_unifi(
    host: str,
    username: str,
    password: str,
    site: str,
    mac: str,
    port: int = DEFAULT_PORT,
    verify_ssl: bool = False,
) -> bool:
    """Frisch einloggen, CSRF-Token holen, Magic Packet ans Gateway schicken.

    Recipe (UniFi Network >= 11.1, internes v2-Endpoint):
    1. POST /api/auth/login -> Session-Cookies (TOKEN, JSESSIONID, ~2 h gueltig)
    2. GET /api/users/self -> Response-Header x-csrf-token
    3. POST /proxy/network/v2/api/site/<site>/wake-on-lan/<mac> (Cookies +
       X-CSRF-Token-Header, Body {})

    Wichtig: Die Console vergibt Cookies fuer einen IP-Host. Cookie-Jars
    (http.cookies-Basis) lehnen Domain-Attribute fuer IP-Adressen unter
    Umstaenden ab — die Session waere dann unauthentifiziert (401 auf
    /api/users/self). Deshalb: DummyCookieJar + Set-Cookie-Werte des Logins
    explizit als Cookie-Header an alle Folgerequests.

    Netzwerkfehler (Console down, falscher Host, Timeout, TLS) werden
    abgefangen und als False gemeldet — der Caller (Button) darf nie ein
    Exception-Traceback sehen, sondern nur das Ergebnis.
    """
    base = f"https://{host}:{port}"
    # verify_ssl=False (Default): Self-Signed-Zertifikat der Console, keine Pruefung.
    connector = aiohttp.TCPConnector(ssl=verify_ssl)
    headers = {"User-Agent": _UA, "Accept": "application/json"}
    try:
        async with aiohttp.ClientSession(
            connector=connector,
            timeout=TIMEOUT,
            cookie_jar=aiohttp.DummyCookieJar(),
            headers=headers,
        ) as session:
            # 1) Login -> Session-Cookies
            async with session.post(
                f"{base}/api/auth/login",
                json={"username": username, "password": password},
            ) as resp:
                if resp.status >= 300:
                    body = await resp.text()
                    _LOGGER.error(
                        "UniFi-Login fehlgeschlagen: HTTP %s %s",
                        resp.status,
                        body[:200],
                    )
                    return False
                cookie_header = _cookie_header(resp)
                if not cookie_header:
                    _LOGGER.error(
                        "Login HTTP %s, aber keine Set-Cookie-Headers", resp.status
                    )
                    return False
                csrf = resp.headers.get("x-csrf-token")

            # 2) CSRF-Token aus Response-Header von /api/users/self
            auth_headers = {"Cookie": cookie_header}
            async with session.get(
                f"{base}/api/users/self", headers=auth_headers
            ) as resp:
                csrf = resp.headers.get("x-csrf-token") or csrf
                if resp.status >= 300 or not csrf:
                    body = await resp.text()
                    _LOGGER.error(
                        "Kein x-csrf-token-Header erhalten (HTTP %s) %s",
                        resp.status,
                        body[:200],
                    )
                    return False

            # 3) Wake-Endpoint (Session traegt der explizite Cookie-Header)
            auth_headers["X-CSRF-Token"] = csrf
            async with session.post(
                f"{base}/proxy/network/v2/api/site/{site}/wake-on-lan/{mac}",
                json={},
                headers=auth_headers,
            ) as resp:
                if resp.status == 200:
                    return True
                body = await resp.text()
                _LOGGER.error(
                    "Wake fehlgeschlagen: HTTP %s %s", resp.status, body[:200]
                )
                return False
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
        # ClientConnectorError (Host down/refused), ClientSSLError/TLS, Timeout.
        _LOGGER.error("UniFi-Console nicht erreichbar (%s:%s): %s", host, port, err)
        return False


def _cookie_header(resp) -> str:
    """'name=value; name2=value2' aus allen Set-Cookie-Headern einer Response."""
    pairs = []
    for raw in resp.headers.getall("Set-Cookie", []):
        pair = raw.split(";", 1)[0].strip()
        if "=" in pair:
            pairs.append(pair)
    return "; ".join(pairs)