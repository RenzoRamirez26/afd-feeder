"""AFD feeder: its four modules and the rod, each as a 3D model of its own, and the whole feeder exploded.

    cad run cad/layout/modules.py      # builds them, checks them, writes STEP and GLB files to cad/exports/modules
                                       # (the STEP files are not kept in git: 24 MB that this command makes again)

Nothing is drawn here. Every part comes from rod_feeder.py's build, which runs all its checks first, and is sorted
into the module whose function made it (screws, pins, magnets and bought parts included):

  afd_hopper     the bucket with its floor, lid and fill cap
  afd_metering   housing, feed wheel and its floor, weigh tray, shutter, top plate with the two sealed bays, and
                 what is inside them: wheel motor and pinion, load cell, servo and linkage, battery, board, switch
  afd_spreader   disc with cone and vanes, sleeve gear, two bearings, flywheel ring
  afd_base       housing, cover, motor plate, disc motor and pinion, Hall switch
  afd_rod        the hollow rod in its printed lengths, the hanging eye, the cross pins, the cable down the bore
  afd_exploded   all of it but the cables, pulled apart along the rod: the modules, then the main parts inside
                 each (LEVELS). afd_exploded_view is the same, turned to the side the exploded drawing looks at

Each model keeps its place on the rod: z = 0 is the underside of the base, as in the full feeder, so the five
models laid over one another are the feeder again. The script stops if a part is in no module or in two, if the
five together are not exactly the full feeder's parts, or if a part other than a screw, pin, magnet or cable is
missing from the exploded levels.
"""

import sys
from pathlib import Path

import build123d as bd
from cad.build123d import memo

from cad import model

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rod_feeder as rf  # noqa: E402, I001

OUT = HERE.parent / "exports" / "modules"
TITLES = {
    "hopper": "Hopper",
    "metering": "Metering and its electronics",
    "spreader": "Spreader",
    "base": "Base: the disc's drive",
    "rod": "Rod",
}


@memo
def feeder_parts():
    """Every part of the feeder, checked, keyed "module|group|label". One build serves all six models."""
    solids, _, info = rf.build()
    return {f"{info['owner'][s.label]}|{s.group}|{s.label}": s for s in solids}


def parts_of(module=None):
    """[(module, group, label, shape)] with labels and colours set, for one module or for all."""
    out = []
    for key, shape in feeder_parts().items():
        owner, group, label = key.split("|")
        if module in (None, owner):
            shape.label, shape.color = label, bd.Color(rf.GROUPS[group])
            out.append((owner, group, label, shape))
    return out


def compound(items, label):
    asm = bd.Compound(children=[shape for *_, shape in items])
    asm.label = label
    return asm


@model
def afd_hopper():
    return compound(parts_of("hopper"), "afd_hopper")


@model
def afd_metering():
    return compound(parts_of("metering"), "afd_metering")


@model
def afd_spreader():
    return compound(parts_of("spreader"), "afd_spreader")


@model
def afd_base():
    return compound(parts_of("base"), "afd_base")


@model
def afd_rod():
    return compound(parts_of("rod"), "afd_rod")


rod_feeder_model = rf.rod_feeder  # the whole feeder, to compare the modules against

MODELS = {"hopper": afd_hopper, "metering": afd_metering, "spreader": afd_spreader, "base": afd_base, "rod": afd_rod}

# ---------------------------------------------------------------------------------------------- exploded --
# The order parts come apart in, top to bottom, module by module. Each entry is one level: the parts in it keep
# their places to one another and move as one. Screws, pins and magnets go with the part they sit in; cables are
# left out. (name on the drawing, [parts])
LEVELS = {
    "hopper": [
        ("Fill cap", ["fill_cap"]),
        ("Lid", ["hopper_lid"]),
        ("Hopper, 3.0 L to the refill mark", ["hopper"]),
    ],
    "metering": [
        ("Bay lids and gaskets", ["board_bay_lid", "motor_bay_lid", "board_bay_gasket", "motor_bay_gasket"]),
        (
            "Battery, controller board with ESP32 and regulator, fuse; wheel motor",
            ["battery_pack", "controller_board", "esp32_module", "regulator", "fuse_holder", "wheel_motor"],
        ),
        (
            "Top plate with the two bays, power switch and charging port",
            ["metering_top", "charge_port", "port_cap", "power_switch", "hall_switch"],
        ),
        ("Feed wheel, 8 pockets, and the motor's pinion", ["feed_wheel", "wheel_pinion"]),
        ("Wheel floor", ["wheel_floor"]),
        (
            "Weigh tray, 4 funnels, with the shutter's servo and linkage",
            ["weigh_tray", "shutter_servo", "servo_horn", "shutter_arm", "shutter_link"],
        ),
        ("Shutter", ["shutter"]),
        ("Load cell, 1 kg", ["load_cell"]),
        ("Housing", ["metering_body"]),
    ],
    "spreader": [
        ("Collar", ["rod_collar"]),
        ("Bearing 6805-2RS", ["bearing_upper"]),
        ("Spacer", ["rod_spacer"]),
        ("Disc with cone, six vanes and sleeve", ["spreader"]),
        ("Flywheel ring, steel, on six screws", ["flywheel_ring", "flywheel_washers"]),
        ("Sleeve gear, 48 teeth, 4 magnets", ["disc_gear"]),
        ("Bearing 6805-2RS", ["bearing_lower"]),
    ],
    "base": [
        ("Cover", ["base_cover"]),
        ("Pinion, 16 teeth", ["disc_pinion"]),
        ("Motor plate and Hall switch", ["motor_plate", "disc_hall"]),
        ("Disc motor, geared", ["disc_motor"]),
        ("Housing, pinned to the rod", ["base_body"]),
    ],
    "rod": [
        ("Hanging eye", ["hanging_eye"]),
        ("Upper rod", ["rod_upper"]),
        ("Lower rod", ["rod_lower"]),
    ],
}
SMALL = ("screw_", "pin_", "magnet_", "disc_magnet_")  # these go with the nearest part of their own module
COLUMNS = (("hopper", "metering"), ("spreader", "base"), ("rod",))  # side by side, so the sheet is not far taller than wide
GAP, MODULE_GAP, COLUMN_GAP = 30.0, 180.0, 430.0  # between levels at least, between modules in a column, between columns
GAP_SHARE = 0.3  # ... and between two levels, this share of the wider one's width, so a wide plate does not hide the next


def children(module):
    """A built module's parts as [(group, label, shape)], read back from its model: quick, and the same in any script."""
    by_colour = {tuple(round(v, 2) for v in tuple(bd.Color(c))[:3]): g for g, c in rf.GROUPS.items()}
    out = []
    for c in MODELS[module]().shape.children:
        group = by_colour[tuple(round(v, 2) for v in tuple(c.color)[:3])]
        out.append((group, c.label, c))
    return out


def report():
    """Checks the sorting and prints one line per module, measured from the built models."""
    seen = []
    for module in rf.MODULES:
        items = children(module)
        assert items, f"{module} has no parts"
        seen += [label for _, label, _ in items]
        box = bd.Compound(children=[shape for *_, shape in items]).bounding_box()
        printed = [i for i in items if i[0] not in rf.NOT_PRINTED]
        bought = sum(i[0] == "Bought parts" for i in items)
        screws = sum(i[0] == "Screws and pins" for i in items)
        resin = sum(i[2].volume for i in printed) / 1000
        print(
            f"  {module:9} {len(items):3} parts: {len(printed)} printed ({resin:.0f} cm3), {bought} bought, "
            f"{screws} screws and pins; "
            f"{box.size.X:.0f} x {box.size.Y:.0f} x {box.size.Z:.0f} mm, z {box.min.Z:.0f} to {box.max.Z:.0f}"
        )
    assert len(seen) == len(set(seen)), "a part is in two modules"
    return seen


def exploded(turn=0.0):
    """The feeder pulled apart, as a tree: module > level > part, each part moved to its exploded place.

    turn: degrees to turn the feeder about the rod before it is pulled apart, to pick the side a drawing looks at.
    Columns stand side by side along (1, 1, 0), which is level and square to the isometric view, with their tops in
    line. In a column each level sits above the one below by GAP or by GAP_SHARE of the wider one's width, whichever
    is more, and by MODULE_GAP between modules: far enough that no two modules overlap in the isometric view, which
    exploded_view.py checks.
    A level's label is its place in its module and its name: "03 Top plate ...".
    """
    tree = []
    for col, modules in enumerate(COLUMNS):
        levels = []  # this column, top to bottom: (module, name, [(label, shape)])
        for module in modules:
            items = {
                label: (shape.rotate(bd.Axis.Z, turn) if turn else shape)
                for group, label, shape in children(module)
                if group != "Cables"
            }
            small = {label: shape for label, shape in items.items() if label.startswith(SMALL)}
            big = {label: shape for label, shape in items.items() if label not in small}
            listed = [label for _, labels in LEVELS[module] for label in labels]
            assert sorted(listed) == sorted(big), f"{module}: levels and parts differ: {set(listed) ^ set(big)}"
            home = {}  # each small part goes with the big part it is nearest to, the higher one if two touch it
            for label, shape in small.items():
                near = sorted(big, key=lambda b: (round(shape.distance(big[b]), 2), -big[b].bounding_box().max.Z))
                home.setdefault(near[0], []).append(label)
            for k, (name, labels) in enumerate(LEVELS[module]):
                with_small = labels + [s for label in labels for s in home.get(label, [])]
                levels.append((module, f"{k + 1:02d} {name}", [(label, items[label]) for label in with_small]))
        z = 0.0  # stack from the bottom up, each level's underside GAP above the top of the one below
        moved = []
        def width(members):
            box = bd.Compound(children=[shape for _, shape in members]).bounding_box()
            return max(box.size.X, box.size.Y)

        for k in range(len(levels) - 1, -1, -1):
            module, name, members = levels[k]
            lo = min(shape.bounding_box().min.Z for _, shape in members)
            hi = max(shape.bounding_box().max.Z for _, shape in members)
            moved.append((module, name, members, z - lo, z + hi - lo))
            gap = 0.0
            if k and levels[k - 1][0] != module:
                gap = MODULE_GAP
            elif k:
                gap = max(GAP, GAP_SHARE * max(width(members), width(levels[k - 1][2])))
            z += hi - lo + gap
        top = max(m[4] for m in moved)
        side = col * COLUMN_GAP / 2**0.5
        for module in modules:
            kids = []
            for owner, name, members, dz, _ in reversed(moved):
                if owner != module:
                    continue
                parts = []
                for label, shape in members:
                    new = shape.moved(bd.Location((side, side, dz - top)))  # the columns' tops in line, at z = 0
                    new.label, new.color = label, shape.color
                    parts.append(new)
                level = bd.Compound(children=parts)
                level.label = name
                kids.append(level)
            branch = bd.Compound(children=kids)
            branch.label = module
            tree.append(branch)
    whole = bd.Compound(children=tree)
    return whole


VIEW_TURN = 30.0  # the side the exploded drawing looks at: turned so the two bays do not hide the top plate


@model
def afd_exploded():
    """Pulled apart, as it stands on the rod."""
    whole = exploded()
    whole.label = "afd_exploded"
    return whole


@model
def afd_exploded_view():
    """Pulled apart and turned to the side the exploded drawing looks at (cad/scripts/exploded_view.py)."""
    whole = exploded(turn=VIEW_TURN)
    whole.label = "afd_exploded_view"
    return whole


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, make in MODELS.items():
        make().export(str(OUT / f"afd_{name}.step"), str(OUT / f"afd_{name}.glb"))
    labels = report()
    feed = ("hopper_feed", "feed_in_pockets", "feed_in_tray")  # the feed drawn in the full model is not a part
    whole = [s.label for s in rod_feeder_model().shape.children if s.label not in feed]
    assert sorted(labels) == sorted(whole), f"the modules are not the feeder's parts: {set(labels) ^ set(whole)}"
    print(f"MODULES: {len(labels)} parts in {len(rf.MODULES)} modules, each in exactly one, and together the whole feeder")
    afd_exploded().export(str(OUT / "afd_exploded.glb"))  # to look at; its STEP would be 23 MB of the same parts
    afd_exploded_view()
