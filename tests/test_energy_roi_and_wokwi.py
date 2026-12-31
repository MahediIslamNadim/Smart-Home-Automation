"""Unit tests for analytics/energy_roi_calculator.py and wokwi/diagram.json."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from analytics.energy_roi_calculator import (  # noqa: E402
    HardwarePowerProfile,
    RoomUsageProfile,
    calculate_progressive_bill_bdt,
    estimate_energy_roi,
    main,
)


class TestProgressiveTariff(unittest.TestCase):
    def test_first_and_second_slab_billing(self) -> None:
        # 50 kWh entirely in first slab @ 5.26 BDT/kWh
        self.assertAlmostEqual(calculate_progressive_bill_bdt(50.0), 263.0, places=2)
        # 100 kWh = 75 * 5.26 (394.50) + 25 * 7.20 (180.00) = 574.50
        self.assertAlmostEqual(calculate_progressive_bill_bdt(100.0), 574.50, places=2)

    def test_zero_and_negative_kwh(self) -> None:
        self.assertEqual(calculate_progressive_bill_bdt(0.0), 0.0)
        with self.assertRaises(ValueError):
            calculate_progressive_bill_bdt(-5.0)


class TestEnergyROIEstimator(unittest.TestCase):
    def test_default_profile_produces_positive_savings_and_payback(self) -> None:
        report = estimate_energy_roi()
        self.assertGreater(report.net_saved_monthly_kwh, 0.0)
        self.assertGreater(report.monthly_savings_bdt, 0.0)
        self.assertGreater(report.annual_co2_saved_kg, 0.0)
        self.assertIsNotNone(report.payback_months)
        assert report.payback_months is not None
        self.assertGreater(report.payback_months, 0.0)
        self.assertGreater(report.efficiency_gain_percent, 30.0)

    def test_controller_overhead_exceeding_savings_returns_none_payback(self) -> None:
        hw = HardwarePowerProfile(
            light_load_watts=1.0,
            fan_max_watts=0.0,
            controller_idle_watts=2.0,
            bom_cost_bdt=1000.0,
        )
        usage = RoomUsageProfile(
            manual_light_hours_per_day=1.0,
            occupied_light_hours_per_day=1.0,
            manual_fan_hours_per_day=0.0,
            hot_hours_per_day=0.0,
        )
        report = estimate_energy_roi(hw, usage)
        self.assertLess(report.net_saved_monthly_kwh, 0.0)
        self.assertIsNone(report.payback_months)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RoomUsageProfile(manual_light_hours_per_day=25.0)
        with self.assertRaises(ValueError):
            RoomUsageProfile(average_pwm_duty_when_hot=1.5)
        with self.assertRaises(ValueError):
            HardwarePowerProfile(bom_cost_bdt=-100.0)

    def test_cli_json_and_text_modes(self) -> None:
        self.assertEqual(main(["--json"]), 0)
        self.assertEqual(main(["--light-watts", "20", "--fan-watts", "60"]), 0)


class TestWokwiDiagramIntegrity(unittest.TestCase):
    def test_wokwi_diagram_matches_arduino_uno_pinout(self) -> None:
        diagram_path = REPO_ROOT / "wokwi" / "diagram.json"
        data = json.loads(diagram_path.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], 1)

        part_ids = {p["id"] for p in data["parts"]}
        for required_id in ("uno", "pir1", "temp1", "led1", "led2", "led3", "fan_pwm_led"):
            self.assertIn(required_id, part_ids)

        endpoints = {ep for conn in data["connections"] for ep in conn[:2]}
        for required_pin in ("uno:2", "uno:3", "uno:4", "uno:5", "uno:9", "uno:A0"):
            self.assertIn(required_pin, endpoints)


if __name__ == "__main__":
    unittest.main()
