"""Exploded view of the whole feeder, step 2 of 2: the sheet.

    cad run cad/scripts/exploded_view.py        # step 1: edges and triangles, into cad/previews/_exploded.*
    python3 cad/scripts/exploded_sheet.py       # step 2: this file, plain Python, no CAD kernel
    python3 cad/scripts/exploded_sheet.py parts # ... or one variant: feed, electronics, names, housings, volume, parts

Writes docs/drawings/AFD_exploded_view.svg, .pdf and .png. The SVG is 1:2 at full size and opens in Illustrator
with named layers: paper, fill, lines-hairline, lines-medium, lines-projection, lines-profile, annotation,
key-assembled, title-block.

The drawing is about one thing: the path a portion of feed takes through the feeder (v3, see
docs/design/exploded_view.md). So:
  the parts the feed touches are drawn in navy with flat tints and white top faces; every other part is grey;
  the feed's path is the only warm colour: a translucent amber band from the fill cap to the spreader's vanes;
  three line weights (hairline for creases, medium where one part ends in front of another, a heavy profile round
  each level, lighter for the grey parts); a dashed outline of each module, the ghost of where a part sits on the
  one below, a dash-dot line for the rod's axis; numbered lowercase labels, warm for the parts on the feed's path;
  three type sizes; no hatch, texture or shadow.

How: the triangles are drawn into a depth buffer to learn, for every point of the sheet, which part and which face is
in front. Flat fills are traced from that. The lines are the exact hidden-line edges from step 1; the buffer only
decides each one's weight. Where the text says a number, the number is read from cad/layout/rod_feeder.py.
"""

import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[2]
PRE, OUT = ROOT / "cad" / "previews", ROOT / "docs" / "drawings"
sys.path.insert(0, str(ROOT / "cad" / "layout"))


def model_facts():
    """The numbers the labels quote, read from the model's source without loading the CAD kernel."""
    import ast

    facts = {}

    def keep(name, value):
        try:
            facts[name.id] = ast.literal_eval(value)
        except (ValueError, SyntaxError, AttributeError):
            pass  # worked out from other numbers: not a fact to quote

    for node in ast.parse((ROOT / "cad" / "layout" / "rod_feeder.py").read_text()).body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            continue
        target = node.targets[0]
        if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple) and len(target.elts) == len(node.value.elts):
            for name, value in zip(target.elts, node.value.elts, strict=True):
                keep(name, value)
        else:
            keep(target, node.value)
    return facts


F = model_facts()

# ---------------------------------------------------------------------------------------------------- house style
NAVY, PAPER, WHITE = "#1e3558", "#f3f0e8", "#ffffff"
FEED, ACC_TEXT = "#e8952f", "#9a520b"  # the feed's colour, and the darker orange that text needs on paper
STONE = "#8c8a84"  # the warm grey of the parts off the feed's path


def mix(a, b, p):
    """Colour a moved the share p towards colour b."""
    ca, cb = (tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * p):02x}" for x, y in zip(ca, cb, strict=True))


def tint(p, base=WHITE):
    return mix(base, NAVY, p)


STEEL = (WHITE, tint(0.07), tint(0.14), tint(0.24), tint(0.36))  # top face, then side faces from lit to shaded
GREY = (mix(WHITE, PAPER, 0.7), mix(WHITE, STONE, 0.12), mix(WHITE, STONE, 0.2), mix(WHITE, STONE, 0.3), mix(WHITE, STONE, 0.42))
MUTED = mix(NAVY, PAPER, 0.3)
OFF_LINE = mix(NAVY, PAPER, 0.5)  # lines of the grey parts
GHOST = mix(NAVY, PAPER, 0.4)  # where a part sits on the one below
HAIR, MEDIUM, PROFILE, PROFILE_OFF = 0.5, 1.0, 2.4, 1.4  # line weights, px
FEED_W, FEED_OPACITY = 13.0, 0.55  # the feed's band: width in px, and how much of the drawing shows through it
TITLE, NAME, SMALL = 72, 26, 18  # the three type sizes, px
FONT = "Inter,'Helvetica Neue',Helvetica,Arial,sans-serif"

S = 1.5  # sheet px per model mm. The sheet is declared 3 px per mm, so this is 1:2 at full size
R = 3.0  # depth-buffer px per model mm
KEY = 0.5  # the assembled key view, as a share of the main drawing's scale
MARGIN, LEADER, PITCH = 84, 64, 72  # sheet margin; shortest leader; least distance between two labels, px

# One label for each level of cad/layout/modules.py LEVELS, found by the level's first part: (name, one line of facts).
LABELS = {
    "fill_cap": ("fill cap", "printed in resin"),
    "hopper_lid": ("lid", "printed in resin"),
    "hopper": ("hopper", f"{3.0:.1f} L to the refill mark · {2 * F['HOP_R']:.0f} mm across"),
    "board_bay_lid": ("bay lids", "2 lids, each on a gasket"),
    "battery_pack": ("electronics and wheel motor", "battery, board with ESP32 and regulator, fuse"),
    "metering_top": ("top plate", "2 bays · power switch · charging port"),
    "feed_wheel": ("feed wheel and pinion", f"8 pockets · {F['RIM_T']} and {F['PINION_T']} teeth"),
    "wheel_floor": ("wheel floor", f"{len(F['TABS'])} keys stop it turning"),
    "weigh_tray": ("weigh tray", f"{len(F['OUTLETS'])} funnels · shutter servo and linkage"),
    "shutter": ("shutter", f"closes the {len(F['OUTLETS'])} funnel mouths"),
    "load_cell": ("load cell", "1 kg bar · between housing and tray"),
    "metering_body": ("metering housing", f"{2 * F['MET_R']:.0f} mm across"),
    "rod_collar": ("collar", f"{F['ROD_OD']:.0f} mm bore"),
    "bearing_upper": ("bearing", f"6805-2RS · {F['BRG_ID']:.0f} × {F['BRG_OD']:.0f} × {F['BRG_W']:.0f} mm"),
    "rod_spacer": ("spacer", "sits between the bearings"),
    "spreader": ("spreader disc", f"{2 * F['DISC_R']:.0f} mm · cone, {F['VANES']} vanes, sleeve"),
    "flywheel_ring": ("flywheel ring", f"steel, 394 g · {F['FLY_SCREWS']} M3 screws"),
    "disc_gear": ("sleeve gear", f"{F['DISC_GEAR_T']} teeth · {F['DISC_MAGNETS']} magnets for speed"),
    "bearing_lower": ("bearing", f"6805-2RS · {F['BRG_ID']:.0f} × {F['BRG_OD']:.0f} × {F['BRG_W']:.0f} mm"),
    "base_cover": ("cover", "4 screws"),
    "disc_pinion": ("pinion", f"{F['DISC_PINION_T']} teeth"),
    "motor_plate": ("motor plate", "carries the Hall switch"),
    "disc_motor": ("disc motor", f"geared · {F['MOTOR_SHAFT'][0]:.0f} mm shaft"),
    "base_body": ("base housing", f"{2 * F['BASE_R']:.0f} mm across · pinned to the rod"),
    "hanging_eye": ("hanging eye", "the feeder hangs from here"),
    "rod_upper": ("upper rod", f"{F['ROD_OD']:.0f} mm tube · {F['ROD_BORE']:.0f} mm bore"),
    "rod_lower": ("lower rod", f"{F['PIN_D']:.0f} mm cross pins"),
}
# The parts the feed touches, from the fill cap to the spreader's vanes. Screws, pins and magnets go with their level.
PATH = ("fill_cap", "hopper_lid", "hopper", "metering_top", "feed_wheel", "wheel_floor", "weigh_tray", "shutter",
        "metering_body", "spreader")  # fmt: skip
SMALL_PARTS = ("screw_", "pin_", "magnet_", "disc_magnet_")
# Dashed lines from an off-axis part to where it seats: (part, the part it meets, whose axis the line follows).
SEATS = (
    ("board_bay_lid", "metering_top", "board_bay_lid"),
    ("motor_bay_lid", "wheel_motor", "motor_bay_lid"),
    ("wheel_motor", "wheel_pinion", "wheel_pinion"),
    ("weigh_tray", "metering_body", "load_cell"),
    ("disc_pinion", "disc_motor", "disc_pinion"),
    ("disc_motor", "base_body", "disc_motor"),
)
# The ghost of where a part sits on the one below it: (the part, the part it sits on).
GHOSTS = (("hopper", "metering_top"), ("feed_wheel", "wheel_floor"), ("shutter", "metering_body"))
# Each module's outline: the radius of its widest part, from the model.
OUTLINE_R = {"hopper": F["HOP_R"], "metering": F["MET_R"], "spreader": F["DISC_R"], "base": F["BASE_R"]}
# Where the drawn portion of feed goes: in through an inlet, a quarter of a pocket's turn, out over a funnel.
INLET, OUTLET = 270.0, 315.0  # degrees in the model, before the view's turn; both face the viewer
POCKET_R = (F["SLOT_R0"] + F["SLOT_R1"]) / 2
# ------------------------------------------------------------------------------------------------------- variants
# The same drawing with a different subject. `python3 cad/scripts/exploded_sheet.py NAME`; no name draws them all.
BLACK = "#141414"
PRODUCT = "Automated Food Dispenser (AFD)"  # the sheet's title
LEAF = ("#eef8ea", "#dcf0d4", "#c9e6be", "#b1d8a3", "#97c787")  # light green: the parts a variant points out
LEAF_TEXT = "#2b6a35"
ASH = (WHITE, "#f0f0f0", "#e3e3e3", "#d3d3d3", "#c0c0c0")
ASH_LINE = "#7d7d7d"
ELECTRONICS = ("battery_pack", "controller_board", "esp32_module", "regulator", "fuse_holder", "wheel_motor", "charge_port",
               "power_switch", "hall_switch", "shutter_servo", "load_cell", "disc_hall", "disc_motor")  # fmt: skip
SENSOR_MAGNETS = ("magnet_", "disc_magnet_")  # what the two Hall switches read
HOUSINGS = ("hopper", "metering_top", "metering_body", "base_body")
MAIN = ("hopper", "feed_wheel", "weigh_tray", "metering_body", "spreader", "base_body")
ROSE = ("#fdebef", "#f9d3da", "#f4bcc7", "#eaa0b0", "#dc8599")
ROSE_TEXT = "#a02c4a"
PALE = (WHITE, "#f1f1ef", "#e6e6e3", "#d9d9d5", "#c9c9c4")
SKY = ("#f2f8fd", "#dcebf8", "#c6ddf2", "#abcbe9", "#8fb6dc")
BLUSH = ("#fdf3f1", "#fae3df", "#f5d2cc", "#edbdb5", "#e3a69d")


def hue_steps(i, n):
    """Five flat steps of one hue for level i of n: a pale top face, then side faces from lit to shaded."""
    import colorsys

    h = (i * 10 % n) / n  # n different hues; stepping by 10 keeps neighbours far apart (10 shares no factor with 27)
    return tuple(
        "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(h, l, 0.62)) for l in (0.93, 0.86, 0.79, 0.71, 0.62)
    )


def scheme(name, levels):
    """What a variant colours, labels and explains. family(label, level) picks a part's row in tones, line and profile."""
    path_levels = {li for li, lv in enumerate(levels) if lv["parts"][0] in PATH}
    every = set(range(len(levels)))
    axis_row = ("dash", "14 4 2 4", None, "the rod's axis")
    sc = dict(name=name, paper=PAPER, ink=NAVY, show=every, style="full", headings=True, feed=False, guides=False, seats=True,
              key=True, overrides={}, targets={}, note=None)  # fmt: skip
    if name == "feed":
        sc.update(
            family=lambda label, li: 0 if label in PATH or (label.startswith(SMALL_PARTS) and li in path_levels) else 1,
            tones=[STEEL, GREY], line=[NAVY, OFF_LINE], profile=[PROFILE, PROFILE_OFF], feed=True, guides=True,
            sub="exploded view · the path the feed takes",
            inks=lambda li: (NAVY, ACC_TEXT, NAVY) if li in path_levels else (MUTED, MUTED, OFF_LINE),
            legend=[("feed", None, None, "the path a portion of feed takes, from the fill cap to the vanes"),
                    ("swatch", STEEL[1], NAVY, "the parts the feed touches"), ("swatch", GREY[2], OFF_LINE, "everything else"),
                    ("dash", "6 5", None, "the outline of each module"),
                    ("dash", "3 4", GHOST, "where a part sits on the one below"), axis_row],
        )  # fmt: skip
    elif name == "electronics":
        wired = {li for li, lv in enumerate(levels) if any(q in ELECTRONICS or q.startswith(SENSOR_MAGNETS) for q in lv["parts"])}
        sc.update(
            family=lambda label, li: 0 if label in ELECTRONICS or label.startswith(SENSOR_MAGNETS) else 1,
            tones=[ROSE, PALE], line=[NAVY, OFF_LINE], profile=[PROFILE, PROFILE_OFF],
            sub="exploded view · electronics, sensors and motors",
            inks=lambda li: (NAVY, ROSE_TEXT, NAVY) if li in wired else (MUTED, MUTED, OFF_LINE),
            legend=[("swatch", ROSE[2], NAVY, "battery, board, switches, sensors, their magnets, servo and motors"),
                    ("swatch", PALE[2], OFF_LINE, "everything else"), axis_row],
            overrides={
                "metering_top": ("switches and charging port", "power switch · charging port · Hall switch for the wheel"),
                "feed_wheel": ("wheel magnets", f"{len(F['INLETS']) * 2} magnets · the Hall switch reads where the wheel is"),
                "weigh_tray": ("shutter servo", "FS90MG · opens and closes the shutter"),
                "load_cell": ("load cell", "1 kg bar · weighs each portion"),
                "disc_gear": ("speed magnets", f"{F['DISC_MAGNETS']} magnets under the sleeve gear"),
                "motor_plate": ("disc Hall switch", "counts the magnets: the disc's speed"),
                "disc_motor": ("disc motor", f"geared · {F['MOTOR_SHAFT'][0]:.0f} mm shaft"),
            },
            targets={"metering_top": "power_switch", "weigh_tray": "shutter_servo", "motor_plate": "disc_hall",
                     "battery_pack": "wheel_motor"},
        )  # fmt: skip
    elif name == "names":
        main = {li for li, lv in enumerate(levels) if lv["parts"][0] in MAIN}
        sc.update(
            family=lambda label, li: 0 if label in MAIN else 1, tones=[LEAF, ASH], line=[BLACK, ASH_LINE],
            profile=[2.0, 1.2], paper=WHITE, ink=BLACK, show=main, style="name", headings=False,
            sub="exploded view · the main parts", inks=lambda li: (LEAF_TEXT, BLACK, BLACK),
            legend=[("swatch", LEAF[2], BLACK, "the six main parts"), ("swatch", ASH[2], ASH_LINE, "everything else"),
                    axis_row],
            overrides={"feed_wheel": ("feed wheel", ""), "spreader": ("spreader disc", ""), "hopper": ("hopper", ""),
                       "metering_body": ("metering housing", ""), "weigh_tray": ("weigh tray", ""),
                       "base_body": ("base housing", "")},
        )  # fmt: skip
    elif name == "housings":
        sc.update(
            family=lambda label, li: 0 if label in HOUSINGS else 1, tones=[SKY, BLUSH], line=[NAVY, NAVY],
            profile=[PROFILE, 1.6], sub="exploded view · housings and what they hold",
            inks=lambda li: (NAVY, MUTED, NAVY),
            legend=[("swatch", SKY[2], NAVY, "hopper, top plate, metering housing and base housing"),
                    ("swatch", BLUSH[2], NAVY, "everything else"), axis_row],
        )  # fmt: skip
    elif name == "volume":
        sc.update(
            family=lambda label, li: 0, tones=[(WHITE, WHITE, WHITE, BLACK, BLACK)], line=[BLACK], profile=[1.6],
            paper="#e9e6df", ink=BLACK, show=set(), headings=False, seats=False, sub="exploded view", legend=[],
            inks=lambda li: (BLACK, BLACK, BLACK),
        )  # fmt: skip
    elif name == "parts":
        steps = [hue_steps(i, len(levels)) for i in range(len(levels))]
        sc.update(
            family=lambda label, li: li, tones=steps, line=[BLACK] * len(levels), profile=[1.8] * len(levels), ink=BLACK,
            paper=WHITE, style="chip", sub="exploded view · every level in its own colour",
            inks=lambda li: (BLACK, BLACK, BLACK), legend=[axis_row],
            note="one colour for each numbered level · screws, pins and magnets take their level's colour",
        )  # fmt: skip
    else:
        raise SystemExit(f"no variant called {name}: choose from {', '.join(VARIANTS)}")
    return sc


VARIANTS = ("feed", "electronics", "names", "housings", "volume", "parts")
AXIS_PART = {
    "hopper": "hopper_lid",
    "metering": "hopper_lid",
    "spreader": "bearing_upper",
    "base": "bearing_upper",
    "rod": "rod_upper",
}


# ------------------------------------------------------------------------------------------------------- geometry
def depth_buffer(meshes, axes, origin, direction, pad=8.0, frame=None):
    """Draw triangle meshes into a depth buffer. Returns part id, face tone and depth per pixel, and the frame.

    frame: (lo, hi) in view mm, to draw several pictures into the same frame; left out, the frame fits the meshes.
    """
    axes, origin = np.asarray(axes, dtype=np.float64), np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction, dtype=np.float64)
    d /= np.linalg.norm(d)
    right = np.array([1.0, 1.0, 0.0]) / np.sqrt(2.0)  # the model direction that runs to the right on the sheet
    flat = [(v.astype(np.float64) @ axes + origin) for v, _ in meshes]
    if frame is None:
        lo = np.min([p.min(0) for p in flat], axis=0) - pad
        hi = np.max([p.max(0) for p in flat], axis=0) + pad
    else:
        lo, hi = (np.asarray(v, dtype=np.float64) for v in frame)
    width, height = int(np.ceil((hi[0] - lo[0]) * R)), int(np.ceil((hi[1] - lo[1]) * R))
    part = np.full((height, width), -1, dtype=np.int16)
    tone = np.zeros((height, width), dtype=np.uint8)
    depth = np.full((height, width), -1e9, dtype=np.float32)
    for k, ((verts, tris), uv) in enumerate(zip(meshes, flat, strict=True)):
        verts = verts.astype(np.float64)
        x, y, z = (uv[:, 0] - lo[0]) * R, (hi[1] - uv[:, 1]) * R, verts @ d
        normal = np.cross(verts[tris[:, 1]] - verts[tris[:, 0]], verts[tris[:, 2]] - verts[tris[:, 0]])
        length = np.linalg.norm(normal, axis=1)
        ok = length > 1e-12
        normal[ok] /= length[ok, None]
        normal[normal @ d < 0] *= -1  # a face seen from its back is shaded as it looks from here
        side = np.digitize(normal @ right, [-0.35, 0.3, 0.75]) + 1  # lit from the left: 1 lightest to 4 darkest
        shade = np.where(normal[:, 2] > 0.85, 0, np.where(normal[:, 2] > 0.2, np.maximum(1, side - 1), side))
        shade = np.where(normal[:, 2] < -0.3, 4, shade)
        tx, ty, tz = x[tris], y[tris], z[tris]
        x0 = np.clip(np.floor(tx.min(1)).astype(int), 0, width - 1)
        x1 = np.clip(np.ceil(tx.max(1)).astype(int), 0, width - 1)
        y0 = np.clip(np.floor(ty.min(1)).astype(int), 0, height - 1)
        y1 = np.clip(np.ceil(ty.max(1)).astype(int), 0, height - 1)
        den = (ty[:, 1] - ty[:, 2]) * (tx[:, 0] - tx[:, 2]) + (tx[:, 2] - tx[:, 1]) * (ty[:, 0] - ty[:, 2])
        for i in np.nonzero(ok & (np.abs(den) > 1e-9))[0]:
            ax, bx, cx = tx[i]
            ay, by, cy = ty[i]
            px = np.arange(x0[i], x1[i] + 1) + 0.5
            py = (np.arange(y0[i], y1[i] + 1) + 0.5)[:, None]
            w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den[i]
            w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den[i]
            w2 = 1.0 - w0 - w1
            zz = w0 * tz[i, 0] + w1 * tz[i, 1] + w2 * tz[i, 2]
            window = (slice(y0[i], y1[i] + 1), slice(x0[i], x1[i] + 1))
            win = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4) & (zz > depth[window])
            if win.any():
                depth[window][win] = zz[win]
                part[window][win] = k
                tone[window][win] = shade[i]
    return dict(part=part, tone=tone, depth=depth, lo=lo, hi=hi)


def traced(mask, place, eps=0.75, least=4.0):
    """The outlines of a mask as SVG path data, holes included (use fill-rule evenodd). place maps pixels to the sheet."""
    contours, tree = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return []

    def ring(contour):
        pts = cv2.approxPolyDP(contour, eps, True).reshape(-1, 2)
        if len(pts) < 3:
            return ""
        xy = place(pts + 0.5)
        return "M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in xy) + "Z"

    paths = []
    for i, contour in enumerate(contours):
        if tree[0][i][3] != -1 or cv2.contourArea(contour) < least:
            continue
        d, child = ring(contour), tree[0][i][2]
        while child != -1:
            if cv2.contourArea(contours[child]) >= least:
                d += ring(contours[child])
            child = tree[0][child][0]
        if d:
            paths.append(d)
    return paths


def runs(flags):
    """Start and end (exclusive) of every run of equal values in a 1D array."""
    cuts = np.flatnonzero(np.diff(flags)) + 1
    return list(zip(np.r_[0, cuts], np.r_[cuts, len(flags)], strict=True))


# ----------------------------------------------------------------------------------------------------------- text
def font_file(weight):
    """Inter's file for a weight, asked of fontconfig, so label widths are measured in the font they are set in."""
    style = {400: "Regular", 500: "Medium", 600: "SemiBold"}[weight]
    try:
        found = subprocess.run(
            ["fc-match", "-f", "%{family}|%{file}", f"Inter:style={style}"], capture_output=True, text=True
        ).stdout
    except OSError:
        return None
    family, _, path = found.partition("|")
    return path if family.startswith("Inter") else None


def text_width(text, size, weight, spacing=0.0):
    path = font_file(weight)
    if path is None:  # Inter is not installed: a fair guess keeps the layout, and the SVG still asks for Inter
        return (0.58 + spacing) * size * len(text)
    return ImageFont.truetype(path, size).getlength(text) + spacing * size * len(text)


def contrast(a, b):
    def lum(c):
        ch = [int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, body, size, weight=500, fill=NAVY, anchor="start", spacing=None):
    extra = f' letter-spacing="{spacing}em"' if spacing else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}"{extra}>{esc(body)}</text>'
    )


# ---------------------------------------------------------------------------------------------------------- sheet
def main(variant="feed"):
    meta = json.loads((PRE / "_exploded.json").read_text())
    data = np.load(PRE / "_exploded.npz")
    parts, levels, view = meta["parts"], meta["levels"], meta["view"]
    modules = [m for column in meta["columns"] for m in column]
    assert [lv["parts"][0] for lv in levels] == list(LABELS), "LABELS no longer matches the levels of modules.py"
    for colour in (NAVY, MUTED, ACC_TEXT):
        assert contrast(colour, PAPER) >= 4.5, f"text colour {colour} is too faint on the paper"

    meshes = [(data[f"v{k}"], data[f"t{k}"]) for k in range(len(parts))]
    buf = depth_buffer(meshes, view["axes"], view["o"], view["direction"])
    part, depth, lo, hi = buf["part"], buf["depth"], buf["lo"], buf["hi"]
    height, width = part.shape
    seen = part >= 0
    level_of = np.array([p["level"] for p in parts] + [-1], dtype=np.int16)
    module_of = np.array([modules.index(p["module"]) for p in parts] + [-1], dtype=np.int16)
    sc = scheme(variant, levels)
    INK, tones = sc["ink"], sc["tones"]
    labels = {**LABELS, **sc["overrides"]}
    fam_of = np.array([sc["family"](p["label"], p["level"]) for p in parts] + [0])
    families = sorted(set(fam_of[:-1].tolist()))
    level, module = level_of[part], module_of[part]
    shade = np.where(seen, buf["tone"] + 1 + 5 * fam_of[part], 0).astype(np.uint8)  # 0 paper, then five tones a family
    box = {}  # each part's place: the middle of its box in the model, and its box on the sheet in mm
    for k, p in enumerate(parts):
        v = meshes[k][0].astype(np.float64)
        uv = v @ np.asarray(view["axes"]) + np.asarray(view["o"])
        box[p["label"]] = dict(mid=(v.min(0) + v.max(0)) / 2, lo=uv.min(0), hi=uv.max(0))

    # ---- labels first: their widths decide where the drawing sits on the sheet
    number_w = text_width("00", SMALL, 600, 0.08) + 12
    label_w = [max(text_width(n, NAME, 500) + number_w, text_width(s, SMALL, 400)) for n, s in labels.values()]
    column_of = [next(c for c, col in enumerate(meta["columns"]) if lv["module"] in col) for lv in levels]
    left_w = max(w for w, c in zip(label_w, column_of, strict=True) if c == 0)
    right_w = max(w for w, c in zip(label_w, column_of, strict=True) if c == len(meta["columns"]) - 1)
    x_off = MARGIN + left_w + LEADER + 8 * S  # sheet x of the buffer's left edge
    y_off = MARGIN
    sheet_w = round(x_off + width * S / R + LEADER + right_w + MARGIN)
    sheet_h = round(y_off + height * S / R + MARGIN)

    def place(pixels):  # buffer pixels to sheet px
        return np.asarray(pixels, dtype=np.float64) * (S / R) + (x_off, y_off)

    def sheet(uv):  # view mm to sheet px
        uv = np.asarray(uv, dtype=np.float64)
        return np.stack([(uv[..., 0] - lo[0]) * S + x_off, (hi[1] - uv[..., 1]) * S + y_off], axis=-1)

    def pixel(uv):  # view mm to buffer row, column
        uv = np.asarray(uv, dtype=np.float64)
        col = np.clip(((uv[..., 0] - lo[0]) * R).astype(int), 0, width - 1)
        row = np.clip(((hi[1] - uv[..., 1]) * R).astype(int), 0, height - 1)
        return row, col

    def project(xyz):  # model mm to view mm
        return np.asarray(xyz, dtype=np.float64) @ np.asarray(view["axes"]) + np.asarray(view["o"])

    # ---- fills: one flat tone per face direction, traced from the buffer
    fills = {m: [] for m in modules}
    clean = cv2.medianBlur(shade, 3)
    clean[~seen] = 0
    for mi, m in enumerate(modules):
        mine = module == mi
        for f in families:  # a mid tone under each family closes hairline gaps
            mask = mine & (clean > 5 * f) & (clean <= 5 * f + 5)
            if not mask.any():
                continue
            fills[m] += [(tones[f][2], d) for d in traced(mask, place, eps=0.6)]
            for t in range(5):
                if tones[f][t] != tones[f][2]:
                    fills[m] += [(tones[f][t], d) for d in traced(mine & (clean == 5 * f + t + 1), place)]

    # ---- lines: exact edges from step 1; the buffer decides each one's weight
    lines = {m: {(w, f): [] for w in range(3) for f in families} for m in modules}  # (weight, family) -> polylines
    for m in modules:
        for kind in ("sharp", "outline", "smooth"):
            for poly in meta["lines"][m][kind]:
                p = np.asarray(poly, dtype=np.float64)
                seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
                if seg.sum() < 0.05:
                    continue
                pieces = np.maximum(1, np.ceil(seg / 1.5).astype(int))
                dense = [p[0]]
                for a, b, n in zip(p[:-1], p[1:], pieces, strict=True):
                    dense += [a + (b - a) * (j / n) for j in range(1, n + 1)]
                dense = np.asarray(dense)
                step = np.diff(dense, axis=0)
                norm = np.linalg.norm(step, axis=1, keepdims=True)
                across = np.stack([-step[:, 1], step[:, 0]], axis=1) / np.maximum(norm, 1e-9)
                mid = (dense[:-1] + dense[1:]) / 2
                ra, ca = pixel(mid + across * 0.5)
                rb, cb = pixel(mid - across * 0.5)
                la, lb = level[ra, ca], level[rb, cb]
                jump = np.abs(depth[ra, ca] - depth[rb, cb]) > 3.0
                weight = np.where(la != lb, 2, np.where((part[ra, ca] != part[rb, cb]) | jump, 1, 0))
                # a slot or hole that looks down onto the next level is not the level's outline: the same level
                # shows again a little further across. Medium, not heavy.
                both = (la != lb) & (la != -1) & (lb != -1)
                if both.any():
                    a_front = depth[ra, ca] > depth[rb, cb]
                    front = np.where(a_front, la, lb)
                    away = np.where(a_front, -1.0, 1.0)[:, None] * across
                    again = np.zeros(len(mid), dtype=bool)
                    for reach in np.arange(1.5, 10.5, 1.0):
                        rr, cc = pixel(mid + away * reach)
                        again |= level[rr, cc] == front
                    weight[both & again] = 1
                weight[(la == -1) & (lb == -1)] = 2  # too thin for the buffer: its edge against the paper
                if len(weight) >= 5:  # one stray sample does not change a line's weight
                    stack = np.stack([np.roll(weight, s) for s in (-2, -1, 0, 1, 2)])
                    smooth = np.sort(stack, axis=0)[2]
                    smooth[:2], smooth[-2:] = weight[:2], weight[-2:]
                    weight = smooth
                front = np.where(depth[ra, ca] >= depth[rb, cb], part[ra, ca], part[rb, cb])
                known = front >= 0
                off = fam_of[front].astype(int)
                off[~known] = np.bincount(off[known]).argmax() if known.any() else families[0]
                key = weight * 1000 + off
                for a, b in runs(key):
                    lines[m][(weight[a], off[a])].append(sheet(dense[a : b + 1]))

    # ---- projection lines, drawn only where the paper shows between the parts
    def over_paper(top, bottom, least=10.0):
        """The stretches of a line that lie over bare paper, as pairs of sheet points."""
        n = max(2, int(np.linalg.norm(np.subtract(top, bottom)) * R))
        along = np.linspace(top, bottom, n)
        r, c = pixel(along)
        bare = ~seen[r, c]
        bare &= ~seen[r, np.clip(c - 2, 0, width - 1)] & ~seen[r, np.clip(c + 2, 0, width - 1)]
        out = []
        for a, b in runs(bare):
            if bare[a] and np.linalg.norm(along[b - 1] - along[a]) * S >= least:
                out.append(sheet(np.stack([along[a], along[b - 1]])))
        return out

    axes_lines, seat_lines, outline_lines = [], [], []
    for column in meta["columns"]:
        x_axis = project(box[AXIS_PART[column[0]]]["mid"])[0]
        tops = [box[p]["hi"][1] for lv in levels if lv["module"] in column for p in lv["parts"]]
        bottoms = [box[p]["lo"][1] for lv in levels if lv["module"] in column for p in lv["parts"]]
        axes_lines += over_paper((x_axis, max(tops) + 6), (x_axis, min(bottoms) - 6), least=6.0)
    for upper, lower, axis in SEATS:
        mid = box[axis]["mid"]
        ends = [project((mid[0], mid[1], box[name]["mid"][2])) for name in (upper, lower)]
        seat_lines.extend(over_paper(*ends))
    for m, radius in OUTLINE_R.items():  # a module's outline: its widest radius, from its first level to its last
        mine = [p for lv in levels if lv["module"] == m for p in lv["parts"]]
        x_axis = project(box[AXIS_PART[m]]["mid"])[0]
        top, bottom = max(box[p]["hi"][1] for p in mine), min(box[p]["lo"][1] for p in mine)
        half = radius * np.hypot(view["axes"][0][0], view["axes"][1][0])  # a circle about the rod, seen from the side
        for x in (x_axis - half, x_axis + half):
            outline_lines += over_paper((x, top), (x, bottom), least=14.0)

    # ---- where each part goes: the exploded position is the assembled one, lifted (and moved to its column)
    key_at = {p["label"]: k for k, p in enumerate(meta["key"])}
    assembled = {p["label"]: data[f"kv{key_at[p['label']]}"].astype(np.float64) for p in parts if p["label"] in key_at}
    shift = {}
    for k, p in enumerate(parts):
        v, w = meshes[k][0].astype(np.float64), assembled[p["label"]]
        shift[p["label"]] = (v.min(0) + v.max(0)) / 2 - (w.min(0) + w.max(0)) / 2

    def z_of(label, end):
        z = assembled[label][:, 2]
        return z.max() if end == "top" else z.min()

    def at(label, deg, r, z):  # a point of the assembled feeder (angle before the view's turn), where it is drawn
        a = np.radians(deg + view["turn"])
        return np.array([r * np.cos(a), r * np.sin(a), z]) + shift[label]

    def on_level(polyline, li, least=6.0):
        """The stretches of a sheet polyline that lie on a part of level li (not hidden by another level)."""
        dense = []
        for a, b in zip(polyline[:-1], polyline[1:], strict=False):
            n = max(2, int(np.linalg.norm(b - a) / 1.5))
            dense += list(np.linspace(a, b, n, endpoint=False))
        dense = np.asarray(dense + [polyline[-1]])
        cols = np.clip(((dense[:, 0] - x_off) * R / S).astype(int), 0, width - 1)
        rows = np.clip(((dense[:, 1] - y_off) * R / S).astype(int), 0, height - 1)
        mine = level[rows, cols] == li
        return [dense[a:b] for a, b in runs(mine) if mine[a] and np.linalg.norm(dense[b - 1] - dense[a]) >= least]

    ghost_lines = []
    for upper, lower in GHOSTS:  # the upper part's footprint, drawn where it lands on the lower part
        w = assembled[upper]
        foot = w[w[:, 2] < w[:, 2].min() + 1.5] + shift[lower]
        hull = cv2.convexHull(sheet(project(foot)).astype(np.float32)).reshape(-1, 2).astype(np.float64)
        ghost_lines += on_level(np.vstack([hull, hull[:1]]), parts[[q["label"] for q in parts].index(lower)]["level"])

    # ---- the feed's path, in the assembled feeder's own numbers
    cap = (assembled["fill_cap"].min(0) + assembled["fill_cap"].max(0)) / 2
    cap_deg, cap_r = np.degrees(np.arctan2(cap[1], cap[0])) - view["turn"], np.hypot(cap[0], cap[1])
    floor_z = F["DISC_Z"] + F["DISC_FLOOR"]
    drop = [
        at("fill_cap", cap_deg, cap_r, z_of("fill_cap", "top") + 70),
        at("hopper", cap_deg, cap_r, z_of("hopper", "top")),
        at("hopper", cap_deg, cap_r, z_of("hopper", "top") - 120),
        at("hopper", INLET, POCKET_R, z_of("hopper", "bottom") + 20),
        at("metering_top", INLET, POCKET_R, z_of("feed_wheel", "top")),
        at("feed_wheel", INLET, POCKET_R, z_of("feed_wheel", "top") - 10),
    ]
    carry = [at("feed_wheel", d, POCKET_R, z_of("feed_wheel", "top") - 10) for d in np.linspace(INLET, OUTLET, 12)[1:]]
    fall = [
        at("weigh_tray", OUTLET, POCKET_R, z_of("weigh_tray", "top")),
        at("weigh_tray", OUTLET, F["PORT_R"], z_of("weigh_tray", "bottom")),
        at("metering_body", OUTLET, F["PORT_R"], z_of("metering_body", "bottom") - 25),
    ]
    band = sheet(project(np.array(drop + carry + fall)))
    landing = at("spreader", OUTLET, F["PORT_R"], floor_z)
    throw = []  # out along a vane and off the rim, the way the vanes lag the disc's turn
    for start, width_px in ((OUTLET, FEED_W), (OUTLET - 70, FEED_W * 0.45), (OUTLET + 70, FEED_W * 0.45)):
        r = np.linspace(F["PORT_R"], F["DISC_R"] + 45, 14)
        deg = start + F["VANE_LAG_DEG"] * np.clip((r - F["PORT_R"]) / (F["DISC_R"] - F["PORT_R"]), 0, 1.6)
        z = floor_z - np.clip(r - F["DISC_R"], 0, None) * 0.35
        throw.append(
            (sheet(project(np.array([at("spreader", d, rr, zz) for d, rr, zz in zip(deg, r, z, strict=True)]))), width_px)
        )
    s0, s1 = band[-1], sheet(project(landing))  # from under the metering housing across to the disc: a dashed arc
    first = np.isin(module, [modules.index(m) for m in meta["columns"][0]]).any(axis=0)
    second = np.isin(module, [modules.index(m) for m in meta["columns"][1]]).any(axis=0)
    gap_x = (np.flatnonzero(first).max() + np.flatnonzero(second).min()) / 2 * S / R + x_off  # between the columns
    middle = (gap_x, s1[1] - 170)  # up the gap to above the disc, then down onto it
    jump = np.array([s0, s0 + (0.0, 90.0), middle, s1 - (0.0, 260.0), s1])

    def arrow(points, size):  # a filled arrowhead on the end of a sheet polyline
        tip, back = points[-1], points[-2]
        d = (tip - back) / max(np.linalg.norm(tip - back), 1e-9)
        n = np.array([-d[1], d[0]])
        a, b, c = tip + d * size * 0.6, tip - d * size + n * size * 0.75, tip - d * size - n * size * 0.75
        return f'<path d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}L{c[0]:.1f} {c[1]:.1f}Z" fill="{FEED}"/>'

    def path_d(points):
        return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)

    feed_head = f'fill="none" stroke="{FEED}" stroke-linecap="round" stroke-linejoin="round"'
    j = jump
    jump_d = (
        f"M{j[0][0]:.1f} {j[0][1]:.1f}C{j[1][0] + 60:.1f} {j[1][1] + 60:.1f} "
        f"{j[2][0]:.1f} {j[0][1] - 200:.1f} {j[2][0]:.1f} {j[2][1]:.1f}"
        f"C{j[2][0]:.1f} {j[2][1] - 140:.1f} {j[4][0]:.1f} {j[4][1] - 190:.1f} {j[4][0]:.1f} {j[4][1]:.1f}"
    )
    feed = [
        f'<g opacity="{FEED_OPACITY}">',
        f'<path {feed_head} stroke-width="{FEED_W}" d="{path_d(band)}"/>',
        *[f'<path {feed_head} stroke-width="{w:.1f}" d="{path_d(t[:-1])}"/>' for t, w in throw],
        "</g>",
        *[arrow(t, 10 + w) for t, w in throw],
        f'<path {feed_head} stroke-width="3" stroke-dasharray="10 8" d="{jump_d}"/>',
        arrow(np.array([j[4] - (0.0, 12.0), j[4]]), 9),
        text(j[2][0] + 16, (j[0][1] + j[4][1]) / 2, "feed falls", SMALL, 400, ACC_TEXT),
        text(j[2][0] + 16, (j[0][1] + j[4][1]) / 2 + SMALL * 1.4, "onto the disc", SMALL, 400, ACC_TEXT),
    ]

    # ---- labels: one for each level, on the side of its column, with a leader to a point on that level
    def first_hit(columns_range, from_left):
        """For every row: the first part met coming in from one side, as (level, column), or -1 where there is none."""
        c0, c1 = columns_range
        window = seen[:, c0:c1]
        if not from_left:
            window = window[:, ::-1]
        hit = window.argmax(axis=1)
        some = window.any(axis=1)
        col = (c0 + hit) if from_left else (c1 - 1 - hit)
        return np.where(some, level[np.arange(height), col], -1), col

    annotation = []
    side_edges = {}
    for ci, column in enumerate(meta["columns"]):
        cols = np.flatnonzero((np.isin(module, [modules.index(m) for m in column])).any(axis=0))
        c0, c1 = cols.min(), cols.max() + 1
        from_left = ci == 0
        hit_level, hit_col = first_hit((c0, c1), from_left)
        inward = 1 if from_left else -1
        edge = (c0 if from_left else c1) * S / R + x_off  # this column's outer edge on the sheet
        x_text = edge - inward * LEADER  # labels start here and run away from the drawing
        side_edges[ci] = (edge, x_text, c0 * S / R + x_off)
        row_px = S / R
        placed, last_y, last_module = [], -1e9, None
        for li, lv in enumerate(levels):
            if lv["module"] not in column:
                continue
            if li not in sc["show"]:
                continue
            aim = sc["targets"].get(lv["parts"][0])  # a part of the level the leader should end on
            mine = (part == [q["label"] for q in parts].index(aim)) if aim else (level == li)
            if not mine.any():  # the part is hidden in this view: the leader goes to its level
                aim, mine = None, level == li
                print(f"  note: {lv['parts'][0]}: the part its label names is hidden; the leader ends on its level")
            rows = np.flatnonzero(hit_level == li) if not aim else np.array([], dtype=int)
            inset = int(4 * R)
            if len(rows):  # of the rows that meet it, those where it reaches furthest towards the labels
                reach = hit_col[rows] * inward
                rows = rows[reach <= reach.min() + 25 * R]
                deep = rows[level[rows, np.clip(hit_col[rows] + inward * inset, 0, width - 1)] == li]
                rows = deep if len(deep) else rows
                straight = True
            else:  # hidden from this side: point at a part of it that shows
                rows, straight = np.flatnonzero(mine.any(axis=1)), False
            want = rows[len(rows) // 2]
            heading = sc["headings"] and lv["module"] != last_module
            floor_y = last_y + PITCH + (PITCH * 0.75 if heading and placed else 0)
            y_want = want * row_px + y_off
            if y_want >= floor_y:
                row = want
            else:  # too close to the label above: take the nearest free row that still meets the level
                later = rows[rows * row_px + y_off >= floor_y]
                row = later[0] if len(later) and (later[0] - want) * row_px < 2.5 * PITCH else want
            y_label = max(row * row_px + y_off, floor_y)
            if straight:
                dot_col = hit_col[row] + inward * (
                    inset if level[row, np.clip(hit_col[row] + inward * inset, 0, width - 1)] == li else 2
                )
            else:
                across = np.flatnonzero(mine[row])
                dot_col = across[0] if from_left else across[-1]
            assert level[row, dot_col] == li, f"the leader of level {li + 1} would end on another level"
            dot = np.array([dot_col * row_px + x_off, row * row_px + y_off])
            placed.append((li, lv, y_label, dot, heading))
            last_y, last_module = y_label, lv["module"]
        for li, lv, y, dot, heading in placed:
            name, spec = labels[lv["parts"][0]]
            number = f"{li + 1:02d}"
            ink, mark, leader_ink = sc["inks"](li)
            anchor = "end" if from_left else "start"
            x_name = x_text - inward * number_w  # the number sits next to the leader, the name beyond it
            shelf = x_text + inward * 10
            drop = abs(dot[1] - y)
            g = [f'<g id="label-{number}">']
            if heading:
                g.append(text(x_name, y - PITCH * 0.8, lv["module"], NAME, 600, INK, anchor))
            if drop > 0.5:  # the label had to move: a level shelf, then straight to the point
                bend = dot[0] - inward * drop
                bend = max(bend, shelf + 12) if from_left else min(bend, shelf - 12)
                leader = f"M{shelf:.1f} {y:.1f}L{bend:.1f} {y:.1f}L{dot[0]:.1f} {dot[1]:.1f}"
            else:
                leader = f"M{shelf:.1f} {y:.1f}L{dot[0]:.1f} {y:.1f}"
            g.append(f'<path d="{leader}" fill="none" stroke="{leader_ink}" stroke-width="0.7"/>')
            g.append(f'<circle cx="{dot[0]:.1f}" cy="{dot[1]:.1f}" r="2.6" fill="{leader_ink}"/>')
            if sc["style"] == "name":  # the name alone, in its own colour
                g.append(text(x_text, y + NAME * 0.35, name, NAME, 600, ink, anchor))
            else:
                if sc["style"] == "chip":  # the number on a chip of the level's colour
                    chip_x = x_text - number_w + 4 if from_left else x_text - 6
                    chip = f'x="{chip_x:.1f}" y="{y - 13:.1f}" width="{number_w - 2:.1f}" height="26" rx="4"'
                    g.append(f'<rect {chip} fill="{tones[li][3]}" stroke="{INK}" stroke-width="0.7"/>')
                g.append(text(x_text, y + SMALL * 0.36, number, SMALL, 600, mark, anchor, 0.08))
                g.append(text(x_name, y + NAME * 0.35, name, NAME, 500, ink, anchor))
                g.append(text(x_name, y + NAME * 0.35 + SMALL * 1.45, spec, SMALL, 400, MUTED, anchor))
            g.append("</g>")
            annotation.append("".join(g))
            assert MARGIN / 2 < y < sheet_h - MARGIN / 2, f"label {number} runs off the sheet"

    for ci in range(1, len(meta["columns"]) - 1):  # the middle column's labels must end before the rod
        widest = max(w for w, c in zip(label_w, column_of, strict=True) if c == ci)
        assert side_edges[ci][1] + widest + 24 < side_edges[ci + 1][2], "a middle label runs into the next column: shorten it"

    # ---- the assembled key, bottom right
    key_meshes = [(data[f"kv{k}"], data[f"kt{k}"]) for k in range(len(meta["key"]))]
    kb = depth_buffer(key_meshes, view["axes"], (0.0, 0.0), view["direction"], pad=4.0)
    k_seen = kb["part"] >= 0
    level_by_label = {p["label"]: p["level"] for p in parts}
    k_fam = np.array([sc["family"](p["label"], level_by_label.get(p["label"], 0)) for p in meta["key"]] + [0])
    k_shade = cv2.medianBlur(np.where(k_seen, kb["tone"] + 1 + 5 * k_fam[kb["part"]], 0).astype(np.uint8), 3)
    k_scale = S * KEY / R
    k_w, k_h = kb["part"].shape[1] * k_scale, kb["part"].shape[0] * k_scale
    k_x, k_y = sheet_w - MARGIN - k_w, sheet_h - MARGIN - SMALL * 3.2 - k_h

    def key_place(pixels):
        return np.asarray(pixels, dtype=np.float64) * k_scale + (k_x, k_y)

    key = []
    for f in families:
        both = (k_shade > 5 * f) & (k_shade <= 5 * f + 5)
        if both.any():
            key += [(tones[f][2], d) for d in traced(both, key_place, eps=1.0, least=12)]
            for t in range(5):
                if tones[f][t] != tones[f][2]:
                    key += [(tones[f][t], d) for d in traced(k_shade == 5 * f + t + 1, key_place, eps=1.0, least=12)]
    key_medium = [d for k in np.unique(kb["part"][k_seen]) for d in traced(kb["part"] == k, key_place, eps=1.0, least=40)]
    key_profile = traced(k_seen, key_place, eps=1.0, least=30)

    # ---- title block, bottom, under the spreader and base
    mid_column = meta["columns"][1]
    t_x = sheet(np.array([min(box[p]["lo"][0] for lv in levels if lv["module"] in mid_column for p in lv["parts"]), 0.0]))[0]
    base_y = sheet_h - MARGIN
    bar = 100 * S

    def stroke(d, dash=None, weight=0.8, colour=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<path d="{d}" fill="none" stroke="{colour or INK}" stroke-width="{weight}"{extra}/>'

    def small(dx, up, words, colour=MUTED):
        return text(t_x + dx, base_y - up, words, SMALL, 400, colour)

    def mark(kind, a, b, up):  # one row of the key to the drawing's marks
        if kind == "swatch":
            at_ = f'x="{t_x:.1f}" y="{base_y - up - 7:.1f}" width="44" height="14"'
            return f'<rect {at_} fill="{a}" stroke="{b}" stroke-width="{MEDIUM}"/>'
        if kind == "feed":
            band_ = f'stroke="{FEED}" stroke-width="{FEED_W}" stroke-linecap="round" opacity="{FEED_OPACITY}"'
            return f'<path d="M{t_x + 6:.1f} {base_y - up:.1f}h32" {band_}/>'
        return stroke(f"M{t_x:.1f} {base_y - up:.1f}h44", a, colour=b)

    ticks = "".join(f"M{t_x + bar * f:.1f} {base_y - 44 - h:.1f}v{2 * h}" for f, h in ((0, 6), (0.5, 4), (1, 6)))
    legend = sc["legend"]
    top = 67 + 30 * len(legend)  # the key's rows stack up from the scale bar
    notes = [f"isometric, turned {view['turn']:.0f}° about the rod · parts lifted along the rod",
             "gaps not to scale · screws, pins and magnets stay with their part · cables left out"]  # fmt: skip
    if sc["note"]:
        notes.append(sc["note"])
    room = k_x - 48 - t_x  # the title stops short of the assembled view
    heads, words = [], PRODUCT.split()
    while words:  # as many words on a line as fit
        n = len(words)
        while n > 1 and text_width(" ".join(words[:n]), TITLE, 600, -0.025) > room:
            n -= 1
        heads.append(" ".join(words[:n]))
        words = words[n:]
    head_y = base_y - top - 109 - 26 * len(notes)
    title = [
        *[
            text(t_x, head_y - TITLE * 1.08 * (len(heads) - 1 - i), words, TITLE, 600, INK, spacing=-0.025)
            for i, words in enumerate(heads)
        ],
        text(t_x, base_y - top - 59 - 26 * len(notes), sc["sub"], NAME, 500, INK),
        *[small(0, top + 17 + 26 * (len(notes) - i), words) for i, words in enumerate(notes)],
        *[
            row
            for i, (kind, a, b, words) in enumerate(legend)
            for row in (mark(kind, a, b, top - 30 * i + 6), small(60, top - 30 * i, words, INK))
        ],
        stroke(f"M{t_x:.1f} {base_y - 44:.1f}h{bar:.1f}{ticks}", weight=MEDIUM),
        small(bar + 14, 38, f"100 mm · 1:2 at full size, {sheet_w / 3:.0f} × {sheet_h / 3:.0f} mm", INK),
        small(0, 0, "drawn from cad/layout/modules.py · not released for manufacture: nothing has been built"),
    ]
    key_caption = [
        text(k_x, sheet_h - MARGIN - SMALL * 1.45, "assembled", SMALL, 600, INK),
        text(k_x, sheet_h - MARGIN, "same view, half the size", SMALL, 400, MUTED),
    ]

    # ---- write
    def strokes(polys, weight, colour=NAVY, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        head = f'fill="none" stroke="{colour}" stroke-width="{weight}" stroke-linecap="round" stroke-linejoin="round"{extra}'
        return [f'<path {head} d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in p) + '"/>' for p in polys]

    def layer(name, body):
        return [f'<g id="{name}">', *body, "</g>"]

    def by_module(name, make):
        return layer(name, [row for m in modules for row in layer(f"{name}-{m}", make(m))])

    def filled(items):
        return [
            f'<path fill="{c}" stroke="{c}" stroke-width="0.7" stroke-linejoin="round" fill-rule="evenodd" d="{d}"/>'
            for c, d in items
        ]

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w / 3:.1f}mm" height="{sheet_h / 3:.1f}mm" '
        f'viewBox="0 0 {sheet_w} {sheet_h}" font-family="{FONT}">',
        f"<title>{PRODUCT}, exploded view</title>",
        *layer("paper", [f'<rect width="{sheet_w}" height="{sheet_h}" fill="{sc["paper"]}"/>']),
        *by_module("fill", lambda m: filled(fills[m])),
        *(layer("feed-path", feed) if sc["feed"] else []),
        *by_module("lines-hairline", lambda m: [r for f in families for r in strokes(lines[m][(0, f)], HAIR, sc["line"][f])]),
        *by_module("lines-medium", lambda m: [r for f in families for r in strokes(lines[m][(1, f)], MEDIUM, sc["line"][f])]),
        *layer(
            "lines-projection",
            strokes(axes_lines, 0.8, INK, "14 4 2 4")
            + (strokes(outline_lines, 0.8, INK, "6 5") + strokes(ghost_lines, 0.9, GHOST, "3 4") if sc["guides"] else [])
            + (strokes(seat_lines, 0.8, OFF_LINE, "6 5") if sc["seats"] else []),
        ),
        *by_module(
            "lines-profile",
            lambda m: [r for f in families for r in strokes(lines[m][(2, f)], sc["profile"][f], sc["line"][f])],
        ),
        *layer("annotation", annotation),
        *layer(
            "key-assembled",
            filled(key)
            + [f'<path fill="none" stroke="{INK}" stroke-width="0.6" stroke-linejoin="round" d="{d}"/>' for d in key_medium]
            + [f'<path fill="none" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round" d="{d}"/>' for d in key_profile]
            + key_caption,
        ),
        *layer("title-block", title),
        "</svg>",
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / ("AFD_exploded_view.svg" if variant == "feed" else f"AFD_exploded_view_{variant}.svg")
    target.write_text("\n".join(svg))
    subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(target.with_suffix(".pdf")), str(target)], check=True)
    subprocess.run(["rsvg-convert", "-w", "2400", "-o", str(target.with_suffix(".png")), str(target)], check=True)
    if font_file(500) is None:
        print("note: Inter is not installed here. Label widths were estimated and the PDF and PNG use a stand-in font.")
    counts = {
        name: sum(len(lines[m][(i, o)]) for m in modules for o in families)
        for i, name in enumerate(("hairline", "medium", "profile"))
    }
    print(
        f"{variant}: sheet {sheet_w} x {sheet_h} px ({sheet_w / 3:.0f} x {sheet_h / 3:.0f} mm at 1:2), "
        f"{len(sc['show'])} labels, lines {counts}"
    )
    seats, size = len(seat_lines) + len(outline_lines) + len(ghost_lines), target.stat().st_size // 1024
    print(f"  {sum(map(len, fills.values()))} fills, {len(axes_lines)} axis and {seats} outline, seat and ghost lines, {size} kB")


if __name__ == "__main__":
    for chosen in sys.argv[1:] or VARIANTS:
        main(chosen)
