// ============================================
//   Smart Energy Saving Home
//   Arduino Uno (PIR HC-SR501 + LM35 + TIP122)
// ============================================

// Pin Definitions
const int PIR_PIN  = 2;
const int LED1     = 3;
const int LED2     = 4;
const int LED3     = 5;
const int FAN_PIN  = 9;   // PWM pin (TIP122 Base via 1k ohm resistor)
const int LM35_PIN = A0;

// Settings
const float TEMP_ON_THRESHOLD  = 30.0f;  // Fan turns ON at or above 30.0 C
const float TEMP_OFF_THRESHOLD = 29.0f;  // Hysteresis: turns OFF below 29.0 C
const float TEMP_MAX           = 50.0f;  // Full PWM speed temperature
const int   PWM_MIN            = 100;    // Minimum PWM to overcome motor stall
const int   PWM_MAX            = 255;
const int   LM35_SAMPLES       = 8;      // Averaging samples to reduce ADC noise

const unsigned long MOTION_TIMEOUT_MS       = 10000UL;  // 10 seconds
const unsigned long TEMP_SAMPLE_INTERVAL_MS = 500UL;    // 0.5 seconds

// State
bool lightOn = false;
bool fanOn   = false;
unsigned long lastMotionTime = 0;
unsigned long lastTempSample = 0;

void setLights(bool state) {
  int level = state ? HIGH : LOW;
  digitalWrite(LED1, level);
  digitalWrite(LED2, level);
  digitalWrite(LED3, level);
}

float readTemperatureC() {
  long sum = 0;
  for (int i = 0; i < LM35_SAMPLES; i++) {
    sum += analogRead(LM35_PIN);
  }
  float avgRaw = (float)sum / (float)LM35_SAMPLES;
  float volts  = avgRaw * (5.0f / 1024.0f);
  return volts * 100.0f;
}

void setup() {
  Serial.begin(9600);

  pinMode(PIR_PIN, INPUT);
  pinMode(LED1, OUTPUT);
  pinMode(LED2, OUTPUT);
  pinMode(LED3, OUTPUT);
  pinMode(FAN_PIN, OUTPUT);

  // Start with all loads OFF
  setLights(false);
  analogWrite(FAN_PIN, 0);

  Serial.println(F("=== Smart Home System Ready ==="));
  delay(2000);  // Initial PIR stabilization
}

void loop() {
  unsigned long now = millis();

  // --- Smart Light (non-blocking PIR check) ---
  if (digitalRead(PIR_PIN) == HIGH) {
    lastMotionTime = now;
    if (!lightOn) {
      lightOn = true;
      setLights(true);
      Serial.println(F("[LIGHT] Motion detected -> ON"));
    }
  } else if (lightOn && (now - lastMotionTime >= MOTION_TIMEOUT_MS)) {
    lightOn = false;
    setLights(false);
    Serial.println(F("[LIGHT] Timeout 10s -> OFF"));
  }

  // --- Smart Fan (non-blocking periodic LM35 sampling with hysteresis) ---
  if (now - lastTempSample >= TEMP_SAMPLE_INTERVAL_MS) {
    lastTempSample = now;
    float tempC = readTemperatureC();

    Serial.print(F("[TEMP] "));
    Serial.print(tempC, 1);
    Serial.println(F(" C"));

    if (!fanOn && tempC >= TEMP_ON_THRESHOLD) {
      fanOn = true;
    } else if (fanOn && tempC < TEMP_OFF_THRESHOLD) {
      fanOn = false;
    }

    if (fanOn) {
      float ratio = (tempC - TEMP_ON_THRESHOLD) / (TEMP_MAX - TEMP_ON_THRESHOLD);
      int speed = (int)(PWM_MIN + ratio * (PWM_MAX - PWM_MIN) + 0.5f);
      speed = constrain(speed, PWM_MIN, PWM_MAX);
      analogWrite(FAN_PIN, speed);
      Serial.print(F("[FAN] ON PWM="));
      Serial.println(speed);
    } else {
      analogWrite(FAN_PIN, 0);
      Serial.println(F("[FAN] OFF"));
    }
  }
}
