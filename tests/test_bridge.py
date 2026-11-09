"""
Unit tests for the telemetry bridge (software/telemetry/bridge.py). No network:
only the pure line-protocol formatter and the dispense-timestamp fallback are
exercised; the poll/write loop is not.
"""
import importlib.util
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("bridge", ROOT / "software" / "telemetry" / "bridge.py")
bridge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bridge)

SAMPLE = {
    "sim": True, "time": "2026-11-09T14:00:00", "levelPct": 71.76, "hopperGrams": 3588.2,
    "portionGrams": 12.2, "lastDispense": "2026-11-09T13:00:00", "nextDispense": None,
    "battery": 7.9, "batteryLow": False, "rtcSynced": True, "dispensing": True,
    "phase": "scatter", "lastError": None, "schedule": [],
}


def test_feeder_point_has_every_field_with_the_right_type():
    (line,) = bridge.format_lines(SAMPLE, "sim", 1_700_000_000)
    measurement_tags, fields, ts = line.split(" ")
    assert measurement_tags == "feeder,source=sim"
    assert ts == "1700000000"
    f = dict(part.split("=", 1) for part in fields.split(","))
    assert f["hopperGrams"] == "3588.2" and f["levelPct"] == "71.76" and f["battery"] == "7.9"
    assert f["batteryLow"] == "0i" and f["dispensing"] == "1i"          # booleans as integers
    assert f["phase"] == '"scatter"' and f["lastError"] == '""'         # strings quoted, None -> ""


def test_tags_and_string_fields_are_escaped():
    status = dict(SAMPLE, lastError='valve "home" \\ fail, retry', phase="open valve")
    (line,) = bridge.format_lines(status, "my sim,1", 1)
    assert line.startswith("feeder,source=my\\ sim\\,1 ")                 # commas and spaces in tags
    assert 'lastError="valve \\"home\\" \\\\ fail, retry"' in line        # quotes and backslashes in strings
    assert 'phase="open valve"' in line                                   # spaces inside strings stay


def test_dispense_point_only_when_a_dispense_timestamp_is_given():
    assert len(bridge.format_lines(SAMPLE, "esp32", 10)) == 1
    lines = bridge.format_lines(SAMPLE, "esp32", 10, dispense_ts=7)
    assert len(lines) == 2
    assert lines[1] == "dispense,source=esp32 portionGrams=12.2 7"


def test_missing_numbers_are_skipped_and_booleans_stay_integers():
    status = dict(SAMPLE, hopperGrams=None, batteryLow=True, dispensing=False, phase=None)
    (line,) = bridge.format_lines(status, "sim", 5)
    assert "hopperGrams" not in line
    assert "batteryLow=1i" in line and "dispensing=0i" in line and 'phase=""' in line


def test_dispense_timestamp_falls_back_when_far_from_wall_time():
    now = 1_700_000_000
    near = datetime.fromtimestamp(now - 60).isoformat()
    assert bridge.dispense_timestamp(near, now) == now - 60
    future = datetime.fromtimestamp(now + 300).isoformat()                # sim clock running fast
    assert bridge.dispense_timestamp(future, now) == now
    stale = datetime.fromtimestamp(now - 7_200).isoformat()               # older than the window
    assert bridge.dispense_timestamp(stale, now) == now
    assert bridge.dispense_timestamp(None, now) == now
    assert bridge.dispense_timestamp("not a date", now) == now
