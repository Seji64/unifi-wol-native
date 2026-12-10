"""Regression tests for wake_via_unifi (cookie handling + error paths).

Run from the repo root:  python3 -m unittest discover -s tests -v
Needs only: aiohttp (+ openssl for the test cert). Home Assistant itself is
stubbed, so the component imports outside HA.

The central test guards the v0.1.0 bug: the UniFi console issues cookies for
an IP host; aiohttp's default cookie jar drops them, so /api/users/self came
back 401. The fix (explicit Cookie header from the login's Set-Cookie values)
is what test_success_sends_explicit_cookie_and_csrf asserts.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


def _stub_module(name, **attrs):
    mod = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules.setdefault(name, mod)
    return mod


class _ConfigFlowBase:
    def __init_subclass__(cls, domain=None, **kwargs):
        super().__init_subclass__(**kwargs)


# --- Home-Assistant-Stubs: Komponente ausserhalb von HA importierbar machen ---
_stub_module("homeassistant")
_stub_module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
_stub_module(
    "homeassistant.config_entries",
    ConfigEntry=object,
    ConfigFlow=_ConfigFlowBase,
    OptionsFlow=object,
    OptionsFlowWithReload=object,
    SOURCE_RECONFIGURE="reconfigure",
    SOURCE_REAUTH="reauth",
)
_stub_module("homeassistant.data_entry_flow", FlowResult=object)
_stub_module("homeassistant.components")
_stub_module("homeassistant.components.button", ButtonEntity=object)
_stub_module("homeassistant.helpers")
_stub_module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
_dt = _stub_module("homeassistant.util.dt", now=lambda: "2026-01-01T00:00:00+00:00")
_util = _stub_module("homeassistant.util")
_util.dt = _dt  # `from homeassistant.util import dt` braucht das Attribut

from custom_components.unifi_wol_native import _cookie_header, wake_via_unifi  # noqa: E402


class ModuleImportTest(unittest.TestCase):
    """Import-Smoke-Test fuer alle drei Module (faengt ImportError/AttributeError).

    voluptuous wird gestubbt: nur das modulinvariante _PORT_SCHEMA laeuft beim
    Import; die Form-Schemas werden erst in Funktionen gebaut.
    """

    def test_config_flow_and_button_import(self):
        import types as _t

        if "voluptuous" not in sys.modules:
            vol_stub = _t.ModuleType("voluptuous")

            class _Any:
                def __init__(self, *args, **kwargs):
                    pass

                def __call__(self, *args, **kwargs):
                    return self

            for name in ("All", "Coerce", "Range", "Required", "Optional", "Schema"):
                setattr(vol_stub, name, _Any)
            sys.modules["voluptuous"] = vol_stub

        import custom_components.unifi_wol_native.button  # noqa: F401
        import custom_components.unifi_wol_native.config_flow  # noqa: F401

try:
    import ssl as ssl_mod

    from aiohttp import web
    from multidict import CIMultiDict

    HAS_DEPS = True
except ImportError:  # pragma: no cover
    HAS_DEPS = False


@unittest.skipUnless(HAS_DEPS and shutil.which("openssl"), "aiohttp/openssl fehlen")
class WakeViaUnifiTest(unittest.IsolatedAsyncioTestCase):
    """wake_via_unifi gegen einen echten (TLS-)Testserver — kein Mock."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        key = Path(cls._tmp.name) / "key.pem"
        cert = Path(cls._tmp.name) / "cert.pem"
        subprocess.run(
            [
                "openssl", "req", "-x509", "-newkey", "rsa:2048",
                "-keyout", str(key), "-out", str(cert),
                "-days", "1", "-nodes", "-subj", "/CN=localhost",
            ],
            check=True,
            capture_output=True,
        )
        cls.key, cls.cert = str(key), str(cert)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    async def _start(self, *, login_status=200, login_cookies=("TOKEN=***; Path=/",),
                     self_csrf="csrf123", wake_status=200):
        """Startet einen Mini-Console-Server; liefert (port, gesehen)."""
        seen: list = []

        async def handle_login(request):
            seen.append(("login", dict(request.headers)))
            resp = web.Response(
                status=login_status,
                text="{}" if login_status == 200 else "invalid credentials",
            )
            for cookie in login_cookies:
                resp.headers.add("Set-Cookie", cookie)
            return resp

        async def handle_self(request):
            seen.append(("self", dict(request.headers)))
            resp = web.Response(status=200, text="{}")
            if self_csrf:
                resp.headers["x-csrf-token"] = self_csrf
            return resp

        async def handle_wake(request):
            seen.append(("wake", dict(request.headers), await request.text()))
            return web.Response(status=wake_status, text="{}")

        app = web.Application()
        app.router.add_post("/api/auth/login", handle_login)
        app.router.add_get("/api/users/self", handle_self)
        app.router.add_post(
            "/proxy/network/v2/api/site/default/wake-on-lan/{mac}", handle_wake
        )

        runner = web.AppRunner(app)
        await runner.setup()
        ctx = ssl_mod.SSLContext(ssl_mod.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.cert, self.key)
        site = web.TCPSite(runner, "127.0.0.1", 0, ssl_context=ctx)
        await site.start()
        port = runner.addresses[0][1]
        self.addAsyncCleanup(runner.cleanup)
        return port, seen

    async def _wake(self, port):
        return await wake_via_unifi(
            "127.0.0.1", "agent", "geheim", "default", "aa:bb:cc:dd:ee:ff",
            port=port, verify_ssl=False,
        )

    async def test_success_sends_explicit_cookie_and_csrf(self):
        """Der Fix: Cookies des Logins landen als Cookie-Header bei self+wake."""
        port, seen = await self._start()
        ok = await self._wake(port)
        self.assertTrue(ok)
        self.assertEqual([step[0] for step in seen], ["login", "self", "wake"])
        self.assertIn("TOKEN=***", seen[1][1].get("Cookie", ""))
        self.assertIn("TOKEN=***", seen[2][1].get("Cookie", ""))
        self.assertEqual(seen[2][1].get("X-CSRF-Token"), "csrf123")
        self.assertEqual(seen[2][2], "{}")

    async def test_login_failure_short_circuits(self):
        """403 beim Login (falsches Passwort) -> False, keine Folgerequests."""
        port, seen = await self._start(login_status=403, login_cookies=())
        ok = await self._wake(port)
        self.assertFalse(ok)
        self.assertEqual([step[0] for step in seen], ["login"])

    async def test_missing_csrf_fails(self):
        """Kein x-csrf-token-Header auf /api/users/self -> False."""
        port, seen = await self._start(self_csrf=None)
        ok = await self._wake(port)
        self.assertFalse(ok)
        self.assertEqual([step[0] for step in seen], ["login", "self"])

    async def test_unreachable_console_returns_false(self):
        """Netzwerkfehler (Console down / falscher Host) -> False, kein Crash.

        Regression for the un-wrapped aiohttp calls: without the try/except in
        wake_via_unifi a refused connection propagated into async_press, left
        the button's `ergebnis` attribute stale, and dumped a traceback.
        """
        ok = await wake_via_unifi(
            "127.0.0.1", "agent", "geheim", "default", "aa:bb:cc:dd:ee:ff",
            port=1, verify_ssl=False,
        )
        self.assertFalse(ok)

    async def test_cookie_header_parser(self):
        """Mehrere Set-Cookie-Header -> 'name=value; name2=value2'."""

        class FakeResp:
            headers = CIMultiDict()

        resp = FakeResp()
        for cookie in ("TOKEN=***; Path=/; HttpOnly", "JSESSIONID=xyz; Path=/"):
            resp.headers.add("Set-Cookie", cookie)
        self.assertEqual(_cookie_header(resp), "TOKEN=***; JSESSIONID=xyz")


if __name__ == "__main__":
    unittest.main()