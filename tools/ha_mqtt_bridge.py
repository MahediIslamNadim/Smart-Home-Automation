#!/usr/bin/env python3
"""Arduino Uno Serial-to-Home Assistant MQTT Discovery Bridge & LM35 Calibrator.

Zero-dependency core module (Python 3 stdlib) for parsing Smart-Home-Automation
Arduino Uno serial telemetry, detecting faulty/floating LM35 readings, computing
LM35 ADC calibration (5.0V DEFAULT vs 1.1V INTERNAL reference), and generating
Home Assistant MQTT Auto-Discovery and state payloads.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# Hardware constants matching Smart-Home-Automation Arduino Uno pinout
ARDUINO_ADC_MAX = 1023
LM35_MV_PER_C = 10.0  # 10 mV / °C
LM35_VALID_MIN_C = -10.0  # Practical indoor/ambient lower sanity bound
LM35_VALID_MAX_C = 100.0  # Practical indoor/ambient upper sanity bound

# Default power estimates (Watts) for energy-state reporting
DEFAULT_LED_TOTAL_W = 0.30  # 3x 5mm LEDs (~20mA @ 5V each)
DEFAULT_FAN_MAX_W = 1.50    # Mini 5V DC fan at 100% PWM

_KV_PAIR_RE = re.compile(
    r"(?P<key>[A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*(?P<val>[^\s,;]+)"
)


@dataclass(frozen=True)
class TelemetryFrame:
    """Normalized telemetry reading from the Arduino Uno Smart Home controller."""

    pir_motion: bool
    temp_c: float
    light_on: bool
    fan_pwm: int  # 0..255
    saved_wh: Optional[float] = None
    warnings: Tuple[str, ...] = field(default_factory=tuple)

    @property
    def fan_percent(self) -> int:
        return round((self.fan_pwm / 255.0) * 100)

    @property
    def estimated_power_w(self) -> float:
        led_w = DEFAULT_LED_TOTAL_W if self.light_on else 0.0
        fan_w = DEFAULT_FAN_MAX_W * (self.fan_pwm / 255.0)
        return round(led_w + fan_w, 3)

    @property
    def sensor_healthy(self) -> bool:
        return len(self.warnings) == 0


def calibrate_lm35_adc(
    raw_adc: int,
    vref_volts: float = 5.0,
    offset_c: float = 0.0,
) -> float:
    """Convert raw 10-bit Arduino Uno ADC reading (0..1023) to °C for LM35.

    Formula:
        millivolts = (raw_adc / 1023.0) * (vref_volts * 1000.0)
        temp_c = (millivolts / 10.0) + offset_c

    Using ``analogReference(INTERNAL)`` (1.1V on ATmega328P) improves resolution
    from ~0.489°C/step (5V) to ~0.108°C/step (1.1V) up to ~110°C.
    """
    if not isinstance(raw_adc, int) or isinstance(raw_adc, bool):
        raise ValueError("raw_adc must be an integer between 0 and 1023")
    if raw_adc < 0 or raw_adc > ARDUINO_ADC_MAX:
        raise ValueError(f"raw_adc out of 10-bit range (0..1023): {raw_adc}")
    if vref_volts <= 0.0 or vref_volts > 5.5:
        raise ValueError(f"vref_volts must be in (0, 5.5]: {vref_volts}")

    millivolts = (raw_adc / float(ARDUINO_ADC_MAX)) * (vref_volts * 1000.0)
    temp_c = (millivolts / LM35_MV_PER_C) + offset_c
    return round(temp_c, 2)


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(int(value))
    text = str(value).strip().lower()
    if text in {"1", "true", "on", "yes", "high", "detected"}:
        return True
    if text in {"0", "false", "off", "no", "low", "none"}:
        return False
    raise ValueError(f"Cannot parse boolean value: {value!r}")


def _parse_pwm(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("PWM cannot be boolean")
    text = str(value).strip()
    if text.endswith("%"):
        pct = float(text[:-1])
        if pct < 0.0 or pct > 100.0:
            raise ValueError(f"Fan percentage out of range (0..100): {pct}")
        return int(round((pct / 100.0) * 255))
    pwm = int(round(float(text)))
    if pwm < 0 or pwm > 255:
        raise ValueError(f"Fan PWM out of range (0..255): {pwm}")
    return pwm


def _parse_temp(value: Any) -> float:
    text = str(value).strip()
    for suffix in ("°C", "°c", "C", "c"):
        if text.endswith(suffix):
            text = text[: -len(suffix)].strip()
            break
    return round(float(text), 2)


def _build_frame(
    pir_raw: Any,
    temp_raw: Any,
    led_raw: Any,
    fan_raw: Any,
    saved_wh_raw: Any = None,
) -> TelemetryFrame:
    pir_motion = _parse_bool(pir_raw)
    temp_c = _parse_temp(temp_raw)
    light_on = _parse_bool(led_raw)
    fan_pwm = _parse_pwm(fan_raw)
    saved_wh = round(float(saved_wh_raw), 3) if saved_wh_raw is not None else None

    warnings: List[str] = []
    if temp_c < LM35_VALID_MIN_C or temp_c > LM35_VALID_MAX_C:
        warnings.append(
            f"LM35 reading {temp_c}°C outside indoor sanity bounds "
            f"[{LM35_VALID_MIN_C}, {LM35_VALID_MAX_C}] — check A0 wiring/ground"
        )
    if saved_wh is not None and saved_wh < 0:
        warnings.append(f"Negative saved_wh reported: {saved_wh}")

    return TelemetryFrame(
        pir_motion=pir_motion,
        temp_c=temp_c,
        light_on=light_on,
        fan_pwm=fan_pwm,
        saved_wh=saved_wh,
        warnings=tuple(warnings),
    )


def parse_serial_line(line: str) -> Optional[TelemetryFrame]:
    """Parse one Arduino Serial Monitor line into a TelemetryFrame.

    Supports both:
    - JSON objects: ``{"pir": 1, "temp_c": 31.5, "led": 1, "fan_pwm": 204}``
    - Key-value text: ``PIR:1 TEMP:31.5C LED:ON FAN:80%``

    Returns ``None`` for blank lines or informational log banners.
    Raises ``ValueError`` if a telemetry line is malformed or missing fields.
    """
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or stripped.startswith("//"):
        return None

    if stripped.startswith("{") and stripped.endswith("}"):
        data = json.loads(stripped)
        if not isinstance(data, dict):
            raise ValueError("JSON telemetry payload must be an object")
        norm = {str(k).lower(): v for k, v in data.items()}
    else:
        matches = _KV_PAIR_RE.findall(stripped)
        if not matches:
            return None
        norm = {k.lower(): v for k, v in matches}

    pir_key = next((k for k in ("pir", "motion", "occupancy") if k in norm), None)
    temp_key = next((k for k in ("temp_c", "temp", "temperature") if k in norm), None)
    led_key = next((k for k in ("led", "light", "lights") if k in norm), None)
    fan_key = next((k for k in ("fan_pwm", "fan", "pwm") if k in norm), None)

    missing = [
        name
        for name, key in (
            ("pir", pir_key),
            ("temp", temp_key),
            ("led", led_key),
            ("fan", fan_key),
        )
        if key is None
    ]
    if missing:
        raise ValueError(f"Telemetry line missing required fields: {', '.join(missing)}")

    saved_key = next((k for k in ("saved_wh", "energy_saved_wh") if k in norm), None)
    return _build_frame(
        pir_raw=norm[pir_key],
        temp_raw=norm[temp_key],
        led_raw=norm[led_key],
        fan_raw=norm[fan_key],
        saved_wh_raw=norm[saved_key] if saved_key else None,
    )


def build_ha_discovery_messages(
    device_id: str = "smart_home_uno_01",
    base_topic: str = "smart_home_uno",
    discovery_prefix: str = "homeassistant",
) -> List[Tuple[str, Dict[str, Any]]]:
    """Build Home Assistant MQTT Auto-Discovery (topic, payload) pairs."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", device_id)
    state_topic = f"{base_topic}/{safe_id}/state"
    availability_topic = f"{base_topic}/{safe_id}/availability"

    device_block = {
        "identifiers": [safe_id],
        "name": "Smart Energy Saving Home (Arduino Uno)",
        "manufacturer": "MahediIslamNadim",
        "model": "Arduino Uno + PIR HC-SR501 + LM35 + TIP122",
    }

    entities: List[Tuple[str, str, Dict[str, Any]]] = [
        (
            "binary_sensor",
            "occupancy",
            {
                "name": "Room Occupancy (PIR)",
                "device_class": "occupancy",
                "value_template": "{{ 'ON' if value_json.pir_motion else 'OFF' }}",
                "payload_on": "ON",
                "payload_off": "OFF",
            },
        ),
        (
            "binary_sensor",
            "smart_light",
            {
                "name": "Smart Light Status",
                "device_class": "light",
                "value_template": "{{ 'ON' if value_json.light_on else 'OFF' }}",
                "payload_on": "ON",
                "payload_off": "OFF",
            },
        ),
        (
            "sensor",
            "temperature",
            {
                "name": "Room Temperature (LM35)",
                "device_class": "temperature",
                "state_class": "measurement",
                "unit_of_measurement": "°C",
                "value_template": "{{ value_json.temp_c }}",
            },
        ),
        (
            "sensor",
            "fan_speed",
            {
                "name": "Smart Fan Speed",
                "state_class": "measurement",
                "unit_of_measurement": "%",
                "icon": "mdi:fan",
                "value_template": "{{ value_json.fan_percent }}",
            },
        ),
        (
            "sensor",
            "estimated_power",
            {
                "name": "Estimated Load Power",
                "device_class": "power",
                "state_class": "measurement",
                "unit_of_measurement": "W",
                "value_template": "{{ value_json.estimated_power_w }}",
            },
        ),
    ]

    messages: List[Tuple[str, Dict[str, Any]]] = []
    for component, obj_id, extra in entities:
        topic = f"{discovery_prefix}/{component}/{safe_id}/{obj_id}/config"
        payload: Dict[str, Any] = {
            "unique_id": f"{safe_id}_{obj_id}",
            "state_topic": state_topic,
            "availability_topic": availability_topic,
            "device": device_block,
            **extra,
        }
        messages.append((topic, payload))
    return messages


def serialize_state_payload(frame: TelemetryFrame) -> Dict[str, Any]:
    """Serialize a TelemetryFrame into a JSON-ready Home Assistant state dict."""
    payload: Dict[str, Any] = {
        "pir_motion": frame.pir_motion,
        "temp_c": frame.temp_c,
        "light_on": frame.light_on,
        "fan_pwm": frame.fan_pwm,
        "fan_percent": frame.fan_percent,
        "estimated_power_w": frame.estimated_power_w,
        "sensor_healthy": frame.sensor_healthy,
    }
    if frame.saved_wh is not None:
        payload["saved_wh"] = frame.saved_wh
    if frame.warnings:
        payload["warnings"] = list(frame.warnings)
    return payload


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Smart-Home-Automation Home Assistant MQTT Discovery Bridge & LM35 Calibrator"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Print Home Assistant discovery payloads and a sample state frame as JSON.",
    )
    parser.add_argument(
        "--file",
        type=str,
        help="Parse a captured Arduino Serial Monitor log file line by line.",
    )
    parser.add_argument(
        "--calibrate-adc",
        type=int,
        default=None,
        help="Convert a raw 10-bit Arduino ADC value (0..1023) to °C for LM35.",
    )
    parser.add_argument(
        "--vref",
        type=float,
        default=5.0,
        help="Arduino ADC reference voltage (5.0 for DEFAULT, 1.1 for INTERNAL).",
    )
    parser.add_argument(
        "--offset",
        type=float,
        default=0.0,
        help="Calibration temperature offset in °C (default: 0.0).",
    )
    parser.add_argument(
        "--device-id",
        type=str,
        default="smart_home_uno_01",
        help="MQTT device identifier for Home Assistant discovery.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_cli().parse_args(argv)

    if args.calibrate_adc is not None:
        temp_c = calibrate_lm35_adc(
            raw_adc=args.calibrate_adc,
            vref_volts=args.vref,
            offset_c=args.offset,
        )
        print(
            json.dumps(
                {
                    "raw_adc": args.calibrate_adc,
                    "vref_volts": args.vref,
                    "offset_c": args.offset,
                    "temperature_c": temp_c,
                },
                indent=2,
            )
        )
        return 0

    if args.file:
        frames: List[Dict[str, Any]] = []
        with open(args.file, "r", encoding="utf-8") as fh:
            for line_no, raw_line in enumerate(fh, start=1):
                try:
                    frame = parse_serial_line(raw_line)
                except ValueError as exc:
                    print(f"[line {line_no}] skipped: {exc}", file=sys.stderr)
                    continue
                if frame is not None:
                    frames.append(serialize_state_payload(frame))
        print(json.dumps({"frames_parsed": len(frames), "frames": frames}, indent=2))
        return 0

    if args.demo:
        discovery = [
            {"topic": topic, "payload": payload}
            for topic, payload in build_ha_discovery_messages(device_id=args.device_id)
        ]
        sample = parse_serial_line("PIR:1 TEMP:31.5C LED:ON FAN:80%")
        assert sample is not None
        print(
            json.dumps(
                {
                    "discovery_count": len(discovery),
                    "discovery": discovery,
                    "sample_state": serialize_state_payload(sample),
                },
                indent=2,
            )
        )
        return 0

    _build_cli().print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
