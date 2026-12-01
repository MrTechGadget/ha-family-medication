# Hardware concept

One centralized station with five labeled momentary switches and five RGB indicators (possibly integrated illuminated buttons). Proposed ESP32-S3-Zero, five WS2812B LEDs, 74AHCT125 level shifter, 330 ohm data resistor, appropriate decoupling and 5 V USB-C supply. Five inputs plus one LED data GPIO; pin assignments, current budget, protection and USB-C power implementation TBD. Alternative: conventional RGB switches with PCA9685 and suitable driver circuitry. No schematic or PCB yet.

LED proposal: green acknowledged; yellow due; pulsing red overdue; blue snoozed; purple awaiting location; dim white upcoming; off disabled; flashing white connectivity fault. Define distinct ambiguity indication and consider accessibility beyond color. One-second hold is approved; adjustable brightness remains proposed. No false success on disconnection.

## Licensing

- Original PCB layouts, schematics, mechanical CAD, enclosure designs and other hardware design sources: **[CERN-OHL-S-2.0](../LICENSES/CERN-OHL-S-2.0.txt)**.
- Standalone prose documentation, including this README: **[CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt)**.

Third-party material retains its own license. See the [project licensing policy](../LICENSING.md) for scope and contribution requirements.
