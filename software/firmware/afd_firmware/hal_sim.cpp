// Simulated hardware: compiled when SIMULATE_HARDWARE is 1.
// Models the feeder with the same numbers as the mathematical model report,
// so the firmware's logic can be exercised on a bare ESP32 with nothing wired.
#include "config.h"
#if SIMULATE_HARDWARE

#include "hal.h"

namespace {
  float    hopperGrams   = 2800.0f;  // what is really in the hopper; the firmware only has its own count
  float    trayGrams     = 0.0f;     // feed sitting in the weigh tray
  float    trayTare      = 0.0f;
  bool     shutterOpen   = false;
  float    batteryVolts  = 7.9f;
  long     stepPosition  = 0;        // steps from the home mark
  uint32_t lastTickMs    = 0;
  bool     jamArmed      = false;    // Serial 'j': wheel stuck for good (every retry fails)
  bool     snagArmed     = false;    // Serial 'k': a pellet caught at a slot edge; backing off frees it
  const float RELEASE_G_PER_S = 150.0f; // how fast the open shutter empties the tray (ASSUMPTION, measure)
  const float NOISE_G      = 0.012f; // HX711 rms noise, 1 kg cell

  float noise() { return ((random(-1000, 1001)) / 1000.0f) * NOISE_G * 1.7f; }
}

void hal_begin() {
  randomSeed(micros());
  Serial.println("[sim] hardware simulated: 2800 g really in the hopper, battery 7.9 V");
  Serial.println("[sim] serial commands: r=refill  j=arm jam  k=arm snag (clears on retry)  e=empty hopper  b=drain battery");
}

bool hal_isSimulated() { return true; }

float hal_readTrayGrams() { return trayGrams - trayTare + noise(); }
void  hal_tareTray()      { trayTare = trayGrams; }
void  hal_shutter(bool open) { shutterOpen = open; }

void hal_motorSetDuty(uint8_t) { /* duty is passed in via hal_tick */ }

// A stuck wheel ignores forward steps (the motor skips). Any reverse step frees a snag.
// Three quarters of the way through a turn the four full pockets are over the outlet slots and drop
// their feed (one step's worth, +/- 8 %) into the tray.
void hal_stepperStep(int8_t dir) {
  if (dir < 0) snagArmed = false;
  long pos = ((stepPosition % STEPS_PER_INDEX) + STEPS_PER_INDEX) % STEPS_PER_INDEX;
  // A jam or snag catches the wheel halfway through an index (not while it sits on a magnet).
  bool stuck = (jamArmed || snagArmed) && pos > STEPS_PER_INDEX / 2 && pos < STEPS_PER_INDEX * 7 / 10;  // before the drop point
  if (dir > 0 && stuck) return;
  stepPosition += dir;
  if (dir > 0 && pos + 1 == STEPS_PER_INDEX * 3 / 4) {
    float moved = min(hopperGrams, STEP_GRAMS_NOMINAL * (1.0f + random(-80, 81) / 1000.0f));
    hopperGrams -= moved; trayGrams += moved;
  }
}
void hal_stepperRelease() {}

bool hal_homeSensed() {
  // One magnet per pocket. The Hall switch sees it over about +/-1.7 degrees of rotor.
  const long window = STEPS_PER_REV * 17 / 3600;
  long pos = ((stepPosition % STEPS_PER_INDEX) + STEPS_PER_INDEX) % STEPS_PER_INDEX;
  return pos < window || pos > STEPS_PER_INDEX - window;
}

float hal_batteryVolts() { return batteryVolts; }

bool hal_rtcGet(struct tm &out) {               // no DS3231 in the sim: use system time
  time_t now = time(nullptr);
  if (now < 100000) return false;                // not yet synced
  localtime_r(&now, &out);
  return true;
}
bool hal_rtcSet(const struct tm &) { return true; }

void hal_tick(uint32_t nowMs, uint8_t motorDuty) {
  if (lastTickMs == 0) { lastTickMs = nowMs; return; }
  float dt = (nowMs - lastTickMs) / 1000.0f;
  lastTickMs = nowMs;

  // Shutter open: the tray empties through the four holes onto the disc.
  if (shutterOpen) trayGrams = max(0.0f, trayGrams - RELEASE_G_PER_S * dt);

  // 7 days full-to-empty at idle; motors multiply the drain while running
  float drain = (8.4f - 6.0f) / (7.0f * 86400.0f) * dt * (motorDuty > 0 ? 40 : 1);
  batteryVolts = max(6.0f, batteryVolts - drain);

  while (Serial.available()) {
    switch (Serial.read()) {
      case 'r': hopperGrams = HOPPER_FULL_GRAMS; Serial.println("[sim] refilled to the mark (now press Refilled on the dashboard)"); break;
      case 'e': hopperGrams = 0;                 Serial.println("[sim] hopper emptied"); break;
      case 'j': jamArmed = true;                 Serial.println("[sim] jam armed for next cycle"); break;
      case 'k': snagArmed = true;                Serial.println("[sim] snag armed: a retry should clear it"); break;
      case 'b': batteryVolts = 6.4f;             Serial.println("[sim] battery set low"); break;
      default: break;
    }
  }
}

// The main sketch calls this after reporting a jam so the next cycle can succeed.
void hal_sim_clearJam() { jamArmed = false; snagArmed = false; }

#endif
