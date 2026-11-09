"""
AFD four-outlet funnel — mockup (CadQuery).

Install once:   pip install cadquery
Run:            python funnel_mockup.py
Output:         AFD_funnel_mockup.step  (Shapr3D / Fusion 360 — units are mm)
                AFD_funnel_mockup.stl   (slicer; choose millimetres on import)
                saved in an "output" folder next to this script.

Shape, top to bottom:
  one round opening  ->  four round openings  ->  four narrow necks  ->  four spouts
All diameters below are INSIDE diameters (the food path); the wall is added
outside them. All dimensions in millimetres. Change a number and re-run.
"""

import math
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "output"

# ------------------------------------------------------------ PARAMETERS --
TOP_DIAMETER    = 350.0   # 35 cm opening at the top
MID_DIAMETER    = 100.0   # four 10 cm circles ...
TOP_TO_MID      = 100.0   # ... 10 cm below the top
NECK_DIAMETER   = 30.0    # four 3 cm circles ...
MID_TO_NECK     = 50.0    # ... 5 cm below the 10 cm circles
SPOUT_DIAMETER  = 30.0    # four 3 cm circles ...
NECK_TO_SPOUT   = 50.0    # ... 5 cm below the previous ones

N_OUTLETS       = 4
OUTLET_RADIUS   = 87.5    # outlet centres, from the middle (matches the valve plate)
WALL            = 3.0     # wall thickness — not specified, my choice
# --------------------------------------------------------------------------

Z_TOP   = TOP_TO_MID + MID_TO_NECK + NECK_TO_SPOUT
Z_MID   = MID_TO_NECK + NECK_TO_SPOUT
Z_NECK  = NECK_TO_SPOUT


def _leg(extra):
    """One of the four passages as a solid: big top circle -> offset mid circle
    -> neck -> spout. `extra` grows every radius (0 = the hollow inside,
    WALL = the outside skin)."""
    x = OUTLET_RADIUS
    r_top, r_mid = TOP_DIAMETER / 2 + extra, MID_DIAMETER / 2 + extra
    r_neck, r_spout = NECK_DIAMETER / 2 + extra, SPOUT_DIAMETER / 2 + extra

    upper = (cq.Workplane("XY").workplane(offset=Z_TOP).circle(r_top)
             .workplane(offset=-TOP_TO_MID).center(x, 0).circle(r_mid)
             .loft(ruled=True))
    cone = (cq.Workplane("XY").workplane(offset=Z_MID).center(x, 0).circle(r_mid)
            .workplane(offset=-MID_TO_NECK).circle(r_neck)
            .loft(ruled=True))
    spout = (cq.Workplane("XY").workplane(offset=Z_NECK).center(x, 0).circle(r_neck)
             .workplane(offset=-NECK_TO_SPOUT).circle(r_spout)
             .loft(ruled=True))
    return upper.union(cone).union(spout)


def _sector():
    """Pie slice of space belonging to one outlet (centred on +X)."""
    half = math.pi / N_OUTLETS
    L = TOP_DIAMETER * 2
    pts = [(0, 0), (L * math.cos(-half), L * math.sin(-half)),
           (L * math.cos(half), L * math.sin(half))]
    if N_OUTLETS == 2:                       # half-plane needs a 4th point
        pts = [(0, -L), (L, -L), (L, L), (0, L)]
    return cq.Workplane("XY").polyline(pts).close().extrude(Z_TOP)


def build():
    # Each outlet owns one pie slice of the funnel. Building the wall one slice
    # at a time and joining the slices on their flat faces is far more reliable
    # than merging four nearly identical cones at the rim.
    piece = _leg(WALL).intersect(_sector()).cut(_leg(0))
    body = piece
    for k in range(1, N_OUTLETS):
        body = body.union(piece.rotate((0, 0, 0), (0, 0, 1), 360.0 * k / N_OUTLETS))
    return body.clean()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    part = build()
    solid = part.val()
    bb = solid.BoundingBox()
    cq.exporters.export(part, str(OUT / "AFD_funnel_mockup.step"))
    cq.exporters.export(part, str(OUT / "AFD_funnel_mockup.stl"),
                        tolerance=0.05, angularTolerance=0.1)
    print(f"valid={solid.isValid()}  size={bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm"
          f"  volume={solid.Volume() / 1000:.1f} cm3")
    print(f"Saved to {OUT}")
