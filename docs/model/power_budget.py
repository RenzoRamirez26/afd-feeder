"""AFD power budget: how long the battery lasts, and what a clock-run power switch and a bigger pack change.

    python3 docs/model/power_budget.py        (or: make power)

Writes docs/model/POWER.md. Standard library only.

Nothing here is measured. Every current is a (low, typical, high) figure from a datasheet or a maker's page, a
sum worked out from the board's netlist, or a guess, and INPUTS says which. The first bench measurement (a meter
in place of the fuse, feeder idle) replaces the top half of this file.

What it covers:
  1. Today        the firmware as it is: Wi-Fi associated all the time, nothing powered down
  2. Firmware     what firmware alone could do on board Rev E, with Wi-Fi kept up or with the ESP32 in deep sleep
  3. The floor    the parts that stay powered on Rev E whatever the firmware does
  4. The switch   a power switch run by the clock's alarm, on the regulator only or on the whole battery
  5. Packs        days for each pack and each plan for how long the phone page stays up
  6. The circuit  bias currents of the proposed switch in each of its states, at 6.0, 7.4 and 8.4 V

Low, typical and high are currents. Days are given as best (low currents, most usable capacity), typical, and
worst (high currents, least capacity): the worst case stacks every maximum at once and is a bound, not a forecast.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG = (ROOT / "software/firmware/afd_firmware/config.h").read_text()


def firmware(name: str) -> float:
    return float(re.search(rf"#define\s+{name}\s+\(?([0-9.]+)", CONFIG).group(1))


# ---- the design, read from the firmware ------------------------------------------------------------------------
ROUNDS = int(firmware("ROUNDS_HALF_BUCKET"))  # rounds in a feeding
FEEDINGS_WEEK = bin(sum(int(v, 16) for n, v in re.findall(r"#define\s+(DAY_\w+)\s+(0x[0-9A-Fa-f]+)", CONFIG)
                        if n in re.search(r"#define\s+DEFAULT_DAYS\s+\((.*?)\)", CONFIG).group(1))).count("1")
LOW_VOLTS = firmware("BATTERY_LOW_VOLTS")  # dispensing locks out below this
REQUIRED_DAYS = 7.0  # between charges: the project's requirement

VBAT, V5 = 7.4, 5.0
EFF = (0.90, 0.85, 0.80)  # the buck at light load: best, typical, worst
USABLE = (0.95, 0.90, 0.80)  # share of the label capacity above the lockout: best, typical, worst
ROUND_MAH = (2.5, 5.0, 8.0)  # battery charge one round takes: low, typical, high

# ---- every consumer: name, rail, (low, typ, high) mA, kind, source -------------------------------------------
READ = "datasheet, read"
RECALLED = "datasheet, recalled"
CALC = "calculated"
GUESS = "guess"
KINDS = (READ, RECALLED, CALC, GUESS)

ESPRESSIF = "Espressif ESP32 datasheet, power modes table"
INPUTS = {
    "esp_today": ("ESP32, Wi-Fi up, 240 MHz, loop never rests", "3V3", (30, 50, 68), READ,
                  ESPRESSIF + ": modem sleep at 240 MHz is 30 to 68 mA. arduino-esp32 turns modem sleep on by "
                  "default in station mode (WiFiGeneric.cpp). The typical figure is a guess inside that range"),
    "esp_tuned": ("ESP32, Wi-Fi up, 80 MHz, loop rests", "3V3", (20, 25, 31), READ,
                  ESPRESSIF + ": modem sleep at 80 MHz is 20 to 31 mA"),
    "esp_lightsleep": ("ESP32, Wi-Fi up, automatic light sleep", "3V3", (2.2, 3.3, 6.0), READ,
                       "Espressif low-power Wi-Fi guide: 3.34 mA at DTIM 1, measured on a bare module in a "
                       "shielded box. Needs a build with power management on, which the Arduino core's is not"),
    "esp_deep": ("ESP32 in deep sleep", "3V3", (0.01, 0.01, 0.15), READ, "Espressif ESP32 datasheet: 10 uA"),
    "halls": ("Two A3144 Hall switches", "3V3", (6.0, 8.8, 18.0), READ,
              "Allegro A3141-4 datasheet: 4.4 typ, 9.0 max mA each, given at 8 V. Its supply range is 4.5 to "
              "24 V and the board gives them 3.3 V, so the low figure is a guess"),
    "hx_on": ("HX711 and the load cell's bridge", "3V3", (3.0, 4.5, 5.5), RECALLED,
              "Avia HX711 datasheet (1.5 mA) plus about 3 V across a 1 kOhm bridge"),
    "hx_off": ("HX711 powered down", "3V3", (0.0, 0.001, 0.01), RECALLED, "Avia HX711 datasheet: under 1 uA"),
    "rtc": ("DS3231 module with its LED", "3V3", (0.2, 1.5, 3.0), GUESS,
            "DS3231 datasheet for the chip (0.2 mA); the ZS-042 module's LED is a guess"),
    "tmc_vio": ("TMC2208 logic supply", "3V3", (0.1, 0.5, 1.5), GUESS, "small; not found in the datasheet"),
    "tmc_vm": ("TMC2208 motor supply, driver disabled", "VBAT", (4.0, 7.0, 10.0), READ,
               "Trinamic TMC2202/2208/2224 datasheet rev 1.14, section 18.2: 7 typ, 10 max mA with the driver "
               "disabled, given at 24 V. The TMC2208 has no standby pin. The low figure is a guess"),
    "devkit": ("DevKit's own regulator, LED and USB chip", "5V", (4.0, 7.0, 14.0), RECALLED,
               "AMS1117 datasheet (5 typ, 11 max mA) plus the LED; DevKit copies differ"),
    "servo_held": ("FS90MG servo, signal held", "5V", (4.0, 6.0, 20.0), GUESS, "the maker lists no idle current"),
    "servo_free": ("FS90MG servo, no signal", "5V", (2.0, 4.0, 8.0), GUESS, "the maker lists no idle current"),
    "buck": ("D24V22F5 regulator, no load", "VBAT", (0.5, 1.0, 2.0), READ,
             "Pololu item 2858: about 1 mA with no load; 5 to 10 uA per volt with EN held low"),
    "divider": ("Battery divider, 133 kOhm", "VBAT", (0.045, 0.056, 0.063), CALC, "6.0, 7.4 and 8.4 V over R1 + R2"),
    "drv": ("DRV8874 asleep", "VBAT", (0.001, 0.002, 0.02), RECALLED, "TI DRV8874 datasheet"),
}
ALWAYS = ["halls", "rtc", "tmc_vio", "tmc_vm", "devkit", "buck", "divider", "drv"]  # firmware cannot switch these
CASES = {
    "Firmware today": ["esp_today", "hx_on", "servo_held"] + ALWAYS,
    "Wi-Fi up, 80 MHz, scale and servo off": ["esp_tuned", "hx_off", "servo_free"] + ALWAYS,
    "Wi-Fi up, automatic light sleep": ["esp_lightsleep", "hx_off", "servo_free"] + ALWAYS,
    "Deep sleep, page never up": ["esp_deep", "hx_off", "servo_free"] + ALWAYS,
}

# ---- packs: label capacity, size, mass, price, source ----------------------------------------------------------
PACKS = {
    "Tenergy AT31004, 2S1P (now)": (2600, "67 x 37 x 21", 99, 44.99),
    "Tenergy 31005, 2S2P": (5200, "72 x 70 x 20", 190, 73.95),
    "Tenergy 31031, 2S3P": (7800, "109 x 70 x 19", 266, 89.99),
    "Tenergy 31577, 2S4P": (10400, "68 x 56 x 56", 370, 113.99),
}
CHOSEN_PACK = "Tenergy 31031, 2S3P"

# ---- how long the page is up, hours a day averaged over the week -----------------------------------------------
FEED_WAKE_H = 9 / 60  # a feeding and three minutes after it
PLANS = {
    "feedings and the button only": FEEDINGS_WEEK * FEED_WAKE_H / 7 + 5 * (10 / 60) / 7,
    "plus 30 minutes a day": FEEDINGS_WEEK * FEED_WAKE_H / 7 + 5 * (10 / 60) / 7 + 0.5 + 1 / 7,
    "plus 2 hours a day": FEEDINGS_WEEK * FEED_WAKE_H / 7 + 2.0 + 5 * (10 / 60) / 7,
    "08:00 to 17:00 on weekdays": 9 * 5 / 7 + FEEDINGS_WEEK * FEED_WAKE_H / 7 + 5 * (10 / 60) / 7,
}
WORKDAY = "08:00 to 17:00 on weekdays"

# ---- the two switches: what stays on while the feeder is off, mA at the battery --------------------------------
PACK_LOSS = (0.03, 0.08, 0.15)  # the pack's own protection board and self-discharge: a guess


def at_battery(rail: str, ma: float, i: int) -> float:
    """Battery current for `ma` drawn at a rail. The DevKit's 3.3 V regulator is linear, so 3V3 mA = 5 V mA."""
    return ma if rail == "VBAT" else ma * V5 / (VBAT * EFF[i])


def draw(case: str, i: int) -> float:
    return sum(at_battery(INPUTS[k][1], INPUTS[k][2][i], i) for k in CASES[case])


def motors_mah_day(i: int) -> float:
    return ROUND_MAH[i] * ROUNDS * FEEDINGS_WEEK / 7.0


def days_always_on(case: str, capacity: float = 2600.0) -> list[float]:
    return [capacity * USABLE[i] / (draw(case, i) * 24 + motors_mah_day(i)) for i in range(3)]


def days_switched(off_ma, awake_case: str, hours_awake: float, capacity: float) -> list[float]:
    return [capacity * USABLE[i] / (off_ma[i] * (24 - hours_awake) + draw(awake_case, i) * hours_awake
                                    + motors_mah_day(i)) for i in range(3)]


def budget_ma(days: float = REQUIRED_DAYS, capacity: float = 2600.0) -> float:
    """The average battery current that lasts `days` on a typical pack."""
    return capacity * USABLE[1] / (days * 24)


# ---- the proposed switch (docs/design/power.md) ----------------------------------------------------------------
# A P-MOSFET Q3 between the battery and everything else. Q4 pulls its gate down (on). Q5 inverts the wake line:
# the clock's alarm pin or the button pulls WAKE_N low, which turns Q5 off and lets R14 turn Q4 on. Once it has
# booted, the ESP32 holds Q4 on through R13 from a GPIO, and lets go to switch itself off.
R9, R20 = 22e3, 2.2e3  # gate to source; Q4's collector to the gate
R13, R14, R16 = 47e3, 100e3, 22e3  # GPIO to ON_B; battery to INV; INV to ON_B
R15, R21 = 470e3, 220e3  # battery to WAKE_N; WAKE_N to ground (limits the pin's voltage if Q5's base opens)
VBE, VSAT = 0.65, 0.05
GPIO_HIGH = (3.3, 2.64)  # the ESP32's output high: nominal, and its datasheet minimum (0.8 x VDD)
INT_MAX_VOLTS = 5.5  # DS3231 datasheet: the alarm pin's pull-up limit, whatever its VCC
BETA_LIMIT = 30.0  # a 2N3904's own gain is at least 40 at these currents (datasheet, recalled): stay under it


def switch_states(v: float) -> dict[str, dict[str, float]]:
    """Currents (uA) and the forced gain of each transistor in each state, at battery voltage `v`."""
    def thevenin(pairs):  # [(volts, ohms), ...] into one node
        g = sum(1 / r for _, r in pairs)
        return sum(u / r for u, r in pairs) / g, 1 / g

    gate_ua = (v - VSAT) / (R9 + R20) * 1e6  # Q4's collector current when it holds Q3 on
    vth, rth = thevenin([(v, R15), (0.0, R21)])
    q5_ib = (vth - VBE) / rth * 1e6
    q5_ic = (v - VSAT) / R14 * 1e6
    asleep = {"battery_uA": (v - VBE) / R15 * 1e6 + q5_ic, "q5_gain": q5_ic / q5_ib, "wake_pin_open_V": vth}
    vth, rth = thevenin([(v, R14 + R16), (0.0, R13)])  # alarm or button: Q5 off, the dead GPIO pulls down
    wake = {"q4_ib_uA": (vth - VBE) / rth * 1e6}
    wake["q4_gain"] = gate_ua / wake["q4_ib_uA"]
    wake["vgs"] = -(v - VSAT) * R9 / (R9 + R20)
    held = {}
    for name, high in zip(("nominal", "minimum"), GPIO_HIGH, strict=True):
        vth, rth = thevenin([(high, R13), (VSAT, R16)])  # alarm cleared: only the GPIO holds Q4 on
        held[name] = gate_ua / ((vth - VBE) / rth * 1e6)
    return {"asleep": asleep, "wake": wake, "held": held}


def off_current_whole_battery() -> tuple[float, float, float]:
    """mA while the whole battery is switched off: the switch's own bias plus the pack's own loss."""
    return tuple(switch_states(v)["asleep"]["battery_uA"] / 1000 + PACK_LOSS[i]
                 for i, v in enumerate((6.0, VBAT, 8.4)))


def off_current_regulator_only() -> tuple[float, float, float]:
    """mA if only the 5 V regulator is switched off: the stepper driver stays on the battery."""
    return tuple(INPUTS["tmc_vm"][2][i] + INPUTS["divider"][2][i] + 10e-3 * VBAT + PACK_LOSS[i] for i in range(3))


# ---- the report -------------------------------------------------------------------------------------------------
def fmt(x: float) -> str:
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}"


def report() -> str:
    out = ["# Power budget", "",
           "Written by `docs/model/power_budget.py` (`make power`). **Nothing here is measured.** The design "
           "record, the options rejected and the switch's circuit are in "
           "[`docs/design/power.md`](../design/power.md).", ""]
    today = days_always_on("Firmware today")
    out += [f"The requirement is {REQUIRED_DAYS:.0f} days between charges. On the 2,600 mAh pack that allows "
            f"{budget_ma():.1f} mA on average. The firmware as it is draws about "
            f"{draw('Firmware today', 1):.0f} mA and lasts about {today[1]:.1f} days "
            f"({today[2]:.1f} to {today[0]:.1f}).", "",
            "## 1. Firmware alone, on board Rev E, 2,600 mAh", "",
            "| Case | Battery mA: low / typical / high | Days: best / typical / worst |", "|---|---|---|"]
    for case in CASES:
        d = days_always_on(case)
        out.append(f"| {case} | {draw(case, 0):.0f} / {draw(case, 1):.0f} / {draw(case, 2):.0f} | "
                   f"{d[0]:.1f} / {d[1]:.1f} / {d[2]:.1f} |")
    out += ["", "## 2. What stays on in deep sleep (typical, at the battery)", "",
            "| Part | mA |", "|---|---|"]
    floor = sorted(((at_battery(INPUTS[k][1], INPUTS[k][2][1], 1), INPUTS[k][0])
                    for k in CASES["Deep sleep, page never up"]), reverse=True)
    out += [f"| {name} | {ma:.2f} |" for ma, name in floor if ma >= 0.05]
    out += [f"| **Total** | **{draw('Deep sleep, page never up', 1):.1f}** |", "",
            "## 3. A power switch run by the clock, 2,600 mAh", "",
            "Days, typical (worst), with the firmware awake at today's draw.", "",
            "| Page is up | Regulator switched off only | Whole battery switched off |", "|---|---|---|"]
    whole, reg = off_current_whole_battery(), off_current_regulator_only()
    for plan, hours in PLANS.items():
        a = days_switched(reg, "Firmware today", hours, 2600)
        b = days_switched(whole, "Firmware today", hours, 2600)
        out.append(f"| {plan} ({hours:.1f} h a day) | {fmt(a[1])} ({fmt(a[2])}) | {fmt(b[1])} ({fmt(b[2])}) |")
    out += ["", f"Off, the regulator-only switch still draws about {reg[1]:.1f} mA (the stepper driver is fed "
            f"straight from the battery); the whole-battery switch about {whole[1]:.2f} mA, half of it the "
            "pack's own loss.", "",
            "## 4. Packs, with the whole battery switched off between wake-ups", "",
            "Days, typical (worst), firmware awake at today's draw.", "",
            "| Pack | mAh | Size, mm | Mass | Price | " + " | ".join(PLANS) + " |",
            "|---|---|---|---|---|" + "---|" * len(PLANS)]
    for name, (mah, size, grams, price) in PACKS.items():
        cells = []
        for hours in PLANS.values():
            d = days_switched(whole, "Firmware today", hours, mah)
            cells.append(f"{fmt(d[1])} ({fmt(d[2])})")
        mark = "**" if name == CHOSEN_PACK else ""
        out.append(f"| {mark}{name}{mark} | {mah:,} | {size} | {grams} g | ${price:.2f} | " + " | ".join(cells) + " |")
    tuned = days_switched(whole, "Wi-Fi up, 80 MHz, scale and servo off", PLANS[WORKDAY], PACKS[CHOSEN_PACK][0])
    out += ["", f"With the firmware's awake draw trimmed (80 MHz, a loop that rests), the chosen pack on the "
            f"working-day plan lasts {fmt(tuned[1])} days ({fmt(tuned[2])} worst).", "",
            "## 5. The switch's bias currents", "",
            "| Battery | Off: battery uA | Off: Q5 gain | Wake: gate volts | Wake: Q4 gain | "
            "Held by GPIO: Q4 gain (nominal / minimum output) | Alarm pin if Q5's base opens |",
            "|---|---|---|---|---|---|---|"]
    for v in (6.0, VBAT, 8.4):
        s = switch_states(v)
        out.append(f"| {v:.1f} V | {s['asleep']['battery_uA']:.0f} | {s['asleep']['q5_gain']:.1f} | "
                   f"{s['wake']['vgs']:.2f} | {s['wake']['q4_gain']:.1f} | "
                   f"{s['held']['nominal']:.1f} / {s['held']['minimum']:.1f} | "
                   f"{s['asleep']['wake_pin_open_V']:.2f} V |")
    out += ["", f"Gain is collector current over base current. A 2N3904's own gain is at least 40 at these "
            f"currents (datasheet, recalled), so a figure under {BETA_LIMIT:.0f} keeps it switched fully on; the "
            f"margin is thinnest when the GPIO alone holds it. The alarm pin's limit is {INT_MAX_VOLTS} V.", "",
            "## Inputs", "", "| Part and state | Rail | mA: low / typ / high | Kind | Source |", "|---|---|---|---|---|"]
    for name, rail, ma, kind, source in INPUTS.values():
        out.append(f"| {name} | {rail} | {ma[0]:g} / {ma[1]:g} / {ma[2]:g} | {kind} | {source} |")
    out += ["", f"- Buck efficiency at light load: {EFF[0]:.2f} / {EFF[1]:.2f} / {EFF[2]:.2f} (best, typical, "
            "worst). Pololu gives 85 to 95 % typical and no light-load figure: a guess.",
            f"- Usable share of the label capacity above the {LOW_VOLTS:.1f} V lockout: {USABLE[0]:.2f} / "
            f"{USABLE[1]:.2f} / {USABLE[2]:.2f}. No discharge curve was read: a guess.",
            f"- One round takes {ROUND_MAH[0]:g} / {ROUND_MAH[1]:g} / {ROUND_MAH[2]:g} mAh from the battery; "
            f"{ROUNDS} rounds, {FEEDINGS_WEEK} feedings a week (`config.h`). The motors are under 2 % of the budget.",
            f"- The pack's own loss while off: {PACK_LOSS[0]:g} / {PACK_LOSS[1]:g} / {PACK_LOSS[2]:g} mA: a guess. "
            "Past about 60 days it sets the answer, so read longer figures as \"months\".",
            "- Pack sizes, masses and prices are from the sellers' pages, read on 2026-12-04.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    path = ROOT / "docs/model/POWER.md"
    path.write_text(report())
    print(f"wrote {path.relative_to(ROOT)}")
    d = days_always_on("Firmware today")
    print(f"today: {draw('Firmware today', 1):.0f} mA, {d[1]:.1f} days ({d[2]:.1f} to {d[0]:.1f})")
