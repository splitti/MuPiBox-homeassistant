# Changelog

## 0.5.11b1 (test version)

- New sleep timer for playback: a number entity sets the minutes, a sensor shows the end. Playback fades out and stops, the box stays on. The shutdown timer is unchanged. Needs MuPiBox NG 1.2.0-test.22 or newer; older versions do not get the new entities.

## 0.5.10b1 (test version)

- Rename the timer entity from "Sleep timer" to "Shutdown timer" (German stays "Ausschalt-Timer"): it switches the box off, it does not only stop playback. Entity IDs, unique IDs, automations and dashboards of existing installations keep working; only the displayed name changes.
- Fix the "Network reachable" sensor of MuPiBox NG boxes paired with the secure protocol: it always showed "disconnected". It now follows the address and Wi-Fi fields the box already sends, the same rule the box uses for its own status.

## 0.5.9

- Distinguish an unreachable MuPiBox, missing local pairing approval, and other rejected requests during secure setup and permission changes.
- Keep existing pairings, verified HTTPS, display-code verification and permission grants unchanged.

## 0.5.8

- Secure local library refresh and interface restart buttons, separately opt-in via `library_refresh` and `ui_restart`.
- Read-only maintenance job status and completion time, with one job at a time and a 30-second per-action cooldown.
- Diagnostic sensors for uptime, load, available RAM, disk space and swap. No extra recurring endpoint. Missing data stays unavailable.
- No automatic new grants, shell commands, software installation or arbitrary admin access. Firmware support required (Classic #217, NG #228); physical testing remains pending.

## 0.5.7

- Secure capability-gated paginated media browser (50 items per page), alongside existing favorites.
- NG firmware support for configured local/NAS folders and tracks, plus directly playable saved Spotify, Music Assistant, TIDAL (existing opt-in experimental build only), Jellyfin and other supported entries.
- Classic firmware support for local albums and directly playable saved active-profile Spotify/TIDAL/Jellyfin/Audible items.
- Optional provider status sensors with sanitized metadata; no raw credentials, addresses, errors or login codes. No provider polling for older firmware.
- Media selection uses opaque IDs resolved by the box against current policy, never direct playback URLs. Full upstream catalogs, Classic NAS/single-track browsing, and device testing remain pending.
- Requires corresponding firmware (NG #227, Classic #216); older firmware retains its existing capabilities.

## 0.5.6

- Active Classic user profile sensor and optional profile selector for firmware advertising `users_select` (NG has no user profiles API yet).
- Seven independently writable weekday app-time limits on firmware advertising `parental_app_time_settings`.
- Separate opt-in `parental_settings` and `user_profile_control` pairing grants; the existing `parental_control` scope cannot change permanent limits or switch profiles.
- No new writable entities on older firmware; reading Classic profiles uses the existing `users` capability.
- Profile and settings firmware changes are pending release/hardware validation (Classic #215, NG #226).

## 0.5.5

- Shared Classic/NG app playtime sensors, daily and bonus minutes, active/exhausted states, and +15/+30 minute and reset buttons.
- Capability-gated entities; older firmware and existing read/control pairings retain their previous behavior. Grant `parental_control` explicitly through secure pairing or Configure.
- Validate actual scope grants; reject unexpected permissions and revoke rejected replacement credentials where possible. Do not follow HTTPS API redirects.
- Add contract, Home Assistant runtime and local verified HTTPS tests. Classic/NG physical-device validation remains pending; app-time features require firmware advertising `parental_app_time`.

## 0.5.4

- Secure API v1: browse and play saved playable favorites using the media player,
  when the box advertises the favorites capability (NG 0.2.0-alpha.92).
- Uses existing read/control scopes, opaque favorite IDs and verified TLS;
  arbitrary URLs are not accepted. Older firmware and legacy integrations
  retain their previous behavior.

## 0.5.3

- Distinguishable discovery cards: Classic versus NG plus the advertised box
  name, with hostname and mDNS instance fallbacks for older firmware.
- Add shared optional Classic/NG power-off timer (v1 capability,
  number entity with power scope, timestamp sensor and developer contract).


## 0.5.2

- Brand images in `brand/` at the sizes Home Assistant expects (icon and logo 256 × 256 plus `@2x` 512 × 512, trimmed, transparent), rendered from the high-resolution MuPiBox logo. Since Home Assistant 2026.3 these local images replace the brands CDN, which no longer accepts custom integrations.

## 0.5.1

- Rejected commands (e.g. HTTP 409 "play" with nothing loaded) now show the box's message as a Home Assistant error instead of "Unknown error".
- "Visit" opens the box's web UI: `web_url` from `/info` when the box sends it, otherwise the NG admin on port 8090 – never the HTTPS API port.
- The device uses the box's own name from `/info`; the automatic setup title "MuPiBox (<ip>)" is replaced on start (a title you changed stays).
- The pinned TLS context is built in an executor, which removes the "blocking call to load_verify_locations" warning.

## 0.5.0

- Secure API v1: MuPiHAT values (battery voltage and current, MuPiHAT temperature, external power) are read from the optional fields of `/state`, so these entities work with pairing again. They stay unavailable on boxes without a MuPiHAT or with older firmware.
- New sensor **Operating state** (`playing`, `in_use`, `idle`, `display_off`, `standby`) from the box's `device.power_state` (MuPiBox NG 0.1.0-test.19 or newer). Shown as a coloured timeline in the history graph.
- One `/state` request per refresh instead of up to four.
- Dashboard docs: battery history template with operating state and hover values.

## 0.4.9

- Remove the unreachable legacy discovery dialog that still offered an optional MuPiBox admin password. Discovered boxes always use the secure HTTPS API v1 pairing (fingerprint and six-digit display code); permissions for announcements and power commands are granted during pairing.

## 0.3.4

- Add clear translated names and icons for the two Home Assistant notification targets: display text and spoken announcement.
- Keep notify entities as action targets; Home Assistant may show their state as `unknown` because notify entities intentionally have no persistent state.
- Add documented compact and full native Home Assistant dashboard templates.

## 0.3.3

- Fix the 0.3.2 release package by including the new Home Assistant `select` platform module required for selectable audio output.

## 0.3.2

- Replace the read-only Audio output sensor with a selectable Home Assistant Audio output entity.
- Allow switching directly between currently available local, Bluetooth, Sonos and Music Assistant output targets.
- Hide the low-level playback-engine diagnostic by default; it remains available for troubleshooting.
- Add user-friendly English/German entity names for network status, TTS status and maintenance buttons.

## 0.3.1

- Rename the misleading `Audio backend` diagnostic to `Playback engine`; `mpv` describes the player engine, not the Linux audio stack.
- Add a separate `Audio output` sensor showing the currently selected MuPiBox output target such as local output, Bluetooth, Sonos or Music Assistant.
- Preserve the old backend sensor unique ID so existing Home Assistant customizations and automations are not recreated.

## 0.3.0

- Replace the separate Local Player and Spotify Connect entities with one provider-neutral MuPiBox media player while preserving the existing local-player registry identity.
- Remove the obsolete separate Spotify media-player registry entry during setup.
- Read battery percentage and charging state from the current MuPiHAT telemetry endpoint, with fallback for older boxes.
- Add MuPiHAT voltage, current, temperature, hardware and external-power diagnostics.
- Add CPU, RAM, storage and CPU-temperature diagnostics from the current MuPiBox system metrics API.
- Add an active-provider sensor and provider status sensors for Spotify, Music Assistant, Jellyfin, Audible and Sendspin.
- Add a display-message notify entity in addition to the existing TTS announcement entity.
- Keep provider/metrics endpoints optional so older MuPiBox builds continue to load with reduced diagnostics.

## 0.2.1

- Replace the legacy Home Assistant branding with the current MuPiBox-NG icon used by the box UI.

## 0.2.0

- Add automatic MuPiBox discovery through mDNS/Zeroconf (`_mupibox._tcp.local.`).
- Use the persistent MuPiBox `box_id` as the stable identity for new setups.
- Update stored host and port automatically when discovery sees an existing box at a new address.
- Migrate existing URL-based config/entity/device identities to `box_id` without changing Home Assistant entity IDs or user customizations.
- Add a discovery confirmation flow with optional Admin credentials.

## 0.1.1

- Release workflow now waits for successful HACS and hassfest validation before publishing.
- Publication metadata and branding prepared for HACS default repository submission.

## 0.1.0

Initial standalone Home Assistant integration for MuPiBox.

- Local MuPiBox media player
- Spotify Connect media player
- Separate local and Spotify volume controls
- Local media browser
- TTS announcement notify entity
- Battery, Wi-Fi and connectivity sensors
- Diagnostic entities
- Library rescan, UI restart, reboot and power-off buttons
- Display screenshot camera
- Config flow with optional MuPiBox Admin authentication
