"""
Guards the one contract in this project: the JSON API shared by the dashboard,
the simulator and the firmware. Runs against the simulator; if a field is
added or renamed here, change all three and this file in the same commit.
"""
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "software" / "sim" / "sim_server.py"
DASHBOARDS = ROOT / "software" / "dashboard"
API_PATHS = ["/api/status", "/api/dispense", "/api/schedule", "/api/tare", "/api/refilled",
             "/api/sim/refill", "/api/sim/empty", "/api/sim/jam"]

STATUS_FIELDS = {
    "sim": bool, "time": str, "levelPct": (int, float), "hopperGrams": (int, float),
    "hopperFullGrams": (int, float), "lastRefill": (str, type(None)), "roundGrams": (int, float),
    "portionGrams": (int, float), "trayGrams": (int, float, type(None)), "lastDispense": (str, type(None)),
    "nextDispense": (str, type(None)), "battery": (int, float), "batteryLow": bool,
    "discRpm": (int, float, type(None)), "discTargetRpm": (int, float), "releaseMs": (int, type(None)),
    "rtcSynced": bool, "dispensing": bool, "phase": (str, type(None)),
    "lastError": (str, type(None)), "schedule": list,
    "roundsLeft": int, "feedingsLeft": int, "refillBy": (str, type(None)), "refillNeeded": bool,
    "refillNote": (str, type(None)),
}
DAY_NAMES = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def sim():
    port = free_port()
    proc = subprocess.Popen([sys.executable, str(SIM), "--port", str(port), "--speed", "20"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(base + "/api/status", timeout=1)
            break
        except Exception:
            time.sleep(0.1)
    else:
        proc.kill()
        raise RuntimeError("simulator did not start")
    yield base
    proc.kill()


def call(base, path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def test_status_has_every_field_with_the_right_type(sim):
    code, s = call(sim, "/api/status")
    assert code == 200
    assert set(s) >= set(STATUS_FIELDS), f"missing: {set(STATUS_FIELDS) - set(s)}"
    for k, t in STATUS_FIELDS.items():
        assert isinstance(s[k], t), f"{k} is {type(s[k]).__name__}"
    for item in s["schedule"]:
        assert set(item) == {"time", "on", "days", "rounds"}
        h, m = item["time"].split(":")
        assert 0 <= int(h) < 24 and 0 <= int(m) < 60
        assert item["days"] and set(item["days"]) <= DAY_NAMES
        assert 1 <= item["rounds"] <= 12


def test_default_schedule_is_the_dsu_week(sim):
    sched = call(sim, "/api/schedule")[1]
    assert sched == [{"time": "08:00", "on": True, "days": ["Sun", "Mon", "Wed", "Fri"], "rounds": 3}]


def test_schedule_round_trip_and_validation(sim):
    old = call(sim, "/api/schedule")[1]
    new = [{"time": "07:30", "on": True, "days": ["Sat", "Sun"], "rounds": 6},
           {"time": "19:00", "on": False}]                   # days and rounds left out: the DSU defaults
    assert call(sim, "/api/schedule", "POST", new)[0] == 200
    assert call(sim, "/api/schedule")[1] == [
        {"time": "07:30", "on": True, "days": ["Sun", "Sat"], "rounds": 6},      # days come back in week order
        {"time": "19:00", "on": False, "days": ["Sun", "Mon", "Wed", "Fri"], "rounds": 3}]
    assert call(sim, "/api/schedule", "POST", [{"time": "25:00", "on": True}])[0] == 400
    assert call(sim, "/api/schedule", "POST", [{"time": "08:00", "days": ["Funday"]}])[0] == 400
    assert call(sim, "/api/schedule", "POST", [{"time": "08:00", "days": []}])[0] == 400
    assert call(sim, "/api/schedule", "POST", [{"time": "08:00", "rounds": 13}])[0] == 400
    assert call(sim, "/api/schedule", "POST", old)[0] == 200


def wait_idle(sim, timeout=40):
    """Poll until the feeding (all its rounds) is over; returns the last status."""
    deadline = time.time() + timeout
    while True:
        s = call(sim, "/api/status")[1]
        if not s["dispensing"] or time.time() > deadline:
            return s
        time.sleep(0.2)


ROUND, STEP = 123, 12.4          # grams: a round's target, and one 45 degree turn of the feed wheel


def test_a_round_is_dosed_by_weight_and_comes_off_the_count(sim):
    before = call(sim, "/api/status")[1]["hopperGrams"]
    code, r = call(sim, "/api/dispense", "POST")
    assert code == 200 and r["ok"]
    code, r = call(sim, "/api/dispense", "POST")
    assert code == 409 and not r["ok"] and r["error"]
    s = wait_idle(sim)
    assert not s["dispensing"] and s["lastError"] is None
    assert s["lastDispense"] is not None
    # the tray stops the wheel within half a turn of the target, and the shutter empties it
    assert abs(s["portionGrams"] - ROUND) <= STEP / 2 + 2
    assert abs(s["trayGrams"]) < 0.5
    assert abs((before - s["hopperGrams"]) - s["portionGrams"]) < 1, "the count drops by what the tray weighed"


def test_the_disc_speed_of_the_last_round_is_reported_against_its_target(sim):
    assert call(sim, "/api/status")[1]["discTargetRpm"] == 165
    call(sim, "/api/dispense", "POST")
    s = wait_idle(sim)
    assert s["discRpm"] is not None, "a round has run, so the disc's speed while it left is known"
    assert abs(s["discRpm"] - s["discTargetRpm"]) <= 0.1 * s["discTargetRpm"], "the speed loop holds the disc within 10 %"


def test_a_feeding_of_three_rounds_carries_the_shortfall_forward(sim):
    call(sim, "/api/sim/refill", "POST")
    call(sim, "/api/refilled", "POST")
    before = call(sim, "/api/status")[1]["hopperGrams"]
    code, r = call(sim, "/api/dispense", "POST", {"rounds": 3})
    assert code == 200 and r["ok"]
    s = call(sim, "/api/status")[1]
    assert s["dispensing"] and s["roundsLeft"] == 2
    assert call(sim, "/api/dispense", "POST")[0] == 409         # busy for the whole feeding, pauses included
    s = wait_idle(sim)                                           # 3 x ~30 s rounds + 2 x 120 s pauses at 20x
    assert not s["dispensing"] and s["roundsLeft"] == 0 and s["lastError"] is None
    # each round aims to make up what the ones before it missed, so the total stays within one turn's half
    assert abs((before - s["hopperGrams"]) - 3 * ROUND) <= STEP / 2 + 3
    assert call(sim, "/api/dispense", "POST", {"rounds": 0})[0] == 400
    assert call(sim, "/api/dispense", "POST", {"rounds": 13})[0] == 400


def test_refill_warning_follows_the_count(sim):
    call(sim, "/api/sim/refill", "POST")
    assert call(sim, "/api/refilled", "POST")[0] == 200
    s = call(sim, "/api/status")[1]
    assert s["hopperGrams"] == s["hopperFullGrams"] == 3100 and s["lastRefill"]
    assert not s["refillNeeded"] and s["refillNote"] is None
    assert s["feedingsLeft"] >= 8                                # 3.1 kg / 369 g per feeding
    assert s["refillBy"] and s["refillBy"] > s["time"]
    from datetime import datetime
    assert datetime.fromisoformat(s["refillBy"]).weekday() == 3, "refills are on Thursday"
    call(sim, "/api/sim/set", "POST", {"count": 200})
    s = call(sim, "/api/status")[1]
    assert s["refillNeeded"] and "Top up" in s["refillNote"] and s["feedingsLeft"] == 0
    call(sim, "/api/refilled", "POST")


def test_jam_produces_a_fault_and_clears_busy(sim):
    assert call(sim, "/api/sim/jam", "POST")[0] == 200
    assert call(sim, "/api/dispense", "POST")[0] == 200
    s = wait_idle(sim)
    assert s["lastError"] and "home" in s["lastError"]
    assert not s["dispensing"]


def test_an_empty_hopper_is_found_by_the_tray_not_by_the_count(sim):
    call(sim, "/api/sim/refill", "POST")
    call(sim, "/api/refilled", "POST")
    wait_idle(sim)
    call(sim, "/api/dispense", "POST")                           # clears anything a stopped round left in the tray
    wait_idle(sim)
    assert call(sim, "/api/sim/empty", "POST")[0] == 200
    before = call(sim, "/api/status")[1]["hopperGrams"]
    assert before > 2900, "pouring the feed out does not change the count: there is no hopper scale"
    code, r = call(sim, "/api/dispense", "POST", {"rounds": 3})
    assert code == 200 and r["ok"], "the count never blocks a feeding"
    s = wait_idle(sim)
    assert "no feed reached the tray" in s["lastError"] and s["roundsLeft"] == 0
    assert abs(s["hopperGrams"] - before) <= 0.2, "turns that find no feed take nothing off the count but scale noise"


def test_a_hopper_that_runs_out_mid_round_throws_what_it_has_and_says_so(sim):
    call(sim, "/api/sim/set", "POST", {"hopper": 60})
    assert call(sim, "/api/dispense", "POST", {"rounds": 2})[0] == 200
    s = wait_idle(sim)
    assert "hopper ran out" in s["lastError"] and s["roundsLeft"] == 0
    assert 50 <= s["portionGrams"] <= 61 and abs(s["trayGrams"]) < 0.5


def test_refilled_and_tare_are_refused_while_a_feeding_runs(sim):
    call(sim, "/api/sim/refill", "POST")
    assert call(sim, "/api/refilled", "POST")[0] == 200
    assert call(sim, "/api/tare", "POST")[0] == 200
    assert call(sim, "/api/dispense", "POST")[0] == 200
    assert call(sim, "/api/refilled", "POST")[0] == 409
    assert call(sim, "/api/tare", "POST")[0] == 409
    wait_idle(sim)


def test_history_has_minute_samples_oldest_first_and_records_a_dispense(sim):
    code, h = call(sim, "/api/history")
    assert code == 200 and h["intervalSec"] == 60
    samples = h["samples"]
    assert isinstance(samples, list) and len(samples) >= 2
    for s in samples:
        assert isinstance(s, dict) and set(s) == {"t", "g", "v"}
        assert isinstance(s["t"], str) and isinstance(s["g"], (int, float)) and isinstance(s["v"], (int, float))
    assert [s["t"] for s in samples] == sorted(s["t"] for s in samples), "samples must be oldest first"
    assert len(samples) <= 1440
    # a dispense adds a sample at the start and at the end of the cycle, so it shows as a step down
    time.sleep(0.2)  # samples carry whole seconds: let the feeder's clock (20x) move past the newest one first
    before = call(sim, "/api/status")[1]["hopperGrams"]
    assert call(sim, "/api/dispense", "POST")[0] == 200
    wait_idle(sim)
    after = call(sim, "/api/history")[1]["samples"]
    new = [s for s in after if s["t"] > samples[-1]["t"]]
    assert len(new) >= 2, "expected start- and end-of-cycle samples"
    assert after[-1]["g"] < before - 50, "newest sample should be a round lower than the level before"
    assert any(a["g"] - b["g"] > 50 for a, b in zip(new, new[1:], strict=False)), "the dispense should show as a step"


def test_dashboard_is_served_and_embedded_header_is_current(sim):
    with urllib.request.urlopen(sim + "/", timeout=5) as r:
        page = r.read().decode()
    assert page.lstrip().startswith("<!doctype html>")
    html = (DASHBOARDS / "index.html").read_text(encoding="utf-8")
    header = (ROOT / "software/firmware/afd_firmware/dashboard_html.h").read_text(encoding="utf-8")
    assert html in header, "run `make embed`: dashboard_html.h is out of date"


def test_dashboard_has_a_persisted_theme_selector():
    page = (DASHBOARDS / "index.html").read_text(encoding="utf-8")
    for needle in ('id="theme"', "data-theme", "data-accent", "afd.theme", "Aquarium"):
        assert needle in page, f"index.html lacks {needle!r}"


def test_index_is_structured_alpine_with_an_accessible_tare_dialog():
    page = (DASHBOARDS / "index.html").read_text(encoding="utf-8")
    for needle in ("Alpine.data(", "Alpine.store(", 'role="dialog"', 'aria-modal="true"', "aria-labelledby",
                   'role="status"', 'aria-live="polite"', ":aria-busy", '$dispatch("toast"', '$watch("status.lastError"',
                   "/api/history", "Alpine.data('history'"):
        assert needle in page, f"index.html lacks {needle!r}"
    assert "confirm(" not in page, "tare must use the modal, not a browser confirm()"
    for p in API_PATHS:
        assert p in page
