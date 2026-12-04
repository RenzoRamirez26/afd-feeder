"""
Checks the power budget (docs/model/power_budget.py): its arithmetic against sums done another way, the claims
the design record makes against what the script works out, and that each check can fail on a planted fault.
"""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("power_budget", ROOT / "docs/model/power_budget.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def test_the_design_comes_from_the_firmware():
    assert p.ROUNDS == 3 and p.FEEDINGS_WEEK == 4, "half a bucket, Sun Mon Wed Fri"
    assert p.LOW_VOLTS == 6.6


def test_every_input_has_a_source_and_says_what_kind_of_number_it_is():
    for key, (_name, rail, ma, kind, source) in p.INPUTS.items():
        assert rail in ("3V3", "5V", "VBAT"), key
        assert kind in p.KINDS and len(source) > 10, key
        assert 0 <= ma[0] <= ma[1] <= ma[2], f"{key}: low, typical, high must be in order"
    for case, keys in p.CASES.items():
        assert set(p.ALWAYS) <= set(keys), f"{case}: firmware cannot switch these parts off on Rev E"


def test_a_rail_current_is_converted_by_power_not_copied():
    # 100 mA at 5 V is 0.5 W; at 85 % that is 0.588 W from a 7.4 V pack
    assert p.at_battery("5V", 100, 1) == pytest.approx(0.5 / 0.85 / 7.4 * 1000)
    assert p.at_battery("3V3", 100, 1) == p.at_battery("5V", 100, 1), "the DevKit's 3.3 V regulator is linear"
    assert p.at_battery("VBAT", 100, 1) == 100


def test_days_by_hand_for_todays_firmware():
    ma = sum(p.at_battery(p.INPUTS[k][1], p.INPUTS[k][2][1], 1) for k in p.CASES["Firmware today"])
    by_hand = 2600 * 0.90 / (ma * 24 + 5.0 * 3 * 4 / 7)
    assert p.days_always_on("Firmware today")[1] == pytest.approx(by_hand)
    assert 60 < ma < 80, "about 70 mA: four separate estimates gave 65 to 72"


def test_no_firmware_change_alone_reaches_a_week_on_rev_e():
    for case in p.CASES:
        best, typical, worst = p.days_always_on(case)
        assert best >= typical >= worst
        assert typical < p.REQUIRED_DAYS, f"{case}: {typical:.1f} days"
    assert p.draw("Deep sleep, page never up", 1) > p.budget_ma(), "the always-on parts alone are over the budget"


def test_the_stepper_driver_is_why_switching_the_regulator_is_not_enough():
    reg, whole = p.off_current_regulator_only(), p.off_current_whole_battery()
    assert reg[1] > 7 and whole[1] < 0.2
    plan = p.PLANS["plus 30 minutes a day"]
    assert p.days_switched(reg, "Firmware today", plan, 2600)[2] < p.REQUIRED_DAYS, "worst case misses a week"
    assert p.days_switched(whole, "Firmware today", plan, 2600)[2] > 2 * p.REQUIRED_DAYS


def test_the_chosen_pack_holds_a_week_with_the_page_up_all_working_day():
    whole, hours = p.off_current_whole_battery(), p.PLANS[p.WORKDAY]
    assert hours == pytest.approx((45 + 4 * 0.15 + 5 / 6) / 7)
    for name, (mah, _size, _grams, _price) in p.PACKS.items():
        worst = p.days_switched(whole, "Firmware today", hours, mah)[2]
        if name == p.CHOSEN_PACK:
            assert worst >= p.REQUIRED_DAYS
        elif mah < p.PACKS[p.CHOSEN_PACK][0]:
            assert worst < p.REQUIRED_DAYS, f"{name} would do, so the chosen pack is bigger than it need be"


def test_the_switch_is_fully_on_or_fully_off_across_the_battery_range():
    for volts in (6.0, 7.4, 8.4):
        s = p.switch_states(volts)
        assert s["asleep"]["battery_uA"] < 110
        assert s["asleep"]["q5_gain"] < p.BETA_LIMIT and s["wake"]["q4_gain"] < p.BETA_LIMIT
        assert max(s["held"].values()) < p.BETA_LIMIT, "the GPIO alone must hold the switch on"
        assert s["wake"]["vgs"] < -4.5, "the MOSFET is specified at -4.5 V on its gate"
        assert s["asleep"]["wake_pin_open_V"] < p.INT_MAX_VOLTS, "the clock's alarm pin, if Q5's base joint opens"


def test_the_switch_check_sees_a_wrong_resistor(monkeypatch):
    monkeypatch.setattr(p, "R13", 220e3)  # too weak a hold resistor: the GPIO could not keep the switch on
    assert max(p.switch_states(8.4)["held"].values()) > p.BETA_LIMIT or p.switch_states(8.4)["held"]["minimum"] < 0
    monkeypatch.setattr(p, "R13", 47e3)
    monkeypatch.setattr(p, "R21", 10e6)  # no clamp: the alarm pin would see nearly the whole battery
    assert p.switch_states(8.4)["asleep"]["wake_pin_open_V"] > p.INT_MAX_VOLTS


def test_the_budget_check_sees_a_forgotten_consumer(monkeypatch):
    cases = dict(p.CASES)
    cases["Deep sleep, page never up"] = [k for k in cases["Deep sleep, page never up"] if k not in ("tmc_vm", "halls")]
    monkeypatch.setattr(p, "CASES", cases)
    assert p.days_always_on("Deep sleep, page never up")[1] > p.REQUIRED_DAYS, (
        "leave out the stepper driver and the Hall switches and deep sleep looks like enough: the mistake the "
        "slides' nine days made")


def test_the_written_report_and_the_design_record_match_the_script():
    assert (ROOT / "docs/model/POWER.md").read_text() == p.report(), "run `make power` and commit POWER.md"
    record = (ROOT / "docs/design/power.md").read_text()
    today = p.days_always_on("Firmware today")[1]
    assert f"about {today:.1f} days" in record
    assert f"{p.draw('Firmware today', 1):.0f} mA" in record
    assert f"{p.budget_ma():.1f} mA" in record
    assert "Tenergy 31031" in record and "7,800 mAh" in record
    assert "Nothing here is measured" in record
