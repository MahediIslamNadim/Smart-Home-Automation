"""Automated verification suite for Smart-Home-Automation."""

from pathlib import Path
import unittest

from simulator.smart_home_model import (
    SmartHomeConfig,
    SmartHomeController,
    celsius_to_lm35_adc,
    compute_fan_pwm,
    lm35_adc_to_celsius,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestLM35Conversion(unittest.TestCase):
    def test_known_adc_temperatures(self) -> None:
        self.assertAlmostEqual(lm35_adc_to_celsius(0), 0.0, places=3)
        self.assertAlmostEqual(lm35_adc_to_celsius(51), 24.9267, places=2)
        self.assertAlmostEqual(lm35_adc_to_celsius(61), 29.8143, places=2)
        self.assertAlmostEqual(lm35_adc_to_celsius(102), 49.8534, places=2)

    def test_roundtrip_celsius_to_adc(self) -> None:
        raw = celsius_to_lm35_adc(30.0)
        self.assertEqual(raw, 61)
        self.assertAlmostEqual(lm35_adc_to_celsius(raw), 30.0, delta=0.5)

    def test_invalid_adc_raises(self) -> None:
        with self.assertRaises(ValueError):
            lm35_adc_to_celsius(-1)
        with self.assertRaises(ValueError):
            lm35_adc_to_celsius(1024)


class TestFanPWMControl(unittest.TestCase):
    def test_threshold_and_pwm_mapping(self) -> None:
        self.assertEqual(compute_fan_pwm(29.9), 0)
        self.assertEqual(compute_fan_pwm(30.0), 100)
        self.assertEqual(compute_fan_pwm(40.0), 177)
        self.assertEqual(compute_fan_pwm(50.0), 255)
        self.assertEqual(compute_fan_pwm(65.0), 255)  # clamped

    def test_hysteresis_prevents_chatter(self) -> None:
        cfg = SmartHomeConfig(temp_threshold_c=30.0, hysteresis_c=2.0)
        # Off below 30C initially
        self.assertEqual(compute_fan_pwm(29.0, cfg, fan_currently_on=False), 0)
        # Stays ON at 29C once running (above 28C turn-off threshold)
        self.assertEqual(compute_fan_pwm(29.0, cfg, fan_currently_on=True), 100)
        # Turns OFF below 28C
        self.assertEqual(compute_fan_pwm(27.9, cfg, fan_currently_on=True), 0)


class TestSmartHomeController(unittest.TestCase):
    def test_pir_motion_and_10s_timeout(self) -> None:
        ctrl = SmartHomeController()
        s0 = ctrl.step(0, pir_high=False, temp_c=25.0)
        self.assertFalse(s0.lights_on)
        self.assertEqual(s0.fan_pwm, 0)

        s1 = ctrl.step(1_000, pir_high=True, temp_c=25.0)
        self.assertTrue(s1.lights_on)

        # Still ON at exactly 10,000 ms elapsed (strict > timeout matches sketch)
        s2 = ctrl.step(11_000, pir_high=False, temp_c=25.0)
        self.assertTrue(s2.lights_on)

        # Turns OFF after > 10,000 ms with no motion
        s3 = ctrl.step(11_001, pir_high=False, temp_c=25.0)
        self.assertFalse(s3.lights_on)

    def test_uint32_millis_rollover_safety(self) -> None:
        ctrl = SmartHomeController()
        near_max = 0xFFFF_FFF0  # 16 ms before 32-bit wrap
        ctrl.step(near_max, pir_high=True, temp_c=26.0)
        # 5,000 ms later (wrapped past 0) -> lights should remain ON
        s_mid = ctrl.step(near_max + 5_000, pir_high=False, temp_c=26.0)
        self.assertTrue(s_mid.lights_on)
        # 10,500 ms later (wrapped past 0) -> lights should turn OFF
        s_end = ctrl.step(near_max + 10_500, pir_high=False, temp_c=26.0)
        self.assertFalse(s_end.lights_on)

    def test_energy_savings_accumulates_when_idle(self) -> None:
        ctrl = SmartHomeController()
        ctrl.step(0, pir_high=False, temp_c=24.0)
        # 1 hour completely idle should save 9W + 5W = 14 Wh
        snap = ctrl.step(3_600_000, pir_high=False, temp_c=24.0)
        self.assertAlmostEqual(snap.energy_saved_wh, 14.0, places=4)


class TestRepositoryIntegrity(unittest.TestCase):
    def test_github_pages_index_entrypoint(self) -> None:
        index_html = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("smart_home_working_Simulation.html", index_html)
        self.assertIn("Arduino%20Uno%20Circuit%20Diagram.jpeg", index_html)
        self.assertIn('http-equiv="refresh"', index_html)

    def test_core_repo_assets_present(self) -> None:
        self.assertTrue((REPO_ROOT / "smart_home_working_Simulation.html").is_file())
        self.assertTrue((REPO_ROOT / "Arduino Uno Circuit Diagram.jpeg").is_file())
        license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)

    def test_hardware_safety_guide_covers_key_components(self) -> None:
        guide = (
            REPO_ROOT / "hardware" / "HARDWARE_SAFETY_AND_CALIBRATION.md"
        ).read_text(encoding="utf-8")
        for token in ("1N4007", "TIP122", "LM35", "HC-SR501"):
            self.assertIn(token, guide)


if __name__ == "__main__":
    unittest.main()
