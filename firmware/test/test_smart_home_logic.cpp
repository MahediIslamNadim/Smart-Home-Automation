#include "../include/smart_home_logic.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <limits>

using smart_home::ControllerConfig;
using smart_home::SmartHomeLogic;
using smart_home::lm35_raw_to_celsius;

static void test_lm35_conversion() {
    ControllerConfig cfg;
    assert(std::fabs(lm35_raw_to_celsius(0.0f, cfg) - 0.0f) < 1e-4f);
    assert(std::fabs(lm35_raw_to_celsius(102.4f, cfg) - 50.0f) < 0.05f);
    assert(std::isnan(lm35_raw_to_celsius(std::numeric_limits<float>::quiet_NaN(), cfg)));
}

static void test_pir_motion_and_uint32_rollover() {
    SmartHomeLogic ctrl;
    const uint32_t near_wrap = 0xFFFFFFF0UL;

    auto s1 = ctrl.step(near_wrap, true, 25.0f);
    assert(s1.lights_on);
    assert(!s1.fan_on);
    assert(s1.fan_pwm == 0);

    // 5000 ms after wrap -> still ON
    auto s2 = ctrl.step(static_cast<uint32_t>(near_wrap + 5000UL), false, 25.0f);
    assert(s2.lights_on);

    // 10000 ms after wrap -> turns OFF
    auto s3 = ctrl.step(static_cast<uint32_t>(near_wrap + 10000UL), false, 25.0f);
    assert(!s3.lights_on);
}

static void test_fan_hysteresis_and_pwm_scaling() {
    SmartHomeLogic ctrl;

    // Below 30 C -> OFF
    auto s1 = ctrl.step(0, false, 29.5f);
    assert(!s1.fan_on && s1.fan_pwm == 0);

    // Reaches 30 C -> ON at pwm_min (100)
    auto s2 = ctrl.step(500, false, 30.0f);
    assert(s2.fan_on && s2.fan_pwm == 100);

    // Drops to 29.2 C (inside hysteresis band) -> stays ON at pwm_min
    auto s3 = ctrl.step(1000, false, 29.2f);
    assert(s3.fan_on && s3.fan_pwm == 100);

    // Rises to 50 C -> full speed (255)
    auto s4 = ctrl.step(1500, false, 50.0f);
    assert(s4.fan_on && s4.fan_pwm == 255);

    // Drops below 29 C -> OFF
    auto s5 = ctrl.step(2000, false, 28.9f);
    assert(!s5.fan_on && s5.fan_pwm == 0);
}

static void test_sensor_fault_failsafe() {
    SmartHomeLogic ctrl;
    auto on = ctrl.step(0, true, 40.0f);
    assert(on.fan_on && on.fan_pwm > 100 && !on.sensor_fault);

    // Reversed/disconnected LM35 producing NaN or >125 C must fail-safe fan OFF
    auto fault_nan = ctrl.step(500, false, std::numeric_limits<float>::quiet_NaN());
    assert(fault_nan.sensor_fault);
    assert(!fault_nan.fan_on && fault_nan.fan_pwm == 0);

    auto fault_high = ctrl.step(1000, false, 200.0f);
    assert(fault_high.sensor_fault);
    assert(!fault_high.fan_on && fault_high.fan_pwm == 0);
}

int main() {
    test_lm35_conversion();
    test_pir_motion_and_uint32_rollover();
    test_fan_hysteresis_and_pwm_scaling();
    test_sensor_fault_failsafe();
    std::cout << "All 4 C++17 SmartHomeLogic firmware tests passed.\n";
    return 0;
}
