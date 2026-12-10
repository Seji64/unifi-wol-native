"""UniFi native Wake-on-LAN — internal v2 API, VLAN-crossing."""
from __future__ import annotations

import asyncio
import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DEFAULT_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["button"]
TIMEOUT = aiohttp.ClientTimeout(total=20)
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


class _LoginError(Exception):
    """Login/CSRF failure; key is a config-flow error key."""

    def __init__(self, key: str, detail: str) -> None:
        super().__init__(detail)
        self.key = key
        self.detail = detail


async def _login_and_csrf(session, base, username, password):
    """Log in and fetch the CSRF token (steps 1+2 of the wake recipe).

    Returns (cookie_header, csrf_token). Raises _LoginError with key
    "invalid_auth" (console rejected the credentials) or "cannot_connect"
    (network, TLS, unexpected HTTP, missing token).
    """
    try:
        async with session.post(
            f"{base}/api/auth/login",
            json={"username": username, "password": password},
        ) as resp:
            if resp.status in (401, 403):
                raise _LoginError(
                    "invalid_auth", f"HTTP {resp.status} {(await resp.text())[:200]}"
                )
            if resp.status >= 300:
                raise _LoginError(
                    "cannot_connect", f"HTTP {resp.status} {(await resp.text())[:200]}"
                )
            cookie_header = _cookie_header(resp)
            if not cookie_header:
                raise _LoginError(
                    "cannot_connect", f"HTTP {resp.status}, no Set-Cookie headers"
                )
            csrf = resp.headers.get("x-csrf-token")

        async with session.get(
            f"{base}/api/users/self", headers={"Cookie": cookie_header}
        ) as resp:
            csrf = resp.headers.get("x-csrf-token") or csrf
            if resp.status >= 300 or not csrf:
                raise _LoginError(
                    "cannot_connect",
                    f"no x-csrf-token (HTTP {resp.status}) {(await resp.text())[:200]}",
                )
        return cookie_header, csrf
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
        raise _LoginError("cannot_connect", str(err)) from err


async def validate_connection(
    host: str,
    port: int,
    username: str,
    password: str,
    verify_ssl: bool = False,
) -> str | None:
    """Check credentials against the console before setup or reconfigure.

    Returns None on success, otherwise a config-flow error key
    ("invalid_auth" or "cannot_connect").
    """
    async with aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(ssl=verify_ssl),
        timeout=TIMEOUT,
        cookie_jar=aiohttp.DummyCookieJar(),
        headers={"User-Agent": _UA, "Accept": "application/json"},
    ) as session:
        base = f"https://{host}:{port}"
        try:
            await _login_and_csrf(session, base, username, password)
        except _LoginError as err:
            _LOGGER.error("Connection check failed (%s:%s): %s", host, port, err.detail)
            return err.key
    return None


async def wake_via_unifi(
    host: str,
    username: str,
    password: str,
    site: str,
    mac: str,
    port: int = DEFAULT_PORT,
    verify_ssl: bool = False,
) -> bool:
    """Log in fresh, fetch a CSRF token, send the magic packet via the gateway.

    Recipe (UniFi Network >= 11.1, internal v2 endpoint):
    1. POST /api/auth/login -> session cookies (~2 h validity)
    2. GET /api/users/self -> x-csrf-token response header
    3. POST /proxy/network/v2/api/site/<site>/wake-on-lan/<mac> (cookies +
       X-CSRF-Token header, body {})

    The console issues cookies for an IP host, and http.cookies-based cookie
    jars may drop domain attributes for IP addresses — the session would then
    be unauthenticated (401 on /api/users/self). Therefore: DummyCookieJar +
    the login's Set-Cookie values forwarded explicitly as a Cookie header on
    all follow-up requests. The browser user agent mirrors the console UI
    (unknown clients may be handled differently).

    Network failures (console down, wrong host, timeout, TLS) are caught and
    reported as False — callers (the button) never see a traceback.
    """
    base = f"https://{host}:{port}"
    try:
        async with aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=verify_ssl),
            timeout=TIMEOUT,
            cookie_jar=aiohttp.DummyCookieJar(),
            headers={"User-Agent": _UA, "Accept": "application/json"},
        ) as session:
            cookie_header, csrf = await _login_and_csrf(
                session, base, username, password
            )
            auth_headers = {"Cookie": cookie_header, "X-CSRF-Token": csrf}
            async with session.post(
                f"{base}/proxy/network/v2/api/site/{site}/wake-on-lan/{mac}",
                json={},
                headers=auth_headers,
            ) as resp:
                if resp.status == 200:
                    return True
                body = await resp.text()
                _LOGGER.error("Wake failed: HTTP %s %s", resp.status, body[:200])
                return False
    except _LoginError as err:
        if err.key == "invalid_auth":
            _LOGGER.error("UniFi login rejected (%s:%s): %s", host, port, err.detail)
        else:
            _LOGGER.error(
                "UniFi console unreachable (%s:%s): %s", host, port, err.detail
            )
        return False
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
        _LOGGER.error("UniFi console unreachable (%s:%s): %s", host, port, err)
        return False


def _cookie_header(resp) -> str:
    """'name=value; name2=value2' from all Set-Cookie headers of a response."""
    pairs = []
    for raw in resp.headers.getall("Set-Cookie", []):
        pair = raw.split(";", 1)[0].strip()
        if "=" in pair:
            pairs.append(pair)
    return "; ".join(pairs)