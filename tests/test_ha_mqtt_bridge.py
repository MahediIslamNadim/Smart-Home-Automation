"""Unit tests for tools/ha_mqtt_bridge.py."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import ha_mqtt_bridge as bridge


class TestHAMQTTBridge(unittest.TestCase):
    def test_calibrate_lm35_default_5v_and_internal_1v1(self) -> None:
        # 62 / 1023 * 5000 / 10 = 30.303...
        self.assertAlmostEqual(bridge.calibrate_lm35_adc(62, vref_volts=5.0), 30.30, places=2)
        # 279 / 1023 * 1100 / 10 = 30.00
        self.assertAlmostEqual(bridge.calibrate_lm35_adc(279, vref_volts=1.1), 30.00, places=2)
        # With offset
        self.assertAlmostEqual(
            bridge.calibrate_lm35_adc(279, vref_volts=1.1, offset_c=-0.5), 29.50, places=2
        )

    def test_calibrate_lm35_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            bridge.calibrate_lm35_adc(-1)
        with self.assertRaises(ValueError):
            bridge.calibrate_lm35_adc(1024)
        with self.assertRaises(ValueError):
            bridge.calibrate_lm35_adc(True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            bridge.calibrate_lm35_adc(100, vref_volts=0.0)

    def test_parse_serial_line_json(self) -> None:
        line = '{"pir": 1, "temp_c": 32.4, "led": 1, "fan_pwm": 204, "saved_wh": 4.25}'
        frame = bridge.parse_serial_line(line)
        self.assertIsNotNone(frame)
        assert frame is not None
        self.assertTrue(frame.pir_motion)
        self.assertEqual(frame.temp_c, 32.4)
        self.assertTrue(frame.light_on)
        self.assertEqual(frame.fan_pwm, 204)
        self.assertEqual(frame.fan_percent, 80)
        self.assertEqual(frame.saved_wh, 4.25)
        self.assertTrue(frame.sensor_healthy)
        self.assertAlmostEqual(frame.estimated_power_w, 1.5, places=2)

    def test_parse_serial_line_key_value_and_percentage_fan(self) -> None:
        frame = bridge.parse_serial_line("PIR:0 TEMP:27.5C LED:OFF FAN:50%")
        self.assertIsNotNone(frame)
        assert frame is not None
        self.assertFalse(frame.pir_motion)
        self.assertEqual(frame.temp_c, 27.5)
        self.assertFalse(frame.light_on)
        self.assertEqual(frame.fan_pwm, 128)
        self.assertEqual(frame.fan_percent, 50)
        self.assertTrue(frame.sensor_healthy)

    def test_parse_serial_line_detects_floating_lm35_fault(self) -> None:
        frame = bridge.parse_serial_line("PIR:1 TEMP:145.0C LED:ON FAN:255")
        self.assertIsNotNone(frame)
        assert frame is not None
        self.assertFalse(frame.sensor_healthy)
        self.assertTrue(any("outside indoor sanity bounds" in w for w in frame.warnings))

    def test_parse_serial_line_ignores_comments_and_rejects_incomplete(self) -> None:
        self.assertIsNone(bridge.parse_serial_line(""))
        self.assertIsNone(bridge.parse_serial_line("# Booting Smart Home Uno..."))
        self.assertIsNone(bridge.parse_serial_line("System initialized."))
        with self.assertRaises(ValueError):
            bridge.parse_serial_line("PIR:1 TEMP:29.0C")

    def test_build_ha_discovery_messages_schema(self) -> None:
        msgs = bridge.build_ha_discovery_messages(device_id="room 01!")
        self.assertEqual(len(msgs), 5)
        topics = [t for t, _ in msgs]
        self.assertIn("homeassistant/binary_sensor/room_01_/occupancy/config", topics)
        self.assertIn("homeassistant/sensor/room_01_/temperature/config", topics)
        unique_ids = [p["unique_id"] for _, p in msgs]
        self.assertEqual(len(set(unique_ids)), 5)
        for _, payload in msgs:
            self.assertEqual(payload["state_topic"], "smart_home_uno/room_01_/state")
            self.assertIn("device", payload)

    def test_cli_demo_and_file_modes(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = bridge.main(["--demo"])
        self.assertEqual(rc, 0)
        demo_out = json.loads(buf.getvalue())
        self.assertEqual(demo_out["discovery_count"], 5)
        self.assertEqual(demo_out["sample_state"]["fan_percent"], 80)

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tmp:
            tmp.write("# header\nPIR:1 TEMP:30.5C LED:ON FAN:100%\n")
            tmp_path = tmp.name

        try:
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = bridge.main(["--file", tmp_path])
            self.assertEqual(rc2, 0)
            file_out = json.loads(buf2.getvalue())
            self.assertEqual(file_out["frames_parsed"], 1)
            self.assertEqual(file_out["frames"][0]["fan_pwm"], 255)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
