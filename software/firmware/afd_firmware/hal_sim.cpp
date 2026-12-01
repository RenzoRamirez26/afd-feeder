// Simulated hardware: compiled when SIMULATE_HARDWARE is 1.
// Models the feeder with the same numbers as the mathematical model report,
// so the firmware's logic can be exercised on a bare ESP32 with nothing wired.
#include "config.h"
#if SIMULATE_HARDWARE

#include "hal.h"

namespace {
  const float HOPPER_TARE_G = 900.0f;   // the empty funnel itself; what the load cell sees with no food
  float    hopperGrams   = 3600.0f;
  float    bowlGrams     = 0.0f;     // feed sitting in the bowl, waiting for the disc
  float    bowlTare      = 0.0f;
  float    tareOffset    = HOPPER_TARE_G;   // factory-tared against the empty hopper
  float    batteryVolts  = 7.9f;
  long     stepPosition  = 0;        // steps from the home mark
  uint32_t lastTickMs    = 0;
  bool     jamArmed      = false;    // Serial 'j': rotor stuck for good (every retry fails)
  bool     snagArmed     = false;    // Serial 'k': a pellet caught at a pocket edge; backing off frees it
  const float THROW_G_PER_S = 20.0f; // how fast the spinning disc empties the bowl
  bool     wasOpen       = false;
  const float NOISE_G      = 0.12f;  // HX711 rms noise, 10 kg cell

  float noise() { return ((random(-1000, 1001)) / 1000.0f) * NOISE_G * 1.7f; }
}

void hal_begin() {
  randomSeed(micros());
  Serial.println("[sim] hardware simulated: hopper 3600 g, battery 7.9 V");
  Serial.println("[sim] serial commands: r=refill  j=arm jam  k=arm snag (clears on retry)  e=empty hopper  b=drain battery");
}

bool hal_isSimulated() { return true; }

float hal_readGrams() { return HOPPER_TARE_G + hopperGrams - tareOffset + noise(); }
// Zeroes on whatever is on the cell right now, like the real HX711.
void  hal_tare()      { tareOffset = HOPPER_TARE_G + hopperGrams; }

float hal_readBowlGrams() { return bowlGrams - bowlTare + noise() * 0.1f; }   // 1 kg cell: ~10x finer
void  hal_tareBowl()      { bowlTare = bowlGrams; }

void hal_motorSetDuty(uint8_t) { /* duty is passed in via hal_tick */ }

// A stuck rotor ignores forward steps (the motor skips). Any reverse step frees a snag.
void hal_stepperStep(int8_t dir) {
  if (dir < 0) snagArmed = false;
  long pos = ((stepPosition % STEPS_PER_INDEX) + STEPS_PER_INDEX) % STEPS_PER_INDEX;
  // A jam or snag catches the rotor halfway through an index (not while it sits on a magnet).
  bool stuck = (jamArmed || snagArmed) && pos > STEPS_PER_INDEX / 2 && pos < STEPS_PER_INDEX * 9 / 10;
  if (dir > 0 && stuck) return;
  stepPosition += dir;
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

void hal_tick(uint32_t nowMs, bool valveOpen, uint8_t motorDuty) {
  if (lastTickMs == 0) { lastTickMs = nowMs; return; }
  float dt = (nowMs - lastTickMs) / 1000.0f;
  lastTickMs = nowMs;

  // Valve opens: the pockets drop one portion (+/- 6 %) from the hopper into the bowl.
  // Disc running: it throws what is in the bowl.
  if (valveOpen && !wasOpen) {
    float moved = min(hopperGrams, PORTION_GRAMS_NOMINAL * (1.0f + random(-60, 61) / 1000.0f));
    hopperGrams -= moved; bowlGrams += moved;
  }
  wasOpen = valveOpen;
  if (motorDuty > 0) bowlGrams = max(0.0f, bowlGrams - THROW_G_PER_S * dt);

  // 7 days full-to-empty at idle; motors multiply the drain while running
  float drain = (8.4f - 6.0f) / (7.0f * 86400.0f) * dt * (motorDuty > 0 ? 40 : 1);
  batteryVolts = max(6.0f, batteryVolts - drain);

  while (Serial.available()) {
    switch (Serial.read()) {
      case 'r': hopperGrams = HOPPER_FULL_GRAMS; Serial.println("[sim] refilled"); break;
      case 'e': hopperGrams = 0;                 Serial.println("[sim] hopper emptied"); break;
      case 'j': jamArmed = true;                 Serial.println("[sim] jam armed for next cycle"); break;
      case 'k': snagArmed = true;                Serial.println("[sim] snag armed: a retry should clear it"); break;
      case 'b': batteryVolts = 6.4f;             Serial.println("[sim] battery set low"); break;
      default: break;
    }
  }
  if (jamArmed && !valveOpen && motorDuty == 0) { /* cleared by the main sketch after the fault */ }
}

// The main sketch calls this after reporting a jam so the next cycle can succeed.
void hal_sim_clearJam() { jamArmed = false; snagArmed = false; }

#endif
