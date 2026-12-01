"""AFD metering section, large rotor set (3/16" to 9/32" AquaMax pellets), rim-driven (layout B).

Printed parts:
  rotor        6 through-pockets of ~125 g each, a 125-tooth gear band on its rim, a 608 bearing in its hub
  housing      floor (outlet port, UHMW tape recess, centre pin), wall with the pinion window,
               the motor tab beside the wall, lid lugs and the Hall sensor pocket
  pinion       18 teeth on the geared NEMA 17's 8 mm D shaft: 125/18 = 6.94:1 on top of the 5.18:1 gearbox
  top_plate    lid with the inlet port; the hopper bolts on later
  chute        carries feed from the off-centre outlet to the feeder's centre line, onto the disc
  flap_clamp   holds a 1.5 mm TPU/rubber anti-pinch strip at the inlet's exit edge

Why rim drive: a pellet caught at a pocket edge takes 2-5 N.m to crush. Through the 6.94:1 rim gear the
gearbox only sees 0.3-0.7 N.m of that, far under its 2 N.m limit, and the centre line under the valve is free.
In a hard jam the printed rim gear is the weak link (a Sollbruchstelle), not the gearbox.

Units mm, +Z up, as printed (rotor cap-down; the assembly turns it back).
Rotation is +CCW seen from above. Inlet port at 0 deg, outlet port at 180 deg, motor and pinion at 0 deg
outside the wall (under the inlet side, away from the drop path). Spokes at 30 + 60k deg carry the magnets;
the Hall sensor sits at 30 deg.

Bought parts: 608ZZ bearing (8 x 22 x 7), 8 x 30 mm steel dowel pin (centre axle, pressed into the floor),
geared NEMA 17 (STEPPERONLINE 17HS15/17HS19-1684S-PG5), 6 x 3 mm N52 magnets, A3144, 3M 5423 tape, M3 inserts.

Assumed (measure and edit the numbers below): gearbox face 22 mm pilot, 4x M3 on a 28 mm circle;
shaft 8 mm D, 20 mm long, flat 0.5 mm deep.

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
ROTOR_OD = model.param("rotor_od", 184.0, min=150, max=186, unit="mm")
ROTOR_H = model.param("rotor_h", 98.0, min=60, max=120, unit="mm")
POCKET_R_IN = 40.0
OUTER_WALL = 2.4
INNER_WALL = 2.4
SPOKE = 4.0
SPOKE_PAD = 9.0             # spokes widen at the rim to hold the magnets
HUB_D = 32.0
TOP_CAP = 3.0
RIB = 2.4
MAGNET_D = 6.15             # 6 x 3 mm magnet, glued
MAGNET_DEPTH = 3.1

# ---- gears ------------------------------------------------------------------------------------
MODULE = 1.5
RIM_TEETH = 125
PINION_TEETH = 18
PRESSURE_DEG = 20.0
FACE = 10.0                 # rim gear face width (bottom band of the rotor)
PINION_FACE = 10.1          # stops 0.3 mm under the top of the rim band, clear of the print skirt
BACKLASH = 0.15             # tooth thinning per gear, mm at the pitch circle
CENTRE_EXTRA = 0.20         # opens the centre distance a little for printed teeth
GEAR_Z0 = 0.6               # band starts this far above the rotor's bottom face

# ---- bearing and axle -------------------------------------------------------------------------
BEARING_OD, BEARING_W = 22.05, 7.0    # 608ZZ, light press
PIN_D = 8.0
PIN_HOLE = 7.95             # press fit for the dowel in the floor boss
BOSS_D, BOSS_H = 11.0, 3.0  # floor boss: the bearing's inner race rests on it
ROTOR_LIFT = 0.3            # rotor's bottom face rides this far above the tape

# ---- housing ----------------------------------------------------------------------------------
FLOOR = 7.0                 # 7 mm leaves 1.7 mm under the glued chute inserts and the tape recess
RADIAL_GAP = 0.6            # gear tips to housing wall
WALL = 2.4
TOP_GAP = 0.4
TAPE_DEPTH = 0.30           # 3M 5423 UHMW film is about 0.28 mm
PORT_R_IN = 48.0
PORT_DEG = 48.0
GEARBOX_PILOT_D = 22.2
GEARBOX_PILOT_DEPTH = 2.5
GEARBOX_SCREW_PCD = 28.0
M3_CLEAR = 3.4
M3_HEAD_D = 6.2
INSERT_HOLE = 4.2           # glued M3 x 5 x 4 insert
INSERT_DEPTH = 6.0
LUG_ANGLES = (40.0, 140.0, 220.0, 320.0)
HALL_DEG = 30.0
HALL_WINDOW = 1.0
MOTOR_DEG = 0.0

# ---- lid and chute ----------------------------------------------------------------------------
LID = 5.0
CHUTE_DROP_DEG = 40.0       # chute floor: steeper than the pellets' angle of repose (about 30-35 deg)
CHUTE_SCREWS = ((-44.0, 46.0), (-44.0, -46.0), (-80.0, 46.0), (-80.0, -46.0))
CHUTE_WALL = 2.4

RESIN = "#d8dde3"
GEAR_COLOUR = "#c9b98f"


def pitch_r(z):
    return MODULE * z / 2


def tip_r(z):
    return pitch_r(z) + MODULE


CENTRE_DISTANCE = pitch_r(RIM_TEETH) + pitch_r(PINION_TEETH) + CENTRE_EXTRA
HOUSING_R_IN = tip_r(RIM_TEETH) + RADIAL_GAP
HOUSING_R_OUT = HOUSING_R_IN + WALL
LUG_R = HOUSING_R_OUT + 5.5


def pocket_volume_cm3():
    r_o = ROTOR_OD / 2 - OUTER_WALL
    area = math.pi * (r_o ** 2 - POCKET_R_IN ** 2) / POCKETS - SPOKE * (r_o - POCKET_R_IN)
    return area * ROTOR_H / 1000.0


def gear_points(z, backlash=BACKLASH):
    """2D outline of an involute spur gear, CCW, centred on the origin."""
    r = pitch_r(z)
    rb = r * math.cos(math.radians(PRESSURE_DEG))
    ra = r + MODULE
    rf = r - 1.25 * MODULE
    inv = lambda a: math.tan(a) - a
    half = (math.pi * MODULE / 2 - backlash) / (2 * r)          # half tooth angle at the pitch circle
    phi0 = half + inv(math.radians(PRESSURE_DEG))               # flank angle at the base circle
    t_max = math.sqrt((ra / rb) ** 2 - 1)
    t_min = math.sqrt((rf / rb) ** 2 - 1) if rf > rb else 0.0  # big gears: the root is outside the base circle
    flank = []                                                  # (radius, angle from tooth centre)
    if rf < rb:
        flank.append((rf, phi0))
    for i in range(9):
        t = t_min + (t_max - t_min) * i / 8
        rho = rb * math.sqrt(1 + t * t)
        flank.append((rho, phi0 - (t - math.atan(t))))
    pts = []
    for k in range(z):
        c = 2 * math.pi * k / z
        for rho, a in flank:                                    # CW-side flank, root to tip
            pts.append((rho * math.cos(c - a), rho * math.sin(c - a)))
        for rho, a in reversed(flank):                          # CCW-side flank, tip to root
            pts.append((rho * math.cos(c + a), rho * math.sin(c + a)))
        nxt = c + 2 * math.pi / z
        a_root = flank[0][1]                                    # angle where the flank meets the root
        for j in (1, 2):                                        # root arc to the next tooth
            a = c + a_root + (nxt - a_root - (c + a_root)) * j / 3
            pts.append((rf * math.cos(a), rf * math.sin(a)))
    return pts


def gear_solid(z, height, backlash=BACKLASH):
    with bd.BuildSketch() as sk:
        with bd.BuildLine():
            bd.Polyline(*gear_points(z, backlash), close=True)
        bd.make_face()
    return bd.extrude(sk.sketch, height)


def cyl(r, h, z0=0.0, x=0.0, y=0.0):
    return bd.Cylinder(r, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((x, y, z0))


def sector(r_in, r_out, deg, height, centre_deg=0.0, z0=0.0):
    a0, a1, am = (math.radians(centre_deg + s * deg / 2) for s in (-1, 1, 0))
    p = lambda r, a: (r * math.cos(a), r * math.sin(a))
    with bd.BuildSketch() as sk:
        with bd.BuildLine():
            bd.Line(p(r_in, a0), p(r_out, a0))
            bd.ThreePointArc(p(r_out, a0), p(r_out, am), p(r_out, a1))
            bd.Line(p(r_out, a1), p(r_in, a1))
            bd.ThreePointArc(p(r_in, a1), p(r_in, am), p(r_in, a0))
        bd.make_face()
    return bd.extrude(sk.sketch, height).translate((0, 0, z0))


def d_bore(height, z0=0.0):
    r = 8.0 / 2 + 0.10
    circle = cyl(r, height, z0)
    cut = bd.Box(2 * r, 2 * r, height, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r - 0.5, 0, z0))
    return circle - cut


def rotor_working():
    """The rotor the way up it runs: gear band at the bottom, cap at the top."""
    r_o = ROTOR_OD / 2
    body = cyl(r_o, ROTOR_H) - cyl(POCKET_R_IN - INNER_WALL, ROTOR_H)
    pockets = cyl(r_o - OUTER_WALL, ROTOR_H) - cyl(POCKET_R_IN, ROTOR_H)
    for k in range(POCKETS):
        spoke = bd.Box(r_o - POCKET_R_IN + 2, SPOKE, ROTOR_H,
                       align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((POCKET_R_IN - 1, 0, 0))
        pad = bd.Box(14, SPOKE_PAD, ROTOR_H,
                     align=(bd.Align.MAX, bd.Align.CENTER, bd.Align.MIN)).translate((r_o - OUTER_WALL + 1, 0, 0))
        pockets -= (spoke + pad).rotate(bd.Axis.Z, 30 + 60 * k)
    body -= pockets

    # hub: full-height boss and ribs (nothing overhangs printed cap-down), closed by the cap
    hub = cyl(HUB_D / 2, ROTOR_H)
    for k in range(POCKETS):
        rib = bd.Box(POCKET_R_IN - INNER_WALL - HUB_D / 2 + 2, RIB, ROTOR_H,
                     align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((HUB_D / 2 - 1, 0, 0))
        hub += rib.rotate(bd.Axis.Z, 30 + 60 * k)
    body = body + hub + cyl(POCKET_R_IN - INNER_WALL + 0.5, TOP_CAP, ROTOR_H - TOP_CAP)

    # bearing seat from below: relief for the floor boss, then the 608 pocket, then pin clearance
    seat_z = BOSS_H - ROTOR_LIFT
    body -= cyl(BOSS_D / 2 + 1.0, seat_z)
    body -= cyl(BEARING_OD / 2, BEARING_W, seat_z)
    body -= cyl(PIN_D / 2 + 1.0, ROTOR_H)                       # pin clearance, and a lifting hole

    for k in range(POCKETS):
        hole = bd.Cylinder(MAGNET_D / 2, MAGNET_DEPTH, rotation=(0, 90, 0),
                           align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX))
        body -= hole.translate((r_o, 0, (ROTOR_H + FACE) / 2)).rotate(bd.Axis.Z, 30 + 60 * k)

    # rim gear band last: booleans on its ~2500 faces are slow, so it gets exactly one.
    # Only the ring outside the rotor wall is added, so the union touches nothing but the wall.
    band = gear_solid(RIM_TEETH, FACE) - cyl(r_o - 0.5, FACE)
    # 45 deg skirt above the band (below it as printed, cap-down) so the teeth are not 125 flat overhangs
    skirt_h = tip_r(RIM_TEETH) - r_o + 0.2
    skirt = bd.Cone(tip_r(RIM_TEETH), r_o - 0.2, skirt_h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    skirt -= cyl(r_o - 0.5, skirt_h)
    return body + (band + skirt.translate((0, 0, FACE))).translate((0, 0, GEAR_Z0))


@model
def rotor():
    grams = pocket_volume_cm3() * BULK_DENSITY * FILL
    assert grams >= STEP_GRAMS * 0.97, f"pocket holds {grams:.0f} g, want {STEP_GRAMS} g"
    assert pitch_r(RIM_TEETH) - 1.25 * MODULE <= ROTOR_OD / 2 + 0.01, "gear roots must sit on the rotor wall"
    body = rotor_working().rotate(bd.Axis.X, 180).translate((0, 0, ROTOR_H))   # as printed: cap down
    body.label = "rotor"
    body.color = RESIN
    return body


@model
def pinion():
    p = gear_solid(PINION_TEETH, PINION_FACE)
    p -= d_bore(PINION_FACE)
    p.label = "pinion"
    p.color = GEAR_COLOUR
    return p


def housing_body():
    r_in, r_out = HOUSING_R_IN, HOUSING_R_OUT
    h = FLOOR + ROTOR_LIFT + ROTOR_H + TOP_GAP
    cup = cyl(r_out, h) - cyl(r_in, h, FLOOR)

    for a in LUG_ANGLES:
        lug = cyl(5.5, h, x=LUG_R)
        web = bd.Box(LUG_R - r_in + 1, 8, h, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r_in - 1, 0, 0))
        cup += (lug + web).rotate(bd.Axis.Z, a)
    block = bd.Box(9, 12, FLOOR + ROTOR_H / 2 + 8, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r_out - 1, 0, 0))
    cup += block.rotate(bd.Axis.Z, HALL_DEG)

    # motor tab beside the wall: the geared NEMA 17 hangs under it, its pinion meshes through the wall
    cx = CENTRE_DISTANCE
    tab = bd.Box(cx + 25 - (r_out - 2), 46, FLOOR, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r_out - 2, 0, 0))
    gusset = bd.Box(cx + 25 - (r_out - 2), 3.0, 24, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN))
    for y in (-21.5, 21.5):
        cup += gusset.translate((r_out - 2, y, 0)).rotate(bd.Axis.Z, MOTOR_DEG)
    cup += tab.rotate(bd.Axis.Z, MOTOR_DEG)

    cup -= cyl(r_in, h, FLOOR)                                  # re-open the bore through the webs
    for a in LUG_ANGLES:
        cup -= bd.Cylinder(INSERT_HOLE / 2, INSERT_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX)).translate(
            (LUG_R, 0, h)).rotate(bd.Axis.Z, a)

    hall = bd.Box(r_out + 9 - (r_in + HALL_WINDOW), 4.8, 4.0,
                  align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER)).translate((r_in + HALL_WINDOW, 0, FLOOR + (ROTOR_H + FACE) / 2))
    leads = bd.Box(2.0, 4.0, 8.0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MAX)).translate(
        (r_in + HALL_WINDOW + 2.0, 0, FLOOR + (ROTOR_H + FACE) / 2))
    cup -= (hall + leads).rotate(bd.Axis.Z, HALL_DEG)

    # pinion window through the wall, and clearance for the pinion over the tab
    win_w = 2 * (tip_r(PINION_TEETH) + 2.5)
    window = bd.Box(r_out - r_in + 6, win_w, PINION_FACE + 3, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate(
        (r_in - 3, 0, FLOOR))
    cup -= window.rotate(bd.Axis.Z, MOTOR_DEG)
    cup -= cyl(tip_r(PINION_TEETH) + 1.5, 30, FLOOR, x=cx)
    # gearbox mount in the tab
    cup -= cyl(6.0, FLOOR, x=cx)
    cup -= cyl(GEARBOX_PILOT_D / 2, GEARBOX_PILOT_DEPTH, x=cx)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        x, y = cx + GEARBOX_SCREW_PCD / 2 * math.cos(a), GEARBOX_SCREW_PCD / 2 * math.sin(a)
        cup -= cyl(M3_CLEAR / 2, FLOOR, x=x, y=y)

    # floor: outlet port, tape recess, centre boss with the dowel hole
    cup -= sector(PORT_R_IN, ROTOR_OD / 2 - OUTER_WALL - 0.5, PORT_DEG, FLOOR, centre_deg=180.0)
    recess = cyl(ROTOR_OD / 2 + 0.5, TAPE_DEPTH, FLOOR - TAPE_DEPTH) - cyl(BOSS_D / 2 + 2.0, TAPE_DEPTH, FLOOR - TAPE_DEPTH)
    cup -= recess
    cup += cyl(BOSS_D / 2, BOSS_H, FLOOR)
    cup -= cyl(PIN_HOLE / 2, FLOOR + BOSS_H, 1.0)                # blind from 1 mm above the underside
    # chute screw inserts, from below, beside the outlet port
    for x, y in CHUTE_SCREWS:
        cup -= cyl(INSERT_HOLE / 2, 5.0, 0.0, x, y)
    return cup


@model
def housing():
    body = housing_body()
    body.label = "housing"
    body.color = RESIN
    return body


@model
def top_plate():
    r_out = HOUSING_R_OUT
    plate = cyl(r_out, LID)
    for a in LUG_ANGLES:
        lug = cyl(5.5, LID, x=LUG_R)
        web = bd.Box(LUG_R - r_out + 2, 8, LID, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)).translate((r_out - 1, 0, 0))
        plate += (lug + web).rotate(bd.Axis.Z, a)
        plate -= cyl(M3_CLEAR / 2, LID, x=LUG_R).rotate(bd.Axis.Z, a)
    plate -= sector(PORT_R_IN, ROTOR_OD / 2 - OUTER_WALL - 1.0, PORT_DEG, LID, centre_deg=0.0)
    exit_deg = math.radians(PORT_DEG / 2 + 7.0)
    for r in (58.0, 80.0):
        x, y = r * math.cos(exit_deg), r * math.sin(exit_deg)
        plate += cyl(4.5, LID + 3.0, x=x, y=y)
        plate -= bd.Cylinder(INSERT_HOLE / 2, INSERT_DEPTH, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX)).translate(
            (x, y, LID + 3.0))
    plate.label = "top_plate"
    plate.color = RESIN
    return plate


@model
def chute():
    """Sloped duct from the outlet (at 180 deg, -X) to a spout on the feeder's centre line.

    Modelled in place under the housing floor: z = 0 is the floor's underside. Prints on its flange.
    """
    x_far = -(ROTOR_OD / 2 - OUTER_WALL) - 1.0
    slope = math.tan(math.radians(CHUTE_DROP_DEG))
    zf = lambda x: -3.0 - (x - x_far) * slope                   # top of the chute floor
    width = 78.0                                                 # covers the outlet's widest chord
    spout = 10.0                                                 # spout half-width (x), drops onto the disc
    bottom = zf(-spout) - 18.0
    t = CHUTE_WALL / math.cos(math.radians(CHUTE_DROP_DEG))      # floor thickness, measured vertically

    def prism(pts, w):
        with bd.BuildSketch(bd.Plane.XZ) as sk:
            with bd.BuildLine():
                bd.Polyline(*pts, close=True)
            bd.make_face()
        return bd.extrude(sk.sketch, w / 2, both=True)

    outer = prism([(x_far - CHUTE_WALL, 0), (spout + CHUTE_WALL, 0), (spout + CHUTE_WALL, bottom),
                   (-spout - CHUTE_WALL, bottom), (-spout - CHUTE_WALL, zf(-spout - CHUTE_WALL) - t),
                   (x_far - CHUTE_WALL, zf(x_far - CHUTE_WALL) - t)], width + 2 * CHUTE_WALL)
    air = prism([(x_far, 1), (spout, 1), (spout, bottom - 1), (-spout, bottom - 1),
                 (-spout, zf(-spout)), (x_far, zf(x_far))], width)
    body = outer - air
    flange = bd.Box(spout + CHUTE_WALL - (x_far - 12), width + 32, 4.0,
                    align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MAX)).translate((x_far - 12, 0, 0))
    flange -= bd.Box(spout - x_far, width, 4.0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MAX)).translate((x_far, 0, 0))
    body += flange
    for x, y in CHUTE_SCREWS:
        body -= cyl(M3_CLEAR / 2, 4.0, -4.0, x, y)
    assert abs(zf(-spout)) < 90, "chute too tall"
    body.label = "chute"
    body.color = RESIN
    return body


@model
def flap_clamp():
    bar = bd.Box(40.0, 10.0, 4.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for x in (-11.0, 11.0):
        bar -= cyl(M3_CLEAR / 2, 4.0, x=x)
    bar.label = "flap_clamp"
    bar.color = RESIN
    return bar


def gear_check():
    """Lewis bending stress on the teeth at the motor's stall torque (worst case: a hard jam)."""
    y_form = {18: 0.309, 125: 0.47}                             # Lewis form factors, 20 deg full depth
    t_out = 1.9                                                 # N.m, geared motor at 1.0 A RMS
    f_t = t_out / (pitch_r(PINION_TEETH) / 1000)                # N at the pitch line
    s_pinion = f_t / (MODULE * PINION_FACE * y_form[18])
    s_rim = f_t / (MODULE * FACE * y_form[125])
    return f_t, s_pinion, s_rim


@model
def metering_large():
    h = housing().shape
    r = rotor().shape.rotate(bd.Axis.X, 180).translate((0, 0, FLOOR + ROTOR_LIFT + ROTOR_H))
    t = top_plate().shape.translate((0, 0, FLOOR + ROTOR_LIFT + ROTOR_H + TOP_GAP))
    # pinion: half a tooth turned so it meshes with the rim gear (a tooth gap faces the rotor at 0 deg)
    p = pinion().shape.rotate(bd.Axis.Z, 180 / PINION_TEETH)   # a tooth gap faces the rim gear's tooth at 0 deg
    p = p.translate((CENTRE_DISTANCE, 0, FLOOR + 0.5))        # teeth span the rim band with 0.4 mm to spare each side
    c = chute().shape
    for s, lab in ((h, "housing"), (r, "rotor"), (t, "top_plate"), (p, "pinion"), (c, "chute")):
        s.label = lab
    asm = bd.Compound(children=[h, r, t, p, c])
    asm.label = "metering_large"
    return asm


if __name__ == "__main__":
    v = pocket_volume_cm3()
    f, sp, sr = gear_check()
    print(f"pocket {v:.0f} cm3 -> {v * BULK_DENSITY * FILL:.0f} g per index; rim ratio {RIM_TEETH / PINION_TEETH:.2f}:1; "
          f"centre distance {CENTRE_DISTANCE:.2f} mm; housing OD {2 * HOUSING_R_OUT:.1f} mm")
    print(f"hard jam at 1.9 N.m: {f:.0f} N on the teeth, Lewis stress pinion {sp:.0f} MPa, rim {sr:.0f} MPa "
          f"(PETG yield ~50 MPa, Tough 2000 resin ~46 MPa)")
    rotor()
    pinion()
    housing()
    top_plate()
    chute()
    flap_clamp()
    metering_large()
