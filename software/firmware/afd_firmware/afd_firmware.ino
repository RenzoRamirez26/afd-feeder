/*
  Automated Food Dispenser (AFD) — ESP32 firmware
  Doc No. AFD-003  Rev. B

  What it does:
    - Joins Wi-Fi (falls back to its own access point "TankFeeder-Setup")
    - Syncs time by NTP; keeps a DS3231 as backup on the real build
    - Serves the dashboard and the JSON API (same contract as sim/sim_server.py)
    - Runs the feeding schedule and a non-blocking dispense state machine
    - Detects a jammed valve (backs off and retries JAM_RETRIES times first), locks out on low
      battery, persists the schedule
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

struct ScheduleEntry { uint8_t hour, minute; bool enabled; };
ScheduleEntry schedule[MAX_SCHEDULE];
int           scheduleCount = 0;

// Order: drop one portion into the still bowl, weigh it, then spin the disc to throw it.
enum Phase { IDLE, OPEN_VALVE, HOME, BACK_OFF, SETTLE_PORTION, WEIGH_PORTION,
             SPIN_UP, SCATTER, SPIN_DOWN, SETTLE, WEIGH };
Phase     phase        = IDLE;
uint32_t  phaseStart   = 0;
long      stepsLeft    = 0;
uint32_t  lastStepUs   = 0;
uint8_t   jamRetries   = 0;     // back-off attempts used in this cycle
bool      leftHome     = false; // the magnet we started on has left S1, so the rotor really moved
uint8_t   motorDuty    = 0;
bool      valveOpen    = false;

time_t    lastDispense = 0;
float     lastPortion  = NAN;
float     gramsBefore  = NAN;
float     bowlBefore   = NAN;   // bowl reading just before the drop (should be about 0)
float     lastBowl     = NAN;
float     lastGrams    = NAN;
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
  s.grams = isNaNf(lastGrams) ? 0.0f : lastGrams;
  s.volts = hal_batteryVolts();
  historyHead = (historyHead + 1) % HISTORY_MAX;
  if (historyCount < HISTORY_MAX) historyCount++;
}

const char *phaseName(Phase p) {
  switch (p) {
    case OPEN_VALVE: return "open valve"; case HOME: return "home"; case BACK_OFF: return "back off";
    case SETTLE_PORTION: return "settle"; case WEIGH_PORTION: return "weigh portion";
    case SPIN_UP: return "spin up"; case SCATTER: return "scatter"; case SPIN_DOWN: return "spin down";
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

time_t nextScheduled() {
  struct tm now; if (!nowLocal(now)) return 0;
  time_t nowT = mktime(&now), best = 0;
  for (int i = 0; i < scheduleCount; i++) {
    if (!schedule[i].enabled) continue;
    struct tm c = now; c.tm_hour = schedule[i].hour; c.tm_min = schedule[i].minute; c.tm_sec = 0;
    time_t ct = mktime(&c);
    if (ct <= nowT) ct += 86400;
    if (!best || ct < best) best = ct;
  }
  return best;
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
  }
  prefs.end();
  if (scheduleCount == 0) {
    scheduleCount = 4;
    schedule[0] = {8, 0, true}; schedule[1] = {13, 0, true}; schedule[2] = {18, 0, true}; schedule[3] = {22, 0, false};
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
  }
  prefs.end();
}

// -------------------------------------------------------- dispense cycle --
bool batteryLow() { return hal_batteryVolts() < BATTERY_LOW_VOLTS; }

bool startDispense(const char *source, String &err) {
  if (phase != IDLE)  { err = "dispense already in progress"; return false; }
  if (batteryLow())   { err = "battery low: dispensing locked out"; return false; }
  if (!isNaNf(lastGrams) && lastGrams < PORTION_GRAMS_NOMINAL) { err = "hopper empty"; return false; }
  lastError = "";
  gramsBefore = hal_readGrams();
  bowlBefore  = hal_readBowlGrams();
  phase = OPEN_VALVE; phaseStart = millis(); stepsLeft = INDEX_LEAD_STEPS; jamRetries = 0; leftHome = false;
  if (!hal_homeSensed()) {                         // left mid-index (an earlier fault, or turned by hand):
    phase = HOME; stepsLeft = STEPS_PER_INDEX;     // finish that index to the next magnet instead of starting a new one
    leftHome = true; valveOpen = true;
  }
  historyPush();                                   // level just before the portion leaves
  Serial.printf("[cycle] start (%s)\n", source);
  return true;
}

void abortCycle(const String &why) {
  hal_motorSetDuty(0); motorDuty = 0; hal_stepperRelease(); valveOpen = false;
  phase = IDLE; lastError = why;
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

    case OPEN_VALVE:                       // most of one index, open loop: the next pocket swings over the outlet
      if (!hal_homeSensed()) leftHome = true;
      if (stepIfDue(+1)) { valveOpen = true; phase = HOME; phaseStart = now; stepsLeft = HOME_SEARCH_STEPS; }
      break;

    case HOME:                             // creep until S1 sees that pocket's magnet; this corrects lost steps
      if (!hal_homeSensed()) leftHome = true;
      else if (leftHome) {                 // a magnet, and not the one we started on: the rotor really moved
        hal_stepperRelease(); valveOpen = false;
        if (jamRetries) Serial.printf("[cycle] jam cleared after %u back-off(s)\n", jamRetries);
        phase = SETTLE_PORTION; phaseStart = now; break;
      }
      if (stepIfDue(+1)) {                 // search budget used up: the rotor is stuck short of the magnet
        if (jamRetries < JAM_RETRIES) {
          jamRetries++;
          Serial.printf("[cycle] no home: backing off, retry %u of %u\n", jamRetries, JAM_RETRIES);
          phase = BACK_OFF; phaseStart = now; stepsLeft = JAM_BACKOFF_STEPS;
        } else {
          abortCycle("valve did not reach home after " + String(JAM_RETRIES) + " retries (jam?)");
        }
      }
      break;

    case BACK_OFF:                         // reverse a few degrees so a caught pellet can drop free, then search again.
      // The rotor may have stalled anywhere in the index, so allow up to a full index (plus the back-off) this time.
      if (stepIfDue(-1)) { phase = HOME; phaseStart = now; stepsLeft = STEPS_PER_INDEX + JAM_BACKOFF_STEPS; }
      break;

    case SETTLE_PORTION:                   // let the bowl stop swinging before weighing the portion
      if (dt >= SETTLE_MS) { phase = WEIGH_PORTION; phaseStart = now; }
      break;

    case WEIGH_PORTION: {                  // the bowl scale (U7) says how much actually dropped
      float b = hal_readBowlGrams();
      lastBowl = b;
      if (!isNaNf(b) && !isNaNf(bowlBefore)) {
        lastPortion = b - bowlBefore;
        if (lastPortion < PORTION_MIN_GRAMS) {
          abortCycle("no feed reached the bowl (hopper empty or feed bridged?)");
          break;
        }
      }                                    // bowl scale missing: carry on, the hopper difference is the fallback
      phase = SPIN_UP; phaseStart = now;
      break;
    }

    case SPIN_UP: {                        // ramp so the suspended unit doesn't jerk
      motorDuty = (uint8_t)min<uint32_t>(MOTOR_DUTY_MAX, (uint32_t)MOTOR_DUTY_MAX * dt / MOTOR_RAMP_MS);
      hal_motorSetDuty(motorDuty);
      if (dt >= MOTOR_RAMP_MS) { phase = SCATTER; phaseStart = now; }
      break;
    }

    case SCATTER:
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
      float after = hal_readGrams();
      float left  = hal_readBowlGrams();   // should be back near zero: the disc threw it all
      bool bowlOk = !isNaNf(lastBowl) && !isNaNf(bowlBefore);
      if (!bowlOk && !isNaNf(after) && !isNaNf(gramsBefore)) lastPortion = gramsBefore - after;
      if (!isNaNf(left) && !isNaNf(bowlBefore) && left - bowlBefore > BOWL_EMPTY_GRAMS)
        lastError = "feed left in the bowl after scattering (" + String(left - bowlBefore, 1) + " g)";
      lastGrams = after; lastBowl = left; lastDispense = time(nullptr); phase = IDLE;
      historyPush();                                   // the drop shows as a clean step
      Serial.printf("[cycle] done: %.1f g dispensed, %.0f g left\n", lastPortion, after);
      break;
    }
  }
}

void checkSchedule() {
  struct tm t; if (!nowLocal(t)) return;
  int minuteOfDay = t.tm_hour * 60 + t.tm_min;
  if (minuteOfDay == lastMinuteChecked) return;
  lastMinuteChecked = minuteOfDay;
  for (int i = 0; i < scheduleCount; i++)
    if (schedule[i].enabled && schedule[i].hour == t.tm_hour && schedule[i].minute == t.tm_min) {
      String err; if (!startDispense("schedule", err)) Serial.printf("[schedule] skipped: %s\n", err.c_str());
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
    e["time"] = buf; e["on"] = schedule[i].enabled;
  }
}

void handleStatus() {
  if (!authed()) return;
  if (phase == IDLE) lastGrams = hal_readGrams();          // never read while motors run
  JsonDocument doc;
  doc["sim"]          = hal_isSimulated();
  doc["time"]         = isoTime(time(nullptr));
  doc["hopperGrams"]  = isNaNf(lastGrams) ? 0 : lastGrams;
  doc["levelPct"]     = isNaNf(lastGrams) ? 0 : constrain(lastGrams / HOPPER_FULL_GRAMS * 100.0f, 0.0f, 100.0f);
  doc["portionGrams"] = isNaNf(lastPortion) ? PORTION_GRAMS_NOMINAL : lastPortion;
  if (phase == IDLE) lastBowl = hal_readBowlGrams();
  if (isNaNf(lastBowl)) doc["bowlGrams"] = (const char *)nullptr;   // bowl scale not answering
  else                 doc["bowlGrams"] = lastBowl;
  doc["lastDispense"] = lastDispense ? isoTime(lastDispense) : (const char *)nullptr;
  time_t nx = nextScheduled();
  doc["nextDispense"] = nx ? isoTime(nx) : (const char *)nullptr;
  doc["battery"]      = hal_batteryVolts();
  doc["batteryLow"]   = batteryLow();
  doc["rtcSynced"]    = timeSynced;
  doc["dispensing"]   = phase != IDLE;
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

void handleDispense() {
  if (!authed()) return;
  String err; bool ok = startDispense("dashboard", err);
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
    schedule[n].hour = h; schedule[n].minute = m; schedule[n].enabled = e["on"] | true; n++;
  }
  scheduleCount = n; saveSchedule();
  out["ok"] = true; sendJson(200, out);
}

void handleTare() {
  if (!authed()) return;
  JsonDocument doc;
  if (phase != IDLE) { doc["error"] = "busy"; sendJson(409, doc); return; }
  hal_tare(); lastGrams = hal_readGrams(); doc["ok"] = true; sendJson(200, doc);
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
  server.onNotFound(handleNotFound);
  server.begin();
  lastGrams = hal_readGrams();
  historyPush();                                   // first history point at boot
  lastHistoryMs = millis();
}

void loop() {
  server.handleClient();
  runCycle();
  checkSchedule();
  hal_tick(millis(), valveOpen, motorDuty);

  // history: one sample a minute, taken between cycles (the WEIGH phase adds its own)
  if (phase == IDLE && millis() - lastHistoryMs >= HISTORY_INTERVAL_MS) {
    lastHistoryMs = millis();
    lastGrams = hal_readGrams();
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
