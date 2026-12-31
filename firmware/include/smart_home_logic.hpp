#pragma once

#include <cmath>
#include <cstdint>

namespace smart_home {

struct ControllerConfig {
    float temp_on_c = 30.0f;           // Fan turns ON at or above 30.0 C
    float temp_off_c = 29.0f;          // Hysteresis turn-OFF threshold (< 29.0 C)
    float temp_max_c = 50.0f;          // Temperature for maximum PWM speed
    uint8_t pwm_min = 100;             // Minimum PWM to overcome DC fan stall
    uint8_t pwm_max = 255;             // Maximum 8-bit PWM duty cycle
    uint32_t motion_timeout_ms = 10000UL;
    float vref_volts = 5.0f;
    uint16_t adc_steps = 1024;         // 10-bit AVR ADC steps (0..1023)
    float temp_fault_min_c = -10.0f;   // Plausibility floor for LM35
    float temp_fault_max_c = 125.0f;   // Plausibility ceiling for LM35
};

struct ControllerOutputs {
    bool lights_on = false;
    bool fan_on = false;
    uint8_t fan_pwm = 0;
    float temp_c = 0.0f;
    bool sensor_fault = false;
};

inline uint8_t clamp_u8(int value, uint8_t low, uint8_t high) {
    if (value < static_cast<int>(low)) {
        return low;
    }
    if (value > static_cast<int>(high)) {
        return high;
    }
    return static_cast<uint8_t>(value);
}

inline float lm35_raw_to_celsius(float avg_adc, const ControllerConfig& cfg) {
    if (!std::isfinite(avg_adc) || cfg.vref_volts <= 0.0f || cfg.adc_steps == 0) {
        return NAN;
    }
    float clamped = avg_adc;
    if (clamped < 0.0f) {
        clamped = 0.0f;
    }
    const float max_raw = static_cast<float>(cfg.adc_steps - 1U);
    if (clamped > max_raw) {
        clamped = max_raw;
    }
    const float volts = clamped * (cfg.vref_volts / static_cast<float>(cfg.adc_steps));
    return volts * 100.0f;
}

class SmartHomeLogic {
public:
    explicit SmartHomeLogic(const ControllerConfig& cfg = ControllerConfig{}) : cfg_(cfg) {}

    ControllerOutputs step(uint32_t now_ms, bool pir_high, float temp_c) {
        // 1. Non-blocking PIR motion lighting with uint32 rollover-safe subtraction
        if (pir_high) {
            lights_on_ = true;
            last_motion_ms_ = now_ms;
            has_motion_timestamp_ = true;
        } else if (lights_on_ && has_motion_timestamp_) {
            const uint32_t elapsed = static_cast<uint32_t>(now_ms - last_motion_ms_);
            if (elapsed >= cfg_.motion_timeout_ms) {
                lights_on_ = false;
            }
        }

        // 2. Sensor plausibility check (fail-safe: turn fan OFF on NaN/out-of-range)
        const bool fault = !std::isfinite(temp_c) || temp_c < cfg_.temp_fault_min_c ||
                           temp_c > cfg_.temp_fault_max_c;
        if (fault) {
            fan_on_ = false;
            fan_pwm_ = 0;
            return ControllerOutputs{lights_on_, fan_on_, fan_pwm_, temp_c, true};
        }

        // 3. Hysteresis fan control with linear PWM scaling
        if (!fan_on_ && temp_c >= cfg_.temp_on_c) {
            fan_on_ = true;
        } else if (fan_on_ && temp_c < cfg_.temp_off_c) {
            fan_on_ = false;
        }

        if (fan_on_) {
            const float span = cfg_.temp_max_c - cfg_.temp_on_c;
            if (span <= 0.0f) {
                fan_pwm_ = cfg_.pwm_max;
            } else {
                const float ratio = (temp_c - cfg_.temp_on_c) / span;
                const float raw_pwm =
                    static_cast<float>(cfg_.pwm_min) +
                    ratio * static_cast<float>(cfg_.pwm_max - cfg_.pwm_min) + 0.5f;
                fan_pwm_ = clamp_u8(static_cast<int>(raw_pwm), cfg_.pwm_min, cfg_.pwm_max);
            }
        } else {
            fan_pwm_ = 0;
        }

        return ControllerOutputs{lights_on_, fan_on_, fan_pwm_, temp_c, false};
    }

    bool lights_on() const { return lights_on_; }
    bool fan_on() const { return fan_on_; }
    uint8_t fan_pwm() const { return fan_pwm_; }

private:
    ControllerConfig cfg_;
    bool lights_on_ = false;
    bool fan_on_ = false;
    uint8_t fan_pwm_ = 0;
    uint32_t last_motion_ms_ = 0;
    bool has_motion_timestamp_ = false;
};

}  // namespace smart_home
