// Real hardware: compiled when SIMULATE_HARDWARE is 0.
// Libraries (Arduino Library Manager): "HX711" by Bogdan Necula, "RTClib" by Adafruit.
// NOT YET TESTED ON HARDWARE. Each function is small so it can be checked one at a time.
#include "config.h"
#if !SIMULATE_HARDWARE

#include "hal.h"
#include <HX711.h>
#include <RTClib.h>
#include <Wire.h>

namespace {
  HX711       tray;        // U5: weigh tray, LC1 1 kg bar cell
  RTC_DS3231  rtc;
  bool        rtcOk = false;

  // Calibration: tare with the tray empty, then put a known mass in it and set
  // TRAY_SCALE_FACTOR = raw counts per gram. Replace this after the bench test.
  const float TRAY_SCALE_FACTOR = 2150.0f;   // model estimate for a 1 kg cell; measure it
  bool   stepperOn = false;
  int8_t lastDir   = 0;

  // Disc tachometer: the time of each of the last DISC_MAGNETS + 1 pulses, newest last.
  volatile uint32_t tachEdge[DISC_MAGNETS + 1] = {0};
  volatile uint32_t tachCount = 0;
  void IRAM_ATTR onTach() {
    uint32_t now = micros();
    if (tachCount && now - tachEdge[DISC_MAGNETS] < TACH_DEBOUNCE_US) return;
    for (int i = 0; i < DISC_MAGNETS; i++) tachEdge[i] = tachEdge[i + 1];
    tachEdge[DISC_MAGNETS] = now;
    tachCount = tachCount + 1;
  }

  const int PWM_CHANNEL = 0, PWM_FREQ = 20000, PWM_BITS = 8;
  const int SERVO_CHANNEL = 1, SERVO_FREQ = 50, SERVO_BITS = 16;
  uint32_t servoDuty(int us) { return (uint32_t)us * 65535UL / 20000UL; }   // 20 ms period
}

void hal_begin() {
  pinMode(PIN_STEPPER_STEP, OUTPUT); digitalWrite(PIN_STEPPER_STEP, LOW);
  pinMode(PIN_STEPPER_DIR,  OUTPUT); digitalWrite(PIN_STEPPER_DIR,  LOW);
  pinMode(PIN_STEPPER_EN,   OUTPUT); digitalWrite(PIN_STEPPER_EN,   HIGH);   // driver off until needed
  pinMode(PIN_HOME_SENSOR, INPUT_PULLUP);
  pinMode(PIN_BATTERY_ADC, INPUT);
  analogSetPinAttenuation(PIN_BATTERY_ADC, ADC_11db);   // ~0 to 3.1 V range
  pinMode(PIN_MOTOR_SLEEP, OUTPUT); digitalWrite(PIN_MOTOR_SLEEP, LOW);     // driver asleep until the disc runs
  pinMode(PIN_MOTOR_DIR,   OUTPUT); digitalWrite(PIN_MOTOR_DIR, DISC_FORWARD ? HIGH : LOW);
  pinMode(PIN_MOTOR_CS, INPUT);
  analogSetPinAttenuation(PIN_MOTOR_CS, ADC_11db);
  pinMode(PIN_DISC_TACH, INPUT_PULLUP);                                      // R8 pulls it up as well
  attachInterrupt(digitalPinToInterrupt(PIN_DISC_TACH), onTach, FALLING);

  // Arduino core 3.x replaced the channel-based LEDC API with a pin-based one.
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(PIN_MOTOR_PWM, PWM_FREQ, PWM_BITS);
  ledcWrite(PIN_MOTOR_PWM, 0);
  ledcAttach(PIN_SERVO, SERVO_FREQ, SERVO_BITS);
#else
  ledcSetup(SERVO_CHANNEL, SERVO_FREQ, SERVO_BITS);
  ledcAttachPin(PIN_SERVO, SERVO_CHANNEL);
  ledcSetup(PWM_CHANNEL, PWM_FREQ, PWM_BITS);
  ledcAttachPin(PIN_MOTOR_PWM, PWM_CHANNEL);
  ledcWrite(PWM_CHANNEL, 0);
#endif

  hal_shutter(false);                                   // closed before anything else moves
  tray.begin(PIN_HX711_DOUT, PIN_HX711_SCK);
  tray.set_scale(TRAY_SCALE_FACTOR);
  tray.tare(LOADCELL_SAMPLES);                          // the tray is empty at power-up (the shutter drains it)

  Wire.begin();
  rtcOk = rtc.begin();
  if (!rtcOk) Serial.println("[hal] DS3231 not found");
  else if (rtc.lostPower()) Serial.println("[hal] RTC lost power; time needs setting");
}

bool hal_isSimulated() { return false; }

float hal_readTrayGrams() {
  if (!tray.wait_ready_timeout(200)) return NAN;
  return tray.get_units(LOADCELL_SAMPLES);     // library averages N raw reads
}
void hal_tareTray() { tray.tare(LOADCELL_SAMPLES); }
void hal_shutter(bool open) {
  uint32_t duty = servoDuty(open ? SERVO_OPEN_US : SERVO_CLOSED_US);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(PIN_SERVO, duty);
#else
  ledcWrite(SERVO_CHANNEL, duty);
#endif
}
void hal_motorForward(bool forward) { digitalWrite(PIN_MOTOR_DIR, forward ? HIGH : LOW); }

uint32_t hal_discPulses() { return tachCount; }

float hal_discRpm() {
  uint32_t edge[DISC_MAGNETS + 1], count;
  noInterrupts();
  for (int i = 0; i <= DISC_MAGNETS; i++) edge[i] = tachEdge[i];
  count = tachCount;
  interrupts();
  if (count < 2 || micros() - edge[DISC_MAGNETS] > 500000UL) return 0.0f;   // stopped, or no pulse yet
  uint32_t n = min<uint32_t>(count - 1, DISC_MAGNETS);                        // intervals in hand, up to one turn
  uint32_t span = edge[DISC_MAGNETS] - edge[DISC_MAGNETS - n];
  return span ? 60.0e6f * n / DISC_MAGNETS / span : 0.0f;
}

float hal_motorAmps() {
  uint32_t mv = 0;
  for (int i = 0; i < 8; i++) mv += analogReadMilliVolts(PIN_MOTOR_CS);
  return mv / 8 / 1000.0f * MOTOR_AMPS_PER_VOLT;
}

void hal_motorSetDuty(uint8_t percent) {
  if (percent > 100) percent = 100;
  digitalWrite(PIN_MOTOR_SLEEP, percent ? HIGH : LOW);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(PIN_MOTOR_PWM, (uint32_t)percent * 255 / 100);
#else
  ledcWrite(PWM_CHANNEL, (uint32_t)percent * 255 / 100);
#endif
}

// TMC2208 timing: DIR must settle before the STEP edge; STEP high and low each >= 100 ns.
void hal_stepperStep(int8_t dir) {
  if (!stepperOn) { digitalWrite(PIN_STEPPER_EN, LOW); stepperOn = true; delayMicroseconds(5); }
  if (dir != lastDir) { digitalWrite(PIN_STEPPER_DIR, dir > 0 ? HIGH : LOW); lastDir = dir; delayMicroseconds(2); }
  digitalWrite(PIN_STEPPER_STEP, HIGH);
  delayMicroseconds(2);
  digitalWrite(PIN_STEPPER_STEP, LOW);
}
void hal_stepperRelease() { digitalWrite(PIN_STEPPER_EN, HIGH); stepperOn = false; }

bool hal_homeSensed() { return digitalRead(PIN_HOME_SENSOR) == LOW; }   // A3144 pulls low on magnet

float hal_batteryVolts() {
  // ESP32 ADC is nonlinear near the ends; a two-point calibration belongs here.
  uint32_t acc = 0;
  for (int i = 0; i < 8; i++) acc += analogReadMilliVolts(PIN_BATTERY_ADC);
  return (acc / 8) / 1000.0f * BATTERY_DIVIDER;
}

bool hal_rtcGet(struct tm &out) {
  if (!rtcOk) return false;
  DateTime n = rtc.now();
  out = {};
  out.tm_year = n.year() - 1900; out.tm_mon = n.month() - 1; out.tm_mday = n.day();
  out.tm_hour = n.hour(); out.tm_min = n.minute(); out.tm_sec = n.second();
  return true;
}
bool hal_rtcSet(const struct tm &in) {
  if (!rtcOk) return false;
  rtc.adjust(DateTime(in.tm_year + 1900, in.tm_mon + 1, in.tm_mday, in.tm_hour, in.tm_min, in.tm_sec));
  return true;
}

void hal_tick(uint32_t, uint8_t) {}

#endif
