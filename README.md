# 🏠 Smart Energy Saving Home (`Smart-Home-Automation`)

> **ষষ্ঠ শ্রেণীর বিজ্ঞান প্রজেক্ট** — Arduino Uno দিয়ে তৈরি একটি স্মার্ট হোম সিস্টেম যা PIR Motion Sensor এবং LM35 Temperature Sensor ব্যবহার করে বিদ্যুৎ সাশ্রয় করে।

[![Live Simulation](https://img.shields.io/badge/🚀%20Live%20Simulation-Click%20Here-4d9fff?style=for-the-badge)](https://hilarious-llama-bad1c4.netlify.app/)
[![Circuit Diagram](https://img.shields.io/badge/🔌%20Circuit%20Diagram-View-ffb547?style=for-the-badge)](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/Arduino%20Uno%20Circuit%20Diagram.jpeg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)
[![GitHub](https://img.shields.io/badge/GitHub-MahediIslamNadim-181717?style=for-the-badge&logo=github)](https://github.com/MahediIslamNadim/Smart-Home-Automation)

---

## 🖼️ Circuit Diagram

[![Arduino Uno Circuit Diagram](https://github.com/MahediIslamNadim/Smart-Home-Automation/raw/main/Arduino%20Uno%20Circuit%20Diagram.jpeg)](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/Arduino%20Uno%20Circuit%20Diagram.jpeg)

> ক্লিক করলে full size-এ দেখা যাবে।

---

## 🎮 Live Simulation

> Browser-এ সরাসরি প্রজেক্টটি test করতে নিচের link-এ যাও:

👉 **[Smart Home Working Simulation — Click to view Live Demo](https://hilarious-llama-bad1c4.netlify.app)**

**কিভাবে use করবে:**
- **"মানুষ প্রবেশ করল"** বাটনে click করো → লাইট জ্বলবে, ১০ সেকেন্ড পর নিজে বন্ধ হবে
- **Temperature Slider** ৩০°C এর উপরে নিয়ে যাও → ফ্যান চালু হবে
- **System Log** দেখো — প্রতিটা sensor event record হচ্ছে

---

## 📋 প্রজেক্ট পরিচিতি

এই প্রজেক্টে একটি Arduino Uno ব্যবহার করে দুটি স্মার্ট সিস্টেম তৈরি করা হয়েছে:

1. **স্মার্ট লাইট সিস্টেম** — PIR Motion Sensor দিয়ে রুমে মানুষ থাকলে লাইট ON, না থাকলে লাইট OFF
2. **স্মার্ট ফ্যান সিস্টেম** — LM35 Temperature Sensor দিয়ে তাপমাত্রা বেশি হলে ফ্যান ON, কম হলে OFF

---

## ✨ Features

- 🔦 PIR sensor দিয়ে non-blocking automatic light control
- 🌡️ Temperature-based automatic fan speed control (PWM + hysteresis + 8-sample averaging)
- ⚡ Real-time standby energy saving tracking
- 📊 Live simulation dashboard (browser-এ চলে, mobile-responsive)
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
| Flyback Diode *(recommended)* | 1N4007 | 1 | DC Fan-এর inductive spike থেকে TIP122 রক্ষা করে |
| DC Fan | Mini 5V Fan | 1 | রুম ঠান্ডা রাখে |
| Jumper Wires | Male-to-Male | 20+ | সংযোগের জন্য |
| Breadboard | Standard | 1 | Circuit তৈরির জন্য |

---

## 🔌 Circuit সংযোগ

### Smart Light System (PIR + LED)

```text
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

```text
LM35 Temperature Sensor
├── VCC  ──────────────── Arduino 5V
├── GND  ──────────────── Arduino GND
└── OUT  ──────────────── Arduino A0

TIP122 Transistor
├── Base      ── 1kΩ ─── Arduino D9 (PWM)
├── Collector ──────────── Fan  (–) Negative
└── Emitter   ──────────── Arduino GND

DC Fan (with optional 1N4007 flyback diode across + and –)
├── (+) Positive ──────── Arduino 5V  (Diode Cathode / stripe)
└── (–) Negative ──────── TIP122 Collector  (Diode Anode)
```

---

## 💻 Arduino Code

সরাসরি Arduino IDE-তে ওপেন করার জন্য সম্পূর্ণ স্কেচটি [`smart_home/smart_home.ino`](smart_home/smart_home.ino) ফাইলে রাখা আছে। এতে non-blocking `millis()` লুপ, 8-sample LM35 averaging এবং 29°C–30°C hysteresis যুক্ত করা হয়েছে যাতে ফ্যান দ্রুত ON/OFF না হয়।

---

## 📁 ফাইল Structure

```text
Smart-Home-Automation/
├── smart_home/
│   └── smart_home.ino                     # Arduino Uno Sketch (Non-blocking + Hysteresis)
├── README.md                              # প্রজেক্টের সম্পূর্ণ ডকুমেন্টেশন
├── smart_home_working_Simulation.html     # Browser Simulation (Premium UI)
├── Arduino Uno Circuit Diagram.jpeg       # Hardware Circuit Diagram
├── .gitignore                             # Repository ignore rules
└── LICENSE                                # MIT License
```

| ফাইল | Link | বিবরণ |
|------|------|-------|
| `smart_home/smart_home.ino` | [View](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/smart_home/smart_home.ino) | Arduino Uno firmware sketch |
| `README.md` | [View](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/README.md) | প্রজেক্টের সম্পূর্ণ documentation |
| `smart_home_working_Simulation.html` | [View](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/smart_home_working_Simulation.html) | Browser simulation |
| `Arduino Uno Circuit Diagram.jpeg` | [View](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/Arduino%20Uno%20Circuit%20Diagram.jpeg) | Hardware circuit diagram |
| `LICENSE` | [View](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/LICENSE) | MIT License |

---

## 🚀 কিভাবে চালাবে

### Simulation চালানো (Browser)

**Option 1 — Live Hosted Demo:**
- সরাসরি ব্রাউজারে ওপেন করো: [hilarious-llama-bad1c4.netlify.app](https://hilarious-llama-bad1c4.netlify.app/)

**Option 2 — Local Offline:**
1. রিপোজিটরি ক্লোন বা [`smart_home_working_Simulation.html`](https://github.com/MahediIslamNadim/Smart-Home-Automation/blob/main/smart_home_working_Simulation.html) ডাউনলোড করো
2. যেকোনো browser-এ open করো (Chrome / Firefox / Edge)
3. Internet ছাড়াও চলবে!

### Real Arduino-তে চালানো

1. [Arduino IDE](https://www.arduino.cc/en/software) download করো
2. সার্কিট উপরের diagram অনুযায়ী তৈরি করো
3. এই রিপোজিটরি ক্লোন করে Arduino IDE-তে [`smart_home/smart_home.ino`](smart_home/smart_home.ino) ওপেন করো
4. Arduino Uno-কে USB দিয়ে computer-এ connect করো
5. **Upload** বাটন চাপো
6. Serial Monitor খুলে দেখো (Baud rate: 9600)

---

## ⚙️ কিভাবে কাজ করে

### Smart Light Logic

```text
PIR Sensor → মানুষ detect করলে D2 = HIGH
    ↓
Arduino → LED [D3, D4, D5] = ON
    ↓
১০ সেকেন্ড কেউ না থাকলে → LED = OFF
    ↓
বিদ্যুৎ সাশ্রয় ✅
```

### Smart Fan Logic

```text
LM35 Sensor → তাপমাত্রা → A0 pin → 8-sample Average Analog Value
    ↓
Arduino → Voltage → Temperature (°C) convert
    ↓
Temperature ≥ 30°C → TIP122 Transistor → Fan ON (PWM speed 100–255)
Temperature < 29°C → Fan OFF (Hysteresis prevents chatter)
    ↓
বিদ্যুৎ সাশ্রয় ✅
```

---

## 📐 LM35 Temperature Calculation

```text
Analog Value  → Voltage  → Temperature

voltage = analogValue × (5.0 ÷ 1024)
tempC   = voltage × 100

উদাহরণ:
  analogValue = 102
  voltage     = 102 × (5.0 ÷ 1024) = 0.498V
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

**GitHub:** [@MahediIslamNadim](https://github.com/MahediIslamNadim)  
**Repository:** [Smart-Home-Automation](https://github.com/MahediIslamNadim/Smart-Home-Automation)

---

## 📄 License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details. Feel free to use, modify, and learn from it! 🚀
