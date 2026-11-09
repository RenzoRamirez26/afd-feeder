"""
AFD flinger disc — orthographic drawing (top, front, right side + isometric).

Install once:   pip install cadquery matplotlib
Run:            python flinger_disc_drawing.py
Output:         AFD_flinger_disc_drawing.pdf  (vector, 11 x 17 in sheet)
                AFD_flinger_disc_drawing.png  (preview)
                saved in the "output" folder next to this script.

The views are projected from the same solid that flinger_disc_mockup.py
builds, and every dimension is read from its PARAMETERS block, so changing
a number there and re-running this script updates the drawing too.
"""

import math
from pathlib import Path

import cadquery as cq
import matplotlib

matplotlib.use("Agg")
import flinger_disc_mockup as part
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape

OUT = Path(__file__).resolve().parent / "output"

# ------------------------------------------------------------ sheet setup --
SHEET_W, SHEET_H = 431.8, 279.4      # ANSI B (11 x 17 in), landscape, in mm
SCALE = 1 / 2.5
SCALE_TEXT = "1 : 2.5"
DWG_NO, REV, DATE, AUTHOR = "AFD-004", "A", "2026-10-04", "Lorenzo"
TITLE = "FLINGER DISC — MOCKUP"
PROJECT = "Automated Food Dispenser"

INK, HID, DIM = "#111111", "#555555", "#1f4e79"
LW_VIS, LW_HID, LW_DIM = 1.1, 0.55, 0.5
TXT = 8.0                            # dimension text size, points

# ------------------------------------------------------------- projection --

def project(shape, toward_viewer, x_axis):
    """Hidden-line projection. Returns (visible, hidden) lists of polylines
    in view coordinates (mm, model scale)."""
    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0),
                                           gp_Dir(*toward_viewer), gp_Dir(*x_axis))))
    hlr.Update()
    hlr.Hide()
    hs = HLRBRep_HLRToShape(hlr)

    def polylines(compounds):
        out = []
        for c in compounds:
            if c is None or c.IsNull():
                continue
            BRepLib.BuildCurves3d_s(c)
            for e in cq.Shape.cast(c).Edges():
                n = 2 if e.geomType() == "LINE" else max(24, int(e.Length() / 2))
                pts = [e.positionAt(i / (n - 1)) for i in range(n)]
                out.append([(p.x, p.y) for p in pts])
        return out

    return (polylines([hs.VCompound(), hs.OutLineVCompound()]),
            polylines([hs.HCompound(), hs.OutLineHCompound()]))

# ---------------------------------------------------------------- drawing --

class Sheet:
    def __init__(self):
        self.fig = plt.figure(figsize=(SHEET_W / 25.4, SHEET_H / 25.4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, SHEET_W)
        self.ax.set_ylim(0, SHEET_H)
        self.ax.set_aspect("equal")
        self.ax.axis("off")

    def lines(self, polys, color, lw, ls="-"):
        self.ax.add_collection(LineCollection(polys, colors=color, linewidths=lw,
                                              linestyles=ls, capstyle="round"))

    def line(self, p, q, color=DIM, lw=LW_DIM, ls="-"):
        self.ax.plot([p[0], q[0]], [p[1], q[1]], color=color, lw=lw, ls=ls,
                     solid_capstyle="butt")

    def text(self, x, y, s, size=TXT, color=DIM, ha="center", va="center", rot=0, weight="normal"):
        self.ax.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, rotation=rot,
                     fontweight=weight, family="DejaVu Sans")

    def arrow(self, tail, head, both=False):
        self.ax.annotate("", xy=head, xytext=tail,
                         arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=DIM,
                                         lw=LW_DIM, shrinkA=0, shrinkB=0, mutation_scale=7))

    def view(self, vis, hid, origin, scale=SCALE, hidden=True):
        tf = lambda poly: [(origin[0] + x * scale, origin[1] + y * scale) for x, y in poly]
        if hidden:
            self.lines([tf(p) for p in hid], HID, LW_HID, (0, (4, 2.5)))
        self.lines([tf(p) for p in vis], INK, LW_VIS)

    # horizontal dimension between paper x1..x2; ext lines start at y_from
    def dim_h(self, x1, x2, y_from, y_dim, label):
        s = 1 if y_dim > y_from else -1
        for x in (x1, x2):
            self.line((x, y_from + s * 1.0), (x, y_dim + s * 1.5))
        self.arrow((x1, y_dim), (x2, y_dim), both=True)
        self.text((x1 + x2) / 2, y_dim + 1.9, label)

    # vertical dimension between paper y1..y2; ext lines start at x_from
    def dim_v(self, y1, y2, x_from, x_dim, label):
        s = 1 if x_dim > x_from else -1
        for y in (y1, y2):
            self.line((x_from + s * 1.0, y), (x_dim + s * 1.5, y))
        if abs(y2 - y1) >= 9:
            self.arrow((x_dim, y1), (x_dim, y2), both=True)
            self.text(x_dim - 1.9, (y1 + y2) / 2, label, rot=90)
        else:                       # too short for arrows inside: point in from outside
            lo, hi = min(y1, y2), max(y1, y2)
            self.arrow((x_dim, lo - 6), (x_dim, lo))
            self.arrow((x_dim, hi + 6), (x_dim, hi))
            self.text(x_dim + s * 1.2, lo - 8.5, label)

    def leader(self, tip, text_at, label, ha="left"):
        self.arrow(text_at, tip)
        dx = 1.2 if ha == "left" else -1.2
        self.text(text_at[0] + dx, text_at[1], label, ha=ha)


def make_drawing():
    solid = part.build().val()
    S = SCALE
    R = part.DISC_DIAMETER / 2
    base = part.BASE_THICKNESS
    top_z = base + max(part.HUB_HEIGHT, part.VANE_HEIGHT)
    fmt = lambda v: f"{v:g}"

    top = project(solid, (0, 0, 1), (1, 0, 0))
    front = project(solid, (0, -1, 0), (1, 0, 0))
    side = project(solid, (1, 0, 0), (0, 1, 0))
    k = 1 / math.sqrt(3)
    iso = project(solid, (k, -k, k), (1 / math.sqrt(2), 1 / math.sqrt(2), 0))

    sh = Sheet()

    # border
    m = 10
    for a, b in [((m, m), (SHEET_W - m, m)), ((SHEET_W - m, m), (SHEET_W - m, SHEET_H - m)),
                 ((SHEET_W - m, SHEET_H - m), (m, SHEET_H - m)), ((m, SHEET_H - m), (m, m))]:
        sh.line(a, b, INK, 0.9)

    # view origins on the sheet (third-angle: top above front, right side to its right)
    FX, FY = 110.0, 55.0                       # front view: disc centre x, underside of base
    TX, TY = FX, FY + top_z * S + 30 + R * S   # top view centre
    SX, SY = 285.0, FY                         # right side view
    IX, IY = 345.0, 192.0                      # isometric

    sh.view(*top, (TX, TY))
    sh.view(*front, (FX, FY))
    sh.view(*side, (SX, SY))
    sh.view(*iso, (IX, IY), scale=0.3, hidden=False)

    # centre lines
    chain = (0, (14, 3, 2.5, 3))
    e = R * S + 5
    sh.line((TX - e, TY), (TX + e, TY), DIM, 0.4, chain)
    sh.line((TX, TY - e), (TX, TY + e), DIM, 0.4, chain)
    for cx in (FX, SX):
        sh.line((cx, FY - 3), (cx, FY + top_z * S + 3), DIM, 0.4, chain)

    # ---- dimensions (values come straight from the CAD parameters) ----
    ftop = FY + top_z * S
    sh.dim_h(FX - R * S, FX + R * S, FY, FY - 10, f"Ø{fmt(part.DISC_DIAMETER)}")
    rh, ro = part.HUB_DIAMETER / 2 * S, part.HOLE_DIAMETER / 2 * S
    sh.dim_h(FX - rh, FX + rh, ftop, ftop + 7, f"Ø{fmt(part.HUB_DIAMETER)}")
    sh.dim_h(FX - ro, FX + ro, ftop + 7, ftop + 14, f"Ø{fmt(part.HOLE_DIAMETER)} THRU")
    for x in (FX - ro, FX + ro):               # carry the hole's extension lines down to the hub
        sh.line((x, ftop + 1), (x, ftop + 8))

    left = FX - R * S
    sh.dim_v(FY, FY + base * S, left, left - 10, fmt(base))
    sh.dim_v(FY + base * S, ftop, left, left - 10, fmt(top_z - base))
    right = SX + R * S
    sh.dim_v(SY, SY + top_z * S, right, right + 10, fmt(top_z))

    # vane thickness leader on the top view (vane 1, near the rim)
    r0 = (part.HOLE_DIAMETER / 2 + part.HUB_DIAMETER / 2) / 2
    r1 = R - part.VANE_END_INSET
    rr = R - 12
    ang = math.radians(72 - part.VANE_SWEEP_DEG * (rr - r0) / (r1 - r0))
    tip = (TX + rr * math.cos(ang) * S, TY + rr * math.sin(ang) * S)
    sh.leader(tip, (TX + R * S * 0.86, TY + R * S * 0.86),
              f"{fmt(part.VANE_THICKNESS)} VANE THICKNESS ({part.N_VANES}×)")

    # view labels
    sh.text(TX, TY + R * S + 9, "TOP VIEW", 9, INK, weight="bold")
    sh.text(FX, FY - 19, "FRONT VIEW", 9, INK, weight="bold")
    sh.text(SX, SY - 7, "RIGHT SIDE VIEW", 9, INK, weight="bold")
    sh.text(IX, IY - 50, "ISOMETRIC (NOT TO SCALE)", 9, INK, weight="bold")

    # notes
    notes = [
        "NOTES",
        "1.  ALL DIMENSIONS IN MILLIMETRES.",
        "2.  MOCKUP ONLY: NO TOLERANCES OR MATERIAL SPECIFIED.",
        f"3.  {part.N_VANES} VANES, EQUALLY SPACED AT {fmt(360 / part.N_VANES)}°, "
        f"{fmt(part.VANE_HEIGHT)} HIGH ABOVE BASE.",
        f"4.  VANES BACKWARD-CURVED: EACH TRAILS {fmt(part.VANE_SWEEP_DEG)}° FROM HUB TO TIP;",
        "     DISC ROTATES COUNTER-CLOCKWISE VIEWED FROM TOP.",
        f"5.  VANES RUN FROM HUB WALL TO {fmt(part.VANE_END_INSET)} SHORT OF RIM.",
        f"6.  HUB Ø{fmt(part.HUB_DIAMETER)} × {fmt(part.HUB_HEIGHT)} HIGH ABOVE BASE; "
        f"Ø{fmt(part.HOLE_DIAMETER)} HOLE THROUGH HUB AND BASE.",
        "7.  DASHED LINES ARE HIDDEN EDGES.",
    ]
    for i, n in enumerate(notes):
        sh.text(238, 128 - i * 5.2, n, 7.5, INK, ha="left", weight="bold" if i == 0 else "normal")

    # title block (bottom right): title row, three data cells, info strip
    bx0, bx1, by0 = SHEET_W - m - 150, SHEET_W - m, m
    y_strip, y_cells, by1 = by0 + 6, by0 + 19, by0 + 34
    for a, b in [((bx0, by0), (bx0, by1)), ((bx0, by1), (bx1, by1)),
                 ((bx0, y_strip), (bx1, y_strip)), ((bx0, y_cells), (bx1, y_cells)),
                 ((bx0 + 75, y_strip), (bx0 + 75, y_cells)),
                 ((bx0 + 112, y_strip), (bx0 + 112, y_cells))]:
        sh.line(a, b, INK, 0.7)
    sh.text(bx0 + 3, by1 - 4.2, PROJECT.upper(), 7, HID, ha="left")
    sh.text(bx0 + 3, by1 - 10.2, TITLE, 12, INK, ha="left", weight="bold")
    cells = [(bx0 + 3, "DWG NO.", f"{DWG_NO}   REV {REV}"),
             (bx0 + 78, "SCALE", SCALE_TEXT),
             (bx0 + 115, "DATE", DATE)]
    for x, k_, v in cells:
        sh.text(x, y_cells - 3.2, k_, 6, HID, ha="left")
        sh.text(x, y_strip + 4.0, v, 9, INK, ha="left", weight="bold")
    sh.text(bx0 + 3, by0 + 3.0, f"DRAWN: {AUTHOR.upper()}   ·   SHEET: ANSI B (11 × 17 in)   ·   "
            "THIRD-ANGLE PROJECTION   ·   UNITS: mm", 6, HID, ha="left")

    OUT.mkdir(parents=True, exist_ok=True)
    pdf, png = OUT / "AFD_flinger_disc_drawing.pdf", OUT / "AFD_flinger_disc_drawing.png"
    sh.fig.savefig(pdf)
    sh.fig.savefig(png, dpi=130)
    return pdf, png


if __name__ == "__main__":
    for p in make_drawing():
        print(f"Saved {p}")
