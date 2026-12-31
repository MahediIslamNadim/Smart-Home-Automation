"""Unit tests for tools/serial_telemetry_analyzer.py."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.serial_telemetry_analyzer import analyze_serial_log, main  # noqa: E402

SAMPLE_LOG = """
=== Smart Home System Ready ===
[TEMP] 27.5°C
[FAN] OFF
[LIGHT] Motion detected -> ON
[TEMP] 30.2 C
[FAN] ON PWM=102
[TEMP] 40.0°C
[FAN] ON PWM=177
[LIGHT] Timeout 10s -> OFF
[TEMP] 28.4 C
[FAN] OFF
"""


class SerialTelemetryAnalyzerTests(unittest.TestCase):
    def test_parses_temperature_fan_light_and_transitions(self) -> None:
        report = analyze_serial_log(SAMPLE_LOG, sample_interval_s=1.0)
        self.assertEqual(report.samples, 4)
        self.assertEqual(report.duration_seconds, 4.0)
        self.assertEqual(report.min_temp_c, 27.5)
        self.assertEqual(report.max_temp_c, 40.0)
        self.assertEqual(report.light_on_events, 1)
        self.assertEqual(report.light_off_events, 1)
        self.assertEqual(report.fan_on_samples, 2)
        self.assertEqual(report.fan_off_samples, 2)
        self.assertEqual(report.fan_state_transitions, 2)  # OFF->ON, ON->OFF
        self.assertGreater(report.estimated_saved_wh, 0.0)
        self.assertGreater(report.estimated_saved_bdt, 0.0)

    def test_empty_log_returns_zeroed_report(self) -> None:
        report = analyze_serial_log("")
        self.assertEqual(report.samples, 0)
        self.assertIsNone(report.avg_temp_c)
        self.assertEqual(report.estimated_saved_wh, 0.0)

    def test_invalid_parameters_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            analyze_serial_log(SAMPLE_LOG, sample_interval_s=0)
        with self.assertRaises(ValueError):
            analyze_serial_log(SAMPLE_LOG, led_watts=-1.0)

    def test_cli_json_and_missing_file_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "serial.log"
            log_path.write_text(SAMPLE_LOG, encoding="utf-8")
            self.assertEqual(main([str(log_path), "--json"]), 0)
            self.assertEqual(main([str(Path(tmpdir) / "missing.log")]), 2)


if __name__ == "__main__":
    unittest.main()
