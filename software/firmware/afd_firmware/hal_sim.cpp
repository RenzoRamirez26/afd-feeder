// Simulated hardware: compiled when SIMULATE_HARDWARE is 1.
// Models the feeder with the same numbers as the mathematical model report,
// so the firmware's logic can be exercised on a bare ESP32 with nothing wired.
#include "config.h"
#if SIMULATE_HARDWARE

#include "hal.h"
#include "tach.h"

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
  // Disc: the motor model of docs/model/disc_drive.py at mid bearing drag. Volts = offset + per-RPM * speed.
  float    discRpm       = 0.0f;
  float    motorVolts    = 0.0f;
  uint32_t tachEdge[DISC_TACH_INTERVALS + 1] = {0};   // pulse times as the real Hall switch would give them (tach.h)
  uint32_t discPulses    = 0;
  float    pulseTurns    = 0.0f;
  bool     discJam       = false;    // Serial 'd': the disc is held; the driver sits at its current limit
  bool     tachDead      = false;    // Serial 't': the Hall switch is unplugged; the disc still turns
  float    hangGrams     = 0.0f;     // Serial 'h': this much feed bridges in a funnel and stays in the tray
  uint32_t lastScaleMs   = 0;        // the HX711 gives a reading every 100 ms
  const float DISC_TAU_S = 0.47f;    // disc inertia over the motor's torque per speed; 0.14 without the flywheel ring
  const float FEED_VOLTS_PER_G_S = 1.37f / 332.0f;   // a round leaving at 332 g/s costs 1.37 V of drive
  const float RELEASE_G_PER_S = 332.0f; // how fast the open shutter empties the tray: 123 g in 0.37 s (model; measure)
  const float NOISE_G      = 0.012f; // HX711 rms noise, 1 kg cell

  float noise() { return ((random(-1000, 1001)) / 1000.0f) * NOISE_G * 1.7f; }
}

void hal_begin() {
  randomSeed(micros());
  Serial.println("[sim] hardware simulated: 2800 g really in the hopper, battery 7.9 V");
  Serial.println("[sim] serial commands: r=refill  j=arm jam  k=arm snag (clears on retry)  e=empty hopper  b=drain battery");
  Serial.println("[sim]                  d=jam the disc  t=unplug/replug the disc's Hall switch  h=a funnel bridges/clears");
}

bool hal_isSimulated() { return true; }

float hal_readTrayGrams() { return trayGrams - trayTare + noise(); }
float hal_trayGramsNow() {        // 10 readings a second; the running disc shakes each one by a few grams
  if (lastTickMs - lastScaleMs < 100) return NAN;
  lastScaleMs = lastTickMs;
  float shake = discRpm > 10 ? (random(-1000, 1001) / 1000.0f) * 3.0f : 0.0f;
  return trayGrams - trayTare + noise() + shake;
}
void  hal_tareTray()      { trayTare = trayGrams; }
float simTrayGrams()      { return trayGrams - trayTare; }   // for the PC harness: what is really in the tray
void  hal_shutter(bool open) { shutterOpen = open; }

void hal_motorSetDuty(uint8_t) { /* duty is passed in via hal_tick */ }
void hal_motorForward(bool) {}
uint32_t hal_discPulses() { return discPulses; }
float hal_discRpm() { return tachDead ? 0.0f : tachRpm(tachEdge, discPulses, lastTickMs * 1000UL); }
float hal_motorAmps() {             // (volts - back-EMF) / winding resistance, capped by the driver
  float amps = (motorVolts - DISC_VOLTS_PER_RPM * discRpm) / 2.18f;
  return constrain(amps, 0.0f, 1.47f);
}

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
  float leaving = (shutterOpen && trayGrams > 0) ? RELEASE_G_PER_S : 0.0f;
  if (shutterOpen) trayGrams = max(min(hangGrams, trayGrams), trayGrams - RELEASE_G_PER_S * dt);
  if (trayGrams <= hangGrams) leaving = 0.0f;

  // Disc: its speed settles toward what the drive volts give, less what the leaving feed takes.
  motorVolts = motorDuty / 100.0f * batteryVolts;
  float settle = (motorVolts - DISC_VOLTS_OFFSET - FEED_VOLTS_PER_G_S * leaving) / DISC_VOLTS_PER_RPM;
  if (discJam || settle < 0) settle = 0;
  discRpm += (settle - discRpm) * min(1.0f, dt / DISC_TAU_S);
  float turned = discRpm / 60.0f * dt * DISC_MAGNETS;   // pulses' worth of turning in this tick
  pulseTurns += turned;
  while (pulseTurns >= 1.0f) {                           // a magnet passed the switch part-way through the tick
    pulseTurns -= 1.0f;
    uint32_t us = nowMs * 1000UL - (uint32_t)(pulseTurns / turned * dt * 1.0e6f);
    if (tachDead) continue;                              // unplugged: the disc turns, no pulse arrives
    for (int i = 0; i < DISC_TACH_INTERVALS; i++) tachEdge[i] = tachEdge[i + 1];
    tachEdge[DISC_TACH_INTERVALS] = us;
    discPulses++;
  }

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
      case 'd': discJam = true;                  Serial.println("[sim] disc jam armed for next cycle"); break;
      case 't': tachDead = !tachDead;            Serial.println(tachDead ? "[sim] disc Hall switch unplugged" : "[sim] disc Hall switch back"); break;
      case 'h': hangGrams = hangGrams > 0 ? 0.0f : 31.0f; Serial.println(hangGrams > 0 ? "[sim] one funnel bridges: 31 g will hang in the tray" : "[sim] funnel cleared"); break;
      default: break;
    }
  }
}

// The main sketch calls this after reporting a jam so the next cycle can succeed.
void hal_sim_clearJam() { jamArmed = false; snagArmed = false; discJam = false; }

#endif
