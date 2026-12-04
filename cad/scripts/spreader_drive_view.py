"""The spreader's drive, turning: step 1 of 2, what each frame is made of.

    cad run cad/scripts/spreader_drive_view.py      # then: python3 cad/scripts/spreader_drive_film.py

The disc motor's pinion turns the sleeve gear; the gear sits on the disc's sleeve, so the disc, its vanes and the
flywheel ring turn with it round the fixed rod. To show the gears, which the cover and the disc hide, the cover and
the disc are lifted along the rod (LIFT), as in the exploded view. Everything else stays where it is on the rod.

The parts come from cad/layout/modules.py. The disc has six vanes, but also four ribs that show through its cone, so
the picture is the same again only after half a turn: FRAMES steps of that half turn make a loop with no jump
(spreader_drive_film.py checks the first frame against the turn's end; a sixth of a turn fails that check). For each
step this script turns the parts, looks at them in isometric view and saves, in cad/previews/:

  _spreader_drive.json   the view, the groups and how each turns, and for every frame the visible edges with hidden
                         lines removed (sharp edges, outlines, smooth edges). 13 MB, not kept in git
  _spreader_drive.npz    every part as triangles, at the first frame

It takes about five minutes.

Nothing here decides how it looks.
"""

import json
import math
import sys
import time
from pathlib import Path

import build123d as bd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "layout"))
sys.path.insert(0, str(ROOT / "cad" / "scripts"))
import modules as mods  # noqa: E402, I001
import rod_feeder as rf  # noqa: E402, I001
from exploded_view import VIEW, polyline, view_map, visible_edges  # noqa: E402, I001

PRE = ROOT / "cad" / "previews"
TURN = -15.0  # degrees the feeder is turned about the rod for this view: the pinion comes to the front
LIFT = {"disc": 200.0, "cover": 95.0}  # mm the disc and the cover are lifted along the rod so the gears show
FRAMES = 90  # steps in one loop: 2 degrees of the disc each
SWEEP = 180.0  # the turn after which the picture repeats: six vanes and four ribs
RATIO = rf.DISC_GEAR_T / rf.DISC_PINION_T  # turns of the pinion for one turn of the disc
# How finely round faces are cut into flat ones: (mm, degrees). A turning part carries its flat faces round with it,
# and the edge between two tints would be seen to creep and jump back as each face passes. Faces as wide as one
# frame's turn land on each other from frame to frame, so the tints stay still.
MESH_TURNING, MESH_STILL = (0.01, SWEEP / FRAMES), (0.05, 5.0)

# group: (parts or part-name starts, what it turns about, turns per turn of the disc, lift)
# The disc turns counter-clockwise seen from above (rod_feeder.py); a gear's partner turns the other way.
GROUPS = {
    "disc": (("spreader", "flywheel_ring", "flywheel_washers", "screw_ring_"), "rod", 1.0, LIFT["disc"]),
    "disc_fixed": (("bearing_upper", "rod_spacer", "rod_collar"), None, 0.0, LIFT["disc"]),
    "cover": (("base_cover", "screw_cover_"), None, 0.0, LIFT["cover"]),
    "gear": (("disc_gear", "disc_magnet_"), "rod", 1.0, 0.0),
    "pinion": (("disc_pinion",), "pinion", -RATIO, 0.0),
    "base": (
        ("base_body", "motor_plate", "disc_motor", "disc_hall", "screw_plate_", "screw_motor_", "bearing_lower"),
        None,
        0.0,
        0.0,
    ),
    "rod": (("rod_lower", "pin_base"), None, 0.0, 0.0),
}
LEFT_OUT = ("cable_", "rod_upper", "hanging_eye", "pin_hub_")  # cables, and the rod above the spreader with its pins


def group_of(label):
    def named(n):  # a name ending in "_" stands for every part whose name starts with it
        return label == n or (n.endswith("_") and label.startswith(n))

    found = [g for g, (names, *_) in GROUPS.items() if any(map(named, names))]
    assert len(found) <= 1, f"{label} is in two groups: {found}"
    return found[0] if found else None


def mesh(shape, fineness):
    verts, tris = shape.tessellate(fineness[0], math.radians(fineness[1]))
    return np.array([tuple(v) for v in verts], dtype=np.float32), np.array(tris, dtype=np.int32).reshape(-1, 3)


def main():
    placed = []  # (group, label, shape at the first frame)
    for module in ("spreader", "base", "rod"):
        for _, label, shape in mods.children(module):
            group = group_of(label)
            if group is None:
                assert label.startswith(LEFT_OUT), f"{label} is in no group and is not one of the parts left out"
                continue
            lift = GROUPS[group][3]
            new = shape.rotate(bd.Axis.Z, TURN).moved(bd.Location((0, 0, lift)))
            new.label = label
            placed.append((group, label, new))
    assert {g for g, *_ in placed} == set(GROUPS), "a group has no parts"

    pinion = next(s for g, _, s in placed if g == "pinion")
    centre = pinion.bounding_box().center()
    axes = {"rod": bd.Axis((0, 0, 0), (0, 0, 1)), "pinion": bd.Axis((centre.X, centre.Y, 0), (0, 0, 1))}
    reach = bd.Vector(centre.X, centre.Y, 0).length  # the two gears' centre distance, for the film's check
    assert abs(SWEEP * RATIO % (360.0 / rf.DISC_PINION_T)) < 1e-9, "the pinion's teeth would jump where the loop joins"
    assert abs(SWEEP % (360.0 / rf.DISC_GEAR_T)) < 1e-9, "the gear's teeth would jump where the loop joins"
    assert abs(SWEEP % (360.0 / rf.VANES)) < 1e-9, "the vanes would jump where the loop joins"

    look_at = bd.Vector(0, 0, 180.0)
    origin = look_at + bd.Vector(*VIEW).normalized() * 5000.0
    o, view_axes = view_map(origin, look_at)

    arrays, parts = {}, []
    for k, (group, label, shape) in enumerate(placed):
        arrays[f"v{k}"], arrays[f"t{k}"] = mesh(shape, MESH_TURNING if GROUPS[group][1] else MESH_STILL)
        parts.append(dict(group=group, label=label))

    frames, started = [], time.time()
    for f in range(FRAMES):
        angle = SWEEP * f / FRAMES
        shapes = []
        for group, _, shape in placed:
            about, rate = GROUPS[group][1], GROUPS[group][2]
            shapes.append(shape.rotate(axes[about], angle * rate) if about else shape)
        found = visible_edges(bd.Compound(children=shapes), origin, look_at)
        frames.append({kind: [p for p in map(polyline, edges) if p] for kind, edges in found.items()})
        count = sum(len(v) for v in frames[-1].values())
        print(f"  frame {f + 1:2}/{FRAMES} at {angle:5.1f} deg: {count} edges, {time.time() - started:.0f} s", flush=True)

    PRE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(PRE / "_spreader_drive.npz", **arrays)
    meta = dict(
        view=dict(direction=VIEW, o=o, axes=view_axes, turn=TURN),
        frames=FRAMES,
        sweep=SWEEP,
        ratio=RATIO,
        lift=LIFT,
        groups={g: dict(about=about, rate=rate, lift=lift) for g, (_, about, rate, lift) in GROUPS.items()},
        pivots=dict(rod=(0.0, 0.0), pinion=(centre.X, centre.Y)),
        centre_distance=reach,
        parts=parts,
        lines=frames,
    )
    (PRE / "_spreader_drive.json").write_text(json.dumps(meta))
    print(f"saved {len(parts)} parts and {FRAMES} frames to cad/previews/_spreader_drive.json and .npz")


if __name__ == "__main__":
    main()
