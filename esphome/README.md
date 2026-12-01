# ESPHome

Planned encrypted native API integration for five momentary buttons and five RGB indicators. Import authoritative state from Home Assistant and send acknowledgment requests. Debounce inputs and implement the approved one-second hold, fault/ambiguity indication and brightness control. Pinout and firmware pending; never report success before server confirmation.

## Licensing

- Original firmware, ESPHome configuration and scripts: **[GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt)**.
- Standalone prose documentation, including this README: **[CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt)**.

Third-party material retains its own license. See the [project licensing policy](../LICENSING.md) for scope and contribution requirements.

## Planned connectivity behavior (firmware deferred)

Use the native persistent ESPHome API connection with a 30-second API reboot timeout; no custom network polling or heartbeat. Use native Wi-Fi recovery with automatic reboot; 60 seconds is a proposed Wi-Fi timeout, subject to hardware testing. Immediately invalidate medication indications on detected disconnection. Slow blue blinking (1 Hz) indicates Wi-Fi connection attempts, fast blue blinking (2 Hz) indicates Wi-Fi connected but waiting for HA, solid blue indicates HA connected but awaiting a fresh authoritative view. Normal medication colors are permitted only after synchronization. Local LED effects do not generate network traffic. Independently enforce freshness and never acknowledge from restored or stale state. Verify native API client identity and behavior during firmware testing; any connected client is not necessarily Home Assistant.
