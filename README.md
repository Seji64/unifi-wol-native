# UniFi Wake-on-LAN (native)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![UniFi Network ≥ 11.1](https://img.shields.io/badge/UniFi%20Network-%E2%89%A511.1-005BFF)](https://ui.com)
[![HA ≥ 2026.3](https://img.shields.io/badge/HA-%E2%89%A52026.3-18BCF2)](https://www.home-assistant.io)

![Icon](custom_components/unifi_wol_native/brand/icon.png)

Wake-on-LAN für Clients in beliebigen VLANs: Das Magic Packet sendet das UniFi-Gateway selbst,
über dasselbe interne v2-Endpoint wie der „Wake Up“-Button in der UniFi Network UI (ab 11.1).
Kein SSH, keine Firewall-Regeln, keine Helper-Hardware.

## Warum

Das eingebaute `wake_on_lan` von HA sendet Layer-2-Broadcasts. Die erreichen Clients in anderen
VLANs nicht. Diese Integration lässt das Gateway (UniFi OS, Network ≥ 11.1) das Packet stattdessen
direkt über das Client-VLAN-Interface schicken. Der Client darf in jedem VLAN hängen. Ansprechpunkt
ist allein das Gateway.

## Features

- Pro Client eine Button-Entity: in der UI drückbar, in Automationen nutzbar, per Sprachbefehl
  über `button.press`.
- Verbindungsdaten samt Passwort lassen sich nachträglich neu konfigurieren, der Anzeigename über
  die Optionen.
- Setup und Neu-Konfiguration prüfen die Verbindung sofort. Falsche Zugangsdaten oder ein falscher
  Host fallen im Formular auf, nicht erst beim ersten Tastendruck.
- Port und SSL-Zertifikatprüfung sind konfigurierbar. Default: 443, ohne Prüfung, weil die Console
  ein Self-Signed-Zertifikat hat.
- Jeder Tastendruck loggt sich frisch ein, denn Console-Sessions leben nur rund zwei Stunden.
  Veraltete Session-Zustände gibt es damit nicht.
- Das Ergebnis steht als Button-Attribut bereit: `result: ok | failed` plus Zeitstempel
  (`last_attempt`).

## Installation

1. Über HACS/Marketplace: dieses Repo als Custom-Repository (Kategorie „Integration“) hinzufügen und
   „UniFi Wake-on-LAN (native)“ installieren. Alternativ den Ordner
   `custom_components/unifi_wol_native` nach `<HA-Config>/custom_components/` kopieren.
2. Home Assistant neu starten.
3. In HA zu Einstellungen → Geräte & Dienste → Integration hinzufügen und
   „UniFi Wake-on-LAN (native)“ auswählen.

## Konfiguration

| Feld | Beschreibung | Default |
|---|---|---|
| Host | IP oder Hostname der UniFi-OS-Console, ohne Port | — |
| Benutzer / Passwort | Lokales Console-Konto, ohne 2FA | — |
| Port | Console-Port | 443 |
| Site-ID | UniFi-Site | `default` |
| SSL-Zertifikat überprüfen | Console-Zertifikat prüfen (bei Self-Signed problematisch) | aus |
| Anzeigename | Button-Name und Eintrags-Titel, später über „Optionen“ änderbar | — |
| MAC-Adresse | MAC des wired Clients, der geweckt werden soll | — |

## Verwendung

In der UI einfach die Button-Entity drücken. Für Automationen oder Sprachbefehle:

```yaml
action: button.press
target:
  entity_id: button.eira
```

## Technik

Pro Tastendruck laufen drei Requests, jeweils frisch:

1. `POST https://<host>:<port>/api/auth/login` mit `{"username","password"}` → Cookies `TOKEN`, `JSESSIONID`
2. `GET https://<host>:<port>/api/users/self` → Response-Header `x-csrf-token`
3. `POST https://<host>:<port>/proxy/network/v2/api/site/<site>/wake-on-lan/<MAC>` mit Cookies und
   `X-CSRF-Token`-Header, Body `{}` → 200

Die Cookies gehen dabei explizit als `Cookie`-Header weiter. Die Console vergibt sie für einen
IP-Host, und Standard-Cookie-Jars können sie unter Umständen verwerfen. Dann kommt Schritt 2 mit
einem 401 zurück.

Es ist ein internes, undokumentiertes Endpoint (Stand UniFi Network 11.1.61, Dezember 2026). Ein
Update kann es brechen.

## Fehlersuche

- `result: failed`: In den HA-Logs nach `unifi_wol_native` schauen. Der genaue HTTP-Status samt
  Body wird geloggt.
- HTTP 403 beim Login: falscher Benutzer oder Passwort, oder das Konto ist gesperrt. Mehrfaches
  Fehlschlagen sperrt Konten; erst entsperren oder neu anlegen.
- HTTP 401 nach dem Login: Session- oder Cookie-Problem. Bitte ein Issue mit der Log-Zeile öffnen.
- Client bootet trotz `ok` nicht: er muss wired sein, WOL über WLAN klappt ohnehin fast nie.
  Außerdem lohnt ein Blick auf den WOL-Support in BIOS und OS des Clients.

## Grenzen

- Es gehen nur wired Clients. Das liegt an UniFi selbst; WLAN-WoL funktioniert ohnehin fast nie.
- Nötig ist ein lokales UniFi-OS-Konto ohne 2FA.

## Tests

```bash
python3 -m unittest discover -s tests -v   # benötigt: aiohttp, openssl
```

## Lizenz

MIT

UniFi and Ubiquiti are trademarks of Ubiquiti Inc. This project is an
independent integration and is not affiliated with or endorsed by Ubiquiti.