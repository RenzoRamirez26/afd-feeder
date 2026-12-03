// harness.h - what both harnesses share: simulated time, the Arduino calls the firmware makes, and a feeding runner.
// The firmware is included as one file (main.cpp is afd_firmware.ino, copied by run.sh) and runs against hal_sim.cpp.
#include "main.cpp"
#include <cmath>
#include <cstdlib>
#include <cstring>

SerialT Serial; WiFiT WiFi; MDNST MDNS;
static uint64_t T = 1;                       // simulated microseconds
uint32_t micros() { T += 20; return (uint32_t)T; }
uint32_t millis() { return (uint32_t)(T / 1000); }
void delay(uint32_t ms) { T += uint64_t(ms) * 1000; }
void delayMicroseconds(uint32_t us) { T += us; }
void pinMode(uint8_t, uint8_t) {} void digitalWrite(uint8_t, uint8_t) {} int digitalRead(uint8_t) { return 1; }
uint32_t analogReadMilliVolts(uint8_t) { return 1900; } void analogSetPinAttenuation(uint8_t, int) {}
bool ledcAttach(uint8_t, uint32_t, uint8_t) { return true; } bool ledcWrite(uint8_t, uint32_t) { return true; }
long random(long a, long b) { return a + rand() % (b - a); } void randomSeed(unsigned long) {}
void configTzTime(const char *, const char *, const char *, const char *) {}

static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("  FAIL: %s\n", msg); fails++; } else printf("  ok: %s\n", msg); } while (0)

// What the disc's speed sensor read during the last round, for the checks on the speed loop.
static float spinUpPeakRpm = 0, shutterOpenRpm = 0, releaseLowRpm = 0;
// How long the shutter stayed open in the last round, and what was really in the tray when it closed.
static uint32_t shutterOpenMs = 0; static float trayAtCloseGrams = 0;
float simTrayGrams();                        // hal_sim.cpp: the tray's true contents, without noise

void inject(const char *s) { Serial.in = s; T += 2000; loop(); T += 2000; loop(); }   // a key typed on the serial monitor

// Runs one feeding (all its rounds) to the end. Returns the grams thrown.
float runFeeding(int rounds, int *turns = nullptr) {
  String err; float thrown = 0; int n = 0;
  if (!startFeeding("test", rounds, err)) { printf("  start failed: %s\n", err.c_str()); return -1; }
  uint64_t t0 = T; Phase last = IDLE; uint32_t releaseAt = 0;
  while ((phase != IDLE || roundsLeft) && T - t0 < 3600000000ULL) {
    T += 200; loop();
    float rpm = hal_discRpm();
    if (phase == SPIN_UP) spinUpPeakRpm = last == SPIN_UP ? max(spinUpPeakRpm, rpm) : rpm;
    if (phase == RELEASE && millis() - phaseStart < 600) releaseLowRpm = last == RELEASE ? min(releaseLowRpm, rpm) : rpm;
    if (phase != last) {
      if (phase == RELEASE) shutterOpenRpm = rpm;
      if (last == RELEASE) { shutterOpenMs = millis() - releaseAt; trayAtCloseGrams = simTrayGrams(); }
      if (phase == RELEASE) releaseAt = millis();
      if (last == WEIGH && phase == IDLE) {
        thrown += lastPortion; n += indexesDone;
        printf("    round: %.1f g in %u turns (target %.0f)\n", lastPortion, indexesDone, roundTarget);
      }
      last = phase;
    }
  }
  if (turns) *turns = n;
  printf("  -> %.0f s, %.1f g thrown, lastError='%s', count %.0f g\n", (T - t0) / 1e6, thrown, lastError.c_str(), lastGrams);
  return thrown;
}
