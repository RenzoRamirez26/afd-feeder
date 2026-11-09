"""
AFD sample parts — parametric CAD written as code (CadQuery).

Install once:   pip install cadquery
Run:            python afd_parts.py
Output:         STEP (import into Fusion 360 as solid bodies) and STL
                (slicer-ready) for each part, in an "output" folder
                next to this script.

All dimensions are millimetres and are EXAMPLE values — change the
numbers in the PARAMETERS block and re-run to regenerate every file.
"""

import math
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "output"

# ------------------------------------------------------------ PARAMETERS --

DISC = dict(
    diameter=200.0,        # fits a 220 mm print bed
    base_thickness=3.0,
    vane_height=12.0,      # ~3 pellet diameters for 4 mm pellets
    vane_thickness=2.4,    # 6 perimeters at 0.4 mm nozzle
    vane_r_start=32.0,     # where vanes begin (clear of the hub)
    vane_r_end=97.0,
    vane_sweep_deg=35.0,   # how far each vane trails behind rotation (CCW)
    hub_od=52.0,
    hub_height=12.0,
    bearing_od=37.0,       # 6805-size bearing: 25 x 37 x 7
    bearing_width=7.0,
    bearing_lip_id=31.0,   # through-hole; leaves a lip the bearing sits on
    fit_clearance=0.15,    # added to bearing bore for a printed press fit
)

VALVE = dict(
    diameter=90.0,
    thickness=4.0,
    ports=4,
    port_r_inner=18.0,
    port_r_outer=38.0,
    port_angle_deg=40.0,
    shaft_d=5.0,           # 28BYJ-48 output shaft
    shaft_flats=3.0,       # across the two flats
    boss_od=12.0,
    boss_height=6.0,
    magnet_d=6.0,          # home-position magnet for the Hall sensor (S1)
    magnet_depth=3.0,
    magnet_r=41.5,
    fit_clearance=0.15,
)

BRACKET = dict(            # 28BYJ-48 mount — verify against your motor
    width=50.0,
    face_height=36.0,
    foot_depth=22.0,
    thickness=3.0,
    ear_spacing=35.0,      # mounting-ear hole centres
    ear_hole_d=4.2,
    shaft_boss_d=9.4,
    shaft_offset=8.0,      # shaft sits 8 mm off the body centre
    foot_hole_d=3.4,       # M3 clearance
    foot_hole_spacing=34.0,
)

# ----------------------------------------------------------------- parts --

def flinger_disc(n_vanes=4, **p):
    p = {**DISC, **p}
    R = p["diameter"] / 2
    t = p["base_thickness"]

    disc = cq.Workplane("XY").circle(R).extrude(t)
    disc = disc.faces("<Z").edges().chamfer(0.8)

    hub = cq.Workplane("XY").circle(p["hub_od"] / 2).extrude(p["hub_height"])
    body = disc.union(hub)

    # One backward-curved vane: centreline angle falls behind as radius grows.
    r0, r1 = p["vane_r_start"], p["vane_r_end"]
    sweep = math.radians(p["vane_sweep_deg"])
    half = p["vane_thickness"] / 2
    N = 24
    left, right = [], []
    for i in range(N + 1):
        r = r0 + (r1 - r0) * i / N
        a = -sweep * (r - r0) / (r1 - r0)
        # tangent of the centreline, then its normal
        dr = (r1 - r0) / N
        da = -sweep / N
        tx = dr * math.cos(a) - r * math.sin(a) * da
        ty = dr * math.sin(a) + r * math.cos(a) * da
        L = math.hypot(tx, ty)
        nx, ny = -ty / L, tx / L
        cx, cy = r * math.cos(a), r * math.sin(a)
        left.append((cx + nx * half, cy + ny * half))
        right.append((cx - nx * half, cy - ny * half))

    vane = (cq.Workplane("XY").workplane(offset=t - 0.01)
            .moveTo(*left[0]).spline(left[1:], includeCurrent=True)
            .lineTo(*right[-1]).spline(list(reversed(right[:-1])), includeCurrent=True)
            .close().extrude(p["vane_height"] + 0.01))

    for k in range(n_vanes):
        body = body.union(vane.rotate((0, 0, 0), (0, 0, 1), 360.0 * k / n_vanes))

    # Trim anything past the rim, then cut the bearing seat and through-hole.
    body = body.intersect(cq.Workplane("XY").circle(R).extrude(t + p["vane_height"] + 5))
    seat_d = p["bearing_od"] + p["fit_clearance"]
    seat = (cq.Workplane("XY").workplane(offset=p["hub_height"] - p["bearing_width"])
            .circle(seat_d / 2).extrude(p["bearing_width"] + p["vane_height"]))
    bore = cq.Workplane("XY").circle(p["bearing_lip_id"] / 2).extrude(p["hub_height"] + 30)
    return body.cut(seat).cut(bore)


def _sector(r_in, r_out, angle_deg):
    h = math.radians(angle_deg) / 2
    pt = lambda r, a: (r * math.cos(a), r * math.sin(a))
    return (cq.Workplane("XY")
            .moveTo(*pt(r_in, -h)).lineTo(*pt(r_out, -h))
            .threePointArc(pt(r_out, 0), pt(r_out, h))
            .lineTo(*pt(r_in, h))
            .threePointArc(pt(r_in, 0), pt(r_in, -h))
            .close())


def valve_plate(**p):
    """Rotating metering plate: sector ports, D-bore for the stepper shaft,
    and a pocket for the home-position magnet."""
    p = {**VALVE, **p}
    t = p["thickness"]
    plate = cq.Workplane("XY").circle(p["diameter"] / 2).extrude(t)
    plate = plate.union(cq.Workplane("XY").circle(p["boss_od"] / 2)
                        .extrude(t + p["boss_height"]))

    port = _sector(p["port_r_inner"], p["port_r_outer"], p["port_angle_deg"]).extrude(t)
    port = port.edges("|Z").fillet(2.0)
    for k in range(p["ports"]):
        plate = plate.cut(port.rotate((0, 0, 0), (0, 0, 1), 360.0 * k / p["ports"]))

    # D-shaped (double-flat) bore for the 28BYJ-48 shaft
    d = p["shaft_d"] + p["fit_clearance"]
    f = p["shaft_flats"] + p["fit_clearance"]
    shaft = (cq.Workplane("XY").circle(d / 2).extrude(t + p["boss_height"])
             .intersect(cq.Workplane("XY").rect(d + 2, f).extrude(t + p["boss_height"])))
    plate = plate.cut(shaft)

    magnet = (cq.Workplane("XY").workplane(offset=t - p["magnet_depth"])
              .center(p["magnet_r"], 0).circle((p["magnet_d"] + p["fit_clearance"]) / 2)
              .extrude(p["magnet_depth"]))
    # put the magnet between two ports, not across one
    magnet = magnet.rotate((0, 0, 0), (0, 0, 1), 180.0 / p["ports"])
    return plate.cut(magnet)


def stepper_bracket(**p):
    """L-bracket for a 28BYJ-48: vertical face for the motor, horizontal
    foot with two M3 holes, and side gussets."""
    p = {**BRACKET, **p}
    w, h, d, t = p["width"], p["face_height"], p["foot_depth"], p["thickness"]

    face = cq.Workplane("XZ").rect(w, h, centered=(True, False)).extrude(-t)
    foot = cq.Workplane("XY").rect(w, d, centered=(True, False)).extrude(t)
    body = face.union(foot)

    gusset = (cq.Workplane("YZ").moveTo(t, t).lineTo(d * 0.8, t).lineTo(t, h * 0.7)
              .close().extrude(t))
    body = body.union(gusset.translate((w / 2 - t, 0, 0)))
    body = body.union(gusset.translate((-w / 2, 0, 0)))

    zc = t + (h - t) / 2 + 2
    holes = (cq.Workplane("XZ").workplane(offset=-t - 1)
             .pushPoints([(-p["ear_spacing"] / 2, zc), (p["ear_spacing"] / 2, zc)])
             .circle(p["ear_hole_d"] / 2).extrude(t + 2))
    boss = (cq.Workplane("XZ").workplane(offset=-t - 1)
            .center(0, zc - p["shaft_offset"]).circle(p["shaft_boss_d"] / 2).extrude(t + 2))
    feet = (cq.Workplane("XY")
            .pushPoints([(-p["foot_hole_spacing"] / 2, d * 0.62),
                         (p["foot_hole_spacing"] / 2, d * 0.62)])
            .circle(p["foot_hole_d"] / 2).extrude(t))
    return body.cut(holes).cut(boss).cut(feet)

# ---------------------------------------------------------------- export --

def report_and_save(name, wp):
    solid = wp.val()
    bb = solid.BoundingBox()
    ok = solid.isValid()
    step = OUT / f"{name}.step"
    stl = OUT / f"{name}.stl"
    cq.exporters.export(wp, str(step))
    cq.exporters.export(wp, str(stl), tolerance=0.05, angularTolerance=0.15)
    print(f"{name:28s} valid={ok}  size={bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:5.1f} mm"
          f"  volume={solid.Volume() / 1000:6.1f} cm3")
    return step, stl


def build_all():
    return {
        "AFD_flinger_disc_3vane": flinger_disc(3),
        "AFD_flinger_disc_4vane": flinger_disc(4),
        "AFD_flinger_disc_6vane": flinger_disc(6),
        "AFD_valve_plate_rotating": valve_plate(),
        "AFD_stepper_bracket": stepper_bracket(),
    }


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, wp in build_all().items():
        report_and_save(name, wp)
    print(f"\nSaved to {OUT}")
