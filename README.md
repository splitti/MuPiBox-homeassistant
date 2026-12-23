# MuPiBox for Home Assistant

<p align="center">
  <img src="https://raw.githubusercontent.com/splitti/MuPiBox-NG/767011be1fa93cc726ec422ec48395ee757c90a7/webui/static/admin/assets/mupi-loading-wordmark.png" alt="MuPiBox logo" width="620">
</p>

[![Integration release](https://img.shields.io/github/v/release/splitti/MuPiBox-homeassistant?style=flat-square&label=integration%20release&color=brightgreen)](https://github.com/splitti/MuPiBox-homeassistant/releases)
[![GitHub Issues](https://img.shields.io/github/issues/splitti/MuPiBox-homeassistant?style=flat-square&label=Issues&color=d77982)](https://github.com/splitti/MuPiBox-homeassistant/issues)
[![License](https://img.shields.io/github/license/splitti/MuPiBox-homeassistant?style=flat-square&color=blue)](LICENSE)

[![Discord](https://img.shields.io/discord/879874342203306005?logo=discord&style=flat-square)](https://discord.gg/4EjCgpCbbe)
[![Website](https://img.shields.io/badge/Website-mupibox.de-4285F4?logo=googlechrome&logoColor=white&style=flat-square)](https://mupibox.de)
[![Documentation](https://img.shields.io/badge/Docs-Documentation-0A7EA4?logo=readthedocs&logoColor=white&style=flat-square)](https://docs.mupibox.de/ng/en/)
[![YouTube](https://img.shields.io/badge/YouTube-MuPiBox-FF0000?logo=youtube&logoColor=white&style=flat-square)](https://www.youtube.com/channel/UCiqTXPBQLYgTB4uPBKzLENA)
[![Facebook](https://img.shields.io/badge/Facebook-MuPiBox-0866FF?logo=facebook&logoColor=white&style=flat-square)](https://www.facebook.com/mupibox)
[![Community Map](https://img.shields.io/badge/Community-Map-2E7D32?logo=openstreetmap&logoColor=white&style=flat-square)](https://mupibox.de/community-map/)
[![Donate](https://img.shields.io/badge/PayPal-Donate-003087?logo=paypal&logoColor=white&style=flat-square)](https://paypal.me/DonateMuPiBox)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-FFDD00?logo=buymeacoffee&logoColor=black&style=flat-square)](https://buymeacoffee.com/mupibox)
[![Bitcoin](https://img.shields.io/badge/Bitcoin-Donate-F7931A?logo=bitcoin&logoColor=white&style=flat-square)](https://mupibox.de/spenden/#bitcoin-spende)

Official HACS custom integration for **MuPiBox Classic and MuPiBox NG**.

**Maintainer:** Olaf Splitt ([@splitti](https://github.com/splitti))  
**Website:** https://mupibox.de  
**Project documentation:** https://docs.mupibox.de  
**Integration version in `manifest.json`:** **0.5.9**
**Repository:** https://github.com/splitti/MuPiBox-homeassistant

The integration has its **own version numbers**, independently of the MuPiBox Classic and NG firmware versions. The installed HACS version is determined by the latest published release; the version above is the version currently declared in the main branch.

> **Official HACS catalog:** [The addition was approved and merged on 19 October 2026](https://github.com/hacs/default/pull/11101). Adding a custom repository is no longer necessary once your HACS catalog has refreshed.

## Compatibility: Classic and NG

Both generations use the same secure Home Assistant integration, provided the installed firmware implements the **MuPiBox HTTPS Home Assistant API v1** contract. A firmware's branding or the presence of older HTTP endpoints alone is **not** proof of API v1 compatibility.

- **MuPiBox NG:** supports secure API v1 onboarding and the features described below, subject to firmware capabilities.
- **MuPiBox Classic:** is recognized separately (generation `classic`). A Classic firmware implementing the shared API v1 contract can be paired and controlled in the same way. Available entities follow the capabilities and data provided by that box.
- **Existing legacy NG entries:** continue to work without automatic migration. New installations **cannot** be configured with legacy HTTP/admin-password onboarding.
- Device names and generations are displayed during discovery (for example, **MuPiBox Classic – Kinderzimmer** and **MuPiBox NG – Wohnzimmer**) so multiple boxes can be distinguished.
- One Home Assistant device and one provider-neutral media player are created per paired MuPiBox; no extra Spotify speaker is created.

The [versioned Classic/NG API contract](docs/classic-api-contract.md) defines requirements for firmware developers; it does not guarantee that every Classic build has all endpoints.

## Install from HACS

1. Open **HACS** in Home Assistant and search for **MuPiBox**.
2. Select the integration and choose **Download**.
3. Restart Home Assistant.
4. Ensure **Smart Home / automatic discovery** is enabled on the MuPiBox. Open **Settings → Devices & services** in Home Assistant and select the discovered box. Alternatively, choose **Add integration → MuPiBox** and enter its hostname/IP and **HTTPS port 8443**.
5. On the MuPiBox, open **Admin → Smart Home → Home Assistant sicher koppeln** (equivalent label on Classic). Enable local pairing approval.
6. Compare the **64-character SHA-256 SPKI fingerprint** displayed in the box's Admin interface with the fingerprint requested by Home Assistant. Copy/paste or enter it only after confirming it matches. This checks the box's TLS identity independently from mDNS.
7. Choose any additional permissions (`notify` for display messages/TTS, `power` for reboot, shutdown and the optional power-off timer, and `parental_control` for app-time changes on supported firmware), approve pairing locally and enter the **six-digit code shown on the box** in Home Assistant. The code is valid for up to five minutes.

**No MuPiBox Admin password is required for a new secure API v1 pairing.** HACS only installs/updates the integration; secure pairing takes place through Home Assistant.

If the integration does not appear immediately in HACS, refresh HACS's catalog and try again. Older instructions describing HACS **Custom repositories** are only a fallback, not the normal installation path.

## Features in secure API v1

| Feature | Availability |
| --- | --- |
| Play, pause, stop, next/previous, seek, volume; currently playing title and provider | Included with `read` / `control`, if the box exposes playback |
| Browse and play saved favorites via media browser | Requires the firmware capability `favorites` (NG alpha.92), existing `read` / `control` scopes |
| Battery percentage, charging, MuPiHAT current/voltage/temperature | When supported and reported by the box; absent hardware is not shown as zero |
| Wi-Fi connectivity/signal, network status, CPU/RAM/storage, CPU temperature | Diagnostics where the box reports values |
| Operating state (playing, in use, idle, display off, standby), software version | Where firmware supplies these fields |
| Select the audio output (local/Bluetooth/other targets) | Based on currently available/selectable outputs supplied by the box |
| View a display screenshot as a camera entity | `read` permission; requires the screenshot endpoint |
| Check update availability | Diagnostic binary sensor via secure `/update` endpoint |
| Display a message or make a TTS announcement | Additional **`notify`** permission |
| Reboot or shut down the box | Additional **`power`** permission |
| Shutdown timer (formerly “Sleep timer”; 0–720 minutes; `0` cancels; switches the box off) and “Power off at” sensor | Only when firmware advertises `sleep_timer`. Setting requires `power`; reading the end timestamp requires `read` |
| App playtime: used and remaining seconds, configured limit and bonus minutes, active/exhausted status | Requires `parental_app_time`; read-only scope is sufficient |
| Add 15/30 minutes or reset today’s app playtime | Requires `parental_app_time` and explicit `parental_control` permission |
| Active user profile | Requires `users` (Classic; only while profiles are enabled) |
| Select user profile | Requires `users_select` and explicit `user_profile_control` grant; bypasses local profile PIN just like parent tools |
| Persistent weekday app time limits | Requires `parental_app_time_settings` and explicit `parental_settings` grant |

The power-off timer shuts down the **whole device**, not just playback. It is distinct from parental-control playback limits. See [Classic sleep-timer firmware notes](docs/CLASSIC_SLEEP_TIMER.md).

**Favorites:** Open the MuPiBox media player and choose Browse media. Only directly playable saved favorites are listed. For automations, select a favorite in the media picker or use its opaque `favorite:<id>` with `media_player.play_media`.

**Not yet mapped over secure API v1:** complete upstream provider catalog browsing and arbitrary administrative functions. Do not assume these controls exist in a newly paired Classic/NG device just because they appear in an older dashboard.

### Extend permissions later (without losing entities)

Open **Settings → Devices & services → MuPiBox → Configure**, choose notifications/TTS, power and/or parental control on supported firmware, approve a fresh pairing on the box and enter the new six-digit code. The integration updates the existing configuration entry, preserving its device identity and Home Assistant entity registry IDs. Existing tokens are **not silently given additional permissions**.

## Existing legacy HTTP installations

Previously configured NG connections remain supported to avoid breaking automations. Their earlier features can include media browsing, direct `spotify:` URIs, per-provider status, library rescan and UI restart, along with screenshots, notifications, output routing and protected Admin actions. They may use local HTTP port `8090` and an optional Admin password.

**Do not use legacy HTTP for new Home Assistant onboarding.** To change an older entry to API v1, first back up your entity IDs, dashboards and automations; removing and re-adding it may require updating references.

## Dashboard examples and API reference

- [Dashboard templates](docs/DASHBOARD.md) — built-in Home Assistant cards, a feature-availability matrix and optional timer controls
- [Home Assistant API guide](docs/API.md) — secure v1 pairing, permissions and legacy API reference
- [Shared Classic/NG API v1 contract](docs/classic-api-contract.md) — protocol and security requirements
- [Classic sleep-timer implementation guide](docs/CLASSIC_SLEEP_TIMER.md) — developer reference

## Manual installation (optional)

Download a released version and copy `custom_components/mupibox` to `<Home Assistant config>/custom_components/mupibox`, then restart Home Assistant. **HACS installation is recommended** for updates.

## Validation, support and license

The repository includes HACS and Hassfest validation workflows. Report problems and firmware incompatibilities in [GitHub Issues](https://github.com/splitti/MuPiBox-homeassistant/issues), including integration version, box generation, box firmware version and the unsupported capability (without fingerprints, pairing codes or tokens).

MIT License — see [LICENSE](LICENSE).

### Optional app time / parental controls

On firmware advertising `parental_app_time`, HA exposes used and remaining seconds, configured limit and bonus minutes, active and exhausted binary sensors. With separately approved `parental_control` pairing permission, three buttons extend by 15/30 minutes or reset today's usage and bonus. Unrestricted time has no numeric remaining value. Do not grant child accounts access to these controls. Hidden entities or dashboards are not an authorization boundary. Classic test firmware `5.1.5-app-time-test.1` implements this API; other firmware must advertise the capability. NG requires the corresponding firmware release. Physical-device validation is still pending. Older firmware remains supported without these entities. Reload the integration after a compatible firmware update.

### Profile and weekday controls (0.5.6)

Read-only Classic profile reporting works with firmware advertising `users`. The selector requires the additional firmware capability `users_select` and separate opt-in `user_profile_control`, which permits switching profiles without the local profile PIN. The seven weekday number entities require `parental_app_time_settings` and `parental_settings`. Zero minutes means unlimited for that day; changing the number does not enable/disable parental control, alter app selection, or reset usage or bonus. Older firmware does not expose these new controls. Configure a new pairing grant only after the firmware implements the corresponding capability; existing permissions are never upgraded automatically. Firmware PRs: Classic #215 and NG #226; hardware validation pending. Keep privileged controls restricted to trusted parent accounts.

### Secure media browser and provider status (0.5.7)

On firmware advertising `media_browser`, open **Browse media** on the MuPiBox player. Saved favorites remain available. NG exposes configured local/NAS albums and their tracks, plus directly playable saved provider items (including native TIDAL only in already-authorized experimental builds). Classic exposes local albums and directly playable saved items of the active profile; Classic NAS, individual tracks and artist/series expansion are not yet supported. The box decides which media is available; Home Assistant never sends filesystem paths or arbitrary streaming URLs. Pages contain at most 50 items, and nothing scans the library on a fixed HA polling interval. The existing box playback policy remains authoritative.

Provider sensors require `provider_status` and an advertised provider list. NG reports Spotify, Music Assistant, Jellyfin, Audible, Sendspin and, where supported, TIDAL. Classic reports Spotify/TIDAL/Jellyfin/Audible. A configured state does not establish a live connection. No account data, URLs or upstream error text are exposed. Firmware changes are in NG #227 / Classic #216. Real-device tests are outstanding; older firmware retains the previous entities and favorites behavior.

### Maintenance and diagnostics (0.5.8)

Firmware advertising `library_refresh` or `ui_restart` supports the respective buttons after explicit separate pairing approval. Existing tokens are not expanded. Choose only the required permissions when re-pairing. The refresh is local media only, not a NAS/streaming-provider sync; the UI restart is not a reboot and can interrupt playback on Classic. One operation per box at a time, with 30-second per-action cooldown. Read-only job status sensors report idle/running/succeeded/failed and completion time, independent of write permission. Success for UI restart means dispatch/script completion, not verified rendering. Status resets on backend restart. Additional optional diagnostic sensors expose uptime, load, available RAM, storage and swap; enable the desired entities in HA. Older firmware has no new entities or calls. Firmware PRs Classic #217 and NG #228; real-device validation pending.
