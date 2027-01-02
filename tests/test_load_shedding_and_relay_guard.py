import unittest

from tools.load_shedding_and_relay_guard import (
    ApplianceLoad,
    LoadSheddingController,
    RelayGuard,
)


class TestRelayGuard(unittest.TestCase):
    def test_dwell_suppression_prevents_chatter(self):
        guard = RelayGuard(min_dwell_s=5.0)
        guard.register_channel("fan_relay")

        first = guard.request_state("fan_relay", True, now_s=10.0)
        self.assertTrue(first["switched"])
        self.assertEqual(first["cycles"], 1)

        chatter = guard.request_state("fan_relay", False, now_s=12.5)
        self.assertFalse(chatter["switched"])
        self.assertEqual(chatter["reason"], "dwell_suppressed")
        self.assertEqual(chatter["retry_after_s"], 2.5)

        after_dwell = guard.request_state("fan_relay", False, now_s=15.0)
        self.assertTrue(after_dwell["switched"])
        self.assertEqual(after_dwell["cycles"], 2)

    def test_wear_report_flags_replacement_threshold(self):
        guard = RelayGuard(min_dwell_s=1.0, warn_remaining_pct=15.0)
        guard.register_channel("light_relay", rated_cycles=1000, initial_cycles=860)
        report = guard.wear_report("light_relay")
        self.assertEqual(report["remaining_pct"], 14.0)
        self.assertTrue(report["needs_replacement"])


class TestLoadSheddingController(unittest.TestCase):
    def setUp(self):
        self.loads = [
            ApplianceLoad("led_light", watts=15.0, priority=1),
            ApplianceLoad("wifi_router", watts=12.0, priority=1),
            ApplianceLoad("ceiling_fan", watts=75.0, priority=2),
            ApplianceLoad("water_heater", watts=1500.0, priority=3),
        ]
        self.ctrl = LoadSheddingController(self.loads, brownout_voltage_v=185.0)

    def test_normal_grid_keeps_all_loads(self):
        res = self.ctrl.select_active_loads(mains_voltage_v=225.0, on_ips_backup=False)
        self.assertEqual(res["mode"], "normal_grid")
        self.assertEqual(len(res["active"]), 4)
        self.assertEqual(res["shed"], [])
        self.assertEqual(res["total_watts"], 1602.0)

    def test_ips_backup_sheds_heavy_load_and_respects_watt_budget(self):
        res = self.ctrl.select_active_loads(
            mains_voltage_v=0.0, on_ips_backup=True, max_ips_watts=100.0
        )
        self.assertEqual(res["mode"], "ips_backup")
        self.assertIn("led_light", res["active"])
        self.assertIn("wifi_router", res["active"])
        self.assertIn("water_heater", res["shed"])
        self.assertIn("ceiling_fan", res["shed"])
        self.assertEqual(res["total_watts"], 27.0)

    def test_brownout_sheds_priority_3_load(self):
        res = self.ctrl.select_active_loads(mains_voltage_v=170.0, on_ips_backup=False)
        self.assertEqual(res["mode"], "brownout")
        self.assertEqual(res["shed"], ["water_heater"])
        self.assertEqual(res["total_watts"], 102.0)

    def test_ips_runtime_estimation(self):
        hours = LoadSheddingController.estimate_ips_runtime_hours(
            battery_ah=150.0, battery_voltage_v=12.0, active_watts=102.0
        )
        self.assertEqual(hours, 12.0)


if __name__ == "__main__":
    unittest.main()
