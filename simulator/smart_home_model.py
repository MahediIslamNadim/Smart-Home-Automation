"""Reference Python model & CLI simulator for Smart-Home-Automation.

Mirrors the Arduino Uno control logic (PIR HC-SR501 smart lighting + LM35/TIP122
PWM fan control) with optional anti-chatter hysteresis and uint32 millis()
rollover-safe timing so firmware behavior can be tested deterministically off-board.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Tuple

UINT32_MASK = 0xFFFFFFFF


@dataclass(frozen=True)
class SmartHomeConfig:
    """Hardware pinout and control thresholds matching the Arduino Uno sketch."""

    pir_pin: int = 2
    led_pins: Tuple[int, int, int] = (3, 4, 5)
    fan_pin: int = 9
    lm35_pin: str = "A0"

    temp_threshold_c: float = 30.0
    temp_max_c: float = 50.0
    hysteresis_c: float = 0.0
    pwm_min: int = 100
    pwm_max: int = 255
    motion_timeout_ms: int = 10_000

    vref_volts: float = 5.0
    adc_max: int = 1023

    # Estimated power draw for energy-saving tracking (Watts)
    led_array_watts: float = 9.0
    fan_max_watts: float = 5.0


@dataclass(frozen=True)
class StepSnapshot:
    """State snapshot emitted after each controller update step."""

    timestamp_ms: int
    temp_c: float
    lights_on: bool
    fan_pwm: int
    fan_on: bool
    energy_saved_wh: float


def constrain(value: int, low: int, high: int) -> int:
    """Clamp an integer to [low, high], matching Arduino constrain()."""
    if low > high:
        raise ValueError(f"low ({low}) must be <= high ({high})")
    return max(low, min(high, value))


def arduino_map(
    value: float,
    in_min: float,
    in_max: float,
    out_min: int,
    out_max: int,
) -> int:
    """Linearly map value from [in_min, in_max] to [out_min, out_max] (truncated int)."""
    if in_max == in_min:
        raise ValueError("in_min and in_max must not be equal")
    scaled = (value - in_min) * (out_max - out_min) / (in_max - in_min) + out_min
    return int(scaled)


def lm35_adc_to_celsius(
    raw_adc: int,
    vref_volts: float = 5.0,
    adc_max: int = 1023,
) -> float:
    """Convert a 10-bit Arduino Uno ADC reading from an LM35 into degrees Celsius."""
    if not (0 <= raw_adc <= adc_max):
        raise ValueError(f"raw_adc must be between 0 and {adc_max}, got {raw_adc}")
    if vref_volts <= 0:
        raise ValueError(f"vref_volts must be positive, got {vref_volts}")
    volts = raw_adc * (vref_volts / adc_max)
    return volts * 100.0


def celsius_to_lm35_adc(
    temp_c: float,
    vref_volts: float = 5.0,
    adc_max: int = 1023,
) -> int:
    """Convert temperature in Celsius to the nearest 10-bit LM35 ADC reading."""
    if temp_c < 0:
        raise ValueError("Basic LM35 configuration only measures >= 0°C")
    volts = temp_c / 100.0
    raw = round(volts * adc_max / vref_volts)
    return constrain(raw, 0, adc_max)


def compute_fan_pwm(
    temp_c: float,
    config: SmartHomeConfig | None = None,
    fan_currently_on: bool = False,
) -> int:
    """Calculate the D9 PWM duty cycle (0 or [pwm_min, pwm_max]) for the DC fan."""
    cfg = config or SmartHomeConfig()
    if cfg.hysteresis_c < 0:
        raise ValueError("hysteresis_c must be >= 0")

    turn_off_threshold = cfg.temp_threshold_c - cfg.hysteresis_c
    should_run = (
        temp_c >= cfg.temp_threshold_c
        if not fan_currently_on
        else temp_c >= turn_off_threshold
    )
    if not should_run:
        return 0

    mapped = arduino_map(
        temp_c,
        cfg.temp_threshold_c,
        cfg.temp_max_c,
        cfg.pwm_min,
        cfg.pwm_max,
    )
    return constrain(mapped, cfg.pwm_min, cfg.pwm_max)


class SmartHomeController:
    """Stateful reference model of the Smart Energy Saving Home controller."""

    def __init__(self, config: SmartHomeConfig | None = None) -> None:
        self.config = config or SmartHomeConfig()
        self.lights_on: bool = False
        self.fan_pwm: int = 0
        self.last_motion_ms: int | None = None
        self._last_step_ms: int | None = None
        self.energy_saved_wh: float = 0.0

    @staticmethod
    def _elapsed_uint32(now_ms: int, past_ms: int) -> int:
        return (now_ms - past_ms) & UINT32_MASK

    def step(self, now_ms: int, pir_high: bool, temp_c: float) -> StepSnapshot:
        """Advance the controller state at `now_ms` given PIR and temperature inputs."""
        now_u32 = now_ms & UINT32_MASK

        # Accumulate energy saved over the interval since the previous step
        if self._last_step_ms is not None:
            dt_hours = self._elapsed_uint32(now_u32, self._last_step_ms) / 3_600_000.0
            saved_light_w = 0.0 if self.lights_on else self.config.led_array_watts
            fan_duty = self.fan_pwm / 255.0
            saved_fan_w = (1.0 - fan_duty) * self.config.fan_max_watts
            self.energy_saved_wh += (saved_light_w + saved_fan_w) * dt_hours

        # --- Smart Light (PIR HC-SR501) ---
        if pir_high:
            self.lights_on = True
            self.last_motion_ms = now_u32
        elif (
            self.lights_on
            and self.last_motion_ms is not None
            and self._elapsed_uint32(now_u32, self.last_motion_ms)
            > self.config.motion_timeout_ms
        ):
            self.lights_on = False

        # --- Smart Fan (LM35 + TIP122 PWM) ---
        self.fan_pwm = compute_fan_pwm(
            temp_c,
            config=self.config,
            fan_currently_on=self.fan_pwm > 0,
        )
        self._last_step_ms = now_u32

        return StepSnapshot(
            timestamp_ms=now_u32,
            temp_c=temp_c,
            lights_on=self.lights_on,
            fan_pwm=self.fan_pwm,
            fan_on=self.fan_pwm > 0,
            energy_saved_wh=round(self.energy_saved_wh, 6),
        )


def run_demo() -> None:
    """Run a short deterministic scenario and print Serial-style telemetry."""
    ctrl = SmartHomeController()
    timeline = [
        (0, False, 25.0),
        (2_000, True, 28.0),
        (8_000, False, 32.0),
        (13_000, False, 40.0),
        (20_000, False, 27.0),
    ]
    print("=== Smart Home Reference Simulator ===")
    for ts, pir, temp in timeline:
        snap = ctrl.step(ts, pir, temp)
        print(
            f"t={snap.timestamp_ms:6d}ms | PIR={int(pir)} | TEMP={snap.temp_c:4.1f}C "
            f"| LIGHT={'ON ' if snap.lights_on else 'OFF'} | FAN_PWM={snap.fan_pwm:3d} "
            f"| SAVED={snap.energy_saved_wh:.5f} Wh"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deterministic Python reference simulator for Smart-Home-Automation."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a sample timeline demonstrating PIR timeout and PWM fan control.",
    )
    args = parser.parse_args()
    if args.demo:
        run_demo()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
