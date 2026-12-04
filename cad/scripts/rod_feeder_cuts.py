"""Cut the rod feeder with four planes and save the cut faces as flat outlines: cad/previews/_rod_feeder_cuts.json

    cad run cad/scripts/rod_feeder_cuts.py       # then: python3 cad/scripts/rod_feeder_sheet.py

A-A: vertical, through two inlet slots (0-180 deg).   B-B: vertical, through two outlet slots (45-225 deg).
K-K: vertical, along the cable channel and through both bays (22.5-202.5 deg).
P:   parallel to K-K, through the charging port and the switch.     H: parallel to K-K, through the Hall switch.
C-C: level, through the feed wheel.                   D-D: level, through the weigh tray.
Each face is saved as triangles (to fill) and edge lines (to outline), with its area and centre for the callouts.
"""

import json
import sys
from pathlib import Path

import build123d as bd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "layout"))
import rod_feeder as rf  # noqa: E402


def faces_of(shape, plane, turn):
    s = shape.rotate(bd.Axis.Z, turn) if turn else shape
    try:
        return bd.section(s, section_by=plane).faces()
    except Exception:
        return []


def cut(parts, plane, turn, axes):
    i, j = axes
    out = []
    for p in parts:
        for f in faces_of(p, plane, turn):
            if f.area < 0.5:
                continue
            verts, tris = f.tessellate(0.05)
            pts = [(round(tuple(v)[i], 2), round(tuple(v)[j], 2)) for v in verts]
            lines = []
            for e in f.edges():
                n = 2 if e.geom_type == bd.GeomType.LINE else 24
                at = [tuple(e @ (k / (n - 1))) for k in range(n)]
                lines.append([(round(q[i], 2), round(q[j], 2)) for q in at])
            c = tuple(f.center())
            out.append(
                dict(
                    label=p.label,
                    group=p.group,
                    color=p.color_hex,
                    pts=pts,
                    tris=[list(t) for t in tris],
                    lines=lines,
                    area=round(f.area, 1),
                    centre=(round(c[i], 1), round(c[j], 1)),
                )
            )
    return out


def main():
    solids, feed, info = rf.build()
    parts = solids + feed
    for p in parts:
        p.color_hex = rf.GROUPS[p.group]
    z_wheel, z_tray = rf.MET_Z + 56.3 + rf.WHEEL_H / 2, rf.MET_Z + 14 + rf.TRAY_H * 0.55
    names = (
        "SLOT_DEG",
        "SLOT_R0",
        "SLOT_R1",
        "FLOOR_HOLE_D",
        "PELLET_MIN",
        "PELLET_MAX",
        "PORT_D",
        "PORT_R",
        "MET_Z",
        "MET_H",
        "HOP_Z",
        "HOP_H",
        "DISC_R",
        "DISC_Z",
        "BASE_H",
        "WHEEL_H",
        "ROD_OD",
        "ROD_BORE",
        "ROD_TOP",
        "MET_R",
        "HOP_R",
        "PLATE_T",
        "BAY_DEG",
        "MOTOR_DEG",
        "PIN_R",
        "HORN",
        "LINK",
        "SERVO_AT",
        "PIN_CLOSED",
        "PIN_OPEN",
        "HUB_R",
        "VANES",
        "VANE_H",
        "VANE_T",
        "VANE_R0",
        "VANE_R1",
        "VANE_LAG_DEG",
        "CONE_R",
        "CONE_DEG",
        "SLEEVE_OUT",
        "SLEEVE_IN",
        "DISC_FLOOR",
        "HALL_AT",
        "HALL_DEG",
        "MAGNET",
        "BAY_DEPTH",
        "PORT_Y",
        "PORT_DROP",
        "SWITCH_Y",
        "SWITCH_DROP",
        "SWITCH",
        "SWITCH_BUMP",
        "SWITCH_HOOD",
        "JACK",
        "HOOD",
        "BAY_INSIDE_H",
        "BATTERY",
        "CELL",
    )
    data = dict(
        info={
            k: ({n: round(g, 2) for n, g in v.items()} if isinstance(v, dict) else round(v, 2))
            for k, v in info.items()
            if k != "owner"  # which module each part belongs to: for cad/layout/modules.py, not for the sheets
        },
        const={k: getattr(rf, k) for k in names},
        cables={k: [[round(v, 2) for v in pt] for pt in pts] for k, (pts, _) in rf.cable_routes().items()},
        linkage=dict(closed=rf.linkage(rf.PIN_CLOSED), open=rf.linkage(rf.PIN_OPEN)),
        z_wheel=z_wheel,
        z_tray=z_tray,
        A=cut(parts, bd.Plane.XZ, 0, (0, 2)),
        B=cut(parts, bd.Plane.XZ, -45, (0, 2)),
        K=cut(parts, bd.Plane.XZ, -rf.BAY_DEG, (0, 2)),
        P=cut(parts, bd.Plane.XZ.offset(-rf.PORT_Y), -rf.BAY_DEG, (0, 2)),
        S=cut(parts, bd.Plane.XZ.offset(-rf.SWITCH_Y), -rf.BAY_DEG, (0, 2)),
        H=cut(parts, bd.Plane.XZ.offset(-rf.HALL_AT[1]), -rf.BAY_DEG, (0, 2)),
        C=cut(parts, bd.Plane.XY.offset(z_wheel), 0, (0, 1)),
        D=cut(parts, bd.Plane.XY.offset(z_tray), 0, (0, 1)),
    )
    printed = [p for p in solids if p.group not in ("Bought parts", "Screws and pins", "Seals", "Cables")]
    misfits = [p.label for p in printed if "does not fit" in rf.print_fit(p)]
    print(f"print fit: {len(printed)} printed parts,", f"DO NOT FIT: {misfits}" if misfits else "all fit the Form 3L")
    path = ROOT / "cad" / "previews" / "_rod_feeder_cuts.json"
    path.write_text(json.dumps(data))
    for k in "ABKPSHCD":
        print(f"cut {k}: {len(data[k])} faces from {len({f['label'] for f in data[k]})} parts")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
