"""The routed board, checked from the generator's own numbers (no KiCad needed).

hardware/pcb/check_board.py does the measuring; these tests run it on the board as committed and on boards with a
fault planted in each kind of check, so a check that stopped seeing anything would fail here.
KiCad's DRC with the pours filled is the fuller check (hardware/pcb/README.md): it also covers the ground pours.
"""

import importlib.util
import json
from pathlib import Path

PCB_DIR = Path(__file__).resolve().parent.parent / "hardware" / "pcb"


def load(name):
    spec = importlib.util.spec_from_file_location(name, PCB_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load("check_board")
gen = checker.gen


def test_the_board_as_routed_passes_every_check():
    assert checker.check() == []


def test_every_net_but_ground_has_copper():
    segments, _ = gen.tracks()
    routed = {net for net, *_ in segments}
    nets = {net for _, _, _, pins, _ in gen.PARTS for _, _, net in pins if net}
    wired = {n for n in nets if sum(net == n for _, _, _, pins, _ in gen.PARTS for _, _, net in pins) > 1}
    assert wired - routed == {"GND"}, "ground is the pours; every other net with two or more pads has tracks"
    assert routed <= nets


def test_power_is_on_the_front_and_signals_keep_to_the_back():
    hand = gen.hand_routes()
    assert {net for net, *_ in hand} == {"BAT_RAW", "BAT_P", "VBAT", "MOTOR_A", "MOTOR_B", "5V"}
    assert all(layer == "F.Cu" for net, layer, _, _ in hand if net != "5V")
    data = json.loads((PCB_DIR / "routes.json").read_text())
    back = sum(seg[1] == "B.Cu" for seg in data["segments"])
    assert back > len(data["segments"]) / 2
    assert all(seg[1] == "B.Cu" for seg in data["segments"] if seg[0].startswith("ST_")), "the coils cross the motor pair"


def test_the_routes_are_written_into_the_board_file():
    text = (PCB_DIR / "afd_controller.kicad_pcb").read_text()
    segments, vias = gen.tracks()
    assert text.count("(segment ") == len(segments) and text.count("(via ") == len(vias)
    assert text.count('(zone (net 1) (net_name "GND")') == 2, "a ground pour on each side"


def test_a_cut_track_is_caught():
    segments, vias = gen.tracks()
    k = next(i for i, s in enumerate(segments) if s[0] == "STEP")
    found = checker.check(segments[:k] + segments[k + 1 :], vias)
    assert any(f.startswith("open: STEP") for f in found)


def test_a_track_moved_onto_another_net_is_caught():
    segments, vias = gen.tracks()
    k = next(i for i, s in enumerate(segments) if s[0] == "MOTOR_B" and s[3][0] == s[4][0])  # a vertical run
    net, layer, width, a, b = segments[k]
    moved = segments[:k] + [(net, layer, width, (a[0] - 1.2, a[1]), (b[0] - 1.2, b[1]))] + segments[k + 1 :]
    found = checker.check(moved, vias)
    assert any(f.startswith("clearance: MOTOR_A and MOTOR_B") or f.startswith("clearance: MOTOR_B") for f in found)


def test_a_thin_battery_track_is_caught():
    segments, vias = gen.tracks()
    thin = [(n, layer, 0.5 if n == "VBAT" else w, a, b) for n, layer, w, a, b in segments]
    assert any(f.startswith("width: VBAT") for f in checker.check(thin, vias))
    assert checker.amps(1.5) >= 3.0 > checker.amps(1.0) >= 1.5


def test_a_track_off_the_45_degree_grid_is_caught():
    segments, vias = gen.tracks()
    net, layer, width, a, b = segments[0]
    bent = [(net, layer, width, a, (b[0] + 0.7, b[1] + 0.2))] + segments[1:]
    assert any(f.startswith("angle:") for f in checker.check(bent, vias))


def test_a_part_moved_without_rerouting_is_caught():
    was = gen.PLACE["J4"]
    gen.PLACE["J4"] = (was[0] + 2.54, was[1], was[2])
    try:
        found = checker.check()
    finally:
        gen.PLACE["J4"] = was
    assert any(f.startswith("open:") or f.startswith("clearance:") for f in found)
