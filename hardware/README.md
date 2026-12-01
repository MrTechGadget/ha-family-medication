# Hardware concept

One centralized station with five labeled momentary switches and five RGB indicators (possibly integrated illuminated buttons). Proposed ESP32-S3-Zero, five WS2812B LEDs, 74AHCT125 level shifter, 330 ohm data resistor, appropriate decoupling and 5 V USB-C supply. Five inputs plus one LED data GPIO; pin assignments, current budget, protection and USB-C power implementation TBD. Alternative: conventional RGB switches with PCA9685 and suitable driver circuitry. No schematic or PCB yet.

LED proposal: green acknowledged; yellow due; pulsing red overdue; blue snoozed; purple awaiting location; dim white upcoming; off disabled; flashing white connectivity fault. Define distinct ambiguity indication and consider accessibility beyond color. One-second hold and adjustable brightness are proposals. No false success on disconnection.
