#!/usr/bin/env python3
"""Generate the AFD controller carrier PCB as a KiCad 8 project.

    python3 hardware/pcb/gen_kicad.py        # writes afd_controller.kicad_* + BOM + SVG preview

The board is a *carrier*: the ESP32 DevKit, the StepStick stepper driver, the HX711
and DS3231 breakouts, the disc motor's driver and the 5 V regulator plug into sockets; the discrete
parts (reverse-polarity MOSFET, battery divider, pull-ups, filters, bulk caps,
screw terminals) are on the board. Everything is
through-hole so it can be hand-soldered.

Rev B (2026-12-02, rod layout): one scale and a shutter servo. U5 is the weigh tray's HX711 (LC1, 1 kg);
the hopper is not weighed, so Rev A's second HX711 socket (U7, GPIO 16/17) is gone. New: J6, a 3-pin servo
header on GPIO 18 with 5 V, its series resistor R6 and a bulk capacitor C6 beside it.

Rev C (2026-12-03, disc speed loop): the disc motor's low-side MOSFET (Q1) and flyback diode (D1) give way to U8, a
Pololu DRV8874 carrier (item 4035) in a socket: an H-bridge with a current limit, set to about 1.5 A by R3 (10 k from
VREF to GND, with SLEEP at 3.3 V), and a current-sense output read on GPIO 35 through R7/C7. New: J7, a 3-pin header
for the Hall switch that reads the disc's speed (GPIO 16, pull-up R8, filter C8), GPIO 17 for direction and GPIO 4
for the driver's sleep pin. R4 now holds the driver's enable low while the ESP32 boots.

Rev E (2026-12-03, routed):
- The board is routed. Power is drawn by hand on the front (hand_routes): battery and VBAT 1.5 mm, the disc motor's
  pair and 5 V 1.0 mm. The signals, 3.3 V and the stepper's coils are placed on the back by text-to-cad's router
  (route_board.py) and kept in routes.json. Ground is a pour on both sides, tied together by the 29 ground pins.
- U4's footprint is corrected to the module's real outline: the pin row is 1.27 mm inside one edge and starts
  1.27 mm from a corner (two published footprints agree). The module now lies below its pins, clear of the ESP32.
- Parts moved to give the power tracks straight runs: C2, C3, R1, R2, C4 (left), R3 and R4 (under U8), R7, Q2, SW1.
  R3 and R7 have their two pads' nets swapped (a resistor has no polarity) so each lead is beside the pin it joins.

Rev D (2026-12-03, named power parts):
- U8's pin order is now Pololu's: read from the carrier's labelled top view, its underside silkscreen and its
  schematic, and matched by three third-party KiCad footprints. Two rows of seven, 12.7 mm apart (Pololu's drill file).
- U4 is a Pololu D24V22F5 (item 2858), five pins in one row, in place of the MP1584 module's four corner pads.
  Its pin order (PG, EN, VIN, GND, VOUT from the corner) is as two published footprints have it; Pololu's own
  picture was not read. It is printed on the module: check REGULATOR_PINS against it before soldering.
- F1 is gone: the fuse is an inline holder in the battery's lead (3 A), which protects the lead, the switch and the
  charging port as well as the board. The battery pack has its own protection board.

Reference designators follow the BOM (AFD-001) and the architecture diagram (AFD-002):
U1 ESP32, U2 DS3231, U4 buck, U5 HX711 (weigh tray); the stepper driver is U6. The BOM's
"D1 motor driver" is U8 here and "D2 stepper driver" is U6; U3 (charge/protect) lives in the
battery pack, not on this board.

Output is deliberately plain: embedded symbols and footprints (no external
libraries needed), global labels instead of wires, parts placed, netted and
routed, ground pours on both sides. Open it in KiCad 8, press B to fill the
pours, run DRC - see hardware/pcb/README.md.
"""
from __future__ import annotations

import csv
import json
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "afd_controller"
ROOT_UUID = "a0b1c2d3-0000-4000-8000-000000000afd"


_uuid_n = 0


def U() -> str:
    """Deterministic UUID: the n-th call always returns the same value, so re-runs are byte-identical."""
    global _uuid_n
    _uuid_n += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"afd_controller:{_uuid_n}"))


# ----------------------------------------------------------------------------
# Parts: (ref, value, footprint-kind, pins[(number, name, net)], description)
# Pin order in the list is the physical pin order of the socket/footprint.
# ----------------------------------------------------------------------------

ESP32_PINS = [  # DOIT ESP32 DevKit V1, 30 pins. Row A = pins 1-15, row B = 16-30
    ("1", "3V3", "3V3"), ("2", "GND", "GND"), ("3", "D15", None), ("4", "D2", None),
    ("5", "D4", "MOTOR_SLEEP"), ("6", "RX2", "DISC_TACH"), ("7", "TX2", "MOTOR_DIR"), ("8", "D5", None),
    ("9", "D18", "SERVO_PWM"), ("10", "D19", None), ("11", "D21", "SDA"), ("12", "RX0", None),
    ("13", "TX0", None), ("14", "D22", "SCL"), ("15", "D23", None),
    ("16", "VIN", "5V"), ("17", "GND", "GND"), ("18", "D13", "HALL"), ("19", "D12", None),
    ("20", "D14", "STEP_EN"), ("21", "D27", "DIR"), ("22", "D26", "STEP"),
    ("23", "D25", "MOTOR_PWM"), ("24", "D33", "HX_SCK"), ("25", "D32", "HX_DT"),
    ("26", "D35", "MOTOR_CS"), ("27", "D34", "VBAT_SENSE"), ("28", "VN", None),
    ("29", "VP", None), ("30", "EN", None),
]

STEPSTICK_PINS = [  # row A pins 1-8, row B pins 9-16 (A4988 / DRV8825 / TMC2208 order)
    ("1", "EN", "STEP_EN"), ("2", "MS1", "MS1"), ("3", "MS2", "MS2"), ("4", "MS3", None),
    ("5", "RST", "RST_SLP"), ("6", "SLP", "RST_SLP"), ("7", "STEP", "STEP"), ("8", "DIR", "DIR"),
    ("9", "VMOT", "VBAT"), ("10", "GND", "GND"), ("11", "2B", "ST_2B"), ("12", "2A", "ST_2A"),
    ("13", "1A", "ST_1A"), ("14", "1B", "ST_1B"), ("15", "VDD", "3V3"), ("16", "GND", "GND"),
]

# Pololu DRV8874 carrier, item 4035, in the order of Pololu's labelled top view (its drill file gives the spacing).
# U8, seen from above (the chip up) with the VM/VIN end to the left: the top row is Pololu's right-hand column and the
# bottom row its left-hand column. That is the carrier's labelled top view turned a quarter turn, not mirrored.
DRV8874_PINS = [
    ("1", "VIN", "VBAT"), ("2", "GND", "GND"), ("3", "OUT1", "MOTOR_A"), ("4", "OUT2", "MOTOR_B"),
    ("5", "IMODE", None), ("6", "FAULT", None), ("7", "CS", "DRV_CS"),
    ("8", "VM", None), ("9", "GND2", "GND"), ("10", "EN", "MOTOR_PWM"), ("11", "PH", "MOTOR_DIR"),
    ("12", "PMODE", "GND"), ("13", "SLEEP", "MOTOR_SLEEP"), ("14", "VREF", "DRV_VREF"),
]

# U4: PG, EN, VIN, GND, VOUT along the row from the corner, as Pololu's page lists them and as two published
# footprints (Sci-Bots, JPL Open Source Rover) and a third's description have them. Pololu's own labelled picture was
# not read: check the names printed on the module before soldering it.
REGULATOR_PINS = [("1", "PG", None), ("2", "EN", None), ("3", "VIN", "VBAT"), ("4", "GND", "GND"), ("5", "VOUT", "5V")]

PARTS = [
    # ref, value, kind, pins, description
    ("U1", "ESP32 DevKit V1 (30-pin)", "esp32", ESP32_PINS,
     "Controller. Plugs into two 1x15 female headers, 25.4 mm apart"),
    ("U6", "TMC2208 StepStick (A4988 fallback)", "stepstick", STEPSTICK_PINS,
     "NEMA 17 driver. TMC2208 runs from 4.75 V; A4988/DRV8825 need VMOT >= 8 V"),
    ("U2", "DS3231 RTC module (ZS-042)", "hdr1x6",
     [("1", "32K", None), ("2", "SQW", None), ("3", "SCL", "SCL"), ("4", "SDA", "SDA"),
      ("5", "VCC", "3V3"), ("6", "GND", "GND")],
     "Real-time clock with CR2032 backup; I2C pull-ups are on the module"),
    ("U4", "Pololu D24V22F5 regulator (item 2858)", "regulator", REGULATOR_PINS,
     "6-8.4 V in, 5 V out (2.5 A) to the DevKit VIN pin and the servo. EN is left open: the module enables itself"),
    ("U5", "HX711 module (MCU side)", "hdr1x4",
     [("1", "GND", "GND"), ("2", "DT", "HX_DT"), ("3", "SCK", "HX_SCK"), ("4", "VCC", "3V3")],
     "Weigh tray scale amplifier (LC1, 1 kg bar cell). Load cell wires (E+ E- A- A+) go to the module's other edge"),
    ("U8", "Pololu DRV8874 carrier (item 4035)", "drv8874", DRV8874_PINS,
     "Disc motor driver: H-bridge, 2.1 A continuous, current limit and current sense. PMODE low = phase/enable mode"),
    ("Q2", "IRF9540N", "to220",
     [("1", "G", "GND"), ("2", "D", "BAT_RAW"), ("3", "S", "BAT_P")],
     "P-MOSFET reverse-polarity protection (drain to battery, source to load)"),
    ("SW1", "Power switch (SPST)", "hdr1x2",
     [("1", "1", "BAT_P"), ("2", "2", "VBAT")],
     "Bridge this header: the panel switch is in the battery's lead, before J1. (Or wire a second switch here)"),
    ("R1", "100k", "res_axial", [("1", "1", "VBAT"), ("2", "2", "VBAT_SENSE")],
     "Battery divider, top"),
    ("R2", "33k", "res_axial", [("1", "1", "VBAT_SENSE"), ("2", "2", "GND")],
     "Battery divider, bottom (matches BATTERY_DIVIDER 133/33 in config.h)"),
    ("R3", "10k", "res_axial", [("1", "1", "GND"), ("2", "2", "DRV_VREF")],
     "Sets the driver's current limit: halves VREF (3.3 V through the carrier's 10 k), so about 1.5 A"),
    ("R4", "100k", "res_axial", [("1", "1", "MOTOR_PWM"), ("2", "2", "GND")],
     "Holds the driver's enable low (motor off) while the ESP32 boots"),
    ("R7", "10k", "res_axial", [("1", "1", "MOTOR_CS"), ("2", "2", "DRV_CS")],
     "Current-sense filter, series (about 1.1 V per amp at the driver)"),
    ("C7", "100nF", "cap_ceramic", [("1", "1", "MOTOR_CS"), ("2", "2", "GND")],
     "Current-sense filter, to ground"),
    ("R8", "4k7", "res_axial", [("1", "1", "3V3"), ("2", "2", "DISC_TACH")],
     "Disc Hall switch pull-up: stiffer than the wheel's, because its lead shares a cable with the motor's"),
    ("C8", "10nF", "cap_ceramic", [("1", "1", "DISC_TACH"), ("2", "2", "GND")],
     "Disc Hall input filter"),
    ("R5", "10k", "res_axial", [("1", "1", "3V3"), ("2", "2", "HALL")],
     "Hall switch pull-up (A3144 is open-collector)"),
    ("C1", "100uF 16V", "cap_radial", [("1", "+", "VBAT"), ("2", "-", "GND")],
     "Bulk cap at the stepper driver VMOT"),
    ("C2", "100uF 16V", "cap_radial", [("1", "+", "VBAT"), ("2", "-", "GND")],
     "Bulk cap at the buck input / motor"),
    ("C3", "10uF 16V", "cap_radial", [("1", "+", "5V"), ("2", "-", "GND")],
     "5 V rail cap"),
    ("C4", "100nF", "cap_ceramic", [("1", "1", "VBAT_SENSE"), ("2", "2", "GND")],
     "ADC filter"),
    ("C5", "100nF", "cap_ceramic", [("1", "1", "HALL"), ("2", "2", "GND")],
     "Hall input filter"),
    ("J1", "Battery 2S (screw 5.08)", "screw2", [("1", "+", "BAT_RAW"), ("2", "-", "GND")],
     "Two 18650 in series with their own protection board, 6.0-8.4 V, through the inline 3 A fuse and the panel switch"),
    ("J2", "Disc motor (screw 5.08)", "screw2", [("1", "A", "MOTOR_A"), ("2", "B", "MOTOR_B")],
     "DC gear motor for the spinning disc; the firmware sets its direction"),
    ("J7", "Disc Hall sensor (JST-XH 3)", "hdr1x3",
     [("1", "3V3", "3V3"), ("2", "GND", "GND"), ("3", "OUT", "DISC_TACH")],
     "A3144 under the disc gear, four magnets a turn; active LOW"),
    ("J3", "NEMA 17 (JST-XH 4)", "hdr1x4",
     [("1", "1A", "ST_1A"), ("2", "1B", "ST_1B"), ("3", "2A", "ST_2A"), ("4", "2B", "ST_2B")],
     "Stepper coils; swap one pair if it turns the wrong way"),
    ("J4", "Hall sensor (JST-XH 3)", "hdr1x3",
     [("1", "3V3", "3V3"), ("2", "GND", "GND"), ("3", "OUT", "HALL")],
     "A3144 at the valve rim; active LOW"),
    ("J6", "Servo (3-pin)", "hdr1x3",
     [("1", "GND", "GND"), ("2", "5V", "5V"), ("3", "SIG", "SERVO_SIG")],
     "MG90S on the weigh tray. Pin 1 is GND: brown wire to the square pad, red in the middle, orange to SIG"),
    ("R6", "220R", "res_axial", [("1", "1", "SERVO_PWM"), ("2", "2", "SERVO_SIG")],
     "Servo signal series resistor (GPIO 18)"),
    ("C6", "470uF 10V", "cap_radial8", [("1", "+", "5V"), ("2", "-", "GND")],
     "Bulk cap at the servo header: the servo's start-up current must not dip the ESP32's 5 V"),
    ("J5", "Spare I2C", "hdr1x4",
     [("1", "3V3", "3V3"), ("2", "GND", "GND"), ("3", "SDA", "SDA"), ("4", "SCL", "SCL")],
     "Future sensor header"),
    ("JP1", "MS1 (microstep)", "hdr1x3",
     [("1", "3V3", "3V3"), ("2", "MS1", "MS1"), ("3", "GND", "GND")],
     "Jumper: MS1 high/low"),
    ("JP2", "MS2 (microstep)", "hdr1x3",
     [("1", "3V3", "3V3"), ("2", "MS2", "MS2"), ("3", "GND", "GND")],
     "Jumper: MS2 high/low"),
]

# ----------------------------------------------------------------------------
# Footprint geometry (mm). pads: list of (x, y, drill, size, shape)
# ----------------------------------------------------------------------------

def hdr_pads(n: int, pitch: float = 2.54, y: float = 0.0):
    return [((i * pitch), y, 1.0, 1.7, "rect" if i == 0 else "circle") for i in range(n)]


def two_row(n_per_row: int, row_gap: float):
    return hdr_pads(n_per_row, y=0) + hdr_pads(n_per_row, y=row_gap)


FOOTPRINTS = {
    "esp32": {"pads": two_row(15, 25.4), "outline": (-3, -3, 14 * 2.54 + 3, 25.4 + 3)},
    "stepstick": {"pads": two_row(8, 15.24), "outline": (-2, -2, 7 * 2.54 + 2, 15.24 + 2)},
    "drv8874": {"pads": two_row(7, 12.7), "outline": (-2, -2, 6 * 2.54 + 2, 12.7 + 2)},  # Pololu's drill file: 0.1 in pitch, rows 0.5 in apart
    "hdr1x2": {"pads": hdr_pads(2), "outline": (-1.3, -1.3, 1 * 2.54 + 1.3, 1.3)},
    "hdr1x3": {"pads": hdr_pads(3), "outline": (-1.3, -1.3, 2 * 2.54 + 1.3, 1.3)},
    "hdr1x4": {"pads": hdr_pads(4), "outline": (-1.3, -1.3, 3 * 2.54 + 1.3, 1.3)},
    "hdr1x6": {"pads": hdr_pads(6), "outline": (-1.3, -1.3, 5 * 2.54 + 1.3, 1.3)},
    # Pololu D24V22Fx, seen from above with its parts up: five pins in a row 1.27 mm inside one edge of a 17.8 mm
    # square, the first 1.27 mm from a corner, and the module lies over the board beside them. Here the row runs
    # right to left (pin 1, PG, at the right) so the module lies below it. Geometry and pin order as in two published
    # footprints (Sci-Bots, JPL Open Source Rover); the names are printed on the module: check them before soldering.
    "regulator": {"pads": [(-x, y, d, s, shape) for x, y, d, s, shape in hdr_pads(5)], "outline": (-16.53, -1.27, 1.27, 16.53)},
    "to220": {"pads": [(0, 0, 1.1, 2.0, "rect"), (2.54, 0, 1.1, 2.0, "circle"),
                       (5.08, 0, 1.1, 2.0, "circle")],
              "outline": (-2.6, -3.5, 7.7, 1.5)},
    "diode_axial": {"pads": [(0, 0, 1.1, 2.0, "rect"), (10.16, 0, 1.1, 2.0, "circle")],
                    "outline": (1.5, -1.8, 8.7, 1.8)},
    "res_axial": {"pads": [(0, 0, 0.8, 1.6, "rect"), (10.16, 0, 0.8, 1.6, "circle")],
                  "outline": (2.0, -1.2, 8.2, 1.2)},
    "cap_radial": {"pads": [(0, 0, 0.8, 1.6, "rect"), (2.5, 0, 0.8, 1.6, "circle")],
                   "outline": (-2.0, -3.3, 4.5, 3.3)},
    "cap_radial8": {"pads": [(0, 0, 0.8, 1.6, "rect"), (3.5, 0, 0.8, 1.6, "circle")],
                    "outline": (-2.25, -4.0, 5.75, 4.0)},
    "cap_ceramic": {"pads": [(0, 0, 0.8, 1.6, "rect"), (5.08, 0, 0.8, 1.6, "circle")],
                    "outline": (-0.5, -1.5, 5.6, 1.5)},
    "screw2": {"pads": [(0, 0, 1.3, 2.6, "rect"), (5.08, 0, 1.3, 2.6, "circle")],
               "outline": (-2.6, -4.0, 7.7, 4.0)},
}

# Board outline and placement (mm). Board is 100 x 80, origin top-left at (20, 20).
BOARD = (20.0, 20.0, 120.0, 100.0)
HOLES = [(23.5, 23.5), (116.5, 23.5), (23.5, 96.5), (116.5, 96.5)]

PLACE = {  # ref: (x, y, rotation)
    "U1": (30.0, 32.0, 0),       # DevKit rows at y=32 and y=57.4, pins along x 30..65.6
    "U6": (72.0, 30.0, 0),       # StepStick rows at y=30 and 45.24
    "JP1": (96.0, 30.0, 0),
    "JP2": (96.0, 36.0, 0),
    "J3": (96.0, 44.0, 0),
    "C1": (72.0, 54.0, 0),
    "U5": (96.0, 54.0, 0),
    "U2": (96.0, 62.0, 0),
    "J5": (96.0, 70.0, 0),
    "J4": (96.0, 78.0, 0),
    "R5": (95.0, 84.0, 0),
    "C5": (95.0, 89.0, 0),
    "J1": (30.0, 89.5, 0),
    "Q2": (74.0, 89.0, 0),
    "SW1": (86.0, 89.0, 0),
    "U4": (44.0, 65.0, 0),       # pin 1 (PG) at the right; VOUT at x = 33.84
    "C2": (48.0, 72.0, 0),
    "C3": (48.0, 80.0, 0),
    "R1": (55.46, 66.0, 0),
    "R2": (55.46, 71.0, 0),
    "C4": (55.46, 76.5, 0),
    "U8": (72.0, 64.0, 0),       # Rev C: the disc motor's driver, where the MOSFET stage was
    "R4": (72.0, 80.5, 0),
    "R7": (78.0, 52.5, 0),       # clear of the disc motor's tracks, which leave U8 upward
    "R3": (77.08, 83.5, 0),      # its second pad is right under U8's VREF pin
    "J2": (109.0, 30.0, 0),      # Rev C: the base's cable lands in the right-hand column: motor, then its Hall switch
    "J7": (109.0, 39.0, 0),
    "R8": (107.0, 44.0, 0),
    "C8": (109.0, 48.5, 0),
    "C7": (109.0, 54.5, 0),
    "R6": (106.0, 72.0, 0),      # Rev B: servo signal resistor, header and bulk cap in the lower right corner
    "J6": (106.0, 78.0, 0),
    "C6": (110.0, 87.0, 0),
}

# ----------------------------------------------------------------------------
# Copper. Power is drawn by hand on the front, each path chosen and sized for its current; the signals are placed on
# the back by text-to-cad's router (route_board.py) and kept in routes.json. Ground is a pour on both sides.
# Widths, 35 um copper, 10 C rise (IPC-2221): 1.5 mm carries 3.2 A (the fuse is 3 A), 1.0 mm carries 2.4 A (the disc
# motor is limited to 1.5 A, the 5 V rail feeds a servo and the ESP32).
# ----------------------------------------------------------------------------
def pad_at(ref, num):
    """Board position of a pad."""
    kind, pins = next((k, p) for r, _, k, p, _ in PARTS if r == ref)
    x, y, _ = PLACE[ref]
    i = [n for n, _, _ in pins].index(str(num))
    px, py = FOOTPRINTS[kind]["pads"][i][:2]
    return (round(x + px, 3), round(y + py, 3))


def hand_routes():
    """[(net, layer, width, [points])]: every corner is 45 degrees."""
    vmot, c1, vin = pad_at("U6", 9), pad_at("C1", 1), pad_at("U8", 1)  # three VBAT pins in one line at x = 72
    sw, reg_in, c2, r1 = pad_at("SW1", 2), pad_at("U4", 3), pad_at("C2", 1), pad_at("R1", 1)
    out1, out2, j2a, j2b = pad_at("U8", 3), pad_at("U8", 4), pad_at("J2", 1), pad_at("J2", 2)
    reg_out, esp_vin, c3, c6, servo = pad_at("U4", 5), pad_at("U1", 16), pad_at("C3", 1), pad_at("C6", 1), pad_at("J6", 2)
    j1, q2d, q2s, sw1 = pad_at("J1", 1), pad_at("Q2", 2), pad_at("Q2", 3), pad_at("SW1", 1)
    branch_y, low_y = 61.5, 86.1  # VBAT's branch to the regulator, and its run under the driver to the switch header
    ya, yb, xa, xb = 58.8, 60.6, 91.9, 93.7  # the disc motor's pair: out of U8, right, up between U6 and the headers
    ta, tb = 32.1, 33.9  # ... and right again between JP1 and JP2 to J2
    f, b = "F.Cu", "B.Cu"
    return [
        # battery: terminal -> reverse-polarity MOSFET -> switch header
        ("BAT_RAW", f, 1.5, [j1, (j1[0], 94.0), (j1[0] + 1.5, 95.5), (q2d[0] - 1.5, 95.5), (q2d[0], 94.0), q2d]),
        ("BAT_P", f, 1.5, [q2s, sw1]),
        # VBAT: a spine through the stepper driver's supply pin, its bulk cap and the disc driver's supply pin
        ("VBAT", f, 1.5, [vmot, c1, (vin[0], branch_y), vin]),
        ("VBAT", f, 1.5, [vin, (70.5, vin[1]), (69.0, vin[1] + 1.5), (69.0, low_y - 1.5), (70.5, low_y),
                          (sw[0] - 1.5, low_y), (sw[0], low_y + 1.5), sw]),
        ("VBAT", f, 1.5, [(vin[0], branch_y), (r1[0], branch_y), (c2[0], branch_y), (reg_in[0] + 1.5, branch_y),
                          (reg_in[0], branch_y + 1.5), reg_in]),
        ("VBAT", f, 1.5, [c2, (c2[0], branch_y)]),
        ("VBAT", f, 1.5, [r1, (r1[0], branch_y)]),
        # disc motor, side by side all the way
        ("MOTOR_A", f, 1.0, [out1, (out1[0], ya + 1.5), (out1[0] + 1.5, ya), (xa - 1.5, ya), (xa, ya - 1.5),
                             (xa, ta + 1.5), (xa + 1.5, ta), (j2a[0] - 4.5, ta), (j2a[0] - 2.4, j2a[1]), j2a]),
        ("MOTOR_B", f, 1.0, [out2, (out2[0], yb + 1.5), (out2[0] + 1.5, yb), (xb - 1.5, yb), (xb, yb - 1.5),
                             (xb, tb + 1.5), (xb + 1.5, tb), (j2b[0] - 3.9, tb), j2b]),
        # 5 V: regulator to the ESP32 on the front; to its cap, the servo header and the servo's cap on the back
        ("5V", f, 1.0, [reg_out, (reg_out[0], 62.5), (esp_vin[0], 62.5 - (reg_out[0] - esp_vin[0])), esp_vin]),
        ("5V", b, 1.0, [reg_out, (reg_out[0], c3[1] - 1.5), (reg_out[0] + 1.5, c3[1]), c3]),
        ("5V", b, 1.0, [c3, (c3[0], 91.0), (c3[0] + 1.5, 92.5), (c6[0] - 3.5, 92.5), (c6[0], 89.0), c6]),
        ("5V", b, 1.0, [c6, (c6[0], servo[1] + 4.0), (servo[0], servo[1] + 4.0 - (c6[0] - servo[0])), servo]),
    ]


def tracks(router=True):
    """All the copper tracks: ([(net, layer, width, (x0, y0), (x1, y1))], [(net, x, y, size, drill)])."""
    segments = [(net, layer, width, a, b) for net, layer, width, pts in hand_routes() for a, b in zip(pts, pts[1:])]
    vias = []
    routes = HERE / "routes.json"
    if router and routes.exists():  # the router's tracks, as route_board.py saved them
        data = json.loads(routes.read_text())
        segments += [(net, layer, width, (x0, y0), (x1, y1)) for net, layer, width, x0, y0, x1, y1 in data["segments"]]
        vias = [tuple(v) for v in data["vias"]]
    return segments, vias


def copper(nets, router=True):
    segments, vias = tracks(router)
    out = [f'  (segment (start {a[0]:.3f} {a[1]:.3f}) (end {b[0]:.3f} {b[1]:.3f}) (width {width}) '
           f'(layer "{layer}") (net {nets[net]}) (uuid "{U()}"))' for net, layer, width, a, b in segments]
    out += [f'  (via (at {x:.3f} {y:.3f}) (size {size}) (drill {drill}) (layers "F.Cu" "B.Cu") '
            f'(net {nets[net]}) (uuid "{U()}"))' for net, x, y, size, drill in vias]
    return "\n".join(out)


# ----------------------------------------------------------------------------
# Net numbering
# ----------------------------------------------------------------------------

def collect_nets():
    names = []
    for _, _, _, pins, _ in PARTS:
        for _, _, net in pins:
            if net and net not in names:
                names.append(net)
    pref = ["GND", "3V3", "5V", "VBAT", "BAT_RAW", "BAT_F", "BAT_P"]
    ordered = [n for n in pref if n in names] + sorted(n for n in names if n not in pref)
    return {n: i + 1 for i, n in enumerate(ordered)}


# ----------------------------------------------------------------------------
# Schematic
# ----------------------------------------------------------------------------

def sym_name(ref: str) -> str:
    return f"AFD:{ref}"


def lib_symbol(ref, value, pins, kind):
    """A box with pins on the left (odd rows) - simple, readable, library-free."""
    n = len(pins)
    two_sided = kind in ("esp32", "stepstick", "drv8874")
    per_side = (n + 1) // 2 if two_sided else n
    h = per_side * 2.54 + 2.54
    w = 25.4 if two_sided else 17.78
    top = h / 2
    lines = [f'    (symbol "{sym_name(ref)}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
             f'      (property "Reference" "{ref[0] if not ref.startswith("JP") else "JP"}" (at 0 {top + 1.27:.2f} 0) (effects (font (size 1.27 1.27))))',
             f'      (property "Value" "{value}" (at 0 {-top - 1.27:.2f} 0) (effects (font (size 1.27 1.27))))',
             f'      (property "Footprint" "AFD:{kind}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
             f'      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
             f'      (symbol "{ref}_0_1"',
             f'        (rectangle (start {-w/2:.2f} {top:.2f}) (end {w/2:.2f} {-top:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))',
             f'      )',
             f'      (symbol "{ref}_1_1"']
    for i, (num, name, _) in enumerate(pins):
        if two_sided and i >= per_side:
            row = i - per_side
            x, ang = w / 2 + 2.54, 180
        else:
            row = i
            x, ang = -w / 2 - 2.54, 0
        y = top - 2.54 * (row + 1)
        lines.append(f'        (pin passive line (at {x:.2f} {y:.2f} {ang}) (length 2.54) '
                     f'(name "{name}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    lines += ['      )', '    )']
    return "\n".join(lines), w, top, per_side, two_sided


def schematic(nets):
    libs, inst = [], []
    # grid placement of symbols on an A3 sheet
    col_x = [40, 110, 180, 250, 320]
    cur = {c: 25.0 for c in range(len(col_x))}
    order = [p[0] for p in PARTS]
    for idx, (ref, value, kind, pins, _) in enumerate(PARTS):
        lib, w, top, per_side, two_sided = lib_symbol(ref, value, pins, kind)
        libs.append(lib)
        c = 0 if ref == "U1" else 1 if ref == "U6" else 2 + (idx % 3)
        x = col_x[c]
        y = cur[c] + top
        cur[c] = y + top + 12
        props = [f'    (property "Reference" "{ref}" (at {x:.2f} {y - top - 2:.2f} 0) (effects (font (size 1.27 1.27))))',
                 f'    (property "Value" "{value}" (at {x:.2f} {y + top + 2:.2f} 0) (effects (font (size 1.27 1.27))))',
                 f'    (property "Footprint" "AFD:{kind}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
                 f'    (property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))']
        pin_lines = [f'    (pin "{num}" (uuid "{U()}"))' for num, _, _ in pins]
        inst.append(f'  (symbol (lib_id "{sym_name(ref)}") (at {x:.2f} {y:.2f} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{U()}")\n'
                    + "\n".join(props) + "\n" + "\n".join(pin_lines)
                    + f'\n    (instances (project "{NAME}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))\n  )')
        # global labels at pin ends
        for i, (num, name, net) in enumerate(pins):
            if two_sided and i >= per_side:
                row = i - per_side
                px, left = w / 2 + 2.54, False
            else:
                row = i
                px, left = -w / 2 - 2.54, True
            py = top - 2.54 * (row + 1)
            sx, sy = x + px, y - py
            label = net if net else f"NC_{ref}_{num}"
            if not net:
                inst.append(f'  (no_connect (at {sx:.2f} {sy:.2f}) (uuid "{U()}"))')
                continue
            ang = 180 if left else 0
            just = "right" if left else "left"
            inst.append(f'  (global_label "{label}" (shape bidirectional) (at {sx:.2f} {sy:.2f} {ang}) (fields_autoplaced yes) '
                        f'(effects (font (size 1.27 1.27)) (justify {just})) (uuid "{U()}") '
                        f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes))))')
    notes = [
        'AFD controller carrier - Rev E',
        'Power: 2S pack (own protection) -> inline 3 A fuse -> panel switch -> J1 -> Q2 reverse protection -> SW1 (bridged) -> VBAT',
        'VBAT feeds U6 VMOT, U8 (DRV8874) -> J2 disc motor, U4 regulator -> 5V -> U1 VIN; U1 makes 3V3',
        'Stepper driver U6: TMC2208 StepStick in standalone STEP/DIR mode. A4988/DRV8825 fit the socket but need VMOT >= 8 V',
        'Firmware pins: STEP=26 DIR=27 EN=14 PWM=25 HALL=13 HX_DT=32 HX_SCK=33 SERVO=18 VBAT=34 SDA=21 SCL=22',
        'One scale: U5 weighs the tray (LC1, 1 kg). The hopper is counted, not weighed. J6 is the shutter servo: 5 V, signal from GPIO 18 through R6',
    ]
    text = "\n".join(f'  (text "{t}" (exclude_from_sim no) (at 40 {200 + 5 * i} 0) (effects (font (size 2 2)) (justify left bottom)) (uuid "{U()}"))'
                     for i, t in enumerate(notes))
    return (f'(kicad_sch (version 20231120) (generator "afd_gen") (generator_version "8.0")\n'
            f'  (uuid "{ROOT_UUID}")\n  (paper "A3")\n'
            f'  (title_block (title "AFD controller carrier") (date "2026-12-03") (rev "E") (company "Delaware State University") '
            f'(comment 1 "Lorenzo Ramirez, Ramon Reyes") (comment 2 "Automated Food Dispenser - Senior Design"))\n'
            f'  (lib_symbols\n' + "\n".join(libs) + '\n  )\n'
            + "\n".join(inst) + "\n" + text + '\n'
            f'  (sheet_instances (path "/" (page "1")))\n)\n')


# ----------------------------------------------------------------------------
# PCB
# ----------------------------------------------------------------------------

LAYERS = """  (layers
    (0 "F.Cu" signal) (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive") (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user) (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user) (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings") (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1") (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user) (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user) (49 "F.Fab" user)
  )"""


REF_AT = {"R3": "in", "R4": "in", "Q2": "below", "C3": "below"}  # where a name goes when there is no room above


def footprint(ref, value, kind, pins, nets, x, y, rot):
    fp = FOOTPRINTS[kind]
    x0, y0, x1, y1 = fp["outline"]
    ref_y = {"in": (y0 + y1) / 2, "below": y1 + 1.6}.get(REF_AT.get(ref), y0 - 1.6)
    out = [f'  (footprint "AFD:{kind}" (layer "F.Cu") (uuid "{U()}") (at {x:.3f} {y:.3f} {rot})',
           f'    (property "Reference" "{ref}" (at {(x0 + x1) / 2:.2f} {ref_y:.2f} 0) (layer "F.SilkS") (uuid "{U()}") (effects (font (size 1 1) (thickness 0.15))))',
           f'    (property "Value" "{value}" (at {(x0 + x1) / 2:.2f} {y1 + 1.6:.2f} 0) (layer "F.Fab") (uuid "{U()}") (effects (font (size 1 1) (thickness 0.15))))',
           f'    (property "Footprint" "AFD:{kind}" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "{U()}") (effects (font (size 1.27 1.27))))',
           f'    (property "Datasheet" "" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "{U()}") (effects (font (size 1.27 1.27))))',
           f'    (property "Description" "" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "{U()}") (effects (font (size 1.27 1.27))))',
           f'    (attr through_hole)',
           f'    (fp_rect (start {x0:.2f} {y0:.2f}) (end {x1:.2f} {y1:.2f}) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS") (uuid "{U()}"))',
           f'    (fp_rect (start {x0 - 0.25:.2f} {y0 - 0.25:.2f}) (end {x1 + 0.25:.2f} {y1 + 0.25:.2f}) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "{U()}"))']
    for (px, py, drill, size, shape), (num, _, net) in zip(fp["pads"], pins):
        netpart = f' (net {nets[net]} "{net}")' if net else ""
        out.append(f'    (pad "{num}" thru_hole {shape} (at {px:.3f} {py:.3f}) (size {size} {size}) (drill {drill}) '
                   f'(layers "*.Cu" "*.Mask"){netpart} (uuid "{U()}"))')
    out.append('  )')
    return "\n".join(out)


def hole(x, y):
    return (f'  (footprint "AFD:M3_hole" (layer "F.Cu") (uuid "{U()}") (at {x} {y})\n'
            f'    (property "Reference" "H" (at 0 -4 0) (layer "F.SilkS") (hide yes) (uuid "{U()}") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'    (property "Value" "M3" (at 0 4 0) (layer "F.Fab") (hide yes) (uuid "{U()}") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'    (attr exclude_from_bom exclude_from_pos_files)\n'
            f'    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask") (uuid "{U()}"))\n  )')


def pcb(nets, router=True):
    x0, y0, x1, y1 = BOARD
    parts = []
    for ref, value, kind, pins, _ in PARTS:
        px, py, rot = PLACE[ref]
        parts.append(footprint(ref, value, kind, pins, nets, px, py, rot))
    parts += [hole(x, y) for x, y in HOLES]
    net_decl = '  (net 0 "")\n' + "\n".join(f'  (net {i} "{n}")' for n, i in nets.items())
    pts = f'(xy {x0} {y0}) (xy {x1} {y0}) (xy {x1} {y1}) (xy {x0} {y1})'
    zone = "\n".join(  # ground on both sides: the tracks cut each pour, and the 29 ground pins tie the two together
        f'  (zone (net {nets["GND"]}) (net_name "GND") (layer "{layer}") (uuid "{U()}") (hatch edge 0.5) '
        f'(connect_pads (clearance 0.3)) (min_thickness 0.25) (filled_areas_thickness no) '
        f'(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.4)) (polygon (pts {pts})))'
        for layer in ("B.Cu", "F.Cu"))
    title = (f'  (gr_text "AFD controller  Rev E  DSU 2026" (at {x0 + 50} {y1 - 2.5} 0) (layer "F.SilkS") (uuid "{U()}") '
             f'(effects (font (size 1.5 1.5) (thickness 0.2))))')
    return (f'(kicad_pcb (version 20240108) (generator "afd_gen") (generator_version "8.0")\n'
            f'  (general (thickness 1.6) (legacy_teardrops no))\n  (paper "A4")\n'
            f'  (title_block (title "AFD controller carrier") (date "2026-12-03") (rev "E") (company "Delaware State University"))\n'
            f'{LAYERS}\n'
            f'  (setup (pad_to_mask_clearance 0.05) (allow_soldermask_bridges_in_footprints no) '
            f'(pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000) (disableapertmacros no) (usegerberextensions no) (usegerberattributes yes) (usegerberadvancedattributes yes) (creategerberjobfile yes) (dashed_line_dash_ratio 12.0) (dashed_line_gap_ratio 3.0) (svgprecision 4) (plotframeref no) (viasonmask no) (mode 1) (useauxorigin no) (hpglpennumber 1) (hpglpenspeed 20) (hpglpendiameter 15.0) (pdf_front_fp_property_popups yes) (pdf_back_fp_property_popups yes) (dxfpolygonmode no) (dxfimperialunits yes) (dxfusepcbnewfont yes) (psnegative no) (psa4output no) (plotreference yes) (plotvalue yes) (plotfptext yes) (plotinvisibletext no) (sketchpadsonfab no) (subtractmaskfromsilk no) (outputformat 1) (mirror no) (drillshape 1) (scaleselection 1) (outputdirectory "")))\n'
            f'{net_decl}\n'
            + "\n".join(parts) + "\n"
            f'  (gr_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts") (uuid "{U()}"))\n'
            f'{title}\n{copper(nets, router)}\n{zone}\n)\n')


def project():
    return ('{\n  "board": {"design_settings": {"defaults": {}, "rules": {"min_clearance": 0.2, "min_track_width": 0.25, "min_via_diameter": 0.6, "min_via_annular_width": 0.15}},\n'
            '    "layer_presets": [], "viewports": []},\n'
            '  "boards": [], "cvpcb": {"equivalence_files": []}, "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},\n'
            f'  "meta": {{"filename": "{NAME}.kicad_pro", "version": 1}},\n'
            '  "net_settings": {"classes": [{"name": "Default", "clearance": 0.2, "track_width": 0.3, "via_diameter": 0.8, "via_drill": 0.4},'
            ' {"name": "Power", "clearance": 0.3, "track_width": 1.0, "via_diameter": 1.0, "via_drill": 0.6}],\n'
            '    "netclass_assignments": {"GND": "Power", "VBAT": "Power", "BAT_RAW": "Power", "BAT_F": "Power", "BAT_P": "Power", "5V": "Power", "MOTOR_A": "Power", "MOTOR_B": "Power", "ST_1A": "Power", "ST_1B": "Power", "ST_2A": "Power", "ST_2B": "Power"}, "meta": {"version": 3}},\n'
            '  "pcbnew": {"page_layout_descr_file": ""}, "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},\n'
            '  "sheets": [["' + ROOT_UUID + '", "Root"]], "text_variables": {}\n}\n')


# ----------------------------------------------------------------------------
# BOM and preview
# ----------------------------------------------------------------------------

def bom_csv(path: Path):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Value", "Footprint", "Description"])
        for ref, value, kind, _, desc in PARTS:
            w.writerow([ref, value, kind, desc])


def preview_svg(nets, path: Path):
    x0, y0, x1, y1 = BOARD
    s = 6  # px per mm
    W, H = (x1 - x0 + 10) * s, (y1 - y0 + 10) * s
    ox, oy = (x0 - 5), (y0 - 5)
    def X(v): return (v - ox) * s
    def Y(v): return (v - oy) * s
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">',
           f'<rect width="{W}" height="{H}" fill="#f4f1ea"/>',
           f'<rect x="{X(x0)}" y="{Y(y0)}" width="{(x1-x0)*s}" height="{(y1-y0)*s}" fill="#2f6b3a" stroke="#111" stroke-width="2"/>']
    for hx, hy in HOLES:
        out.append(f'<circle cx="{X(hx)}" cy="{Y(hy)}" r="{1.6*s}" fill="#f4f1ea" stroke="#ccc"/>')
    segments, vias = tracks()
    for want, colour in (("B.Cu", "#6fa8dc"), ("F.Cu", "#e06666")):  # back first, so the front is drawn over it
        for net, layer, width, a, b in segments:
            if layer == want:
                out.append(f'<line x1="{X(a[0]):.1f}" y1="{Y(a[1]):.1f}" x2="{X(b[0]):.1f}" y2="{Y(b[1]):.1f}" stroke="{colour}" '
                           f'stroke-width="{width*s:.1f}" stroke-linecap="round"/>')
    for net, vx, vy, size, drill in vias:
        out.append(f'<circle cx="{X(vx):.1f}" cy="{Y(vy):.1f}" r="{size*s/2:.1f}" fill="#d9b35a"/>')
    for ref, value, kind, pins, _ in PARTS:
        px, py, _ = PLACE[ref]
        fx0, fy0, fx1, fy1 = FOOTPRINTS[kind]["outline"]
        out.append(f'<rect x="{X(px+fx0)}" y="{Y(py+fy0)}" width="{(fx1-fx0)*s}" height="{(fy1-fy0)*s}" fill="none" stroke="#fff" stroke-width="1.2"/>')
        ty = {"in": Y(py + (fy0 + fy1) / 2) + 4, "below": Y(py + fy1) + 11}.get(REF_AT.get(ref), Y(py + fy0) - 3)
        tx = X(px + fx0) + (4 if REF_AT.get(ref) == "in" else 0)
        out.append(f'<text x="{tx}" y="{ty}" font-size="10" fill="#fff" font-weight="bold">{ref}</text>')
        for (qx, qy, _d, size, shape), (num, name, net) in zip(FOOTPRINTS[kind]["pads"], pins):
            col = "#d9b35a" if net else "#999"
            if shape == "rect":
                out.append(f'<rect x="{X(px+qx)-size*s/2}" y="{Y(py+qy)-size*s/2}" width="{size*s}" height="{size*s}" fill="{col}"/>')
            else:
                out.append(f'<circle cx="{X(px+qx)}" cy="{Y(py+qy)}" r="{size*s/2}" fill="{col}"/>')
            out.append(f'<circle cx="{X(px+qx)}" cy="{Y(py+qy)}" r="{0.45*s}" fill="#2f6b3a"/>')
    out.append(f'<text x="{X(x0+8)}" y="{Y(y1-1.5)}" font-size="11" fill="#fff">AFD controller carrier · Rev E · 100 × 80 mm · routed: front red, back blue; ground pours not drawn</text>')
    out.append('</svg>')
    path.write_text("\n".join(out))


LABELS = {  # short names for the labelled preview
    "U1": "ESP32 DevKit V1", "U6": "TMC2208", "U2": "DS3231 clock", "U4": "5 V regulator",
    "U5": "HX711 tray scale", "J6": "servo", "R6": "220R servo", "C6": "470uF", "U8": "DRV8874 disc driver", "Q2": "IRF9540 reverse protect",
    "SW1": "switch header (bridged)", "R1": "100k", "R2": "33k",
    "R3": "10k current limit", "R4": "100k pull-down", "R7": "10k", "R8": "4k7", "C7": "100nF", "C8": "10nF",
    "J7": "disc Hall", "R5": "10k Hall pull-up", "C1": "100uF", "C2": "100uF",
    "C3": "10uF", "C4": "100nF", "C5": "100nF", "J1": "battery 2S", "J2": "disc motor",
    "J3": "NEMA 17", "J4": "Hall sensor", "J5": "spare I2C", "JP1": "MS1", "JP2": "MS2",
}


def labeled_svg(path: Path):
    """Preview with the real part name on every footprint, for slides and the README."""
    x0, y0, x1, y1 = BOARD
    s = 6
    W, H = (x1 - x0 + 10) * s, (y1 - y0 + 10) * s
    ox, oy = (x0 - 5), (y0 - 5)
    def X(v): return (v - ox) * s
    def Y(v): return (v - oy) * s
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">',
           f'<rect width="{W}" height="{H}" fill="#f4f1ea"/>',
           f'<rect x="{X(x0)}" y="{Y(y0)}" width="{(x1-x0)*s}" height="{(y1-y0)*s}" fill="#2f6b3a" stroke="#111" stroke-width="2"/>']
    for hx, hy in HOLES:
        out.append(f'<circle cx="{X(hx)}" cy="{Y(hy)}" r="{1.6*s}" fill="#f4f1ea" stroke="#ccc"/>')
    for ref, value, kind, pins, _ in PARTS:
        px, py, _ = PLACE[ref]
        fx0, fy0, fx1, fy1 = FOOTPRINTS[kind]["outline"]
        out.append(f'<rect x="{X(px+fx0)}" y="{Y(py+fy0)}" width="{(fx1-fx0)*s}" height="{(fy1-fy0)*s}" fill="#3a7d47" stroke="#fff" stroke-width="1.2"/>')
        for (qx, qy, _d, size, shape), (num, name, net) in zip(FOOTPRINTS[kind]["pads"], pins):
            col = "#d9b35a" if net else "#999"
            if shape == "rect":
                out.append(f'<rect x="{X(px+qx)-size*s/2}" y="{Y(py+qy)-size*s/2}" width="{size*s}" height="{size*s}" fill="{col}"/>')
            else:
                out.append(f'<circle cx="{X(px+qx)}" cy="{Y(py+qy)}" r="{size*s/2}" fill="{col}"/>')
            out.append(f'<circle cx="{X(px+qx)}" cy="{Y(py+qy)}" r="{0.45*s}" fill="#2f6b3a"/>')
        w_mm, h_mm = fx1 - fx0, fy1 - fy0
        if w_mm >= 20 and h_mm >= 8:      # modules and terminals: name inside
            cx, cy = X(px + (fx0 + fx1) / 2), Y(py + (fy0 + fy1) / 2)
            out.append(f'<text x="{cx}" y="{cy}" font-size="13" font-weight="bold" fill="#fff" text-anchor="middle" dominant-baseline="middle">{ref} · {LABELS.get(ref, value)}</text>')
        else:                              # small parts: reference only, see the table
            ty = {"in": Y(py + (fy0 + fy1) / 2) + 4, "below": Y(py + fy1) + 12}.get(REF_AT.get(ref), Y(py + fy0) - 3)
            tx = X(px + fx0) + (4 if REF_AT.get(ref) == "in" else 0)
            out.append(f'<text x="{tx}" y="{ty}" font-size="11" fill="#fff" font-weight="bold">{ref}</text>')
    out.append(f'<text x="{X(x0+8)}" y="{Y(y1-1.5)}" font-size="11" fill="#fff">AFD controller carrier · Rev E · 100 × 80 mm · see table for small parts</text>')
    out.append('</svg>')
    path.write_text("\n".join(out))


def main():
    nets = collect_nets()
    (HERE / f"{NAME}.kicad_pro").write_text(project())
    (HERE / f"{NAME}.kicad_sch").write_text(schematic(nets))
    (HERE / f"{NAME}.kicad_pcb").write_text(pcb(nets))
    bom_csv(HERE / f"{NAME}_bom.csv")
    preview_svg(nets, HERE / f"{NAME}_placement.svg")
    labeled_svg(HERE / f"{NAME}_labeled.svg")
    print(f"wrote {NAME}.kicad_pro/.kicad_sch/.kicad_pcb, {NAME}_bom.csv, {NAME}_placement.svg, {NAME}_labeled.svg "
          f"({len(PARTS)} parts, {len(nets)} nets)")


if __name__ == "__main__":
    main()
