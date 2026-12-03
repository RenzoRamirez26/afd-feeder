"""AFD feeder, fit test: two small prints that show whether resin holds the 0.3 mm gaps (rod layout, 2026-12-02).

Print these before the 180 mm parts. Every piece is a slice of the real part from rod_feeder.py, cut with a wedge,
so a change to the model changes the test piece too. Nothing here is redrawn by hand.

  WHEEL STACK    a 24 deg slice round the inlet slot at 270 deg: the housing (hub, floor, wall and ledge), the wheel
                 floor, the feed wheel with one pocket, and the top plate with the slot and its rim. The housing
                 and the top plate keep a wider arc of the wall, so the plate is held by its two real M3 screws
                 (at 250 and 295 deg), as on the feeder.
                 Gaps to try: wheel to the rim over it, and the wheel's lands to its floor. The wheel rides on its
                 two thrust rings. A slice of the wheel floor would hang from the ledge by one end, so the housing
                 slice has a post under its inner end, for the test only.
  SHUTTER STACK  a 103 deg slice of the weigh tray with one funnel and the two hangers beside it, and the same slice
                 of the shutter ring. Gap to try: the funnel's mouth to the shutter.
                 A quarter ring on two hangers would tip, so the tray slice has two extra feet, for the test only.

Not in the test: the gap between the shutter and the collars. It depends on the height of the load cell, a bought
part; set it with a shim under the cell on the real feeder. A slice also cannot show whether a whole 180 mm wheel
stays flat: that needs the first full print.

    cad run cad/layout/fit_test.py        # builds both, runs the checks, writes the STL files to cad/exports/fit_test
"""

import json
import math
import sys
from pathlib import Path

import build123d as bd

from cad import model

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rod_feeder as rf  # noqa: E402

OUT = HERE.parent / "exports" / "fit_test"
Z = rf.MET_Z
STACK_DEG = (258.0, 282.0)  # round the inlet slot at 270 deg
ARC_DEG, ARC_R = (247.0, 298.0), 104.0  # the housing and top plate also keep the wall out here, with two screw ears
POST_R = 32.0  # the test-only post under the wheel floor's inner end reaches this far out
TRAY_DEG = (95.5, 198.5)  # the funnel at 135 deg and the hangers at 102 and 192 deg
TEST_FEET = (115.0, 160.0)  # two extra feet under the shutter's inner edge, at these angles
FOOT_R = (26.5, 29.4, 36.0)  # each: post from and to (radius), and how far out its foot reaches
STACK_TURN, TRAY_TURN = 90.0, -147.0  # for the pictures both slices are turned to point along +X ...
SHIFT = (0.0, -150.0, 0.0)  # ... and the shutter stack stands beside the wheel stack


def sector(deg, z0, z1):
    a0, a1 = deg
    return rf.turned(rf.wedge(a1 - a0, z1 - z0, z0), (a0 + a1) / 2)


def slice_of(shape, deg, z0, z1, label, group="Metering"):
    return rf.part(shape & sector(deg, z0, z1), label, group)


def tee(z0, z1):
    """The narrow slice plus the wider arc of the wall: a T seen from above."""
    return sector(STACK_DEG, z0, z1) + (sector(ARC_DEG, z0, z1) & rf.tube(ARC_R, 200, z1 - z0, z0))


def pieces(plant=None):
    """The six printed pieces, in the feeder's own axes, and the two solids the hidden gaps are measured on."""
    kit = rf.Kit()
    rf.rod_parts(kit)  # the cross pins' holes pass through the hub
    fixed, weighed, m = rf.metering_parts(kit)
    by = {p.label: p for p in kit.cut(fixed + weighed)}
    top_z = Z + rf.MET_H

    post = rf.tube(rf.HUB_R - 1, POST_R, 47, Z + 5) & sector(STACK_DEG, Z, top_z)  # from the housing floor to the wheel floor
    stack = [
        rf.part((by["metering_body"] & tee(Z, top_z)) + post, "fit_housing", "Metering"),
        slice_of(by["wheel_floor"], STACK_DEG, Z, top_z, "fit_wheel_floor"),
        slice_of(by["feed_wheel"], STACK_DEG, Z, top_z, "fit_wheel", "Spreader"),
        rf.part(by["metering_top"] & tee(Z, top_z), "fit_top_plate", "Hopper"),  # the plate only: no bay stands here
    ]
    screws = [k for k in kit.items if k.label in ("screw_top_250", "screw_top_295")]
    lands = m["lands"] & sector(STACK_DEG, Z, top_z)

    r0, r1, reach = FOOT_R  # the posts stand inside the shutter's bore and join the funnel's wall or the deck above
    feet = rf.tube(r0, reach, 2, Z + 8) + rf.tube(r0, r1, m["deck_z"] + 2 - (Z + 8), Z + 8)
    feet = feet & rf.at_angles(lambda: rf.wedge(8, 60, Z), TEST_FEET)
    feet -= rf.turned(rf.funnel(m["funnel_z"]).translate((rf.PORT_R, 0, 0)), 135)
    tray = (by["weigh_tray"] & sector(TRAY_DEG, Z, top_z)) + feet
    tray -= rf.turned(rf.cyl(rf.FUNNEL_TOP_D / 2 + 3, 60, Z, rf.PORT_R), 225)  # a corner of the next funnel
    shutter = by["shutter"] & sector(TRAY_DEG, Z, top_z)
    if plant == "rub":  # a shutter printed 0.3 mm too thick
        shutter = shutter + (by["shutter"] & sector(TRAY_DEG, Z, top_z)).translate((0, 0, 0.3))
    hang = [rf.part(tray, "fit_tray", "Metering"), rf.part(shutter, "fit_shutter", "Spreader")]
    funnels = m["funnels"] & sector(TRAY_DEG, Z, top_z)
    return stack, hang, dict(lands=lands, funnels=funnels, post=post, screws=screws)


def check(stack, hang, hidden):
    """Stops the build unless each test piece shows the gap it is printed to show, and stands the way it will be used."""
    by = {p.label: p for p in stack + hang}
    want = rf.GAPS
    got = {
        "wheel to the top plate": by["fit_wheel"].distance(by["fit_top_plate"]),
        "wheel to its floor": hidden["lands"].distance(by["fit_wheel_floor"]),
        "funnel mouths to the shutter": hidden["funnels"].distance(by["fit_shutter"]),
    }
    off = {k: f"{g:.2f} mm, not {want[k]}" for k, g in got.items() if abs(g - want[k]) > 0.05}
    assert not off, f"a test piece does not show the gap it is for: {off}"

    rests = {  # each pair must touch: this is what sets the gaps
        "wheel on its floor (thrust rings)": ("fit_wheel", "fit_wheel_floor"),
        "wheel floor on the housing ledge": ("fit_wheel_floor", "fit_housing"),
        "top plate on the housing wall": ("fit_top_plate", "fit_housing"),
        "shutter on the tray's feet": ("fit_shutter", "fit_tray"),
    }
    loose = {k: f"{by[x].distance(by[y]):.2f} mm apart" for k, (x, y) in rests.items() if by[x].distance(by[y]) > 0.01}
    assert not loose, f"pieces that should rest on each other do not: {loose}"
    assert hidden["post"].distance(by["fit_wheel_floor"]) < 0.01, "the test post does not reach the wheel floor"
    assert len(hidden["screws"]) == 2, "the top plate slice has lost a screw"
    for k in hidden["screws"]:  # each screw passes through the plate slice into an ear of the housing slice
        assert all(k.distance(by[n]) < 0.2 for n in ("fit_top_plate", "fit_housing")), f"{k.label} misses the slices"

    parts = stack + hang
    clashes = []
    for i, p in enumerate(parts):
        for q in parts[i + 1 :]:
            both = p & q
            v = both.volume if both is not None else 0.0
            if v > 1e-2:
                clashes.append(f"{p.label} x {q.label}: {v:.1f} mm3")
    assert not clashes, "test pieces share volume: " + "; ".join(clashes)

    # the quarter ring must sit flat: its centre of mass inside the four feet (two hangers, two test feet)
    com = by["fit_shutter"].center(bd.CenterOf.MASS)
    inner = (max(FOOT_R[0], 30.0) + FOOT_R[2]) / 2
    hook = rf.SHUTTER_R - 1.0  # where the hangers' hooks carry the shutter
    feet = [rf.pol(hook, 102), rf.pol(hook, 192), rf.pol(inner, TEST_FEET[1]), rf.pol(inner, TEST_FEET[0])]
    side = lambda p, q: (q[0] - p[0]) * (com.Y - p[1]) - (q[1] - p[1]) * (com.X - p[0])  # noqa: E731
    turns = [side(feet[k], feet[(k + 1) % 4]) for k in range(4)]
    assert all(t > 0 for t in turns) or all(t < 0 for t in turns), "the shutter slice would tip off its feet"
    margin = min(abs(t) / math.dist(feet[k], feet[(k + 1) % 4]) for k, t in enumerate(turns))

    for p in parts:
        assert "does not fit" not in rf.print_fit(p), f"{p.label} does not fit the printer"
        assert len(p.solids()) == 1, f"{p.label} is {len(p.solids())} separate pieces"
    return got, margin


def report(stack, hang, got, margin):
    parts = stack + hang
    print(f"FIT TEST: {len(parts)} pieces, {sum(p.volume for p in parts) / 1000:.0f} cm3 of resin in all, no clashes")
    for p in parts:
        b = p.bounding_box()
        size = " x ".join(f"{d:.0f}" for d in sorted((b.max.X - b.min.X, b.max.Y - b.min.Y, b.max.Z - b.min.Z), reverse=True))
        print(f"  PRINT {p.label}: {size} mm, {p.volume / 1000:.0f} cm3")
    print("  gaps the pieces show, mm: " + "; ".join(f"{k} {g:.2f}" for k, g in got.items()))
    print(f"  the shutter slice sits on four feet; its centre of mass is {margin:.0f} mm inside them")
    rows = []
    for p in parts:
        b = p.bounding_box()
        size = sorted((b.max.X - b.min.X, b.max.Y - b.min.Y, b.max.Z - b.min.Z), reverse=True)
        rows.append(dict(label=p.label, size=[round(d) for d in size], cm3=round(p.volume / 1000)))
    note = dict(pieces=rows, gaps={k: round(g, 2) for k, g in got.items()}, limit=round(0.7 * rf.PELLET_MIN, 2))
    (HERE.parent / "previews" / "_fit_test.json").write_text(json.dumps(note))  # read by rod_feeder_sheet.py


def liner(plant=None):
    """The optional mouth liner (not part of the fit test): one cup, standing in the funnel at 135 deg."""
    cup, inside = rf.mouth_liner(Z + 14, grow=0.4 if plant == "fat" else 0.0)
    place = lambda shape: rf.turned(shape.translate((rf.PORT_R, 0, 0)), 135)  # noqa: E731
    return rf.part(place(cup), f"mouth_liner_{rf.LINER_D:.0f}", "Metering"), place(inside)


def check_liner(cup, inside):
    """Stops the build unless the liner drops into a funnel, leaves room for a round, and keeps the funnel's slope."""
    kit = rf.Kit()
    rf.rod_parts(kit)
    fixed, weighed, m = rf.metering_parts(kit)
    by = {p.label: p for p in kit.cut(fixed + weighed)}
    assert abs(m["funnel_z"] - (Z + 14)) < 1e-6, "the liner is drawn at the wrong height"
    both = cup & by["weigh_tray"]
    assert (both.volume if both is not None else 0.0) < 1e-2, "the liner does not drop into the funnel"
    assert cup.distance(by["weigh_tray"]) < 0.01, "the liner does not seat on the funnel's cone"
    assert cup.distance(by["shutter"]) >= rf.GAPS["funnel mouths to the shutter"] - 0.01, "the liner rubs the shutter"
    grams = 4 * inside.volume / 1000 * rf.BULK_DENSITY
    need = rf.PORTION_G + 13.0  # a round plus one 45 deg turn of the wheel (12.4 g, from the feeder's build)
    assert grams >= need, f"with liners the tray holds {grams:.0f} g, less than a round plus one turn ({need:.0f} g)"
    assert len(cup.solids()) == 1 and "does not fit" not in rf.print_fit(cup), "the liner is not one printable piece"
    return grams


def prove_check_fails():
    try:
        check(*pieces(plant="rub"))
    except AssertionError as err:
        print(f"  planted fault 'rub' caught: {str(err)[:120]}")
    else:
        raise SystemExit("planted fault 'rub' was NOT caught: the check is blind")
    try:
        check_liner(*liner(plant="fat"))
    except AssertionError as err:
        print(f"  planted fault 'fat' caught: {str(err)[:120]}")
    else:
        raise SystemExit("planted fault 'fat' was NOT caught: the liner check is blind")


def group(parts, label, turn, move=(0.0, 0.0, 0.0), spread=0.0):
    kids = []
    for k, p in enumerate(parts):
        s = rf.turned(p, turn).translate((move[0], move[1], move[2] + spread * k))
        s.label, s.color = p.label, p.color
        kids.append(s)
    out = bd.Compound(children=kids)
    out.label = label
    return out


@model
def fit_test():
    stack, hang, hidden = pieces()
    got, margin = check(stack, hang, hidden)
    report(stack, hang, got, margin)
    cup, inside = liner()
    grams = check_liner(cup, inside)
    print(f"  OPTION {cup.label}: {cup.volume / 1000:.0f} cm3 each, four needed; with them the tray holds {grams:.0f} g")
    prove_check_fails()
    stack = stack + hidden["screws"]
    both = bd.Compound(children=[group(stack, "wheel_stack", STACK_TURN), group(hang, "shutter_stack", TRAY_TURN, SHIFT)])
    both.label = "fit_test"
    return both


@model
def fit_test_apart():
    """The same pieces lifted apart, for the picture."""
    stack, hang, hidden = pieces()
    lifted = group(stack, "wheel_stack", STACK_TURN, spread=24.0)
    screws = group(hidden["screws"], "screws", STACK_TURN, (0, 0, 24.0 * 4))
    both = bd.Compound(children=[lifted, screws, group(hang, "shutter_stack", TRAY_TURN, SHIFT, spread=-26.0)])
    both.label = "fit_test_apart"
    return both


def one_piece(name):
    def body():
        stack, hang, _ = pieces()
        return next(p for p in stack + hang if p.label == name)

    body.__name__ = body.__qualname__ = name
    return model(body)


PIECES = ("fit_housing", "fit_wheel_floor", "fit_wheel", "fit_top_plate", "fit_tray", "fit_shutter")
for _name in PIECES:  # one model each, so each can be exported as its own STL
    globals()[_name] = one_piece(_name)


@model
def mouth_liner():
    """The optional liner on its own, mouth down at the origin, as it prints."""
    return rf.part(rf.mouth_liner(0.0)[0], f"mouth_liner_{rf.LINER_D:.0f}", "Metering")

if __name__ == "__main__":
    fit_test()
    fit_test_apart()
    OUT.mkdir(parents=True, exist_ok=True)
    for name in PIECES:
        globals()[name]().export(str(OUT / f"{name}.stl"), tolerance=0.02)
    mouth_liner().export(str(OUT / f"mouth_liner_{rf.LINER_D:.0f}.stl"), tolerance=0.02)
