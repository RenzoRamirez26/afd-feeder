"""
AFD flinger disc — mockup (CadQuery).

Install once:   pip install cadquery
Run:            python flinger_disc_mockup.py
Output:         AFD_flinger_disc_mockup.step  (Fusion 360: File > Open)
                AFD_flinger_disc_mockup.stl   (slicer / mesh viewers)
                saved in an "output" folder next to this script.

All dimensions in millimetres. Change a number below and re-run.
"""

import math
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "output"

# ------------------------------------------------------------ PARAMETERS --
DISC_DIAMETER  = 350.0   # 35 cm
HOLE_DIAMETER  = 40.0    # 4 cm centre hole, goes all the way through
HUB_DIAMETER   = 50.0    # 5 cm ring around the hole (5 mm wall each side)
HUB_HEIGHT     = 50.0    # 5 cm, measured above the base plate
VANE_HEIGHT    = 50.0    # 5 cm, measured above the base plate
N_VANES        = 5

BASE_THICKNESS = 10.0    # 1 cm
VANE_THICKNESS = 5.0     # 0.5 cm
VANE_SWEEP_DEG = 35.0    # how far each vane trails behind (disc spins CCW from above)
VANE_END_INSET = 3.0     # vanes stop this far short of the rim
# --------------------------------------------------------------------------


def build():
    R = DISC_DIAMETER / 2
    t = BASE_THICKNESS

    body = cq.Workplane("XY").circle(R).extrude(t)
    body = body.union(cq.Workplane("XY").circle(HUB_DIAMETER / 2).extrude(t + HUB_HEIGHT))

    # Backward-curved vane: starts inside the hub wall (so it fuses to it)
    # and its angle falls behind steadily as the radius grows.
    r0 = (HOLE_DIAMETER / 2 + HUB_DIAMETER / 2) / 2
    r1 = R - VANE_END_INSET
    sweep = math.radians(VANE_SWEEP_DEG)
    half = VANE_THICKNESS / 2
    N = 32
    left, right = [], []
    for i in range(N + 1):
        r = r0 + (r1 - r0) * i / N
        a = -sweep * (r - r0) / (r1 - r0)
        dr, da = (r1 - r0) / N, -sweep / N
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
            .close().extrude(VANE_HEIGHT + 0.01))

    for k in range(N_VANES):
        body = body.union(vane.rotate((0, 0, 0), (0, 0, 1), 360.0 * k / N_VANES))

    hole = cq.Workplane("XY").circle(HOLE_DIAMETER / 2).extrude(t + max(HUB_HEIGHT, VANE_HEIGHT) + 1)
    return body.cut(hole)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    part = build()
    solid = part.val()
    bb = solid.BoundingBox()
    cq.exporters.export(part, str(OUT / "AFD_flinger_disc_mockup.step"))
    cq.exporters.export(part, str(OUT / "AFD_flinger_disc_mockup.stl"),
                        tolerance=0.05, angularTolerance=0.1)
    print(f"valid={solid.isValid()}  size={bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm"
          f"  volume={solid.Volume() / 1000:.1f} cm3")
    print(f"Saved to {OUT}")
