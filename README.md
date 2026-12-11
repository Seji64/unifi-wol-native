# UniFi Wake-on-LAN (native)

[![Validate](https://github.com/Seji64/unifi-wol-native/actions/workflows/validate.yml/badge.svg)](https://github.com/Seji64/unifi-wol-native/actions/workflows/validate.yml)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![UniFi Network ≥ 11.1](https://img.shields.io/badge/UniFi%20Network-%E2%89%A511.1-005BFF)](https://ui.com)
[![HA ≥ 2026.3](https://img.shields.io/badge/HA-%E2%89%A52026.3-18BCF2)](https://www.home-assistant.io)

Wake-on-LAN for clients in any VLAN. The UniFi gateway sends the magic packet itself, through the
same internal v2 endpoint the "Wake Up" button in the UniFi Network UI (11.1 and later) uses.
No SSH, no firewall rules, no helper hardware.

## Why

HA's built-in `wake_on_lan` sends Layer-2 broadcasts. Those never reach clients in other VLANs.
This integration lets the gateway (UniFi OS, Network 11.1+) send the packet directly out of the
client's own VLAN interface instead. The client can sit in any VLAN. The gateway is the only
contact point.

## Features

- One button entity per client: pressable in the UI, usable in automations, triggerable by voice
  via `button.press`.
- Connection details and password can be reconfigured later, the display name through options.
- Setup and reconfiguration check the connection right away. Wrong credentials or a wrong host show
  up in the form, not on the first button press.
- Port and SSL certificate verification are configurable. Default: 443, no verification, because
  the console uses a self-signed certificate.
- Every press logs in fresh, since console sessions only live about two hours. No stale session
  state can pile up.
- The result is available as a button attribute: `result: ok | failed` plus timestamp
  (`last_attempt`).

## Installation

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Seji64&repository=unifi-wol-native&category=integration)

1. Via HACS/Marketplace: add this repo as a custom repository (category "Integration") and install
   "UniFi Wake-on-LAN (native)". Or copy the `custom_components/unifi_wol_native` folder into
   `<HA-Config>/custom_components/`.
2. Restart Home Assistant.
3. In HA go to Settings → Devices & Services → Add Integration and pick
   "UniFi Wake-on-LAN (native)".

## Configuration

| Field | Description | Default |
|---|---|---|
| Host | IP or hostname of the UniFi OS console, without port | — |
| Username / password | Local console account, without 2FA | — |
| Port | Console port | 443 |
| Site ID | UniFi site | `default` |
| Verify SSL certificate | Check the console certificate (problematic with self-signed) | off |
| Display name | Button name and entry title, changeable later via "Options" | — |
| MAC address | MAC of the wired client to wake | — |

## Usage

Press the button entity in the UI. For automations or voice commands:

```yaml
action: button.press
target:
  entity_id: button.my_wol_pc
```

## How it works

Each press runs three requests, all fresh:

1. `POST https://<host>:<port>/api/auth/login` with `{"username","password"}` → cookies `TOKEN`, `JSESSIONID`
2. `GET https://<host>:<port>/api/users/self` → response header `x-csrf-token`
3. `POST https://<host>:<port>/proxy/network/v2/api/site/<site>/wake-on-lan/<MAC>` with the cookies
   and `X-CSRF-Token` header, body `{}` → 200

The cookies are passed explicitly as a `Cookie` header. The console issues them for an IP host, and
standard cookie jars may drop them. Then step 2 comes back with a 401.

This is an internal, undocumented endpoint (as of UniFi Network 11.1.61, December 2026). An update
can break it.

## Troubleshooting

- `result: failed`: check the HA logs for `unifi_wol_native`. The exact HTTP status and body get
  logged.
- HTTP 403 on login: wrong username or password, or the account is locked. Repeated failures lock
  accounts; unlock or create a new one first.
- HTTP 401 after login: session or cookie problem. Please open an issue with the log line.
- Client does not boot despite `ok`: it must be wired, WOL over Wi-Fi almost never works anyway.
  Also worth checking WOL support in the client's BIOS and OS.

## Limits

- Only wired clients work. That is a UniFi-side limitation; Wi-Fi WoL almost never works anyway.
- A local UniFi OS account without 2FA is required.

## Tests

```bash
python3 -m unittest discover -s tests -v   # requires: aiohttp, openssl
```

## License

MIT

UniFi and Ubiquiti are trademarks of Ubiquiti Inc. This project is an
independent integration and is not affiliated with or endorsed by Ubiquiti.
