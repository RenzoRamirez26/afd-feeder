#!/usr/bin/env python3
"""
AFD simulated feeder — a stand-in for the ESP32 that serves the dashboard
and answers the same HTTP API, with simulated hardware behind it.

Run:    python sim_server.py                 # http://localhost:8080, no password
        python sim_server.py --password fish # ask for a password (any username)
        python sim_server.py --port 9000 --speed 60   # 60x faster clock for demos
        python sim_server.py --dashboard /path/to/scratch.html   # serve another HTML file at /

Then open http://localhost:8080 on this computer, or http://<this computer's
address>:8080 from a phone on the same Wi-Fi.

Standard library only. The API below is the contract the firmware follows,
so the dashboard needs no changes when the real board replaces this script.

  GET  /api/status            feeder state as JSON
  POST /api/dispense          start a feeding: optional body {"rounds": n} (default 1); each round is dosed
                              by weight to 123 g and thrown ROUND_GAP_S apart (409 if busy or locked out)
  GET  /api/schedule          [{time:"HH:MM", on:true, days:["Sun","Mon","Wed","Fri"], rounds:3}, ...]
  GET  /api/history           last 24 h, one sample a minute of feeder time plus one at the start
                              and end of each dispense: {intervalSec: 60, samples: [{t, g, v}, ...]} oldest
                              first (t ISO time, g hopper grams by count, v battery volts); seeded with a
                              plausible previous day at start-up so the chart is never empty
  POST /api/schedule          replace the schedule with the posted list (days and rounds optional:
                              Sun/Mon/Wed/Fri and 3 rounds when left out)
  POST /api/tare              zero the tray's load cell with the tray empty
  POST /api/refilled          the hopper was filled to the mark: restart the count at HOPPER_FULL_G
  POST /api/sim/refill        (sim only) pour feed into the hopper up to the mark (the count does not
                              change until /api/refilled)
  POST /api/sim/set           (sim only) {"hopper": g, "count": g}: what is really in the hopper, and what
                              the feeder believes; for tests and demos
  POST /api/sim/empty         (sim only) pour the food out of the hopper
  POST /api/sim/jam           (sim only) make the next cycle jam
"""

import argparse
import base64
import json
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
DASHBOARD = HERE.parent / "dashboard" / "index.html"

# ---------------------------------------------------------------- physics --
# Same numbers as the mathematical model report (AFD-00x). Change here, and
# the simulated feeder behaves differently; the dashboard just shows it.
HOPPER_FULL_G = 3100.0      # 7.0 L to the refill mark at 0.45 g/cm3 (AquaMax pellets)
PORTION_G = 123.0           # one round of a feeding, dosed by weight in the tray
STEP_G = 12.4               # one 45 degree turn of the feed wheel: four 3.1 g pockets
STEP_SCATTER = 0.08         # +/- 8% turn-to-turn variation
STEP_MIN_G = STEP_G * 0.25  # a turn that adds less than this found no feed
TRAY_MAX_G = 150.0          # never load the tray past this
TRAY_EMPTY_G = 2.0
MAX_INDEXES_PER_ROUND = 24
EMPTY_INDEXES = 3           # turns in a row with almost nothing = hopper empty or feed bridged
BATTERY_FULL_V = 8.4        # two-cell pack
BATTERY_EMPTY_V = 6.0
BATTERY_LOW_V = 6.6         # lockout threshold (3.3 V per cell)
BATTERY_DAYS = 7.0          # days from full to empty with 4 feedings/day
HISTORY_MAX = 1440          # 24 h of one-minute samples, same as the firmware's RAM ring
HISTORY_INTERVAL_S = 60     # seconds of feeder time between samples

# Schedule: same rules as config.h. DSU feeds Sun, Mon, Wed, Fri and refills every Thursday.
DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]     # index = day of week, Sunday 0
DEFAULT_DAYS = ["Sun", "Mon", "Wed", "Fri"]
DEFAULT_ROUNDS = 3          # half a bucket (a 4 in x 8 in bucket holds about 1.65 L)
MAX_ROUNDS = 12
ROUND_GAP_S = 120           # pause between the rounds of one feeding (pellets float, then sink)
REFILL_WDAY = 4             # Thursday, Sunday = 0: no feeding that day, and the weekend comes right after
REFILL_HOUR = 12
SPARE_FEEDINGS = 1          # one extra feeding in hand, in case the refill slips a day

DISC_RPM = 165              # the firmware holds the disc here with a speed loop (config.h DISC_RPM)

# Dispense state machine timing, in seconds of feeder time. Same order as the firmware: turn the wheel
# 45 degrees, let the tray settle, weigh it, and repeat until the round's weight is in the tray; then spin
# the disc up, open the shutter, keep spinning, stop, and check the tray is empty.
PHASE_S = {"open valve": 0.9, "home": 0.2, "settle tray": 0.7, "weigh tray": 0.2, "spin up": 3.3, "release": 0.9,
           "scatter": 2.5, "spin down": 0.2, "settle end": 2.0, "weigh": 1.0}
PHASE_NEXT = {"open valve": "home", "home": "settle tray", "settle tray": "weigh tray", "spin up": "release",
              "release": "scatter", "scatter": "spin down", "spin down": "settle end", "settle end": "weigh"}
TRAY_NOISE_G = 0.012        # HX711 rms noise on the 1 kg tray cell


class Feeder:
    """Simulated feeder. All times are 'feeder time', which can run faster
    than wall time for demos (speed > 1)."""

    def __init__(self, speed=1.0):
        self.lock = threading.Lock()
        self.speed = speed
        self.t0_wall = time.time()
        self.t0_feeder = datetime.now()
        self.grams = 2800.0                # what is really in the hopper
        self.count = 2800.0                # what the feeder believes: counted down from the last refill
        self.last_refill = None
        self.tray = 0.0                    # feed sitting in the weigh tray
        self.tray_tare = 0.0
        self.tray_prev = 0.0               # tray reading after the last turn
        self.target = PORTION_G            # grams this round aims for
        self.owed = 0.0                    # what earlier rounds of this feeding fell short (+) or overshot (-)
        self.indexes = 0
        self.empty_indexes = 0
        self.ran_short = False
        self.last_portion = PORTION_G
        self.last_disc_rpm = None   # mean disc speed while the last round left; None until a round has run
        self.last_release_ms = None  # how long the tray took to read empty with the shutter open
        self.battery = 7.9
        self.last_dispense = None
        self.last_error = None
        self.dispensing = False
        self.phase = None
        self.phase_ends = None
        self.jam_next = False
        self.rounds_left = 0               # rounds of the current feeding not started yet
        self.next_round_at = None
        self.last_minute_checked = None
        self.schedule = [{"time": "08:00", "on": True, "days": list(DEFAULT_DAYS), "rounds": DEFAULT_ROUNDS}]
        self.history = deque(maxlen=HISTORY_MAX)   # [{t, g, v}], oldest first
        self.last_sample = None                    # feeder time of the last minute sample
        self._seed_history()
        threading.Thread(target=self._run, daemon=True).start()

    # -- time --
    def now(self):
        return self.t0_feeder + timedelta(seconds=(time.time() - self.t0_wall) * self.speed)

    @staticmethod
    def wday(t):
        """Day of week with Sunday = 0, as in C's tm_wday."""
        return (t.weekday() + 1) % 7

    def upcoming(self, days=28):
        """(time, rounds) of every scheduled feeding after now, in order."""
        now = self.now()
        out = []
        for d in range(days + 1):
            day = (now + timedelta(days=d)).replace(second=0, microsecond=0)
            for item in self.schedule:
                if not item["on"]:
                    continue
                h, m = map(int, item["time"].split(":"))
                t = day.replace(hour=h, minute=m)
                if t > now and DAY_NAMES[self.wday(t)] in item["days"]:
                    out.append((t, item["rounds"]))
        return sorted(out)

    def next_scheduled(self):
        nxt = self.upcoming(7)
        return nxt[0][0] if nxt else None

    def next_refill(self):
        now = self.now()
        for d in range(8):
            t = (now + timedelta(days=d)).replace(hour=REFILL_HOUR, minute=0, second=0, microsecond=0)
            if self.wday(t) == REFILL_WDAY and t > now:
                return t
        return None

    def refill_check(self, hopper):
        """Grams needed until the next refill plus SPARE_FEEDINGS, and how many feedings the hopper covers."""
        per = PORTION_G                                 # a round is dosed to this weight
        refill_at = self.next_refill()
        cum = need = self.rounds_left * per
        covering, left, spares = cum <= hopper, 0, 0
        for t, rounds in self.upcoming(28):
            g = rounds * per
            if t < refill_at:
                need += g
            elif spares < SPARE_FEEDINGS:
                need += g
                spares += 1
            cum += g
            if covering and cum <= hopper:
                left += 1
            else:
                covering = False
        return need, left, refill_at

    # -- actions --
    def start_feeding(self, source, rounds):
        """A feeding: `rounds` rounds of PORTION_G each, ROUND_GAP_S apart."""
        if not isinstance(rounds, int) or not 1 <= rounds <= MAX_ROUNDS:
            return False, f"rounds must be 1 to {MAX_ROUNDS}"
        with self.lock:
            if self.rounds_left:
                return False, "dispense already in progress"
            self.owed = 0.0
        ok, err = self.start_dispense(source)
        if ok:
            with self.lock:
                self.rounds_left = rounds - 1
        return ok, err

    def start_dispense(self, source):
        """One round: fill the tray to the round's weight, then throw it."""
        with self.lock:
            if self.dispensing:
                return False, "dispense already in progress"
            if self.battery < BATTERY_LOW_V:
                return False, "battery low: dispensing locked out"
            self.dispensing = True
            self.last_error = None
            self.target = max(PORTION_G * 0.5, min(TRAY_MAX_G, PORTION_G + self.owed))
            self.tray_prev = self.tray - self.tray_tare
            self.indexes, self.empty_indexes, self.ran_short = 0, 0, False
            # feed left in the tray by a stopped round counts toward this one
            self._enter_phase("spin up" if self.tray_prev >= self.target - STEP_G / 2 else "open valve")
            self._sample(self.now())        # level just before the round leaves
            print(f"[{self.now():%H:%M:%S}] round started ({source}), target {self.target:.0f} g")
            return True, None

    def _enter_phase(self, name):
        self.phase_key = name
        self.phase = {"settle tray": "settle", "settle end": "settle"}.get(name, name)
        self.phase_ends = self.now() + timedelta(seconds=PHASE_S[name])

    def tare(self):
        """Zero the tray's load cell (only sensible with the tray empty). False if busy."""
        with self.lock:
            if self.dispensing or self.rounds_left:
                return False
            self.tray_tare = self.tray
            self.tray_prev = 0.0
            return True

    def refilled(self):
        """The hopper was filled to the mark: restart the count. False if busy."""
        with self.lock:
            if self.dispensing or self.rounds_left:
                return False
            self.count = HOPPER_FULL_G
            self.last_refill = self.now()
            self._sample(self.now())
            return True

    def refill(self):
        """(sim) pour feed in up to the mark. The count does not know until refilled() is called."""
        with self.lock:
            self.grams = HOPPER_FULL_G

    def empty(self):
        with self.lock:
            self.grams = 0.0

    # -- history --
    def _sample(self, now):
        """Append one history sample: the counted hopper level. Caller holds the lock."""
        self.history.append({"t": now.isoformat(timespec="seconds"), "g": round(self.count, 1), "v": round(self.battery, 2)})
        self.last_sample = now

    def _seed_history(self):
        """Invent the previous 24 h: the count was one feeding higher before each scheduled
        feeding that has already happened, and the battery was a little fuller."""
        import random
        now = self.now()
        start = now - timedelta(seconds=HISTORY_MAX * HISTORY_INTERVAL_S)

        def rounds_at(t):                               # rounds fed at minute t, 0 if none
            return sum(s["rounds"] for s in self.schedule if s["on"] and s["time"] == t.strftime("%H:%M")
                       and DAY_NAMES[self.wday(t)] in s["days"])
        grams = self.count
        for i in range(HISTORY_MAX):                    # count the feedings in the window, backwards
            t = start + timedelta(seconds=i * HISTORY_INTERVAL_S)
            grams += PORTION_G * rounds_at(t)
        grams = min(grams, HOPPER_FULL_G)
        drain_per_s = (BATTERY_FULL_V - BATTERY_EMPTY_V) / (BATTERY_DAYS * 86400)
        for i in range(HISTORY_MAX):
            t = start + timedelta(seconds=i * HISTORY_INTERVAL_S)
            for _ in range(rounds_at(t)):
                grams -= PORTION_G + random.uniform(-STEP_G / 2, STEP_G / 2)
            volts = self.battery + drain_per_s * (now - t).total_seconds()
            self.history.append({"t": t.isoformat(timespec="seconds"), "g": round(max(0.0, grams), 1),
                                 "v": round(min(BATTERY_FULL_V, volts), 2)})
        self.last_sample = now

    def history_payload(self):
        with self.lock:
            return {"intervalSec": HISTORY_INTERVAL_S, "samples": list(self.history)}

    def arm_jam(self):
        with self.lock:
            self.jam_next = True

    def set_schedule(self, items):
        clean = []
        for it in items:
            t = str(it.get("time", ""))
            h, m = t.split(":")
            h, m = int(h), int(m)
            if not (0 <= h < 24 and 0 <= m < 60):
                raise ValueError("bad time " + t)
            days = it.get("days", DEFAULT_DAYS)
            if not days or any(d not in DAY_NAMES for d in days):
                raise ValueError("bad days " + repr(days))
            rounds = it.get("rounds", DEFAULT_ROUNDS)
            if not isinstance(rounds, int) or not 1 <= rounds <= MAX_ROUNDS:
                raise ValueError("bad rounds " + repr(rounds))
            clean.append({"time": f"{h:02d}:{m:02d}", "on": bool(it.get("on", True)),
                          "days": [d for d in DAY_NAMES if d in days], "rounds": rounds})
        with self.lock:
            self.schedule = clean[:12]

    # -- background loop: scheduler + dispense state machine + battery --
    def _run(self):
        import random
        last_wall = time.time()
        while True:
            time.sleep(0.1)
            now_wall = time.time()
            dt = (now_wall - last_wall) * self.speed
            last_wall = now_wall
            with self.lock:
                # battery drains over BATTERY_DAYS; motors add a little during a cycle
                drain = (BATTERY_FULL_V - BATTERY_EMPTY_V) / (BATTERY_DAYS * 86400) * dt
                if self.dispensing:
                    drain *= 40
                self.battery = max(BATTERY_EMPTY_V, self.battery - drain)

                now = self.now()
                # history: one sample a minute of feeder time, skipped mid-cycle (start_dispense and
                # the end-of-cycle sample below bracket the drop, so every dispense is a clean step)
                if not self.dispensing and (self.last_sample is None or
                                            (now - self.last_sample).total_seconds() >= HISTORY_INTERVAL_S):
                    self._sample(now)
                # scheduler: fire once per matching minute
                key = now.strftime("%H:%M")
                if key != self.last_minute_checked:
                    self.last_minute_checked = key
                    due = [s for s in self.schedule if s["on"] and s["time"] == key
                           and DAY_NAMES[self.wday(now)] in s["days"]]
                    if due and not self.dispensing and not self.rounds_left:
                        self.lock.release()
                        try:
                            self.start_feeding("schedule", due[0]["rounds"])
                        finally:
                            self.lock.acquire()
                # next round of a feeding, once the pause is over
                if self.rounds_left and not self.dispensing and now >= self.next_round_at:
                    self.lock.release()
                    try:
                        ok, err = self.start_dispense("round")
                    finally:
                        self.lock.acquire()
                    if ok:
                        self.rounds_left -= 1
                    else:
                        self.last_error, self.rounds_left = "feeding stopped early: " + err, 0

                # state machine
                if self.dispensing and now >= self.phase_ends:
                    key = self.phase_key
                    if key == "home" and self.jam_next:
                        # the firmware backs off and retries JAM_RETRIES (3) times before giving up
                        self.jam_next = False
                        self._fault(now, "wheel did not reach home after 3 retries (jam?)")
                        continue
                    if key == "open valve":             # four full pockets reach the outlet slots and drop into the tray
                        moved = min(self.grams, STEP_G * (1 + random.uniform(-STEP_SCATTER, STEP_SCATTER)))
                        self.grams -= moved
                        self.tray += moved
                    if key == "weigh tray":             # what arrived comes off the hopper count
                        t = self.tray - self.tray_tare + random.gauss(0, TRAY_NOISE_G)
                        gain = t - self.tray_prev
                        if gain > 0:
                            self.count = max(0.0, self.count - gain)
                        self.tray_prev = t
                        self.indexes += 1
                        self.empty_indexes = self.empty_indexes + 1 if gain < STEP_MIN_G else 0
                        enough = t >= self.target - STEP_G / 2 or t >= TRAY_MAX_G - STEP_G
                        stalled = self.empty_indexes >= EMPTY_INDEXES or self.indexes >= MAX_INDEXES_PER_ROUND
                        if enough:
                            self._enter_phase("spin up")
                        elif stalled and t > TRAY_EMPTY_G:
                            self.ran_short = True       # throw what there is
                            self._enter_phase("spin up")
                        elif stalled:
                            self._fault(now, "no feed reached the tray (hopper empty or feed bridged?)")
                        else:
                            self._enter_phase("open valve")
                        continue
                    if key == "release":                # shutter open, disc at speed: the tray empties onto it
                        self.tray = 0.0
                        self.last_disc_rpm = round(DISC_RPM * (1 + random.gauss(0, 0.015)), 1)   # the loop holds it
                        self.last_release_ms = random.choice((500, 600, 600, 700))   # the scale reads every 100 ms
                    if key == "weigh":
                        kept = max(0.0, self.tray - self.tray_tare)
                        self.last_portion = round(self.tray_prev - kept, 1)
                        self.owed = self.target - self.last_portion
                        if self.ran_short:
                            self.last_error = (f"hopper ran out: this round threw {self.last_portion:.0f} g "
                                               f"of {self.target:.0f} g")
                            self.rounds_left = 0
                        self.tray_prev = kept
                        self.dispensing = False
                        self.phase = None
                        self.last_dispense = now
                        self._sample(now)
                        if self.rounds_left:
                            self.next_round_at = now + timedelta(seconds=ROUND_GAP_S)
                        print(f"[{now:%H:%M:%S}] round done: {self.last_portion:.1f} g in {self.indexes} turn(s), "
                              f"{self.count:.0f} g left by count")
                    else:
                        self._enter_phase(PHASE_NEXT[key])

    def _fault(self, now, why):
        """Stop the cycle and cancel the rest of the feeding. Caller holds the lock."""
        self.dispensing = False
        self.phase = None
        self.last_error = why
        self.rounds_left = 0
        print(f"[{now:%H:%M:%S}] FAULT: {why}")

    # -- status --
    def status(self):
        import random
        with self.lock:
            reading = self.count                     # counted since the last refill, not weighed
            nxt = self.next_scheduled()
            need, left, refill_at = self.refill_check(reading)
            short = reading < need
            weekend = self.wday(self.now()) in (5, 6, 0)
            note = (f"{'Top up before the weekend' if weekend else 'Top up soon'}: {reading:.0f} g left by count, "
                    f"{need:.0f} g needed until the {DAY_NAMES[REFILL_WDAY]} refill "
                    "(one spare feeding included)") if short else None
            return {
                "sim": True,
                "time": self.now().isoformat(timespec="seconds"),
                "levelPct": max(0.0, min(100.0, reading / HOPPER_FULL_G * 100)),
                "hopperGrams": round(reading, 1),
                "hopperFullGrams": HOPPER_FULL_G,
                "lastRefill": self.last_refill.isoformat(timespec="seconds") if self.last_refill else None,
                "portionGrams": self.last_portion,
                "roundGrams": PORTION_G,
                "trayGrams": round(self.tray - self.tray_tare + random.gauss(0, TRAY_NOISE_G), 2),
                "lastDispense": self.last_dispense.isoformat(timespec="seconds") if self.last_dispense else None,
                "nextDispense": nxt.isoformat(timespec="seconds") if nxt else None,
                "battery": round(self.battery, 2),
                "discRpm": self.last_disc_rpm,
                "discTargetRpm": DISC_RPM,
                "releaseMs": self.last_release_ms,
                "batteryLow": self.battery < BATTERY_LOW_V,
                "rtcSynced": True,
                "dispensing": self.dispensing or self.rounds_left > 0,
                "roundsLeft": self.rounds_left,
                "feedingsLeft": left,
                "refillBy": refill_at.isoformat(timespec="seconds") if refill_at else None,
                "refillNeeded": short,
                "refillNote": note,
                "phase": self.phase,
                "lastError": self.last_error,
                "schedule": [dict(s) for s in self.schedule],
            }


# ------------------------------------------------------------------ http --
class Handler(BaseHTTPRequestHandler):
    feeder: Feeder = None
    password: str = None
    dashboard: Path = DASHBOARD      # the HTML served at /

    def log_message(self, fmt, *args):  # quieter log: only API writes
        if self.command == "POST":
            super().log_message(fmt, *args)

    def _authed(self):
        if not self.password:
            return True
        hdr = self.headers.get("Authorization", "")
        if hdr.startswith("Basic "):
            try:
                userpass = base64.b64decode(hdr[6:]).decode()
                return userpass.split(":", 1)[1] == self.password
            except Exception:
                return False
        return False

    def _deny(self):
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Tank Feeder"')
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Password required")

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._authed():
            return self._deny()
        if self.path in ("/", "/index.html"):
            self._html(self.dashboard.read_bytes())
        elif self.path == "/api/status":
            self._json(200, self.feeder.status())
        elif self.path == "/api/schedule":
            self._json(200, self.feeder.status()["schedule"])
        elif self.path == "/api/history":
            self._json(200, self.feeder.history_payload())
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self._authed():
            return self._deny()
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if self.path == "/api/dispense":
            try:
                rounds = json.loads(raw).get("rounds", 1) if raw.strip() else 1
            except Exception:
                return self._json(400, {"ok": False, "error": "bad json"})
            if not isinstance(rounds, int) or not 1 <= rounds <= MAX_ROUNDS:
                return self._json(400, {"ok": False, "error": f"rounds must be 1 to {MAX_ROUNDS}"})
            ok, err = self.feeder.start_feeding("dashboard", rounds)
            return self._json(200 if ok else 409, {"ok": ok, "error": err})
        if self.path == "/api/schedule":
            try:
                self.feeder.set_schedule(json.loads(raw or b"[]"))
            except Exception as e:
                return self._json(400, {"error": f"bad schedule: {e}"})
            return self._json(200, {"ok": True})
        if self.path == "/api/tare":
            ok = self.feeder.tare()
            return self._json(200 if ok else 409, {"ok": True} if ok else {"error": "busy"})
        if self.path == "/api/refilled":
            ok = self.feeder.refilled()
            return self._json(200 if ok else 409, {"ok": True, "hopperGrams": HOPPER_FULL_G} if ok else {"error": "busy"})
        if self.path == "/api/sim/refill":
            self.feeder.refill()
            return self._json(200, {"ok": True})
        if self.path == "/api/sim/empty":
            self.feeder.empty()
            return self._json(200, {"ok": True})
        if self.path == "/api/sim/set":         # (sim only) {"hopper": grams really in it, "count": grams the feeder believes}
            try:
                want = json.loads(raw or b"{}")
                with self.feeder.lock:
                    if "hopper" in want:
                        self.feeder.grams = max(0.0, min(HOPPER_FULL_G, float(want["hopper"])))
                    if "count" in want:
                        self.feeder.count = max(0.0, min(HOPPER_FULL_G, float(want["count"])))
            except Exception:
                return self._json(400, {"error": "bad json"})
            return self._json(200, {"ok": True})
        if self.path == "/api/sim/jam":
            self.feeder.arm_jam()
            return self._json(200, {"ok": True})
        self._json(404, {"error": "not found"})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--password", default=None, help="require this password (any username)")
    ap.add_argument("--speed", type=float, default=1.0, help="feeder clock speed multiplier, e.g. 60")
    ap.add_argument("--dashboard", default=None, metavar="HTML",
                    help="HTML file to serve at / instead of dashboard/index.html, e.g. a scratch copy while editing")
    args = ap.parse_args()

    dashboard = Path(args.dashboard).resolve() if args.dashboard else DASHBOARD
    if not dashboard.is_file():
        raise SystemExit(f"dashboard not found at {dashboard}")
    Handler.feeder = Feeder(speed=args.speed)
    Handler.password = args.password
    Handler.dashboard = dashboard
    srv = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"Simulated feeder on http://localhost:{args.port}  "
          f"(password {'ON' if args.password else 'off'}, clock x{args.speed:g}). Ctrl-C to stop.")
    print(f"Serving {dashboard.name} at /")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
