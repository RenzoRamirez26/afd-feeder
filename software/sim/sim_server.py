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
  POST /api/dispense          start one feed cycle (409 if busy or locked out)
  GET  /api/schedule          [{time:"HH:MM", on:true}, ...]
  GET  /api/history           last 24 h, one sample a minute of feeder time plus one at the start
                              and end of each dispense: {intervalSec: 60, samples: [{t, g, v}, ...]} oldest
                              first (t ISO time, g hopper grams, v battery volts); seeded with a
                              plausible previous day at start-up so the chart is never empty
  POST /api/schedule          replace the schedule with the posted list
  POST /api/tare              zero the load cell with the hopper empty
  POST /api/sim/refill        (sim only) fill the hopper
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
HOPPER_FULL_G = 5000.0      # 7.9 L funnel at 0.65 g/cm3
HOPPER_TARE_G = 900.0       # the empty funnel itself; what the load cell sees with no food
PORTION_G = 12.2            # one index of four 22-degree pockets
PORTION_SCATTER = 0.06      # +/- 6% cycle-to-cycle variation
BATTERY_FULL_V = 8.4        # two-cell pack
BATTERY_EMPTY_V = 6.0
BATTERY_LOW_V = 6.6         # lockout threshold (3.3 V per cell)
BATTERY_DAYS = 7.0          # days from full to empty with 4 feedings/day
LOADCELL_NOISE_G = 0.12     # HX711 rms noise in grams (10 kg cell)
HISTORY_MAX = 1440          # 24 h of one-minute samples, same as the firmware's RAM ring
HISTORY_INTERVAL_S = 60     # seconds of feeder time between samples

# Dispense state machine timing, in seconds of feeder time.
# Same order as the firmware: drop one portion into the still bowl, weigh it on the
# bowl scale, then spin the disc to throw it, then weigh the hopper.
PHASES = [("open valve", 0.8), ("home", 0.1), ("settle", 2.0),
          ("weigh portion", 0.5), ("spin up", 1.5), ("scatter", 3.0), ("spin down", 0.2),
          ("settle", 2.0), ("weigh", 1.0)]
BOWL_NOISE_G = 0.012        # HX711 rms noise on the 1 kg bowl cell


class Feeder:
    """Simulated feeder. All times are 'feeder time', which can run faster
    than wall time for demos (speed > 1)."""

    def __init__(self, speed=1.0):
        self.lock = threading.Lock()
        self.speed = speed
        self.t0_wall = time.time()
        self.t0_feeder = datetime.now()
        self.grams = 3600.0
        self.bowl = 0.0                    # feed sitting in the bowl, waiting for the disc
        self.last_portion = PORTION_G
        self.tare_offset = HOPPER_TARE_G   # factory-tared against the empty hopper
        self.battery = 7.9
        self.last_dispense = None
        self.last_error = None
        self.dispensing = False
        self.phase = None
        self.phase_ends = None
        self.phase_index = 0
        self.jam_next = False
        self.last_minute_checked = None
        self.schedule = [{"time": "08:00", "on": True}, {"time": "13:00", "on": True},
                         {"time": "18:00", "on": True}, {"time": "22:00", "on": False}]
        self.history = deque(maxlen=HISTORY_MAX)   # [{t, g, v}], oldest first
        self.last_sample = None                    # feeder time of the last minute sample
        self._seed_history()
        threading.Thread(target=self._run, daemon=True).start()

    # -- time --
    def now(self):
        return self.t0_feeder + timedelta(seconds=(time.time() - self.t0_wall) * self.speed)

    def next_scheduled(self):
        now = self.now()
        best = None
        for item in self.schedule:
            if not item["on"]:
                continue
            h, m = map(int, item["time"].split(":"))
            cand = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if cand <= now:
                cand += timedelta(days=1)
            if best is None or cand < best:
                best = cand
        return best

    # -- actions --
    def start_dispense(self, source):
        with self.lock:
            if self.dispensing:
                return False, "dispense already in progress"
            if self.battery < BATTERY_LOW_V:
                return False, "battery low: dispensing locked out"
            if self.grams < PORTION_G:
                return False, "hopper empty"
            self.dispensing = True
            self.last_error = None
            self.phase_index = 0
            self._enter_phase()
            self._sample(self.now())        # level just before the portion leaves
            print(f"[{self.now():%H:%M:%S}] dispense started ({source})")
            return True, None

    def _enter_phase(self):
        name, dur = PHASES[self.phase_index]
        self.phase = name
        self.phase_ends = self.now() + timedelta(seconds=dur)

    def tare(self):
        with self.lock:
            # Zeroes on whatever is on the cell right now, like the real HX711:
            # tare with food in the hopper and that food disappears from the reading.
            self.tare_offset = HOPPER_TARE_G + self.grams

    def refill(self):
        with self.lock:
            self.grams = HOPPER_FULL_G

    def empty(self):
        with self.lock:
            self.grams = 0.0

    # -- history --
    def _reading(self):
        """What the load cell reports, before noise (same formula as status())."""
        return HOPPER_TARE_G + self.grams - self.tare_offset

    def _sample(self, now):
        """Append one history sample. Caller holds the lock."""
        import random
        self.history.append({"t": now.isoformat(timespec="seconds"),
                             "g": round(self._reading() + random.gauss(0, LOADCELL_NOISE_G), 1),
                             "v": round(self.battery, 2)})
        self.last_sample = now

    def _seed_history(self):
        """Invent the previous 24 h: the hopper held one portion more before each scheduled
        feeding that has already happened, the battery was a little fuller, plus load-cell noise."""
        import random
        now = self.now()
        start = now - timedelta(seconds=HISTORY_MAX * HISTORY_INTERVAL_S)
        times = [s["time"] for s in self.schedule if s["on"]]
        grams = self.grams
        for i in range(HISTORY_MAX):                    # count the feedings in the window, backwards
            t = start + timedelta(seconds=i * HISTORY_INTERVAL_S)
            if t.strftime("%H:%M") in times:
                grams += PORTION_G
        grams = min(grams, HOPPER_FULL_G)
        drain_per_s = (BATTERY_FULL_V - BATTERY_EMPTY_V) / (BATTERY_DAYS * 86400)
        for i in range(HISTORY_MAX):
            t = start + timedelta(seconds=i * HISTORY_INTERVAL_S)
            if t.strftime("%H:%M") in times:
                grams -= PORTION_G * (1 + random.uniform(-PORTION_SCATTER, PORTION_SCATTER))
            volts = self.battery + drain_per_s * (now - t).total_seconds()
            reading = HOPPER_TARE_G + max(0.0, grams) - self.tare_offset
            self.history.append({"t": t.isoformat(timespec="seconds"),
                                 "g": round(reading + random.gauss(0, LOADCELL_NOISE_G), 1),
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
            clean.append({"time": f"{h:02d}:{m:02d}", "on": bool(it.get("on", True))})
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
                    if any(s["on"] and s["time"] == key for s in self.schedule) and not self.dispensing:
                        self.lock.release()
                        try:
                            self.start_dispense("schedule")
                        finally:
                            self.lock.acquire()

                # state machine
                if self.dispensing and now >= self.phase_ends:
                    if self.phase == "home" and self.jam_next:
                        # the firmware backs off and retries JAM_RETRIES (3) times before giving up
                        self.jam_next = False
                        self.dispensing = False
                        self.phase = None
                        self.last_error = "valve did not reach home after 3 retries (jam?)"
                        print(f"[{now:%H:%M:%S}] FAULT: {self.last_error}")
                        continue
                    if self.phase == "open valve":      # pockets drop one portion into the bowl
                        portion = min(self.grams, PORTION_G * (1 + random.uniform(-PORTION_SCATTER, PORTION_SCATTER)))
                        self.grams -= portion
                        self.bowl += portion
                    if self.phase == "weigh portion":
                        self.last_portion = round(self.bowl, 1)
                    if self.phase == "scatter":         # the disc throws what is in the bowl
                        self.bowl = 0.0
                    self.phase_index += 1
                    if self.phase_index >= len(PHASES):
                        self.dispensing = False
                        self.phase = None
                        self.last_dispense = now
                        self._sample(now)
                        print(f"[{now:%H:%M:%S}] dispense complete, {self.grams:.0f} g left")
                    else:
                        self._enter_phase()

    # -- status --
    def status(self):
        import random
        with self.lock:
            reading = HOPPER_TARE_G + self.grams - self.tare_offset + random.gauss(0, LOADCELL_NOISE_G)
            nxt = self.next_scheduled()
            return {
                "sim": True,
                "time": self.now().isoformat(timespec="seconds"),
                "levelPct": max(0.0, min(100.0, reading / HOPPER_FULL_G * 100)),
                "hopperGrams": round(reading, 1),
                "portionGrams": self.last_portion,
                "bowlGrams": round(self.bowl + random.gauss(0, BOWL_NOISE_G), 2),
                "lastDispense": self.last_dispense.isoformat(timespec="seconds") if self.last_dispense else None,
                "nextDispense": nxt.isoformat(timespec="seconds") if nxt else None,
                "battery": round(self.battery, 2),
                "batteryLow": self.battery < BATTERY_LOW_V,
                "rtcSynced": True,
                "dispensing": self.dispensing,
                "phase": self.phase,
                "lastError": self.last_error,
                "schedule": list(self.schedule),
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
            ok, err = self.feeder.start_dispense("dashboard")
            return self._json(200 if ok else 409, {"ok": ok, "error": err})
        if self.path == "/api/schedule":
            try:
                self.feeder.set_schedule(json.loads(raw or b"[]"))
            except Exception as e:
                return self._json(400, {"error": f"bad schedule: {e}"})
            return self._json(200, {"ok": True})
        if self.path == "/api/tare":
            self.feeder.tare()
            return self._json(200, {"ok": True})
        if self.path == "/api/sim/refill":
            self.feeder.refill()
            return self._json(200, {"ok": True})
        if self.path == "/api/sim/empty":
            self.feeder.empty()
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
