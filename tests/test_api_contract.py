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
VARIANTS = ["grafana", "pico", "vanilla"]
THEMED_PAGES = ["index.html", "variants/pico.html"]
API_PATHS = ["/api/status", "/api/dispense", "/api/schedule", "/api/tare",
             "/api/sim/refill", "/api/sim/empty", "/api/sim/jam"]

STATUS_FIELDS = {
    "sim": bool, "time": str, "levelPct": (int, float), "hopperGrams": (int, float),
    "portionGrams": (int, float), "lastDispense": (str, type(None)),
    "nextDispense": (str, type(None)), "battery": (int, float), "batteryLow": bool,
    "rtcSynced": bool, "dispensing": bool, "phase": (str, type(None)),
    "lastError": (str, type(None)), "schedule": list,
}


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
        assert set(item) == {"time", "on"}
        h, m = item["time"].split(":")
        assert 0 <= int(h) < 24 and 0 <= int(m) < 60


def test_schedule_round_trip_and_validation(sim):
    new = [{"time": "07:30", "on": True}, {"time": "19:00", "on": False}]
    assert call(sim, "/api/schedule", "POST", new)[0] == 200
    assert call(sim, "/api/schedule")[1] == new
    assert call(sim, "/api/schedule", "POST", [{"time": "25:00", "on": True}])[0] == 400


def test_dispense_is_rejected_while_busy_and_lowers_the_hopper(sim):
    before = call(sim, "/api/status")[1]["hopperGrams"]
    code, r = call(sim, "/api/dispense", "POST")
    assert code == 200 and r["ok"]
    code, r = call(sim, "/api/dispense", "POST")
    assert code == 409 and not r["ok"] and r["error"]
    time.sleep(1.5)  # 9.5 s cycle at 20x
    s = call(sim, "/api/status")[1]
    assert not s["dispensing"]
    assert s["lastDispense"] is not None
    assert s["hopperGrams"] < before - 5


def test_jam_produces_a_fault_and_clears_busy(sim):
    assert call(sim, "/api/sim/jam", "POST")[0] == 200
    assert call(sim, "/api/dispense", "POST")[0] == 200
    time.sleep(1.5)
    s = call(sim, "/api/status")[1]
    assert s["lastError"] and "home" in s["lastError"]
    assert not s["dispensing"]


def test_empty_refill_and_tare_behave_like_a_real_load_cell(sim):
    assert call(sim, "/api/sim/empty", "POST")[0] == 200
    assert call(sim, "/api/status")[1]["hopperGrams"] < 5
    code, r = call(sim, "/api/dispense", "POST")
    assert code == 409 and not r["ok"]
    assert call(sim, "/api/sim/refill", "POST")[0] == 200
    full = call(sim, "/api/status")[1]["hopperGrams"]
    assert full > 4900
    # taring a loaded hopper zeroes on the food, hiding it (as the real HX711 would)
    assert call(sim, "/api/tare", "POST")[0] == 200
    assert abs(call(sim, "/api/status")[1]["hopperGrams"]) < 5
    # taring the empty hopper restores a correct reading after a refill
    assert call(sim, "/api/sim/empty", "POST")[0] == 200
    assert call(sim, "/api/tare", "POST")[0] == 200
    assert call(sim, "/api/sim/refill", "POST")[0] == 200
    assert abs(call(sim, "/api/status")[1]["hopperGrams"] - full) < 5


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
    before = call(sim, "/api/status")[1]["hopperGrams"]
    assert call(sim, "/api/dispense", "POST")[0] == 200
    time.sleep(1.5)  # 9.5 s cycle at 20x
    after = call(sim, "/api/history")[1]["samples"]
    new = [s for s in after if s["t"] > samples[-1]["t"]]
    assert len(new) >= 2, "expected start- and end-of-cycle samples"
    assert after[-1]["g"] < before - 5, "newest sample should be a portion lower than the level before"
    assert any(a["g"] - b["g"] > 5 for a, b in zip(new, new[1:], strict=False)), "the dispense should show as a step"


def test_dashboard_is_served_and_embedded_header_is_current(sim):
    with urllib.request.urlopen(sim + "/", timeout=5) as r:
        page = r.read().decode()
    assert page.lstrip().startswith("<!doctype html>")
    # the firmware may embed index.html or any variant, but it must be byte-for-byte current
    candidates = [DASHBOARDS / "index.html", *sorted((DASHBOARDS / "variants").glob("*.html"))]
    header = (ROOT / "software/firmware/afd_firmware/dashboard_html.h").read_text(encoding="utf-8")
    assert any(f.read_text(encoding="utf-8") in header for f in candidates), \
        "run `make embed`: dashboard_html.h matches no dashboard file"


@pytest.mark.parametrize("name", VARIANTS)
def test_dashboard_variant_is_served_and_speaks_the_same_api(sim, name):
    with urllib.request.urlopen(f"{sim}/variants/{name}.html", timeout=5) as r:
        assert r.headers.get_content_type() == "text/html"
        page = r.read().decode()
    assert page.lstrip().startswith("<!doctype html>")
    assert page == (DASHBOARDS / "variants" / f"{name}.html").read_text(encoding="utf-8")
    for path in API_PATHS:
        assert path in page, f"{name}.html does not use {path}"
    for label in ("Tare empty hopper", "Refill (sim)", "Empty (sim)", "Inject jam (sim)", "Dispense now"):
        assert label in page, f"{name}.html lacks the {label!r} control"


@pytest.mark.parametrize("rel", THEMED_PAGES)
def test_themed_pages_have_a_persisted_theme_selector(rel):
    page = (DASHBOARDS / rel).read_text(encoding="utf-8")
    for needle in ('id="theme"', "data-theme", "data-accent", "afd.theme", "Aquarium"):
        assert needle in page, f"{rel} lacks {needle!r}"


def test_index_is_structured_alpine_with_an_accessible_tare_dialog():
    page = (DASHBOARDS / "index.html").read_text(encoding="utf-8")
    for needle in ("Alpine.data(", "Alpine.store(", 'role="dialog"', 'aria-modal="true"', "aria-labelledby",
                   'role="status"', 'aria-live="polite"', ":aria-busy", '$dispatch("toast"', '$watch("status.lastError"',
                   "/api/history", "Alpine.data('history'"):
        assert needle in page, f"index.html lacks {needle!r}"
    assert "confirm(" not in page, "tare must use the modal, not a browser confirm()"
    for p in API_PATHS:
        assert p in page


def test_unknown_or_traversing_variant_paths_are_rejected(sim):
    assert call(sim, "/variants/nope.html")[0] == 404
    assert call(sim, "/variants/../index.html")[0] == 404
    assert call(sim, "/variants/grafana.html/../../sim/sim_server.py")[0] == 404
