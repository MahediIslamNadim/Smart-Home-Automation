# Home Assistant Integration & LM35 Sensor Calibration Guide

This guide explains how to connect the **Smart Energy Saving Home** (`Arduino Uno + PIR HC-SR501 + LM35 + TIP122`) to **Home Assistant** via MQTT and how to calibrate the **LM35** temperature sensor for accurate, noise-free readings.

## 1. Quick Start: Preview Home Assistant Discovery Payloads

`tools/ha_mqtt_bridge.py` runs with **Python 3 standard library only** (no external packages required for parsing, calibration, or payload generation):

```bash
python3 tools/ha_mqtt_bridge.py --demo
```

This prints all 5 Home Assistant MQTT Auto-Discovery config topics:
- `binary_sensor` — Room Occupancy (`PIR HC-SR501` on `D2`)
- `binary_sensor` — Smart Light Status (`LED1–LED3` on `D3–D5`)
- `sensor` — Room Temperature (`LM35` on `A0`, `°C`)
- `sensor` — Smart Fan Speed (`TIP122` PWM on `D9`, `%`)
- `sensor` — Estimated Load Power (`W`)

To parse a captured Arduino Serial Monitor log file:

```bash
python3 tools/ha_mqtt_bridge.py --file serial_capture.log
```

If you prefer manual YAML instead of MQTT Auto-Discovery, copy `homeassistant/configuration_snippet.yaml` into your Home Assistant `configuration.yaml`.

## 2. LM35 ADC Calibration (`5.0V` vs `1.1V` Reference)

The LM35 outputs **10 mV per °C** (for example, `30.0°C = 300 mV`).

| Arduino `analogReference()` | Reference Voltage | Resolution per ADC Step | Max Measurable Temp |
| --- | --- | --- | --- |
| `DEFAULT` | `5.0 V` | `~0.49 °C` | `150 °C` |
| `INTERNAL` (ATmega328P) | `1.1 V` | `~0.11 °C` | `~110 °C` |

Verify any raw `analogRead(A0)` value from the command line:

```bash
# Default 5.0V reference (raw ADC = 62 -> ~30.30 °C)
python3 tools/ha_mqtt_bridge.py --calibrate-adc 62 --vref 5.0

# High-precision 1.1V INTERNAL reference (raw ADC = 279 -> ~30.00 °C)
python3 tools/ha_mqtt_bridge.py --calibrate-adc 279 --vref 1.1
```

## 3. Common Hardware Noise & Safety Fixes

- **Floating `A0` / Jumpy LM35 readings:** If `ha_mqtt_bridge.py` raises an indoor sanity warning (`< -10°C` or `> 100°C`), verify LM35 `GND` shares a solid common ground with Arduino Uno `GND` (avoid sharing the high-current fan return path). Adding a `100 nF` ceramic capacitor between LM35 `VCC` and `GND` reduces PWM switching noise.
- **Inductive kickback protection on `D9` / TIP122:** Place a `1N4007` flyback diode across the 5V DC fan terminals (cathode band to `+5V`, anode to TIP122 Collector) to protect the transistor and prevent Arduino brownouts when the fan switches off.
- **PIR HC-SR501 warm-up:** Allow 30–60 seconds after power-on for the PIR sensor to stabilize before relying on occupancy triggers.
