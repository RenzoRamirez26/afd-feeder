"""Exploded view of the whole feeder, step 1 of 2: what the drawing is made of.

    cad run cad/scripts/exploded_view.py        # then: python3 cad/scripts/exploded_sheet.py

The parts and where each one goes when the feeder is pulled apart come from cad/layout/modules.py (LEVELS and the
model afd_exploded_view). This script looks at that arrangement in isometric view and saves, in cad/previews/:

  _exploded.json   the view; for each module its visible edges with hidden lines removed, sorted into sharp edges,
                   outlines and smooth edges (where a curved face runs into a flat one); the name of every level
  _exploded.npz    every part as triangles, pulled apart for the main drawing and assembled for the small key

exploded_sheet.py turns those into the sheet. Nothing here decides how it looks.
"""

import json
import sys
from pathlib import Path

import build123d as bd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "layout"))
import modules as mods  # noqa: E402, I001
import rod_feeder as rf  # noqa: E402, I001

PRE = ROOT / "cad" / "previews"
VIEW = (1.0, -1.0, 1.0)  # isometric: from the front right, looking down
UP = (0.0, 0.0, 1.0)
MESH_MM, MESH_RAD = 0.25, 0.25  # how finely curved faces are cut into triangles


def projector(origin, look_at):
    from OCP.gp import gp_Ax1, gp_Ax2
    from OCP.HLRAlgo import HLRAlgo_Projector

    camera = gp_Ax2()
    direction = (bd.Vector(origin) - bd.Vector(look_at)).normalized()
    camera.SetAxis(gp_Ax1(bd.Vector(origin).to_pnt(), direction.to_dir()))
    camera.SetYDirection(bd.Vector(UP).normalized().to_dir())
    return HLRAlgo_Projector(camera)


def visible_edges(shape, origin, look_at):
    """Hidden-line removal. Returns {"sharp": [...], "outline": [...], "smooth": [...]} of edges on the view plane."""
    from build123d.topology import downcast
    from OCP.BRepLib import BRepLib
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.TopAbs import TopAbs_ShapeEnum
    from OCP.TopExp import TopExp_Explorer

    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(projector(origin, look_at))
    hlr.Update()
    hlr.Hide()
    found = HLRBRep_HLRToShape(hlr)

    def edges(compound):
        out = []
        if compound is None or compound.IsNull():
            return out
        explorer = TopExp_Explorer(downcast(compound), TopAbs_ShapeEnum.TopAbs_EDGE)
        while explorer.More():
            edge = downcast(explorer.Current())
            BRepLib.BuildCurves3d_s(edge, 1e-9)  # the curve is 2D only until this; reading it would crash
            out.append(bd.Edge(edge))
            explorer.Next()
        return out

    return dict(sharp=edges(found.VCompound()), outline=edges(found.OutLineVCompound()), smooth=edges(found.Rg1LineVCompound()))


def polyline(edge):
    """Points along a projected edge, close enough that a curve looks smooth; None for a speck seen end-on."""
    if edge.length < 0.05:
        return None
    if edge.geom_type == bd.GeomType.LINE:
        pts = [edge @ 0, edge @ 1]
    else:
        n = max(6, min(200, int(edge.length / 1.2) + 2))
        pts = [edge @ (k / (n - 1)) for k in range(n)]
    return [(round(p.X, 2), round(p.Y, 2)) for p in pts]


def view_map(origin, look_at):
    """The view's own map from model to view plane, recovered from three unit lines: (origin image, three axis images)."""
    images = []
    for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        found = visible_edges(bd.Edge.make_line((0, 0, 0), axis), origin, look_at)
        edge = (found["sharp"] + found["outline"] + found["smooth"])[0]
        a, b = edge @ 0, edge @ 1
        images.append(((a.X, a.Y), (b.X, b.Y)))
    ends = [p for pair in images for p in pair]
    o = max(ends, key=lambda p: sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) < 1e-6 for q in ends))
    axes = [(b if abs(a[0] - o[0]) + abs(a[1] - o[1]) < 1e-6 else a) for a, b in images]
    return o, [(e[0] - o[0], e[1] - o[1]) for e in axes]


def mesh(shape):
    verts, tris = shape.tessellate(MESH_MM, MESH_RAD)
    return np.array([tuple(v) for v in verts], dtype=np.float32), np.array(tris, dtype=np.int32).reshape(-1, 3)


def main():
    tree = mods.afd_exploded_view().shape  # module > level > part, built and kept by the cad server
    centre = tree.bounding_box().center()
    origin = centre + bd.Vector(*VIEW).normalized() * 5000.0
    o, axes = view_map(origin, centre)

    group_of = {label: group for module in rf.MODULES for group, label, _ in mods.children(module)}
    arrays, parts, lines, levels = {}, [], {}, []
    for branch in tree.children:
        module = branch.label
        found = visible_edges(branch, origin, centre)
        lines[module] = {kind: [p for p in map(polyline, edges) if p] for kind, edges in found.items()}
        print(f"  {module:9} " + ", ".join(f"{len(v)} {k}" for k, v in lines[module].items()), flush=True)
        for level in branch.children:
            levels.append(dict(module=module, name=level.label[3:], parts=[p.label for p in level.children]))
            for part in level.children:
                k = len(parts)
                arrays[f"v{k}"], arrays[f"t{k}"] = mesh(part)
                parts.append(dict(module=module, level=len(levels) - 1, label=part.label, group=group_of[part.label]))

    key = []  # the same parts where they sit on the rod, turned the same way, for the small assembled view
    for module in rf.MODULES:
        for group, label, shape in mods.children(module):
            if group == "Cables":
                continue
            k = len(key)
            arrays[f"kv{k}"], arrays[f"kt{k}"] = mesh(shape.rotate(bd.Axis.Z, mods.VIEW_TURN))
            key.append(dict(module=module, label=label, group=group))

    PRE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(PRE / "_exploded.npz", **arrays)
    meta = dict(
        view=dict(direction=VIEW, o=o, axes=axes, turn=mods.VIEW_TURN),
        columns=mods.COLUMNS,
        parts=parts,
        levels=levels,
        key=key,
        lines=lines,
    )
    (PRE / "_exploded.json").write_text(json.dumps(meta))
    triangles = sum(len(arrays[f"t{k}"]) for k in range(len(parts)))
    print(f"saved {len(parts)} parts in {len(levels)} levels, {triangles} triangles, to cad/previews/_exploded.json and .npz")


if __name__ == "__main__":
    main()
