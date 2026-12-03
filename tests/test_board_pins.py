"""The carrier board and the firmware must agree on every pin.

Rev A of the board had two scale sockets and no servo header while the firmware had moved to one scale and a
servo. Rev C adds the disc's driver, its current sense and the Hall switch that reads the disc's speed. Rev D gives
the driver's socket Pololu's pin order and takes the fuse off the board. Rev E is routed (test_board_routes.py).
These tests read the board generator, the generated KiCad board and config.h, and fail if they drift apart.
"""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PCB_DIR = ROOT / "hardware" / "pcb"
CONFIG = ROOT / "software" / "firmware" / "afd_firmware" / "config.h"

FIRMWARE_TO_NET = {  # the firmware's name for a pin, and the board net that must reach that GPIO
    "PIN_MOTOR_PWM": "MOTOR_PWM",
    "PIN_MOTOR_DIR": "MOTOR_DIR",
    "PIN_MOTOR_SLEEP": "MOTOR_SLEEP",
    "PIN_MOTOR_CS": "MOTOR_CS",
    "PIN_DISC_TACH": "DISC_TACH",
    "PIN_STEPPER_STEP": "STEP",
    "PIN_STEPPER_DIR": "DIR",
    "PIN_STEPPER_EN": "STEP_EN",
    "PIN_HOME_SENSOR": "HALL",
    "PIN_HX711_DOUT": "HX_DT",
    "PIN_HX711_SCK": "HX_SCK",
    "PIN_SERVO": "SERVO_PWM",
    "PIN_BATTERY_ADC": "VBAT_SENSE",
}


PAD = re.compile(
    r'\(pad "(\w+)" thru_hole \w+ \(at [^)]*\) \(size [^)]*\) \(drill [^)]*\) \(layers [^)]*\)'
    r'(?: \(net \d+ "([^"]+)"\))?'
)


def generator():
    spec = importlib.util.spec_from_file_location("gen_kicad", PCB_DIR / "gen_kicad.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def firmware_pins():
    return {name: int(gpio) for name, gpio in re.findall(r"#define\s+(PIN_\w+)\s+(\d+)", CONFIG.read_text())}


OTHER_NAMES = {"RX2": 16, "TX2": 17, "RX0": 3, "TX0": 1, "VP": 36, "VN": 39}  # DevKit pins not printed as D<n>


def board_gpio_nets(gen):
    """GPIO number -> net, from the ESP32 socket's pins (named D18, D32, RX2, ...)."""
    out = {}
    for _, name, net in gen.ESP32_PINS:
        gpio = int(name[1:]) if re.fullmatch(r"D\d+", name) else OTHER_NAMES.get(name)
        if net and gpio is not None:
            out[gpio] = net
    return out


def test_every_firmware_pin_reaches_its_net_on_the_board():
    gen, pins = generator(), firmware_pins()
    assert set(pins) == set(FIRMWARE_TO_NET), "config.h has a pin this test does not know, or has lost one"
    on_board = board_gpio_nets(gen)
    for name, net in FIRMWARE_TO_NET.items():
        assert on_board.get(pins[name]) == net, (
            f"{name} is GPIO {pins[name]}, but the board puts {on_board.get(pins[name])} there"
        )


def test_the_board_drives_no_gpio_the_firmware_does_not_use():
    gen, pins = generator(), firmware_pins()
    i2c = {21: "SDA", 22: "SCL"}  # the clock, through the Wire library's default pins
    extra = {g: n for g, n in board_gpio_nets(gen).items() if g not in pins.values() and i2c.get(g) != n}
    assert not extra, f"the board wires GPIOs the firmware never touches: {extra}"


def test_one_scale_and_a_servo_header():
    gen = generator()
    parts = {ref: (value, pins) for ref, value, _, pins, _ in gen.PARTS}
    scales = [ref for ref, (value, _) in parts.items() if "HX711" in value]
    assert scales == ["U5"], f"the rod layout has one scale, on the weigh tray; the board has {scales}"
    assert [net for _, _, net in parts["J6"][1]] == ["GND", "5V", "SERVO_SIG"], "servo plug order: brown, red, orange"
    assert [net for _, _, net in parts["R6"][1]] == ["SERVO_PWM", "SERVO_SIG"]
    assert [net for _, _, net in parts["C6"][1]] == ["5V", "GND"]


def test_the_disc_driver_limits_current_and_reports_it():
    """One H-bridge with a current limit for the disc motor; no bare MOSFET stage. The limit and the sense scale
    are what the firmware's MOTOR_AMPS_PER_VOLT and the model's 1.5 A assume."""
    gen = generator()
    parts = {ref: (value, pins) for ref, value, _, pins, _ in gen.PARTS}
    assert "Q1" not in parts and "D1" not in parts, "the MOSFET stage is back"
    driver = {name: net for _, name, net in parts["U8"][1]}
    assert driver["EN"] == "MOTOR_PWM" and driver["PH"] == "MOTOR_DIR" and driver["SLEEP"] == "MOTOR_SLEEP"
    assert driver["PMODE"] == "GND", "PMODE low selects phase/enable: duty maps straight to motor voltage"
    assert {driver["OUT1"], driver["OUT2"]} == {net for _, _, net in parts["J2"][1]} == {"MOTOR_A", "MOTOR_B"}
    # a resistor has no polarity: which pad takes which net is the layout's choice
    assert parts["R3"][0] == "10k" and {net for _, _, net in parts["R3"][1]} == {driver["VREF"], "GND"}
    assert {net for _, _, net in parts["R7"][1]} == {driver["CS"], "MOTOR_CS"}
    assert [net for _, _, net in parts["J7"][1]] == ["3V3", "GND", "DISC_TACH"]
    assert [net for _, _, net in parts["R8"][1]] == ["3V3", "DISC_TACH"], "the Hall switch is open-collector"


def test_the_driver_socket_follows_pololus_pin_order():
    """Pololu's labelled top view of the DRV8874 carrier (item 4035), power end up: the left column reads VM, GND,
    EN/IN1, PH/IN2, PMODE, SLEEP, VREF and the right column VIN, GND, OUT1, OUT2, IMODE, FAULT, CS. The footprint is
    that view turned a quarter turn (power end to the left), so the right column is its top row. A wrong order here
    puts battery volts on a logic pin."""
    gen = generator()
    names = [name for _, name, _ in gen.DRV8874_PINS]
    assert names[:7] == ["VIN", "GND", "OUT1", "OUT2", "IMODE", "FAULT", "CS"], "top row: Pololu's right-hand column"
    assert names[7:] == ["VM", "GND2", "EN", "PH", "PMODE", "SLEEP", "VREF"], "bottom row: Pololu's left-hand column"
    pads = gen.FOOTPRINTS["drv8874"]["pads"]
    assert len(pads) == 14 and {round(y, 2) for _, y, *_ in pads} == {0.0, 12.7}, "two rows of seven, 0.5 in apart"
    assert [round(x, 2) for x, y, *_ in pads if y == 0] == [round(2.54 * k, 2) for k in range(7)], "0.1 in pitch"
    nets = {name: net for _, name, net in gen.DRV8874_PINS}
    assert nets["VIN"] == "VBAT" and nets["VM"] is None, "feed VIN; VM is the carrier's own reverse-protected output"
    assert nets["GND"] == nets["GND2"] == "GND" and nets["FAULT"] is None and nets["IMODE"] is None


def test_the_fuse_is_in_the_battery_lead_and_the_regulator_is_the_pololu_one():
    gen = generator()
    parts = {ref: (value, pins) for ref, value, _, pins, _ in gen.PARTS}
    assert "F1" not in parts, "the fuse is an inline holder at the battery, which also protects the switch and the port"
    nets = {net for _, (_, pins) in parts.items() for _, _, net in pins}
    assert "BAT_F" not in nets
    assert [net for _, _, net in parts["J1"][1]] == ["BAT_RAW", "GND"] and parts["Q2"][1][1][2] == "BAT_RAW"
    assert "D24V22F5" in parts["U4"][0]
    assert {name: net for _, name, net in parts["U4"][1]} == {"PG": None, "EN": None, "VIN": "VBAT", "GND": "GND", "VOUT": "5V"}


def test_the_generated_board_matches_its_generator():
    """The committed .kicad_pcb must be the generator's output: every pad of every part on its net."""
    gen = generator()
    text = (PCB_DIR / "afd_controller.kicad_pcb").read_text()
    blocks = re.split(r'\n  \(footprint "AFD:', text)[1:]
    seen = {}
    for block in blocks:
        ref = re.search(r'\(property "Reference" "([^"]+)"', block).group(1)
        pads = PAD.findall(block)
        if pads:
            seen[ref] = {num: net or None for num, net in pads}
    want = {ref: {num: net for num, _, net in pins} for ref, _, _, pins, _ in gen.PARTS}
    assert seen == want
    assert '(rev "E")' in text and "HX2_" not in text and "Q1_GATE" not in text and "BAT_F" not in text
