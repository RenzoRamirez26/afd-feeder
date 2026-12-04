/*
  Automated Food Dispenser (AFD) — ESP32 firmware
  Doc No. AFD-003  Rev. F  (rod layout: feed wheel, weigh tray, shutter; disc speed held by a loop that waits for
                            the disc to settle before the shutter opens; the shutter closes when the tray reads empty)

  What it does:
    - Joins Wi-Fi (falls back to its own access point "TankFeeder-Setup")
    - Syncs time by NTP; keeps a DS3231 as backup on the real build
    - Serves the dashboard and the JSON API (same contract as sim/sim_server.py)
    - Runs the feeding schedule (time, days of the week, rounds per feeding) and a non-blocking
      dispense state machine; a feeding of N rounds is thrown ROUND_GAP_S apart
    - Doses each round BY WEIGHT: the feed wheel turns 45 degrees at a time (about 12 g) until the weigh
      tray holds the round's weight, the disc spins up, the shutter opens and the tray empties onto it.
      What a round misses or overshoots is carried into the next round of the same feeding
    - COUNTS the hopper level down from each refill (there is no hopper scale): POST /api/refilled sets it
      to HOPPER_FULL_GRAMS, every gram the tray weighs comes off it, and the count survives a reboot
    - Warns when the hopper will not last until the next refill (Thursday, REFILL_WDAY) plus one spare
      feeding, so a short fill is caught on Friday, before the unattended weekend
    - HOLDS THE DISC'S SPEED: a Hall switch times the disc, and a loop sets the motor's duty to keep DISC_RPM
      whatever the battery and the bearings do, with a boost while the round leaves. The shutter opens only once
      the disc is up to speed. If the switch gives no pulse the round still goes out, at the model's duty, and
      the dashboard says so; a jammed disc (motor at its current limit, disc slow) stops the cycle
    - CLOSES THE SHUTTER ON WEIGHT: while the round leaves it reads the tray's scale and closes the shutter once the
      tray reads empty (RELEASE_ON_WEIGHT), instead of after a fixed time. If the tray never reads empty the shutter
      closes at RELEASE_MS as before, and the weighing after the disc stops reports the feed that stayed
    - Detects a jammed wheel (backs off and retries JAM_RETRIES times first) and an empty or bridged
      hopper (turns that add no weight), locks out on low battery, persists the schedule
    - Keeps 24 h of history in RAM (1440 one-minute samples of hopper grams and battery,
      plus one at the start and end of every cycle; 12 bytes each, about 17 KB) and serves it at GET /api/history
      as {intervalSec, samples:[{t,g,v}]}, streamed so no large JSON document is built
    - Optional HTTP Basic login for the dashboard (secrets.h)

  Build setup:
    1. Copy secrets.h.example to secrets.h and fill it in.
    2. Run  python tools/embed_dashboard.py  to regenerate dashboard_html.h
       after editing dashboard/index.html.
    3. In config.h, SIMULATE_HARDWARE 1 needs no extra libraries and no wiring.
       SIMULATE_HARDWARE 0 needs ArduinoJson, HX711 (Bogdan Necula), RTClib (Adafruit).
    ArduinoJson (Benoit Blanchon) is needed in both modes.
*/

#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <ArduinoJson.h>
#include <time.h>

#include "config.h"
#include "secrets.h"
#include "hal.h"
#include "dashboard_html.h"

#if SIMULATE_HARDWARE
void hal_sim_clearJam();
#endif

// ---------------------------------------------------------------- state --
WebServer   server(80);
Preferences prefs;

// A type that a function returns or takes is declared here, above the first function. The Arduino build writes a
// prototype for every function of the sketch above the first one, and a type declared lower down is not known there
// yet: "does not name a type" (tests/test_firmware_sketch.py checks this; the PC build cannot see it).
struct RefillCheck { float needGrams; int feedingsLeft; time_t refillAt; bool known; };   // what refillCheck() answers

struct ScheduleEntry { uint8_t hour, minute; bool enabled; uint8_t days, rounds; };   // days: DAY_* bits
const char *DAY_NAMES[7] = { "Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat" };
ScheduleEntry schedule[MAX_SCHEDULE];
int           scheduleCount = 0;

// Order: turn the wheel and weigh until the round is in the still tray, spin the disc up, open the shutter.
enum Phase { IDLE, OPEN_VALVE, HOME, BACK_OFF, SETTLE_TRAY, WEIGH_TRAY,
             SPIN_UP, RELEASE, SCATTER, SPIN_DOWN, SETTLE, WEIGH };
Phase     phase        = IDLE;
uint32_t  phaseStart   = 0;
long      stepsLeft    = 0;
uint32_t  lastStepUs   = 0;
uint8_t   jamRetries   = 0;     // back-off attempts used in this turn of the wheel
bool      leftHome     = false; // the magnet we started on has left S1, so the wheel really moved
uint8_t   motorDuty    = 0;
// Disc speed loop (SPIN_UP to SCATTER)
float     discInteg    = 0;     // the loop's integral term, % duty
uint32_t  discCtlMs    = 0;     // when the loop last ran
uint32_t  discPulses0  = 0;     // pulse count when this round's spin-up began
uint32_t  discJamPulses = 0;    // pulse count when the motor went to its current limit
uint32_t  discSettledSince = 0; // when the disc's reading came within DISC_RPM_BAND of DISC_RPM; 0 = it is outside
bool      discOpenLoop = false; // the Hall switch gave no pulse: this round runs on the model's duty alone
uint32_t  discJamSince = 0;     // when the motor went to its current limit with the disc slow; 0 = it has not
float     discSum      = 0;     // speed summed while the round leaves, for its mean
uint16_t  discSamples  = 0;
float     lastDiscRpm  = NAN;   // mean disc speed while the last round left
uint8_t   trayGoneReads = 0;    // readings in a row that showed the tray empty while the shutter was open
uint32_t  trayGoneAt   = 0;     // when the tray first read empty during this release; 0 = it has not yet
int32_t   lastReleaseMs = -1;   // how long the last round took to leave the tray; -1 = it was not seen to empty
uint8_t   roundsLeft   = 0;     // rounds of the current feeding not started yet
uint32_t  nextRoundMs  = 0;     // when the next round may start
float     roundTarget  = PORTION_GRAMS_NOMINAL;   // grams this round aims for
float     owedGrams    = 0;     // what earlier rounds of this feeding fell short (+) or overshot (-)
float     trayPrev     = 0;     // tray reading after the last turn
uint8_t   indexesDone  = 0;     // turns of the wheel in this round
uint8_t   emptyIndexes = 0;     // turns in a row that added almost nothing
bool      ranShort     = false; // the hopper ran out during this round

time_t    lastDispense = 0;
time_t    lastRefill   = 0;
float     lastPortion  = NAN;   // grams the last round really threw
float     lastTray     = NAN;
float     lastGrams    = HOPPER_FULL_GRAMS;   // hopper level, COUNTED down from the last refill
String    lastError;
int       lastMinuteChecked = -1;
bool      timeSynced   = false;
bool      apMode       = false;

static inline bool isNaNf(float v) { return v != v; }   // portable NaN test

// ------------------------------------------------------------- history --
// Ring of the last 24 h: one sample a minute plus one at the start and end of each cycle. Lost on
// reboot; RAM cost is HISTORY_MAX x 12 bytes = about 17 KB, which the ESP32 can spare.
struct HistorySample { uint32_t epoch; float grams; float volts; };
const int HISTORY_MAX = 1440;
const uint32_t HISTORY_INTERVAL_MS = 60000UL;
HistorySample history[HISTORY_MAX];
int historyHead = 0, historyCount = 0;       // next write slot; samples in the ring
uint32_t lastHistoryMs = 0;

void historyPush() {
  HistorySample &s = history[historyHead];
  s.epoch = (uint32_t)time(nullptr);
  s.grams = lastGrams;
  s.volts = hal_batteryVolts();
  historyHead = (historyHead + 1) % HISTORY_MAX;
  if (historyCount < HISTORY_MAX) historyCount++;
}

const char *phaseName(Phase p) {
  switch (p) {
    case OPEN_VALVE: return "open valve"; case HOME: return "home"; case BACK_OFF: return "back off";
    case SETTLE_TRAY: return "settle"; case WEIGH_TRAY: return "weigh tray";
    case SPIN_UP: return "spin up"; case RELEASE: return "release"; case SCATTER: return "scatter"; case SPIN_DOWN: return "spin down";
    case SETTLE: return "settle"; case WEIGH: return "weigh"; default: return "";
  }
}

// ----------------------------------------------------------------- time --
bool nowLocal(struct tm &t) {
  time_t now = time(nullptr);
  if (now > 100000) { localtime_r(&now, &t); return true; }   // NTP or RTC-seeded system clock
  return hal_rtcGet(t);
}

String isoTime(time_t t) {
  if (t <= 0) return "";
  struct tm tm; localtime_r(&t, &tm);
  char buf[32]; strftime(buf, sizeof buf, "%Y-%m-%dT%H:%M:%S", &tm);
  return String(buf);
}

// Time of schedule entry i on the day `dayOffset` days from `now`, or 0 if it does not run that day.
time_t entryTimeOn(const struct tm &now, int dayOffset, int i) {
  if (!schedule[i].enabled) return 0;
  struct tm c = now; c.tm_mday += dayOffset; c.tm_hour = schedule[i].hour; c.tm_min = schedule[i].minute; c.tm_sec = 0;
  c.tm_isdst = -1;
  time_t t = mktime(&c);                                   // normalises the date and sets tm_wday
  return (schedule[i].days & (1 << c.tm_wday)) ? t : 0;
}

time_t nextScheduled() {
  struct tm now; if (!nowLocal(now)) return 0;
  time_t nowT = mktime(&now), best = 0;
  for (int d = 0; d <= 7; d++)
    for (int i = 0; i < scheduleCount; i++) {
      time_t t = entryTimeOn(now, d, i);
      if (t > nowT && (!best || t < best)) best = t;
    }
  return best;
}

// The next refill (REFILL_WDAY at REFILL_HOUR:00) after now.
time_t nextRefill(const struct tm &now, time_t nowT) {
  for (int d = 0; d <= 7; d++) {
    struct tm c = now; c.tm_mday += d; c.tm_hour = REFILL_HOUR; c.tm_min = 0; c.tm_sec = 0; c.tm_isdst = -1;
    time_t t = mktime(&c);
    if (c.tm_wday == REFILL_WDAY && t > nowT) return t;
  }
  return 0;
}

// Grams the feedings until the next refill need (plus SPARE_FEEDINGS), and how many feedings the hopper covers.
RefillCheck refillCheck(float hopperGrams) {
  RefillCheck r = { 0, 0, 0, false };
  struct tm now; if (!nowLocal(now)) return r;
  time_t nowT = mktime(&now);
  r.refillAt = nextRefill(now, nowT);
  const float perPocket = PORTION_GRAMS_NOMINAL;           // a round is dosed to this weight
  int order[MAX_SCHEDULE]; for (int i = 0; i < scheduleCount; i++) order[i] = i;     // by time of day
  for (int a = 1; a < scheduleCount; a++)
    for (int b = a; b > 0 && schedule[order[b]].hour * 60 + schedule[order[b]].minute <
                             schedule[order[b - 1]].hour * 60 + schedule[order[b - 1]].minute; b--) {
      int t = order[b]; order[b] = order[b - 1]; order[b - 1] = t;
    }
  float cum = roundsLeft * perPocket;                      // rounds of a feeding already under way
  r.needGrams = cum;
  bool covering = cum <= hopperGrams;
  int spares = 0;
  for (int d = 0; d < 28; d++)
    for (int k = 0; k < scheduleCount; k++) {
      int i = order[k];
      time_t t = entryTimeOn(now, d, i);
      if (t <= nowT) continue;
      float g = schedule[i].rounds * perPocket;
      if (t < r.refillAt) r.needGrams += g;
      else if (spares < SPARE_FEEDINGS) { r.needGrams += g; spares++; }
      cum += g;
      if (covering && cum <= hopperGrams) r.feedingsLeft++; else covering = false;
    }
  r.known = true;
  return r;
}

void seedClockFromRtc() {
  struct tm t;
  if (hal_rtcGet(t)) { time_t e = mktime(&t); struct timeval tv = { e, 0 }; settimeofday(&tv, nullptr); }
}

// -------------------------------------------------------------- schedule --
void loadSchedule() {
  prefs.begin("feeder", true);
  scheduleCount = min((int)prefs.getUInt("count", 0), MAX_SCHEDULE);
  for (int i = 0; i < scheduleCount; i++) {
    char k[8];
    snprintf(k, 8, "h%d", i); schedule[i].hour    = prefs.getUChar(k, 8);
    snprintf(k, 8, "m%d", i); schedule[i].minute  = prefs.getUChar(k, 0);
    snprintf(k, 8, "e%d", i); schedule[i].enabled = prefs.getBool(k, true);
    snprintf(k, 8, "d%d", i); schedule[i].days    = prefs.getUChar(k, DEFAULT_DAYS);
    snprintf(k, 8, "p%d", i); schedule[i].rounds  = prefs.getUChar(k, DEFAULT_ROUNDS);
  }
  prefs.end();
  if (scheduleCount == 0) {
    scheduleCount = 1;                                    // DSU: one feeding a day, Sun/Mon/Wed/Fri, half a bucket
    schedule[0] = {8, 0, true, DEFAULT_DAYS, DEFAULT_ROUNDS};
  }
}

void saveSchedule() {
  prefs.begin("feeder", false);
  prefs.putUInt("count", scheduleCount);
  for (int i = 0; i < scheduleCount; i++) {
    char k[8];
    snprintf(k, 8, "h%d", i); prefs.putUChar(k, schedule[i].hour);
    snprintf(k, 8, "m%d", i); prefs.putUChar(k, schedule[i].minute);
    snprintf(k, 8, "e%d", i); prefs.putBool(k, schedule[i].enabled);
    snprintf(k, 8, "d%d", i); prefs.putUChar(k, schedule[i].days);
    snprintf(k, 8, "p%d", i); prefs.putUChar(k, schedule[i].rounds);
  }
  prefs.end();
}

// The counted hopper level and the time of the last refill survive a reboot.
void loadHopper() {
  prefs.begin("feeder", true);
  lastGrams  = prefs.getFloat("hopG", HOPPER_FULL_GRAMS);
  lastRefill = (time_t)prefs.getULong("refT", 0);
  prefs.end();
}

void saveHopper() {
  prefs.begin("feeder", false);
  prefs.putFloat("hopG", lastGrams);
  prefs.putULong("refT", (uint32_t)lastRefill);
  prefs.end();
}

// -------------------------------------------------------- dispense cycle --
bool batteryLow() { return hal_batteryVolts() < BATTERY_LOW_VOLTS; }

// One turn of the wheel: 45 degrees, four pockets from the inlet slots to the outlet slots.
void beginIndex() {
  phase = OPEN_VALVE; phaseStart = millis(); stepsLeft = INDEX_LEAD_STEPS; jamRetries = 0; leftHome = false;
  if (!hal_homeSensed()) {                         // left mid-turn (an earlier fault, or turned by hand):
    phase = HOME; stepsLeft = STEPS_PER_INDEX;     // finish that turn to the next magnet instead of starting a new one
    leftHome = true;
  }
}

// One round: fill the tray to the round's weight, then throw it.
void beginSpinUp(uint32_t now);

bool startDispense(const char *source, String &err) {
  if (phase != IDLE)  { err = "dispense already in progress"; return false; }
  if (batteryLow())   { err = "battery low: dispensing locked out"; return false; }
  float t = hal_readTrayGrams();
  if (isNaNf(t))      { err = "tray scale not answering"; return false; }
  lastError = "";
  roundTarget = constrain(PORTION_GRAMS_NOMINAL + owedGrams, PORTION_GRAMS_NOMINAL * 0.5f, TRAY_MAX_GRAMS);
  trayPrev = t; lastTray = t; indexesDone = 0; emptyIndexes = 0; ranShort = false;
  historyPush();                                   // level just before the round leaves
  Serial.printf("[cycle] start (%s): target %.0f g\n", source, roundTarget);
  if (t >= roundTarget - STEP_GRAMS_NOMINAL / 2) beginSpinUp(millis());   // feed left from a stopped round
  else beginIndex();
  return true;
}

// A feeding: `rounds` rounds of PORTION_GRAMS_NOMINAL each. The first starts now, the rest ROUND_GAP_S apart.
bool startFeeding(const char *source, int rounds, String &err) {
  if (roundsLeft) { err = "dispense already in progress"; return false; }
  if (rounds < 1 || rounds > MAX_ROUNDS) { err = "rounds must be 1 to " + String(MAX_ROUNDS); return false; }
  owedGrams = 0;
  if (!startDispense(source, err)) return false;
  roundsLeft = rounds - 1;
  if (rounds > 1) Serial.printf("[feeding] %d rounds of %.0f g, %d s apart\n", rounds, PORTION_GRAMS_NOMINAL, ROUND_GAP_S);
  return true;
}

void beginSpinUp(uint32_t now) {
  phase = SPIN_UP; phaseStart = now;
  discInteg = 0; discCtlMs = now; discOpenLoop = false; discJamSince = 0; discSum = 0; discSamples = 0;
  discSettledSince = 0;
  discPulses0 = discJamPulses = hal_discPulses();
  hal_motorForward(DISC_FORWARD);
}

// One pass of the disc's speed loop: the model's duty for this speed and battery, trimmed by what the Hall
// switch measures. boost = the round is leaving, which takes more torque than the bearings do. ramping = the
// reference is still rising.
void discDrive(uint32_t now, float refRpm, bool boost, bool ramping) {
  float dt = (now - discCtlMs) / 1000.0f;
  if (dt < 0.02f) return;                                  // 50 times a second is plenty: a turn takes 0.36 s
  discCtlMs = now;
  float vbat  = max(hal_batteryVolts(), 5.0f);
  float volts = DISC_VOLTS_OFFSET + DISC_VOLTS_PER_RPM * refRpm + (boost ? DISC_BOOST_VOLTS : 0.0f);
  float duty  = volts / vbat * 100.0f;
  float rpm   = hal_discRpm();
  if (!discOpenLoop) {
    // The reading is 0 until the second pulse, about a third of a turn in. Trimming on that 0 made the disc
    // overshoot by 40 to 70 RPM (docs/model), so: no trim until the switch reads, and no integral while ramping.
    float trim = discInteg;
    if (rpm > 0) {
      float err = refRpm - rpm;
      if (!ramping) discInteg = constrain(discInteg + DISC_KI * err * dt, -40.0f, 40.0f);
      trim = DISC_KP * err + discInteg;
    }
    duty += trim * DISC_GAIN_VOLTS / vbat;                 // the same trim in volts whatever the battery's charge
  }
  motorDuty = (uint8_t)constrain(duty, 0.0f, (float)MOTOR_DUTY_MAX);
  hal_motorSetDuty(motorDuty);
  // jam: the driver holds the motor at its current limit and no magnet passes the Hall switch
  uint32_t pulses = hal_discPulses();
  if (hal_motorAmps() < MOTOR_JAM_AMPS || pulses != discJamPulses) { discJamSince = 0; discJamPulses = pulses; }
  else if (!discJamSince) discJamSince = now ? now : 1;
}

bool discJammed(uint32_t now) { return discJamSince && now - discJamSince >= MOTOR_JAM_MS; }

void abortCycle(const String &why) {
  hal_motorSetDuty(0); motorDuty = 0; hal_stepperRelease(); hal_shutter(false);
  if (roundsLeft) Serial.printf("[feeding] %u round(s) cancelled\n", roundsLeft);
  roundsLeft = 0;
  phase = IDLE; lastError = why;
  saveHopper();
  Serial.printf("[cycle] FAULT: %s\n", why.c_str());
#if SIMULATE_HARDWARE
  hal_sim_clearJam();
#endif
}

// Advance the stepper by one step if its interval has passed. Returns true when stepsLeft hits 0.
bool stepIfDue(int8_t dir) {
  uint32_t us = micros();
  if (us - lastStepUs >= STEP_INTERVAL_US && stepsLeft > 0) { hal_stepperStep(dir); stepsLeft--; lastStepUs = us; }
  return stepsLeft <= 0;
}

void runCycle() {
  uint32_t now = millis(), dt = now - phaseStart;
  switch (phase) {
    case IDLE: break;

    case OPEN_VALVE:                       // most of one turn, open loop: four full pockets swing over the outlet slots
      if (!hal_homeSensed()) leftHome = true;
      if (stepIfDue(+1)) { phase = HOME; phaseStart = now; stepsLeft = HOME_SEARCH_STEPS; }
      break;

    case HOME:                             // creep until S1 sees the next pocket's magnet; this corrects lost steps
      if (!hal_homeSensed()) leftHome = true;
      else if (leftHome) {                 // a magnet, and not the one we started on: the wheel really moved
        hal_stepperRelease();
        if (jamRetries) Serial.printf("[cycle] jam cleared after %u back-off(s)\n", jamRetries);
        phase = SETTLE_TRAY; phaseStart = now; break;
      }
      if (stepIfDue(+1)) {                 // search budget used up: the wheel is stuck short of the magnet
        if (jamRetries < JAM_RETRIES) {
          jamRetries++;
          Serial.printf("[cycle] no home: backing off, retry %u of %u\n", jamRetries, JAM_RETRIES);
          phase = BACK_OFF; phaseStart = now; stepsLeft = JAM_BACKOFF_STEPS;
        } else {
          abortCycle("wheel did not reach home after " + String(JAM_RETRIES) + " retries (jam?)");
        }
      }
      break;

    case BACK_OFF:                         // reverse a few degrees so a caught pellet can drop free, then search again.
      // The wheel may have stalled anywhere in the turn, so allow up to a full turn (plus the back-off) this time.
      if (stepIfDue(-1)) { phase = HOME; phaseStart = now; stepsLeft = STEPS_PER_INDEX + JAM_BACKOFF_STEPS; }
      break;

    case SETTLE_TRAY:                      // let the tray stop moving before reading it
      if (dt >= INDEX_SETTLE_MS) { phase = WEIGH_TRAY; phaseStart = now; }
      break;

    case WEIGH_TRAY: {                     // how much is in the tray now; what arrived comes off the hopper count
      float t = hal_readTrayGrams();
      if (isNaNf(t)) { abortCycle("tray scale stopped answering"); break; }
      float gain = t - trayPrev;
      if (gain > 0) lastGrams = max(0.0f, lastGrams - gain);
      trayPrev = t; lastTray = t; indexesDone++;
      emptyIndexes = gain < STEP_MIN_GRAMS ? emptyIndexes + 1 : 0;
      bool enough = t >= roundTarget - STEP_GRAMS_NOMINAL / 2 || t >= TRAY_MAX_GRAMS - STEP_GRAMS_NOMINAL;
      bool stalled = emptyIndexes >= EMPTY_INDEXES || indexesDone >= MAX_INDEXES_PER_ROUND;
      if (enough) beginSpinUp(now);
      else if (stalled && t > TRAY_EMPTY_GRAMS) { ranShort = true; beginSpinUp(now); }   // throw what there is
      else if (stalled) abortCycle("no feed reached the tray (hopper empty or feed bridged?)");
      else beginIndex();
      break;
    }

    case SPIN_UP: {                        // ramp so the suspended unit doesn't jerk, then wait for the disc to settle
      bool ramping = dt < MOTOR_RAMP_MS;
      discDrive(now, DISC_RPM * min(1.0f, (float)dt / MOTOR_RAMP_MS), false, ramping);
      if (discJammed(now)) { abortCycle("disc jammed: the motor is at its current limit and the disc is not turning"); break; }
      if (ramping) break;
      if (!discOpenLoop && hal_discPulses() == discPulses0 && dt >= MOTOR_RAMP_MS + DISC_TACH_WAIT_MS) {
        discOpenLoop = true;               // feed anyway, on the model's duty, rather than leave the fish unfed
        Serial.println("[cycle] no pulse from the disc's Hall switch: running this round at a fixed duty");
      }
      float rpm = hal_discRpm();
      if (fabsf(rpm - DISC_RPM) > DISC_RPM * DISC_RPM_BAND) discSettledSince = 0;
      else if (!discSettledSince) discSettledSince = now ? now : 1;
      bool settled = discSettledSince && now - discSettledSince >= DISC_SETTLE_MS;
      if (discOpenLoop || settled) {
        hal_shutter(true); phase = RELEASE; phaseStart = now; trayGoneReads = 0; trayGoneAt = 0; lastReleaseMs = -1;
      }
      else if (dt >= DISC_SPINUP_TIMEOUT_MS)
        abortCycle("disc did not settle at " + String(DISC_RPM) + " RPM: it reads " + String(rpm, 0));
      break;
    }

    case RELEASE:                          // shutter open, disc at speed: the four funnels empty onto it
      discDrive(now, DISC_RPM, dt < DISC_BOOST_MS, false);
      if (discJammed(now)) { abortCycle("disc jammed while the round was leaving"); break; }
      if (dt < DISC_BOOST_MS && !discOpenLoop) { discSum += hal_discRpm(); discSamples++; }
      if (RELEASE_ON_WEIGHT && !trayGoneAt) {   // weigh the tray as it empties: one quick reading whenever one is ready
        float g = hal_trayGramsNow();
        if (!isNaNf(g)) trayGoneReads = g <= TRAY_GONE_GRAMS ? trayGoneReads + 1 : 0;
        if (trayGoneReads >= TRAY_GONE_READS) { trayGoneAt = now ? now : 1; lastReleaseMs = dt; }
      }
      // Close once the tray has read empty and the last pellets have had time to fall clear. If it never reads
      // empty, close at RELEASE_MS anyway: the weighing after the disc stops says what is left.
      if ((trayGoneAt && now - trayGoneAt >= SHUTTER_CLEAR_MS && dt >= RELEASE_MIN_MS) || dt >= RELEASE_MS) {
        hal_shutter(false); phase = SCATTER; phaseStart = now;
        lastDiscRpm = discSamples ? discSum / discSamples : NAN;
      }
      break;

    case SCATTER:                          // keep spinning until the last pellets have left the disc
      discDrive(now, DISC_RPM, false, false);
      if (dt >= MOTOR_RUN_MS) { phase = SPIN_DOWN; phaseStart = now; }
      break;

    case SPIN_DOWN:
      hal_motorSetDuty(0); motorDuty = 0;
      phase = SETTLE; phaseStart = now;
      break;

    case SETTLE:                           // wait for the pendulum swing to die before weighing
      if (dt >= SETTLE_MS) { phase = WEIGH; phaseStart = now; }
      break;

    case WEIGH: {
      float left = hal_readTrayGrams();    // should be back near zero: it all went through the shutter
      float kept = isNaNf(left) ? 0.0f : max(0.0f, left);
      lastPortion = trayPrev - kept;
      owedGrams   = roundTarget - lastPortion;
      if (discOpenLoop) lastError = "disc speed sensor not reading: this round ran at a fixed duty";
      if (kept > TRAY_EMPTY_GRAMS) lastError = "feed left in the tray after the release (" + String(kept, 1) + " g)";
      if (ranShort) {
        lastError = "hopper ran out: this round threw " + String(lastPortion, 0) + " g of " + String(roundTarget, 0) + " g";
        if (roundsLeft) Serial.printf("[feeding] %u round(s) cancelled\n", roundsLeft);
        roundsLeft = 0;
      }
      trayPrev = kept; lastTray = isNaNf(left) ? NAN : left; lastDispense = time(nullptr); phase = IDLE;
      if (roundsLeft) nextRoundMs = millis() + ROUND_GAP_S * 1000UL;
      saveHopper();
      historyPush();                                   // the drop shows as a clean step
      Serial.printf("[cycle] done: %.1f g thrown in %u turn(s) at %.0f RPM, tray empty after %ld ms, %.0f g left by count\n",
                    lastPortion, indexesDone, lastDiscRpm, (long)lastReleaseMs, lastGrams);
      break;
    }
  }
}

void runRounds() {                         // start the next round of a feeding once the pause is over
  if (!roundsLeft || phase != IDLE || (int32_t)(millis() - nextRoundMs) < 0) return;
  String err;
  if (startDispense("round", err)) roundsLeft--;
  else { lastError = "feeding stopped early: " + err; roundsLeft = 0; }
}

void checkSchedule() {
  struct tm t; if (!nowLocal(t)) return;
  int minuteOfDay = t.tm_hour * 60 + t.tm_min;
  if (minuteOfDay == lastMinuteChecked) return;
  lastMinuteChecked = minuteOfDay;
  for (int i = 0; i < scheduleCount; i++)
    if (schedule[i].enabled && (schedule[i].days & (1 << t.tm_wday)) &&
        schedule[i].hour == t.tm_hour && schedule[i].minute == t.tm_min) {
      String err; if (!startFeeding("schedule", schedule[i].rounds, err)) Serial.printf("[schedule] skipped: %s\n", err.c_str());
      break;
    }
}

// ------------------------------------------------------------------ http --
bool authed() {
  if (strlen(DASH_PASSWORD) == 0) return true;
  if (server.authenticate(DASH_USER, DASH_PASSWORD)) return true;
  server.requestAuthentication(BASIC_AUTH, "Tank Feeder");
  return false;
}

void sendJson(int code, JsonDocument &doc) {
  String out; serializeJson(doc, out);
  server.sendHeader("Cache-Control", "no-store");
  server.send(code, "application/json", out);
}

void handleRoot() {
  if (!authed()) return;
  server.send_P(200, "text/html; charset=utf-8", DASHBOARD_HTML);
}

void fillSchedule(JsonArray arr) {
  for (int i = 0; i < scheduleCount; i++) {
    JsonObject e = arr.add<JsonObject>();
    char buf[8]; snprintf(buf, sizeof buf, "%02d:%02d", schedule[i].hour, schedule[i].minute);
    e["time"] = buf; e["on"] = schedule[i].enabled; e["rounds"] = schedule[i].rounds;
    JsonArray days = e["days"].to<JsonArray>();
    for (int d = 0; d < 7; d++) if (schedule[i].days & (1 << d)) days.add(DAY_NAMES[d]);
  }
}

void handleStatus() {
  if (!authed()) return;
  JsonDocument doc;
  doc["sim"]          = hal_isSimulated();
  doc["time"]         = isoTime(time(nullptr));
  doc["hopperGrams"]  = lastGrams;                          // counted since the last refill, not weighed
  doc["hopperFullGrams"] = HOPPER_FULL_GRAMS;
  doc["levelPct"]     = constrain(lastGrams / HOPPER_FULL_GRAMS * 100.0f, 0.0f, 100.0f);
  doc["lastRefill"]   = lastRefill ? isoTime(lastRefill) : (const char *)nullptr;
  doc["portionGrams"] = isNaNf(lastPortion) ? PORTION_GRAMS_NOMINAL : lastPortion;
  doc["roundGrams"]   = PORTION_GRAMS_NOMINAL;
  if (phase == IDLE) lastTray = hal_readTrayGrams();        // never read while motors run
  if (isNaNf(lastTray)) doc["trayGrams"] = (const char *)nullptr;   // tray scale not answering
  else                 doc["trayGrams"] = lastTray;
  doc["lastDispense"] = lastDispense ? isoTime(lastDispense) : (const char *)nullptr;
  time_t nx = nextScheduled();
  doc["nextDispense"] = nx ? isoTime(nx) : (const char *)nullptr;
  doc["battery"]      = hal_batteryVolts();
  if (isNaNf(lastDiscRpm)) doc["discRpm"] = (const char *)nullptr;   // no round yet, or the Hall switch was not reading
  else                     doc["discRpm"] = lastDiscRpm;             // mean while the last round left
  doc["discTargetRpm"] = DISC_RPM;
  if (lastReleaseMs < 0) doc["releaseMs"] = (const char *)nullptr;   // no round yet, or the tray was not seen to empty
  else                   doc["releaseMs"] = lastReleaseMs;           // shutter open until the tray read empty
  doc["batteryLow"]   = batteryLow();
  doc["rtcSynced"]    = timeSynced;
  doc["dispensing"]   = phase != IDLE || roundsLeft > 0;
  doc["roundsLeft"]   = roundsLeft;
  {
    RefillCheck rc = refillCheck(lastGrams);
    float have = lastGrams;
    bool need = rc.known && have < rc.needGrams;
    doc["feedingsLeft"] = rc.feedingsLeft;
    doc["refillBy"]     = rc.refillAt ? isoTime(rc.refillAt) : (const char *)nullptr;
    doc["refillNeeded"] = need;
    if (need) {
      struct tm t; nowLocal(t);
      bool weekend = t.tm_wday == 5 || t.tm_wday == 6 || t.tm_wday == 0;    // Fri, Sat, Sun
      char note[160];
      snprintf(note, sizeof note, "%s: %.0f g left by count, %.0f g needed until the %s refill (one spare feeding included)",
               weekend ? "Top up before the weekend" : "Top up soon", have, rc.needGrams, DAY_NAMES[REFILL_WDAY]);
      doc["refillNote"] = note;
    } else {
      doc["refillNote"] = (const char *)nullptr;
    }
  }
  doc["phase"]        = phaseName(phase);
  doc["lastError"]    = lastError.length() ? lastError.c_str() : (const char *)nullptr;
  doc["apMode"]       = apMode;
  fillSchedule(doc["schedule"].to<JsonArray>());
  sendJson(200, doc);
}

// Streams {"intervalSec":60,"samples":[{"t":"...","g":..,"v":..},...]} oldest first in
// chunks, so 1440 samples never sit in one ArduinoJson document (which would need ~100 KB).
void handleHistory() {
  if (!authed()) return;
  server.sendHeader("Cache-Control", "no-store");
  server.setContentLength(CONTENT_LENGTH_UNKNOWN);          // chunked transfer
  server.send(200, "application/json", "");
  String chunk; chunk.reserve(4096);
  chunk = "{\"intervalSec\":60,\"samples\":[";
  int start = (historyHead - historyCount + HISTORY_MAX) % HISTORY_MAX;
  for (int i = 0; i < historyCount; i++) {
    const HistorySample &s = history[(start + i) % HISTORY_MAX];
    char buf[80];
    snprintf(buf, sizeof buf, "%s{\"t\":\"%s\",\"g\":%.1f,\"v\":%.2f}",
             i ? "," : "", isoTime((time_t)s.epoch).c_str(), s.grams, s.volts);
    chunk += buf;
    if (chunk.length() > 3500) { server.sendContent(chunk); chunk = ""; }
  }
  chunk += "]}";
  server.sendContent(chunk);
  server.sendContent("");                                  // terminates the chunked body
}

void handleDispense() {                 // optional body {"rounds": n}: a whole feeding in rounds; default 1
  if (!authed()) return;
  int rounds = 1;
  if (server.hasArg("plain") && server.arg("plain").length()) {
    JsonDocument in;
    if (deserializeJson(in, server.arg("plain")) || !in.is<JsonObject>()) {
      JsonDocument out; out["ok"] = false; out["error"] = "bad json"; sendJson(400, out); return;
    }
    rounds = in["rounds"] | 1;
    if (rounds < 1 || rounds > MAX_ROUNDS) {
      JsonDocument out; out["ok"] = false; out["error"] = "rounds must be 1 to " + String(MAX_ROUNDS);
      sendJson(400, out); return;
    }
  }
  String err; bool ok = startFeeding("dashboard", rounds, err);
  JsonDocument doc; doc["ok"] = ok; if (!ok) doc["error"] = err;
  sendJson(ok ? 200 : 409, doc);
}

void handleScheduleGet() {
  if (!authed()) return;
  JsonDocument doc; fillSchedule(doc.to<JsonArray>()); sendJson(200, doc);
}

void handleSchedulePost() {
  if (!authed()) return;
  JsonDocument in, out;
  if (deserializeJson(in, server.arg("plain")) || !in.is<JsonArray>()) {
    out["error"] = "bad json"; sendJson(400, out); return;
  }
  int n = 0;
  for (JsonObject e : in.as<JsonArray>()) {
    if (n >= MAX_SCHEDULE) break;
    int h = -1, m = -1; sscanf(e["time"] | "", "%d:%d", &h, &m);
    if (h < 0 || h > 23 || m < 0 || m > 59) { out["error"] = "bad time"; sendJson(400, out); return; }
    uint8_t days = DEFAULT_DAYS;
    if (!e["days"].isNull()) {
      days = 0;
      for (JsonVariant v : e["days"].as<JsonArray>()) {
        int d = -1; for (int k = 0; k < 7; k++) if (strcmp(v | "", DAY_NAMES[k]) == 0) d = k;
        if (d < 0) { out["error"] = "bad day"; sendJson(400, out); return; }
        days |= 1 << d;
      }
      if (!days) { out["error"] = "no days"; sendJson(400, out); return; }
    }
    int rounds = e["rounds"] | DEFAULT_ROUNDS;
    if (rounds < 1 || rounds > MAX_ROUNDS) { out["error"] = "bad rounds"; sendJson(400, out); return; }
    schedule[n].hour = h; schedule[n].minute = m; schedule[n].enabled = e["on"] | true;
    schedule[n].days = days; schedule[n].rounds = rounds; n++;
  }
  scheduleCount = n; saveSchedule();
  out["ok"] = true; sendJson(200, out);
}

void handleTare() {                     // zero the tray scale; only with the tray empty
  if (!authed()) return;
  JsonDocument doc;
  if (phase != IDLE || roundsLeft) { doc["error"] = "busy"; sendJson(409, doc); return; }
  hal_tareTray(); trayPrev = 0; lastTray = hal_readTrayGrams(); doc["ok"] = true; sendJson(200, doc);
}

void handleRefilled() {                 // the hopper was just filled to the mark: restart the count
  if (!authed()) return;
  JsonDocument doc;
  if (phase != IDLE || roundsLeft) { doc["error"] = "busy"; sendJson(409, doc); return; }
  lastGrams = HOPPER_FULL_GRAMS; lastRefill = time(nullptr); saveHopper(); historyPush();
  Serial.println("[hopper] refilled to the mark: count reset");
  doc["ok"] = true; doc["hopperGrams"] = lastGrams; sendJson(200, doc);
}

void handleNotFound() {
  JsonDocument doc; doc["error"] = "not found"; sendJson(404, doc);
}

// ------------------------------------------------------------------ wifi --
void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("[wifi] connecting");
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 15000) { delay(250); Serial.print('.'); }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("[wifi] %s  http://%s/\n", WIFI_SSID, WiFi.localIP().toString().c_str());
    if (MDNS.begin(MDNS_HOSTNAME)) {
      MDNS.addService("http", "tcp", 80);
      Serial.printf("[wifi] also http://%s.local/\n", MDNS_HOSTNAME);
    } else {
      Serial.println("[wifi] mDNS failed to start");
    }
    configTzTime(TZ_INFO, NTP_SERVER);
  } else {
    apMode = true;
    WiFi.mode(WIFI_AP); WiFi.softAP("TankFeeder-Setup");
    Serial.printf("[wifi] no network; AP TankFeeder-Setup at http://%s/\n", WiFi.softAPIP().toString().c_str());
  }
}

// ----------------------------------------------------------------- setup --
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\nAFD firmware starting");
  hal_begin();
  loadSchedule();
  loadHopper();
  seedClockFromRtc();
  connectWifi();

  server.on("/",              HTTP_GET,  handleRoot);
  server.on("/index.html",    HTTP_GET,  handleRoot);
  server.on("/api/status",    HTTP_GET,  handleStatus);
  server.on("/api/dispense",  HTTP_POST, handleDispense);
  server.on("/api/schedule",  HTTP_GET,  handleScheduleGet);
  server.on("/api/schedule",  HTTP_POST, handleSchedulePost);
  server.on("/api/history",   HTTP_GET,  handleHistory);
  server.on("/api/tare",      HTTP_POST, handleTare);
  server.on("/api/refilled",  HTTP_POST, handleRefilled);
  server.onNotFound(handleNotFound);
  server.begin();
  historyPush();                                   // first history point at boot
  lastHistoryMs = millis();
}

void loop() {
  server.handleClient();
  runCycle();
  runRounds();
  checkSchedule();
  hal_tick(millis(), motorDuty);

  // history: one sample a minute, taken between cycles (the WEIGH phase adds its own)
  if (phase == IDLE && millis() - lastHistoryMs >= HISTORY_INTERVAL_MS) {
    lastHistoryMs = millis();
    historyPush();
  }

  // once NTP lands, note it and push the time into the RTC so it survives offline
  static uint32_t lastSyncCheck = 0;
  if (!timeSynced && millis() - lastSyncCheck > 2000) {
    lastSyncCheck = millis();
    time_t now = time(nullptr);
    if (now > 1700000000) { timeSynced = true; struct tm t; localtime_r(&now, &t); hal_rtcSet(t); Serial.println("[time] synced"); }
  }
}
