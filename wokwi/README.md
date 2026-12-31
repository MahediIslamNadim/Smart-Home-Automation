# Wokwi Hardware Simulation (`wokwi/`)

This directory contains a ready-to-load [Wokwi](https://wokwi.com/) circuit definition (`diagram.json`) matching the exact **Arduino Uno** pinout of `Smart-Home-Automation`:

| Signal | Arduino Uno Pin | Wokwi Part | Notes |
| :--- | :---: | :--- | :--- |
| PIR Motion (`HC-SR501`) | `D2` | `wokwi-pir-motion-sensor` (`pir1`) | Triggers room LEDs on motion |
| Room LED 1–3 | `D3`, `D4`, `D5` | `wokwi-led` (`led1`–`led3`) + `220Ω` | Active-HIGH room lighting |
| Temperature Sensor (`LM35`) | `A0` | `wokwi-ntc-temperature-sensor` (`temp1`) | Analog temperature proxy on `A0` |
| Fan PWM (`TIP122` Base) | `D9` | `wokwi-led` (`fan_pwm_led`) + `1kΩ` | Visualizes PWM duty cycle (`100–255`) |

## Usage

1. Open [wokwi.com/projects/new/arduino-uno](https://wokwi.com/projects/new/arduino-uno) or install the **Wokwi Simulator** extension in VS Code.
2. Replace `diagram.json` with [`wokwi/diagram.json`](diagram.json).
3. Paste the Arduino Uno sketch and click **Start Simulation** to test PIR motion triggers and `D9` PWM brightness live.
