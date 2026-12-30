# Hardware Safety, Calibration & Troubleshooting Guide

> Practical real-world hardware notes for building the **Smart Energy Saving Home** (`Arduino Uno` + `HC-SR501 PIR` + `LM35` + `TIP122` + `5V DC Fan`) safely on a breadboard or PCB.

## 1. Critical Electrical Safety Upgrades

### 1.1 Flyback Diode (`1N4007`) Across the DC Fan
A DC fan is an inductive load. When `TIP122` switches off during `D9` PWM cycles, the collapsing magnetic field generates a high-voltage reverse spike (*inductive kickback*) that can damage the `TIP122` transistor or reset the Arduino Uno.

- **Fix:** Connect a **`1N4007`** (or `1N4001`/`1N5819`) flyback diode directly in parallel across the DC fan terminals:
  - **Cathode (silver band)** → Fan `(+)` / `+5V` supply rail
  - **Anode** → Fan `(-)` / `TIP122` Collector

### 1.2 Separate 5V Motor Supply & Common Ground
Drawing DC motor stall/inrush current directly from the Arduino Uno `5V` pin can cause:
1. Brownout resets of the ATmega328P microcontroller.
2. Voltage droop on the `5V` rail, which shifts the Arduino's default `AREF` voltage and makes **LM35** temperature readings jump wildly whenever the fan turns on.

- **Fix:** Power the DC fan from a dedicated external `5V` (`>= 1A`) supply or battery pack, and tie the external supply `GND` directly to Arduino `GND` (**common ground**). Keep the `LM35` and `HC-SR501` on the Arduino's clean `5V` rail.

### 1.3 Base Resistor & LED Current Limiting
- Keep the **`1kΩ`** resistor between Arduino `D9` and the `TIP122` Base (limits base current to ~3.6 mA while fully saturating the Darlington pair for a mini 5V fan).
- Keep one **`220Ω`** resistor in series with each of the three 5mm LEDs on `D3`, `D4`, and `D5` (~13 mA per pin, safely under the 20 mA recommended per-pin limit).

## 2. Recommended Safety Add-On BOM

| Component | Spec | Qty | Purpose |
|-----------|------|-----|---------|
| Flyback Diode | `1N4007` (or `1N4001`) | 1 | Protects `TIP122` & Arduino from DC motor inductive spikes |
| Decoupling Capacitor | `0.1µF` (100nF) ceramic | 2 | Stabilizes `LM35` VCC and filters motor brush noise |
| External Power Supply | `5V DC, >= 1A` | 1 | Prevents brownouts and `LM35` ADC drift when fan starts |

## 3. LM35 Temperature Sensor Calibration

The `LM35` outputs **10 mV / °C** linearly (`25°C = 250 mV`, `30°C = 300 mV`, `50°C = 500 mV`).

| Temperature (°C) | LM35 Output (mV) | Expected 10-bit ADC (`5.0V` AREF) | Expected Fan PWM (`D9`) |
|------------------|------------------|-----------------------------------|-------------------------|
| `20°C` | `200 mV` | `~41` | `0` (OFF) |
| `25°C` | `250 mV` | `~51` | `0` (OFF) |
| `30°C` | `300 mV` | `~61` | `100` (Min ON) |
| `40°C` | `400 mV` | `~82` | `177` (Medium) |
| `50°C` | `500 mV` | `~102` | `255` (Max) |

### Reducing ADC Noise & Fan Chatter
- **Multi-sample averaging:** Read `analogRead(A0)` 8–16 times with a short `2ms` pause and average the readings before computing `tempC`.
- **Higher precision (optional):** Switching to `analogReference(INTERNAL)` (`1.1V` reference on Uno) improves resolution from `~0.49°C/step` to `~0.11°C/step` (supports up to `110°C`).
- **Hysteresis:** If the room hovers right around `30.0°C`, add a `1.0°C`–`2.0°C` turn-off hysteresis (turn ON at `>= 30°C`, turn OFF at `< 28°C`) to prevent rapid fan on/off cycling.

## 4. HC-SR501 PIR Sensor Tuning & Troubleshooting

- **Warm-up time:** Real `HC-SR501` modules need **30–60 seconds** after power-up to calibrate to ambient infrared levels (during this window, false `HIGH` pulses are normal).
- **Trimmer potentiometers (view with pins facing down):**
  - **`Tx` (Time Delay):** Turn fully counter-clockwise for the shortest hardware hold time (~3–5 seconds) so Arduino's `MOTION_TIMEOUT` (`10000 ms`) controls the shutoff cleanly.
  - **`Sx` (Sensitivity):** Start at midpoint (~5 meters range) and adjust down if hallways trigger false positives.
- **Trigger Mode Jumper:** Use **`H` (Repeatable Trigger)** so continuous movement in the room keeps the light timer refreshed.

### Quick Troubleshooting Checklist

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Fan turns on/off rapidly near `30°C` | ADC noise or `5V` rail droop | Add `0.1µF` cap on `LM35`, average 16 samples, use separate motor `5V` supply |
| Arduino resets when fan starts | Motor inrush current collapsing USB `5V` | Power fan from external `5V >= 1A` rail with common `GND` |
| `LM35` reads `400°C+` or `0°C` | Reversed `VCC`/`GND` or floating `A0` | Immediately disconnect power (reversed LM35 overheats); verify flat-face pinout (`1:VCC, 2:OUT, 3:GND`) |
| Lights stay ON much longer than 10s | `HC-SR501` `Tx` pot turned too high | Rotate `Tx` potentiometer fully counter-clockwise |
