"""Engineering drawings of the feeder's four modules and its rod: docs/drawings/AFD_module_drawings.pdf

    cad run cad/scripts/module_drawings.py

A2 sheets. For each module: one sheet with its top, front and right views and an isometric view, then one sheet
for each section through the rod's axis, with the main parts named. The rod is on one sheet. Every view is
projected from the models in cad/layout/modules.py and every dimension is measured from their geometry, so the
drawing follows the model.

What these drawings are not: they give no tolerances, the outside views show no hidden lines (the sections show the
inside instead), and the sections are line work without hatching. Nothing has been built from them.
"""

import sys
from pathlib import Path

import build123d as bd
import cad.eng_drawing as _sheet_tool  # noqa: I001
from cad.eng_drawing import Sheet, eng_drawing

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "layout"))
import modules as mods  # noqa: E402, I001
import rod_feeder as rf  # noqa: E402, I001

_project = _sheet_tool._project_to_viewport


def _project_without_specks(shape, origin, up, look_at):
    """The sheet tool's projection, less the edges that project to a point.

    Seen end-on, a cable's bend or the cut edge of a funnel projects to an edge under 0.05 mm long. It would print as
    nothing, and the sheet tool refuses the whole drawing over it ("zero-length entity"). Dropping those edges is
    the only change made to what the tool draws.
    """
    visible, hidden = _project(shape, origin, up, look_at)
    keep = lambda edges: bd.ShapeList(e for e in edges if e.length > 0.05)  # noqa: E731
    return keep(visible), keep(hidden)


_sheet_tool._project_to_viewport = _project_without_specks

AUTHOR, REVISION, DATE = "Lorenzo", "A", "2026-12-03"
W, H = 594.0, 420.0  # A2
COMMON = [
    "MEASURED FROM THE 3D MODEL. NO TOLERANCES. NOT RELEASED FOR MANUFACTURE.",
    "NO HIDDEN LINES IN OUTSIDE VIEWS. SECTIONS NOT HATCHED. CABLES NOT DRAWN.",
]

# what each named part is called on the drawing; a part not listed gets no leader
NAMES = {
    "hopper": {
        "hopper": "HOPPER, 3.0 L",
        "hopper_lid": "LID",
        "fill_cap": "FILL CAP",
    },
    "metering": {
        "metering_body": "HOUSING",
        "metering_top": "TOP PLATE AND BAYS",
        "feed_wheel": "FEED WHEEL, 8 POCKETS",
        "wheel_floor": "WHEEL FLOOR",
        "weigh_tray": "WEIGH TRAY, 4 FUNNELS",
        "shutter": "SHUTTER",
        "wheel_motor": "WHEEL MOTOR, NEMA 17",
        "wheel_pinion": "PINION, 36 TEETH",
        "motor_bay_lid": "MOTOR BAY LID",
        "board_bay_lid": "BOARD BAY LID",
        "controller_board": "CONTROLLER BOARD",
        "esp32_module": "ESP32",
        "battery_pack": "BATTERY PACK",
        "load_cell": "LOAD CELL, 1 kg",
        "power_switch": "POWER SWITCH",
        "shutter_servo": "SHUTTER SERVO",
        "shutter_arm": "SHUTTER ARM",
    },
    "spreader": {
        "spreader": "DISC, CONE, 6 VANES, SLEEVE",
        "disc_gear": "SLEEVE GEAR, 48 TEETH",
        "flywheel_ring": "FLYWHEEL RING, STEEL",
        "bearing_lower": "BEARING 6805-2RS",
        "bearing_upper": "BEARING 6805-2RS",
        "rod_spacer": "SPACER",
        "rod_collar": "COLLAR",
        "disc_magnet_0": "MAGNET, 1 OF 4",
    },
    "base": {
        "base_body": "HOUSING",
        "base_cover": "COVER",
        "motor_plate": "MOTOR PLATE",
        "disc_motor": "DISC MOTOR, POLOLU 37D",
        "disc_pinion": "PINION, 16 TEETH",
        "disc_hall": "HALL SWITCH",
    },
    "rod": {
        "rod_lower": "LOWER ROD",
        "rod_upper": "UPPER ROD",
        "hanging_eye": "HANGING EYE",
    },
}
NUMBERS = {"hopper": "AFD-101", "metering": "AFD-102", "spreader": "AFD-103", "base": "AFD-104", "rod": "AFD-105"}


# ------------------------------------------------------------------ geometry helpers --
def module_shape(module):
    """The module's model without its cables: they cross every view and say nothing a builder needs here."""
    whole = mods.MODELS[module]().shape
    kept = bd.Compound(children=[c for c in whole.children if not c.label.startswith("cable_")])
    kept.label = whole.label
    return kept


def boxes(shape):
    return {c.label: c.bounding_box() for c in shape.children}


def section(shape, turn):
    """The half of the module behind a plane through the rod's axis: turned by `turn` degrees, then y >= 0 kept."""
    kids = []
    for c in shape.children:
        s = (c.rotate(bd.Axis.Z, turn) if turn else c) & rf.HALF()
        if s is None or s.volume < 1e-3:
            continue
        s.label = c.label
        kids.append(s)
    return bd.Compound(children=kids)


def triangle_area(a, b, c):
    """Twice the area of a triangle in the plane y = 0."""
    return abs((b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2]))


def cut_point(part):
    """A point inside the largest face a cut part shows on the plane y = 0, or None if the plane misses it."""
    best, where = 0.0, None
    for face in part.faces():
        box = face.bounding_box()
        if abs(box.min.Y) > 1e-4 or abs(box.max.Y) > 1e-4 or face.area <= best:
            continue
        verts, tris = face.tessellate(0.1)
        if not tris:
            continue
        pts = [tuple(v) for v in verts]
        t = max(tris, key=lambda tri: triangle_area(*(pts[k] for k in tri)))
        best = face.area
        where = (sum(pts[k][0] for k in t) / 3, 0.0, sum(pts[k][2] for k in t) / 3)
    return where


def name_parts(view, cut, names, at, scale, column=22.0, pitch=8.0):
    """Leaders from the named parts' cut faces to two columns of names, left and right of a section view."""
    box = cut.bounding_box()
    cx, cz = (box.min.X + box.max.X) / 2, (box.min.Z + box.max.Z) / 2
    found, missed = {"L": [], "R": []}, []
    for c in cut.children:
        if c.label not in names:
            continue
        p = cut_point(c)
        if p is None:
            missed.append(c.label)
            continue
        found["L" if p[0] < 0 else "R"].append((p, names[c.label]))
    for side, items in found.items():
        items.sort(key=lambda it: -it[0][2])  # top to bottom
        # each name at its part's own height, so the leaders run level; then pushed apart to one line's pitch
        ys = [at[1] + (p[2] - cz) * scale for p, _ in items]
        for k in range(1, len(ys)):
            ys[k] = min(ys[k], ys[k - 1] - pitch)
        for k, (p, text) in enumerate(items):
            px, py = at[0] + (p[0] - cx) * scale, at[1] + (p[2] - cz) * scale
            edge = at[0] + (box.size.X / 2 * scale + column) * (-1 if side == "L" else 1)
            reach = edge - px - (len(text) * 2.2 if side == "L" else 0)  # text runs rightwards from its anchor
            view.note(text, p, offset=(reach, ys[k] - py))
    return missed + [label for label in names if label not in {c.label for c in cut.children}]


def page(module, title, scale, notes, sheet_no=""):
    return Sheet(
        "A2",
        scale=scale,
        title=title,
        part_number=NUMBERS[module] + sheet_no,
        material="RESIN + BOUGHT PARTS",
        revision=REVISION,
        author=AUTHOR,
        notes=notes + COMMON,
        revisions=[(REVISION, DATE, "FIRST ISSUE, FROM cad/layout/modules.py")],
    )


def scale_text(scale):
    return "1:1" if scale == 1 else f"1:{1 / scale:g}"


def span_note(shape):
    box = shape.bounding_box()
    return f"Z = 0 IS THE UNDERSIDE OF THE BASE. THIS MODULE: Z {box.min.Z:.0f} TO {box.max.Z:.0f}."


# ------------------------------------------------------------------------- the sheets --
ISO_SCALES = (1.0, 0.5, 0.4, 0.25, 0.2)


def outside_sheet(module, title, scale, dims, sections):
    """Top over front, right beside front (third angle), and an isometric view in the free corner."""
    shape = module_shape(module)
    box = shape.bounding_box()
    wx, wy, wz = box.size.X * scale, box.size.Y * scale, box.size.Z * scale
    x1, y_front = 72 + wx / 2, 92 + wz / 2
    y_top = y_front + wz / 2 + 38 + wy / 2
    x2 = x1 + wx / 2 + 62 + wy / 2
    # the isometric view in the top right corner, at the largest standard scale that clears the right view
    across, tall = (box.size.X + box.size.Y) * 0.71, (box.size.X + box.size.Y) * 0.41 + box.size.Z * 0.82
    clear = lambda k: W - 24 - across * k >= x2 + wy / 2 + 12 or H - 30 - tall * k >= y_front + wz / 2 + 22  # noqa: E731
    iso = next(k for k in ISO_SCALES if k <= scale and across * k <= 230 and tall * k <= 230 and clear(k))
    iso_at = (W - 24 - across * iso / 2, H - 30 - tall * iso / 2)
    notes = [span_note(shape), f"SECTIONS: {sections}. ISOMETRIC VIEW AT {scale_text(iso)}."]
    sheet = page(module, f"{title}: OUTSIDE", scale, notes, "-1")
    top = sheet.view(shape, "top", at=(x1, y_top), hidden=False)
    front = sheet.view(shape, "front", at=(x1, y_front), hidden=False)
    right = sheet.view(shape, "right", at=(x2, y_front), hidden=False)
    sheet.view(shape, "iso", at=iso_at, label=f"ISOMETRIC  {scale_text(iso)}", hidden=False, scale=iso)
    top.overall()
    front.overall()
    dims(top, front, right, boxes(shape))
    return sheet


def section_sheet(module, title, label, turn, what, scale, dims, sheet_no):
    """One section through the rod's axis, with the named parts it passes through."""
    shape = module_shape(module)
    sheet = page(module, f"{title}: SECTION {label}", scale, [span_note(shape), f"SECTION {label}: {what}."], sheet_no)
    cut = section(shape, turn)
    at = (W / 2 + 15, 240.0)
    sec = sheet.view(cut, "front", at=at, label=f"SECTION {label}", hidden=False)
    dims(sec, boxes(shape))
    missed = name_parts(sec, cut, NAMES[module], at, scale)
    return sheet, set(NAMES[module]) - set(missed)


def rod_sheet():
    """The rod is tall and thin: front, right and section side by side, the top view and the isometric beside them."""
    shape = module_shape("rod")
    box, b, s = shape.bounding_box(), boxes(shape), 0.5
    notes = [span_note(shape), "TOP VIEW 2:1 AND ISOMETRIC 1:5 ARE NOT IN LINE WITH THE OTHER VIEWS."]
    sheet = page("rod", "ROD AND HANGING EYE", s, notes)
    y_row = 90 + box.size.Z * s / 2
    front = sheet.view(shape, "front", at=(200, y_row), hidden=False)  # clear of the notes in the bottom left corner
    sheet.view(shape, "right", at=(275, y_row), hidden=False)
    cut = section(shape, 0.0)
    sec = sheet.view(cut, "front", at=(340, y_row), label="SECTION A-A", hidden=False)
    sheet.view(shape, "top", at=(W - 62, H - 90), label="TOP  2:1", hidden=False, scale=2.0)
    sheet.view(shape, "iso", at=(W - 62, 200), label="ISOMETRIC  1:5", hidden=False, scale=0.2)
    lower, upper, eye = b["rod_lower"], b["rod_upper"], b["hanging_eye"]
    front.dim((eye.min.X, 0, box.min.Z), (eye.min.X, 0, box.max.Z), offset=-20)  # the whole length
    for part in (lower, upper, eye):  # the three printed lengths
        front.dim((part.max.X, 0, part.min.Z), (part.max.X, 0, part.max.Z), offset=20)
    for pin in ("pin_base", "pin_hub_lower", "pin_hub_upper"):
        z = (b[pin].min.Z + b[pin].max.Z) / 2
        text = f"CROSS PIN 4 x 35 AT Z {z:.0f}"
        front.note(text, (b[pin].min.X, b[pin].min.Y, z), offset=(-34 - 2.2 * len(text), 6))
    half = rf.ROD_OD / 2
    sec.note("HANGING EYE", (eye.max.X, 0, (eye.min.Z + eye.max.Z) / 2), offset=(22, 0))
    size = f"OUTSIDE {rf.ROD_OD:g}, BORE {rf.ROD_BORE:g}"
    sec.note(f"UPPER ROD, {size}", (half, 0, upper.min.Z + 0.6 * upper.size.Z), offset=(22, 0))
    sec.note(f"LOWER ROD, {size}", (half, 0, lower.min.Z + 0.5 * lower.size.Z), offset=(22, 0))
    sec.note("THE TWO LENGTHS MEET INSIDE THE METERING HUB", (half, 0, upper.min.Z), offset=(22, -8))
    return sheet


def no_dims(*_):
    pass


def hopper_outside(top, front, right, b):
    body, cap = b["hopper"], b["fill_cap"]
    right.dim((0, body.max.Y, body.min.Z), (0, body.max.Y, body.max.Z))  # the bucket without its lid
    top.diameter(((cap.min.X + cap.max.X) / 2, (cap.min.Y + cap.max.Y) / 2, cap.max.Z), cap.size.X / 2, angle=200)


def hopper_section(sec, b):
    body = b["hopper"]
    sec.dim((rf.SLOT_R0, 0, body.min.Z), (rf.SLOT_R1, 0, body.min.Z), offset=-16)  # an inlet slot, along the radius
    sec.dim((-rf.SLOT_R1, 0, body.min.Z), (rf.SLOT_R1, 0, body.min.Z), offset=-30)  # across the two slots' outer ends


def metering_outside(top, front, right, b):
    body = b["metering_body"]
    right.dim((0, body.min.Y, body.min.Z), (0, body.max.Y, body.min.Z))  # the housing's diameter
    right.dim((0, body.max.Y, body.min.Z), (0, body.max.Y, body.max.Z))  # and its height


def metering_bays(sec, b):
    wheel = b["feed_wheel"]
    sec.dim((wheel.min.X, 0, wheel.min.Z), (wheel.max.X, 0, wheel.min.Z), offset=-80)  # the wheel, over its rim gear


def metering_funnels(sec, b):
    tray, shutter = b["weigh_tray"], b["shutter"]
    sec.dim((shutter.min.X, 0, shutter.min.Z), (shutter.max.X, 0, shutter.min.Z), offset=-40)  # the shutter
    sec.dim((tray.min.X, 0, tray.min.Z), (tray.max.X, 0, tray.min.Z), offset=-54)  # the tray
    r, half = rf.PORT_R, rf.PORT_D / 2
    sec.dim((r - half, 0, tray.min.Z), (r + half, 0, tray.min.Z), offset=-26)  # one funnel's mouth


def spreader_outside(top, front, right, b):
    disc = b["spreader"]
    top.diameter((0, 0, disc.max.Z), rf.SLEEVE_OUT, angle=35)  # the sleeve
    right.dim((0, disc.max.Y, disc.min.Z), (0, disc.max.Y, disc.max.Z))  # the printed part's height


def spreader_section(sec, b):
    ring, disc = b["flywheel_ring"], b["spreader"]
    sec.dim((-rf.FLY_IN, 0, ring.min.Z), (rf.FLY_IN, 0, ring.min.Z), offset=-34)  # the ring's bore
    sec.dim((ring.min.X, 0, ring.min.Z), (ring.max.X, 0, ring.min.Z), offset=-46)  # and its outside
    sec.dim((disc.min.X, 0, rf.DISC_Z), (disc.max.X, 0, rf.DISC_Z), offset=-58)  # the disc
    floor = rf.DISC_Z + rf.DISC_FLOOR
    sec.dim((-rf.CONE_R, 0, floor), (rf.CONE_R, 0, floor), offset=95)  # the cone's foot


def base_section(sec, b):
    body, plate, pinion = b["base_body"], b["motor_plate"], b["disc_pinion"]
    sec.dim((body.min.X, 0, body.min.Z), (body.min.X, 0, plate.min.Z), offset=-18)  # up to the motor plate's underside
    sec.dim((body.min.X, 0, body.min.Z), (body.max.X, 0, body.min.Z), offset=-18)  # the housing
    axis = (pinion.min.X + pinion.max.X) / 2
    sec.dim((0, 0, pinion.max.Z), (axis, 0, pinion.max.Z), offset=30)  # rod axis to the pinion's axis


@eng_drawing(out="../../docs/drawings/AFD_module_drawings.pdf")
def module_drawings():
    sheets, named = [], {m: set() for m in NAMES}

    def sections(module, title, scale, plan):
        for k, (label, turn, what, dims) in enumerate(plan):
            sheet, found = section_sheet(module, title, label, turn, what, scale, dims, f"-{k + 2}")
            sheets.append(sheet)
            named[module] |= found

    sheets.append(outside_sheet("hopper", "HOPPER", 0.5, hopper_outside, "A-A ON SHEET 2"))
    sections("hopper", "HOPPER", 0.5, [("A-A", 90.0, "THROUGH TWO INLET SLOTS AND THE FILL CAP", hopper_section)])

    sheets.append(outside_sheet("metering", "METERING MODULE", 0.5, metering_outside, "A-A TO D-D ON SHEETS 4 TO 7"))
    sections(
        "metering",
        "METERING MODULE",
        1.0,
        [
            ("A-A", -rf.BAY_DEG, "ALONG THE CABLE CHANNEL, THROUGH BOTH BAYS (22.5 DEG)", metering_bays),
            ("B-B", -45.0, "THROUGH TWO FUNNELS AND THEIR OUTLETS (45 DEG)", metering_funnels),
            ("C-C", 0.0, "THROUGH TWO INLET SLOTS AND THE LOAD CELL (0 DEG)", no_dims),
            ("D-D", -90.0, "THROUGH TWO INLET SLOTS AND THE SERVO (90 DEG)", no_dims),
        ],
    )

    sheets.append(outside_sheet("spreader", "SPREADER", 0.5, spreader_outside, "A-A ON SHEET 9"))
    sections("spreader", "SPREADER", 1.0, [("A-A", 0.0, "THROUGH TWO OF THE GEAR'S MAGNETS", spreader_section)])

    sheets.append(outside_sheet("base", "BASE", 1.0, no_dims, "A-A ON SHEET 11"))
    sections("base", "BASE", 1.0, [("A-A", 0.0, "THROUGH THE DISC MOTOR AND ITS HALL SWITCH", base_section)])

    sheets.append(rod_sheet())
    for module, names in NAMES.items():
        missed = sorted(set(names) - named[module]) if module != "rod" else []
        if missed:
            print(f"  {module}: no section passes through {', '.join(missed)}; not named on the drawing")
    return sheets


if __name__ == "__main__":
    module_drawings()
