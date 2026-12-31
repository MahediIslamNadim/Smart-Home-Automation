#!/usr/bin/env python3
"""Serial Monitor telemetry log analyzer for Smart-Home-Automation.

Parses Arduino Uno Serial Monitor output ([LIGHT], [TEMP], [FAN] lines) to
compute temperature stats, fan duty cycle, chatter count, and estimated
energy/cost savings (Wh, kWh, BDT).
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sys

TEMP_RE = re.compile(r"\[TEMP\]\s*(-?\d+(?:\.\d+)?)\s*(?:°?C)\b", re.IGNORECASE)
FAN_ON_RE = re.compile(r"\[FAN\]\s*ON\s+PWM=(\d+)", re.IGNORECASE)
FAN_OFF_RE = re.compile(r"\[FAN\]\s*OFF\b", re.IGNORECASE)
LIGHT_ON_RE = re.compile(r"\[LIGHT\].*\bON\b", re.IGNORECASE)
LIGHT_OFF_RE = re.compile(r"\[LIGHT\].*\bOFF\b", re.IGNORECASE)


@dataclass(frozen=True)
class TelemetryReport:
    samples: int
    duration_seconds: float
    min_temp_c: float | None
    max_temp_c: float | None
    avg_temp_c: float | None
    light_on_events: int
    light_off_events: int
    fan_on_samples: int
    fan_off_samples: int
    fan_state_transitions: int
    avg_fan_pwm: float
    estimated_saved_wh: float
    estimated_saved_bdt: float


def analyze_serial_log(
    log_text: str,
    *,
    sample_interval_s: float = 0.5,
    led_watts: float = 9.0,
    fan_max_watts: float = 5.0,
    bdt_per_kwh: float = 8.5,
) -> TelemetryReport:
    """Parse raw Arduino Serial Monitor text into a structured TelemetryReport."""
    if sample_interval_s <= 0:
        raise ValueError("sample_interval_s must be > 0")
    if led_watts < 0 or fan_max_watts < 0 or bdt_per_kwh < 0:
        raise ValueError("wattage and tariff parameters must be >= 0")

    temps: list[float] = []
    light_on = False
    light_on_events = 0
    light_off_events = 0

    fan_pwms: list[int] = []
    fan_on_samples = 0
    fan_off_samples = 0
    last_fan_on: bool | None = None
    fan_transitions = 0

    saved_wh = 0.0
    dt_hours = sample_interval_s / 3600.0

    for raw_line in log_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if LIGHT_ON_RE.search(line):
            light_on = True
            light_on_events += 1
        elif LIGHT_OFF_RE.search(line):
            light_on = False
            light_off_events += 1

        temp_match = TEMP_RE.search(line)
        if temp_match:
            temps.append(float(temp_match.group(1)))

        fan_on_match = FAN_ON_RE.search(line)
        if fan_on_match:
            pwm = max(0, min(255, int(fan_on_match.group(1))))
            fan_pwms.append(pwm)
            fan_on_samples += 1
            if last_fan_on is False:
                fan_transitions += 1
            last_fan_on = True
            saved_light = 0.0 if light_on else led_watts
            saved_fan = (1.0 - (pwm / 255.0)) * fan_max_watts
            saved_wh += (saved_light + saved_fan) * dt_hours
        elif FAN_OFF_RE.search(line):
            fan_pwms.append(0)
            fan_off_samples += 1
            if last_fan_on is True:
                fan_transitions += 1
            last_fan_on = False
            saved_light = 0.0 if light_on else led_watts
            saved_wh += (saved_light + fan_max_watts) * dt_hours

    samples = max(len(temps), len(fan_pwms))
    duration_s = round(samples * sample_interval_s, 3)
    avg_temp = round(sum(temps) / len(temps), 2) if temps else None
    avg_pwm = round(sum(fan_pwms) / len(fan_pwms), 2) if fan_pwms else 0.0
    saved_bdt = round((saved_wh / 1000.0) * bdt_per_kwh, 6)

    return TelemetryReport(
        samples=samples,
        duration_seconds=duration_s,
        min_temp_c=min(temps) if temps else None,
        max_temp_c=max(temps) if temps else None,
        avg_temp_c=avg_temp,
        light_on_events=light_on_events,
        light_off_events=light_off_events,
        fan_on_samples=fan_on_samples,
        fan_off_samples=fan_off_samples,
        fan_state_transitions=fan_transitions,
        avg_fan_pwm=avg_pwm,
        estimated_saved_wh=round(saved_wh, 6),
        estimated_saved_bdt=saved_bdt,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze Arduino Uno Smart-Home Serial Monitor logs."
    )
    parser.add_argument("logfile", type=Path, help="Path to captured Serial Monitor log file")
    parser.add_argument(
        "--interval",
        type=float,
        default=0.5,
        help="LM35 sampling interval in seconds (default: 0.5)",
    )
    parser.add_argument("--json", action="store_true", help="Output report as JSON")
    args = parser.parse_args(argv)

    if not args.logfile.is_file():
        print(f"Error: log file not found: {args.logfile}", file=sys.stderr)
        return 2

    report = analyze_serial_log(
        args.logfile.read_text(encoding="utf-8"),
        sample_interval_s=args.interval,
    )
    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        print(
            f"Samples: {report.samples} ({report.duration_seconds}s) | "
            f"Temp avg/max: {report.avg_temp_c}/{report.max_temp_c} C | "
            f"Fan transitions: {report.fan_state_transitions} | "
            f"Saved: {report.estimated_saved_wh:.4f} Wh (~{report.estimated_saved_bdt:.4f} BDT)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
