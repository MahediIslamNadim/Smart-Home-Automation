# Smart-Home-Automation
Smart Energy Saving Smart Home automation system.

# 🏠 Smart Energy Saving Home

> **ষষ্ঠ শ্রেণীর বিজ্ঞান প্রজেক্ট** — Arduino দিয়ে তৈরি একটি স্মার্ট হোম সিস্টেম যা PIR Motion Sensor এবং Temperature Sensor ব্যবহার করে বিদ্যুৎ সাশ্রয় করে।

---

## 📋 প্রজেক্ট পরিচিতি

এই প্রজেক্টে একটি Arduino Uno ব্যবহার করে দুটি স্মার্ট সিস্টেম তৈরি করা হয়েছে:

1. **স্মার্ট লাইট সিস্টেম** — PIR Motion Sensor দিয়ে রুমে মানুষ থাকলে লাইট ON, না থাকলে লাইট OFF
2. **স্মার্ট ফ্যান সিস্টেম** — LM35 Temperature Sensor দিয়ে তাপমাত্রা বেশি হলে ফ্যান ON, কম হলে OFF

---

## ✨ Features

- 🔦 PIR sensor দিয়ে automatic light control
- 🌡️ Temperature-based automatic fan speed control (PWM)
- ⚡ Real-time energy saving tracking
- 📊 Live simulation dashboard (browser-এ চলে)
- 🖥️ Serial Monitor-style system log
- 🌙 Dark theme premium UI

---

## 🛒 প্রয়োজনীয় Components

| Component | Model | Quantity | কাজ |
|-----------|-------|----------|-----|
| Microcontroller | Arduino Uno | 1 | সব কিছু নিয়ন্ত্রণ করে |
| Motion Sensor | PIR HC-SR501 | 1 | মানুষ detect করে |
| Temperature Sensor | LM35 | 1 | তাপমাত্রা মাপে |
| LED Light | 5mm LED | 2–3 | রুমের আলো |
| Resistor | 220Ω | 3 | LED-এর জন্য |
| Transistor | TIP122 | 1 | ফ্যান চালানোর জন্য |
| Resistor | 1kΩ | 1 | Transistor Base-এর জন্য |
| DC Fan | Mini 5V Fan | 1 | রুম ঠান্ডা রাখে |
| Jumper Wires | Male-to-Male | 20+ | সংযোগের জন্য |
| Breadboard | Standard | 1 | Circuit তৈরির জন্য |

---

## 🔌 Circuit সংযোগ

### Smart Light System (PIR + LED)

```
PIR Sensor (HC-SR501)
├── VCC  ──────────────── Arduino 5V
├── GND  ──────────────── Arduino GND
└── OUT  ──────────────── Arduino D2

LED Lights
├── LED+ ── 220Ω ────── Arduino D3 (LED 1)
├── LED+ ── 220Ω ────── Arduino D4 (LED 2)
├── LED+ ── 220Ω ────── Arduino D5 (LED 3)
└── LED- ──────────────── Arduino GND
```

### Smart Fan System (LM35 + TIP122 + Fan)

```
LM35 Temperature Sensor
├── VCC  ──────────────── Arduino 5V
├── GND  ──────────────── Arduino GND
└── OUT  ──────────────── Arduino A0

TIP122 Transistor
├── Base      ── 1kΩ ─── Arduino D9 (PWM)
├── Collector ──────────── Fan  (–) Negative
└── Emitter   ──────────── Arduino GND

DC Fan
├── (+) Positive ──────── Arduino 5V
└── (–) Negative ──────── TIP122 Collector
```

---

## 💻 Arduino Code

```cpp
// ============================================
//   Smart Energy Saving Home
//   Class 6 Science Project
// ============================================

// Pin Definitions
const int PIR_PIN  = 2;
const int LED1     = 3;
const int LED2     = 4;
const int LED3     = 5;
const int FAN_PIN  = 9;   // PWM pin
const int LM35_PIN = A0;

// Settings
const float TEMP_THRESHOLD = 30.0;   // °C
const int   MOTION_TIMEOUT = 10000;  // 10 seconds

// Variables
bool motionDetected = false;
unsigned long lastMotionTime = 0;

void setup() {
  Serial.begin(9600);
  pinMode(PIR_PIN, INPUT);
  pinMode(LED1, OUTPUT);
  pinMode(LED2, OUTPUT);
  pinMode(LED3, OUTPUT);
  pinMode(FAN_PIN, OUTPUT);

  // সব বন্ধ করে শুরু
  digitalWrite(LED1, LOW);
  digitalWrite(LED2, LOW);
  digitalWrite(LED3, LOW);
  analogWrite(FAN_PIN, 0);

  Serial.println("=== Smart Home System Ready ===");
  delay(2000); // PIR warm-up
}

void loop() {
  // --- Smart Light ---
  int pirValue = digitalRead(PIR_PIN);

  if (pirValue == HIGH) {
    motionDetected = true;
    lastMotionTime = millis();
    digitalWrite(LED1, HIGH);
    digitalWrite(LED2, HIGH);
    digitalWrite(LED3, HIGH);
    Serial.println("[LIGHT] Motion → ON");
  }

  if (motionDetected && (millis() - lastMotionTime > MOTION_TIMEOUT)) {
    motionDetected = false;
    digitalWrite(LED1, LOW);
    digitalWrite(LED2, LOW);
    digitalWrite(LED3, LOW);
    Serial.println("[LIGHT] Timeout → OFF");
  }

  // --- Smart Fan ---
  int   raw   = analogRead(LM35_PIN);
  float volts = raw * (5.0 / 1023.0);
  float tempC = volts * 100.0;

  Serial.print("[TEMP] ");
  Serial.print(tempC, 1);
  Serial.println("°C");

  if (tempC >= TEMP_THRESHOLD) {
    int speed = map(tempC, TEMP_THRESHOLD, 50, 100, 255);
    speed = constrain(speed, 100, 255);
    analogWrite(FAN_PIN, speed);
    Serial.print("[FAN] ON PWM=");
    Serial.println(speed);
  } else {
    analogWrite(FAN_PIN, 0);
    Serial.println("[FAN] OFF");
  }

  delay(500);
}
```

---

## 📁 ফাইল Structure

```
Smart-Energy-Saving-Home/
│
├── README.md                    ← এই ফাইল
├── smart_home_premium.html      ← Browser Simulation (Premium UI)
└── arduino_code/
    └── smart_home.ino           ← Arduino Source Code
```

---

## 🚀 কিভাবে চালাবে

### Simulation চালানো (Browser)

1. `smart_home_premium.html` ফাইলটি যেকোনো browser-এ open করো
2. **"মানুষ প্রবেশ করল"** বাটনে click করলে লাইট জ্বলবে, ১০ সেকেন্ড পর নিজে নিজে বন্ধ হবে
3. **Temperature Slider** বাড়ালে ৩০°C এর উপরে গেলে ফ্যান চালু হবে

### Real Arduino-তে চালানো

1. [Arduino IDE](https://www.arduino.cc/en/software) download করো
2. সার্কিট উপরের diagram অনুযায়ী তৈরি করো
3. `smart_home.ino` ফাইলটি Arduino IDE-তে open করো
4. Arduino Uno-কে USB দিয়ে computer-এ connect করো
5. **Upload** বাটন চাপো
6. Serial Monitor খুলে দেখো (Baud rate: 9600)

---

## ⚙️ কিভাবে কাজ করে

### Smart Light Logic

```
PIR Sensor → মানুষ detect করলে D2 = HIGH
    ↓
Arduino → LED [D3, D4, D5] = ON
    ↓
১০ সেকেন্ড কেউ না থাকলে → LED = OFF
    ↓
বিদ্যুৎ সাশ্রয় ✅
```

### Smart Fan Logic

```
LM35 Sensor → তাপমাত্রা → A0 pin → Analog Value
    ↓
Arduino → Voltage → Temperature (°C) convert
    ↓
Temperature > 30°C → TIP122 Transistor → Fan ON (PWM speed)
Temperature ≤ 30°C → Fan OFF
    ↓
বিদ্যুৎ সাশ্রয় ✅
```

---

## 📐 LM35 Temperature Calculation

```
Analog Value  → Voltage  → Temperature

voltage = analogValue × (5.0 ÷ 1023)
tempC   = voltage × 100

উদাহরণ:
  analogValue = 102
  voltage     = 102 × (5.0 ÷ 1023) = 0.498V
  tempC       = 0.498 × 100 = 49.8°C
```

---

## 🎯 প্রজেক্টের উদ্দেশ্য

| লক্ষ্য | বিবরণ |
|--------|-------|
| বিদ্যুৎ সাশ্রয় | অপ্রয়োজনীয় সময়ে লাইট ও ফ্যান বন্ধ রাখা |
| Automation | মানুষের হাত ছাড়াই সব কিছু চলে |
| Smart Living | Sensor দিয়ে পরিবেশ বুঝে সিদ্ধান্ত নেওয়া |
| IoT শেখা | Arduino ও Electronics এর হাতে-কলমে অভিজ্ঞতা |

---

## 👨‍🔬 তৈরিকারক

**ষষ্ঠ শ্রেণী বিজ্ঞান প্রজেক্ট**
Simulation UI powered by HTML · CSS · JavaScript
Hardware powered by Arduino Uno

---

## 📄 License

This project is made for educational purposes.
Feel free to use, modify, and learn from it! 🚀
