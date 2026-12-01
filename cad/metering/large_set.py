"""AFD metering section, large rotor set (3/16" to 9/32" AquaMax pellets).

Three printed parts plus a flap clamp:
  rotor        6 through-pockets of ~125 g each, rides on the housing floor, driven by its 8 mm D bore
  housing      floor (outlet port, UHMW tape recess, motor mount) and the wall around the rotor
  top_plate    lid with the inlet port; the hopper bolts on later
  flap_clamp   holds a 1.5 mm TPU/rubber anti-pinch strip at the inlet's exit edge

Units mm, +Z up, as printed (each part stands on its largest flat face).
Rotation is +CCW seen from above. Inlet port centred at 0 deg, outlet port at 180 deg.
At home a pocket sits centred under the inlet and one over the outlet; spokes are at 30 + 60k deg
and each spoke carries a magnet, so the Hall sensor at 30 deg sees one magnet per index.

Assumed (measure and edit the numbers below):
  gearbox face: 22 mm pilot boss, 4x M3 on a 28 mm circle (STEPPERONLINE PG5 typical; not on the
  product page). Shaft 8 mm D, 20 mm long, flat 0.5 mm deep.

Check: cad model dfm "$ID" --process printing --technology sla --build-volume 335x200x300
"""
import math

import build123d as bd
from cad import model

# ---- feed and pockets -------------------------------------------------------------------------
POCKETS = 6
STEP_GRAMS = 125.0          # feed per index
BULK_DENSITY = 0.45         # g/cm3, floating extruded pellets
FILL = 0.90                 # pockets fill to about 90 % of their volume

# ---- rotor ------------------------------------------------------------------------------------
ROTOR_OD = model.param("rotor_od", 190.0, min=150, max=196, unit="mm")
ROTOR_H = model.param("rotor_h", 90.0, min=60, max=110, unit="mm")
POCKET_R_IN = 40.0          # pockets run from here ...
OUTER_WALL = 2.4            # ... to the outer wall
INNER_WALL = 2.4
SPOKE = 4.0                 # spoke (pocket divider) width
SPOKE_PAD = 9.0             # spokes widen to this at the rim to hold the magnets
HUB_D = 24.0
HUB_BORE_H = 22.0           # D-bore depth: shaft engagement plus margin
SHAFT_D = 8.0
SHAFT_FLAT = 0.5            # D-flat depth
BORE_CLEAR = 0.10           # radial clearance on the D bore (resin)
TOP_CAP = 3.0               # closes the hub region so fines cannot collect in it
RIB = 2.4
MAGNET_D = 6.15             # 6 x 3 mm N52 magnet, glued
MAGNET_DEPTH = 3.1

# ---- housing ----------------------------------------------------------------------------------
FLOOR = 6.0
RADIAL_GAP = 0.5            # rotor OD to housing wall
WALL = 2.4
TOP_GAP = 0.4               # rotor top to lid
TAPE_DEPTH = 0.30           # 3M 5423 UHMW film is about 0.28 mm
PORT_R_IN = 48.0            # ports start where the wedge pockets are wider than 6 x pellet
PORT_DEG = 48.0             # port angular width (a pocket spans 60 deg minus a spoke)
GEARBOX_PILOT_D = 22.2
GEARBOX_PILOT_DEPTH = 2.5
GEARBOX_SCREW_PCD = 28.0
M3_CLEAR = 3.4
M3_HEAD_D = 6.2
INSERT_HOLE = 4.2           # glued M3 x 5 x 4 insert
INSERT_DEPTH = 6.0
LUG_ANGLES = (40.0, 140.0, 220.0, 320.0)
LUG_R = 104.0
HALL_DEG = 30.0             # Hall sensor at a spoke angle
HALL_WINDOW = 1.0           # resin left between sensor face and rotor

# ---- lid --------------------------------------------------------------------------------------
LID = 5.0

RESIN = "#d8dde3"


def pocket_volume_cm3():
    r_o = ROTOR_OD / 2 - OUTER_WALL
    r_i = POCKET_R_IN
    area = math.pi * (r_o ** 2 - r_i ** 2) / POCKETS - SPOKE * (r_o - r_i)
    return area * ROTOR_H / 1000.0


def sector(r_in, r_out, deg, height, centre_deg=0.0):
    """Annular sector port, centred on centre_deg, as a solid from z=0 up."""
    a0 = math.radians(centre_deg - deg / 2)
    a1 = math.radians(centre_deg + deg / 2)
    am = math.radians(centre_deg)
    p = lambda r, a: (r * math.cos(a), r * math.sin(a))
    with bd.BuildSketch() as sk:
        with bd.BuildLine():
            bd.Line(p(r_in, a0), p(r_out, a0))
            bd.ThreePointArc(p(r_out, a0), p(r_out, am), p(r_out, a1))
            bd.Line(p(r_out, a1), p(r_in, a1))
            bd.ThreePointArc(p(r_in, a1), p(r_in, am), p(r_in, a0))
        bd.make_face()
    return bd.extrude(sk.sketch, height)


def d_bore(height):
    r = SHAFT_D / 2 + BORE_CLEAR
    circle = bd.Cylinder(r, height, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    cut = bd.Box(2 * r, 2 * r, height, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN))
    cut = cut.translate((r - SHAFT_FLAT, 0, 0))
    return circle - cut


@model
def rotor():
    r_o = ROTOR_OD / 2
    ring = bd.Cylinder(r_o, ROTOR_H, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    ring -= bd.Cylinder(POCKET_R_IN - INNER_WALL, ROTOR_H,
                        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    # pockets: the annulus minus spokes
    pockets = bd.Cylinder(r_o - OUTER_WALL, ROTOR_H, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    pockets -= bd.Cylinder(POCKET_R_IN, ROTOR_H, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for k in range(POCKETS):
        ang = 30 + 60 * k
        spoke = bd.Box(r_o - POCKET_R_IN + 2, SPOKE, ROTOR_H,
                       align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((POCKET_R_IN - 1, 0, 0))
        pad = bd.Box(14, SPOKE_PAD, ROTOR_H,
                     align=(bd.Align.MAX, bd.Align.CENTER, bd.Align.MIN)).translate((r_o - OUTER_WALL + 1, 0, 0))
        pockets -= (spoke + pad).rotate(bd.Axis.Z, ang)
    body = ring - pockets

    # hub: boss with the D bore, ribs out to the inner wall, closed on top
    # boss and ribs run the full height: stiffer, and nothing overhangs when printed cap-down
    hub = bd.Cylinder(HUB_D / 2, ROTOR_H, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for k in range(POCKETS):
        rib = bd.Box(POCKET_R_IN - INNER_WALL - HUB_D / 2 + 2, RIB, ROTOR_H,
                     align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((HUB_D / 2 - 1, 0, 0))
        hub += rib.rotate(bd.Axis.Z, 30 + 60 * k)
    cap = bd.Cylinder(POCKET_R_IN - INNER_WALL + 0.5, TOP_CAP,
                      align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX)).translate((0, 0, ROTOR_H))
    body = body + hub + cap
    body -= d_bore(HUB_BORE_H)
    # small lifting hole through the cap (also drains resin)
    body -= bd.Cylinder(3.0, ROTOR_H, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))

    # magnets: one per spoke, radial, at mid height
    for k in range(POCKETS):
        hole = bd.Cylinder(MAGNET_D / 2, MAGNET_DEPTH, rotation=(0, 90, 0),
                           align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX))
        hole = hole.translate((r_o, 0, ROTOR_H / 2))
        body -= hole.rotate(bd.Axis.Z, 30 + 60 * k)

    vol = pocket_volume_cm3()
    grams = vol * BULK_DENSITY * FILL
    assert grams >= STEP_GRAMS * 0.95, f"pocket holds {grams:.0f} g, want {STEP_GRAMS} g"
    # as printed: cap down on the build plate, so the cap is not a 69 mm bridge
    body = body.rotate(bd.Axis.X, 180).translate((0, 0, ROTOR_H))
    body.label = "rotor"
    body.color = RESIN
    return body


def housing_body():
    r_in = ROTOR_OD / 2 + RADIAL_GAP
    r_out = r_in + WALL
    h = FLOOR + ROTOR_H + TOP_GAP
    cup = bd.Cylinder(r_out, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    cup -= bd.Cylinder(r_in, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((0, 0, FLOOR))

    # lugs for the lid screws (glued inserts from the top)
    for a in LUG_ANGLES:
        lug = bd.Cylinder(5.5, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((LUG_R, 0, 0))
        web = bd.Box(LUG_R - r_in + 1, 8, h, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r_in - 1, 0, 0))
        cup += (lug + web).rotate(bd.Axis.Z, a)
    # Hall sensor block on the outside of the wall
    block = bd.Box(9, 12, FLOOR + ROTOR_H / 2 + 8, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate(
        (r_out - 1, 0, 0))   # runs down to the floor: no overhang, and stiffer
    cup += block.rotate(bd.Axis.Z, HALL_DEG)

    # re-open the rotor bore through the lug webs
    cup -= bd.Cylinder(r_in, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((0, 0, FLOOR))
    for a in LUG_ANGLES:
        ins = bd.Cylinder(INSERT_HOLE / 2, INSERT_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX))
        cup -= ins.translate((LUG_R, 0, h)).rotate(bd.Axis.Z, a)

    # Hall pocket: TO-92 (4.6 x 3.6 body) pushed in from outside to HALL_WINDOW from the rotor,
    # with a channel for its three leads going down
    hall = bd.Box(r_out + 9 - (r_in + HALL_WINDOW), 4.8, 4.0,
                  align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER)).translate((r_in + HALL_WINDOW, 0, FLOOR + ROTOR_H / 2))
    leads = bd.Box(2.0, 4.0, 8.0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MAX)).translate(
        (r_in + HALL_WINDOW + 2.0, 0, FLOOR + ROTOR_H / 2))
    cup -= (hall + leads).rotate(bd.Axis.Z, HALL_DEG)

    # floor: outlet port, tape recess, motor mount
    cup -= sector(PORT_R_IN, r_in - 3.0, PORT_DEG, FLOOR, centre_deg=180.0)
    recess = bd.Cylinder(r_in - 1.0, TAPE_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX))
    recess -= bd.Cylinder(POCKET_R_IN - INNER_WALL, TAPE_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX))
    cup -= recess.translate((0, 0, FLOOR))
    cup -= bd.Cylinder(6.0, FLOOR, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))  # shaft clearance
    cup -= bd.Cylinder(GEARBOX_PILOT_D / 2, GEARBOX_PILOT_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for k in range(4):
        a = 45 + 90 * k
        x, y = GEARBOX_SCREW_PCD / 2 * math.cos(math.radians(a)), GEARBOX_SCREW_PCD / 2 * math.sin(math.radians(a))
        cup -= bd.Cylinder(M3_CLEAR / 2, FLOOR, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((x, y, 0))
        cup -= bd.Cylinder(M3_HEAD_D / 2, 3.5, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX)).translate((x, y, FLOOR))
    return cup


@model
def housing():
    body = housing_body()
    body.label = "housing"
    body.color = RESIN
    return body


@model
def top_plate():
    r_out = ROTOR_OD / 2 + RADIAL_GAP + WALL
    plate = bd.Cylinder(r_out, LID, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for a in LUG_ANGLES:
        lug = bd.Cylinder(5.5, LID, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((LUG_R, 0, 0))
        web = bd.Box(LUG_R - r_out + 2, 8, LID, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r_out - 1, 0, 0))
        plate += (lug + web).rotate(bd.Axis.Z, a)
        plate -= bd.Cylinder(M3_CLEAR / 2, LID, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate(
            (LUG_R, 0, 0)).rotate(bd.Axis.Z, a)
    plate -= sector(PORT_R_IN, ROTOR_OD / 2 - OUTER_WALL - 1.0, PORT_DEG, LID, centre_deg=0.0)
    # flap clamp: two insert holes beyond the inlet's exit (CCW) edge
    exit_deg = PORT_DEG / 2 + 7.0
    for r in (58.0, 82.0):
        a = math.radians(exit_deg)
        x, y = r * math.cos(a), r * math.sin(a)
        plate += bd.Cylinder(4.5, LID + 3.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((x, y, 0))
        plate -= bd.Cylinder(INSERT_HOLE / 2, INSERT_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX)).translate(
            (x, y, LID + 3.0))
    plate.label = "top_plate"
    plate.color = RESIN
    return plate


@model
def flap_clamp():
    """Bar that clamps the anti-pinch strip to the lid along the inlet's exit edge."""
    length, width, thick = 40.0, 10.0, 4.0
    bar = bd.Box(length, width, thick, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for x in (-12.0, 12.0):
        bar -= bd.Cylinder(M3_CLEAR / 2, thick, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((x, 0, 0))
    bar.label = "flap_clamp"
    bar.color = RESIN
    return bar


@model
def metering_large():
    """The set assembled at home position, for checking fits."""
    h = housing().shape
    r = rotor().shape.rotate(bd.Axis.X, 180).translate((0, 0, FLOOR + ROTOR_H))   # back to working orientation
    t = top_plate().shape.translate((0, 0, FLOOR + ROTOR_H + TOP_GAP))
    h.label, r.label, t.label = "housing", "rotor", "top_plate"
    asm = bd.Compound(children=[h, r, t])
    asm.label = "metering_large"
    return asm


if __name__ == "__main__":
    print(f"pocket volume {pocket_volume_cm3():.0f} cm3 -> {pocket_volume_cm3() * BULK_DENSITY * FILL:.0f} g per index")
    rotor()
    housing()
    top_plate()
    flap_clamp()
    metering_large()
