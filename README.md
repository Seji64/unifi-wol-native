# UniFi Wake-on-LAN (native)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![UniFi Network ≥ 11.1](https://img.shields.io/badge/UniFi%20Network-%E2%89%A511.1-005BFF)](https://ui.com)
[![HA ≥ 2026.3](https://img.shields.io/badge/HA-%E2%89%A52026.3-18BCF2)](https://www.home-assistant.io)

![Icon](custom_components/unifi_wol_native/brand/icon.png)

**Wake-on-LAN für Clients in beliebigen VLANs** — das UniFi-Gateway verschickt das Magic Packet
selbst (internes v2-API-Endpoint, dasselbe wie der „Wake Up“-Button in der UniFi Network UI ≥ 11.1).
Kein SSH, keine Firewall-Regeln, keine Helper-Hardware.

## Warum

HA's eingebautes `wake_on_lan` sendet Layer-2-Broadcasts — die erreichen Clients in anderen VLANs
nicht. Diese Integration lässt das Gateway (UniFi OS, Network ≥ 11.1) das Packet direkt über sein
Client-VLAN-Interface senden. Der Client darf beliebige VLANs nutzen — das Gateway ist der einzige
ANSprechpunkt.

## Features

- **Button-Entity** pro Client — in der UI drückbar, in Automationen nutzbar, per Sprachbefehl
  (Service `button.press`).
- **Neu konfigurieren** (Verbindungsdaten + Passwort) und **Optionen** (Anzeigename) nachträglich.
- **Verbindungsprüfung** beim Setup und Neu konfigurieren — falsche Zugangsdaten oder ein falscher
  Host fallen sofort im Formular auf.
- **Port** und **SSL-Zertifikatprüfung** konfigurierbar (Default: 443, keine Prüfung — die Console
  nutzt ein Self-Signed-Zertifikat).
- Frischer Login pro Tastendruck (Console-Sessions leben nur ~2 h — kein veralteter Session-Zustand).
- Press-Ergebnis als Button-Attribut: `result: ok | failed` + Zeitstempel (`last_attempt`).

## Installation

1. **HACS/Marketplace**: dieses Repo als Custom-Repository hinzufügen (Kategorie „Integration“) und
   „UniFi Wake-on-LAN (native)“ installieren. Oder: Ordner `custom_components/unifi_wol_native` nach
   `<HA-Config>/custom_components/` kopieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → „UniFi Wake-on-LAN (native)“.

## Konfiguration

| Feld | Beschreibung | Default |
|---|---|---|
| Host | IP/Hostname der UniFi-OS-Console (ohne Port) | — |
| Benutzer / Passwort | Lokales Console-Konto (**ohne 2FA**) | — |
| Port | Console-Port | 443 |
| Site-ID | UniFi-Site | `default` |
| SSL-Zertifikat überprüfen | Console-Zertifikat prüfen (bei Self-Signed undicht) | aus |
| Anzeigename | Button-Name + Eintrags-Titel (nachträglich über „Optionen“ änderbar) | — |
| MAC-Adresse | MAC des **wired** Clients, der geweckt werden soll | — |

## Verwendung

- **UI**: Button-Entity drücken.
- **Automation / Sprache**:

```yaml
action: button.press
target:
  entity_id: button.eira
```

## Technik

Pro Tastendruck, frisch (3 Requests):

1. `POST https://<host>:<port>/api/auth/login` `{"username","password"}` → Cookies `TOKEN`, `JSESSIONID`
2. `GET https://<host>:<port>/api/users/self` → Response-Header `x-csrf-token`
3. `POST https://<host>:<port>/proxy/network/v2/api/site/<site>/wake-on-lan/<MAC>`
   (Cookies + `X-CSRF-Token`-Header, Body `{}`) → 200

Die Cookies werden **explizit als `Cookie`-Header** weitergereicht: Die Console vergibt sie für einen
IP-Host, und Standard-Cookie-Jars können sie verwerfen (→ 401 auf Schritt 2).

Das ist ein **internes, undokumentiertes** Endpoint (Stand UniFi Network 11.1.61, Dez 2026) — kann
mit Updates brechen.

## Fehlersuche

- **`result: failed`**: HA-Logs nach `unifi_wol_native` prüfen — exakter HTTP-Status +
  Body werden geloggt.
- **HTTP 403 beim Login**: falscher Benutzer/Passwort — oder das Konto ist gesperrt (wiederholtes
  Fehlschlagen sperrt Konten; entsperren oder neu anlegen).
- **HTTP 401 nach Login**: Session-/Cookie-Problem — bitte Issue mit der Log-Zeile öffnen.
- **Client bootet nicht trotz `ok`**: muss **wired** sein (WOL über WLAN funktioniert ohnehin fast
  nie); WOL-Support im BIOS/OS des Clients prüfen.

## Grenzen

- Nur **wired Clients** (UniFi-seitige Einschränkung des Features; WLAN-WoL funktioniert ohnehin
  fast nie).
- Lokales UniFi-OS-Konto **ohne 2FA** nötig.

## Tests

```bash
python3 -m unittest discover -s tests -v   # benötigt: aiohttp, openssl
```

## Lizenz

MIT

UniFi and Ubiquiti are trademarks of Ubiquiti Inc. This project is an
independent integration and is not affiliated with or endorsed by Ubiquiti.