"""
AFD rotating valve plate — mockup (CadQuery).

Install once:   pip install cadquery
Run:            python valve_plate_mockup.py
Output:         AFD_valve_plate_mockup.step  (Shapr3D / Fusion 360 — units are mm)
                AFD_valve_plate_mockup.stl   (slicer; choose millimetres on import)
                saved in an "output" folder next to this script.

All dimensions in millimetres. Change a number below and re-run.
"""

import math
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent / "output"

# ------------------------------------------------------------ PARAMETERS --
PLATE_DIAMETER  = 340.0   # 34 cm
PLATE_THICKNESS = 4.0     # not specified — carried over
CENTRE_HOLE     = 20.0    # 2 cm plain round hole, straight through

# Wedge-shaped ports. They are sized around the holes in the mating parts,
# which are MATING_HOLE_D across and centred MATING_HOLE_R from the middle.
MATING_HOLE_D   = 30.0    # 3 cm holes in the other parts
MATING_HOLE_R   = 87.5    # 8.75 cm from centre
N_PORTS         = 4
PORT_R_INNER    = 70.0    # inner edge of each port, from centre
PORT_R_OUTER    = 105.0   # outer edge of each port, from centre
PORT_ANGLE_DEG  = 40.0    # angular width of each port
PORT_CORNER_R   = 4.0     # rounded port corners
# --------------------------------------------------------------------------


def _sector(r_in, r_out, angle_deg):
    h = math.radians(angle_deg) / 2
    pt = lambda r, a: (r * math.cos(a), r * math.sin(a))
    return (cq.Workplane("XY")
            .moveTo(*pt(r_in, -h)).lineTo(*pt(r_out, -h))
            .threePointArc(pt(r_out, 0), pt(r_out, h))
            .lineTo(*pt(r_in, h))
            .threePointArc(pt(r_in, 0), pt(r_in, -h))
            .close())


def build():
    t = PLATE_THICKNESS
    plate = cq.Workplane("XY").circle(PLATE_DIAMETER / 2).extrude(t)

    port = _sector(PORT_R_INNER, PORT_R_OUTER, PORT_ANGLE_DEG).extrude(t)
    if PORT_CORNER_R > 0:
        port = port.edges("|Z").fillet(PORT_CORNER_R)
    for k in range(N_PORTS):
        plate = plate.cut(port.rotate((0, 0, 0), (0, 0, 1), 360.0 * k / N_PORTS))

    return plate.cut(cq.Workplane("XY").circle(CENTRE_HOLE / 2).extrude(t))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    part = build()
    solid = part.val()
    bb = solid.BoundingBox()
    cq.exporters.export(part, str(OUT / "AFD_valve_plate_mockup.step"))
    cq.exporters.export(part, str(OUT / "AFD_valve_plate_mockup.stl"),
                        tolerance=0.02, angularTolerance=0.1)
    print(f"valid={solid.isValid()}  size={bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm"
          f"  volume={solid.Volume() / 1000:.2f} cm3")
    print(f"Saved to {OUT}")
