# UniFi Wake-on-LAN (native)

Minimale Home-Assistant-Custom-Integration: Wake-on-LAN für Clients in **beliebigen VLANs**,
indem das UniFi-Gateway das Magic Packet selbst verschickt (internes v2-API-Endpoint,
dasselbe wie der „Wake Up"-Button in der UniFi Network UI ≥ 11.1).

## Warum

HA's eingebautes `wake_on_lan` sendet Layer-2-Broadcasts — die erreichen Clients in anderen
VLANs nicht. Dieses Integrations-Backend lässt das Gateway (UniFi OS, Network ≥ 11.1) das
Packet direkt über sein Client-VLAN-Interface senden. Kein SSH, keine Firewall-Regeln,
kein Helper-Hardware.

## Setup

1. Via HACS installieren (Custom Repository: diese Repo-URL, Kategorie „Integration")
   **oder** Ordner `custom_components/unifi_wol_native` nach `<HA-config>/custom_components/`
   kopieren und HA neu starten.
2. Settings → Devices & Services → Integration hinzufügen → „UniFi Wake-on-LAN (native)":
   - **Host**: IP/Hostname der UniFi-OS-Console (z. B. `10.195.0.254`)
   - **Benutzer/Passwort**: lokales UniFi-OS-Konto (ohne 2FA)
   - **Site-ID**: üblich `default`
   - **Anzeigename/MAC**: Name + MAC des zu weckenden Clients
3. HA neu starten nach Installation (custom components werden nur beim Start geladen).

## Technik (dokumentiert, damit eine Reparatur bei UniFi-Updates möglich bleibt)

Pro Tastendruck, frisch (Session-Cookies der Console leben nur ~2 h):

1. `POST https://<host>/api/auth/login` `{"username","password"}` → Cookies `TOKEN`, `JSESSIONID`
2. `GET https://<host>/api/users/self` → Response-Header `x-csrf-token`
3. `POST https://<host>/proxy/network/v2/api/site/<site>/wake-on-lan/<MAC>`
   (Cookies + `X-CSRF-Token`-Header, Body `{}`) → 200

Das ist ein **internes, undokumentiertes** Endpoint (Stand UniFi Network 11.1.61, Dez 2026) —
kann mit Updates brechen. Bei Fehlern: HA-Logs nach `unifi_wol_native` prüfen; Button-Attribut
`ergebnis` zeigt `ok`/`fehlgeschlagen`.

## Grenzen

- Nur **wired** Clients (UniFi-seitige Einschränkung des Features; WLAN-WoL funktioniert ohnehin fast nie).
- Lokales UniFi-OS-Konto ohne 2FA nötig; fehlversuche sperren Konten („SSO Account locked") —
  nach Sperre nicht erneut probieren, sondern entsperren/neu anlegen.
