"""Labelled sheets of the rod feeder from its cut faces: cad/previews/rod_feeder_sections.png, rod_feeder_plans.png
and rod_feeder_power.png

    cad run cad/layout/rod_feeder.py
    cad run cad/scripts/rod_feeder_cuts.py
    python3 cad/scripts/rod_feeder_sheet.py

Flat colours, one per module; numbered callouts shared by every view; cable routes as dashed lines; no texture.
The outside view is a snapshot of the model. Needs matplotlib and pillow.
"""

import json
import math
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection, PolyCollection  # noqa: E402
from matplotlib.patches import Circle, Patch, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PRE = ROOT / "cad" / "previews"
DOC = "29b3cdab-6fcc-5c37-8e24-3dc06f0181d1"  # rod_feeder: the id follows the script path and model name
INK, FEED, CABLE, PAPER = "#1f2d3d", "#c85f10", "#b0206a", "white"
GROUPS = {
    "Hopper": "#cfe0ee",
    "Feed": "#e8741c",
    "Metering": "#5fb3a6",
    "Spreader": "#4f6aa3",
    "Base": "#b9a6cf",
    "Rod": "#57a86a",
    "Bought parts": "#4b5866",
    "Screws and pins": "#11161c",
    "Seals": "#e3b23c",
    "Cables": "#b0206a",
}
FEED_NUMS = (6, 13, 16)

# number, part labels it covers, name
PARTS = [
    (1, ("hanging_eye",), "Hanging eye: the whole feeder hangs here"),
    (2, ("rod_upper", "rod_lower"), "Fixed hollow rod, 2 lengths, with cable holes"),
    (3, ("rod_collar", "rod_spacer"), "Spacers on the rod"),
    (4, ("hopper_lid", "fill_cap"), "Lid and fill cap"),
    (5, ("hopper",), "Hopper: ring round the rod, sloped floor"),
    (6, ("hopper_feed",), "Feed to the refill mark"),
    (7, ("motor_bay_lid", "board_bay_lid"), "Bay lid, screwed down on a gasket (2)"),
    (8, ("wheel_motor",), "Wheel motor, geared NEMA 17"),
    (9, ("controller_board", "esp32_module"), "Controller board with the ESP32 on its sockets"),
    (10, ("metering_top",), "Top plate with both bays and the cable channel"),
    (11, ("feed_wheel",), "Feed wheel, 8 pockets, 20 mm thick, rim gear"),
    (12, ("wheel_pinion",), "Wheel pinion, 36 teeth"),
    (13, ("feed_in_pockets",), "Feed in the pockets"),
    (14, ("wheel_floor",), "Wheel floor, 4 outlet slots"),
    (15, ("weigh_tray",), "Weigh tray: 4 funnels, hangs on the load cell"),
    (16, ("feed_in_tray",), "Feed being weighed"),
    (17, ("load_cell",), "Load cell, 1 kg"),
    (18, ("shutter",), "Shutter ring, drawn closed"),
    (19, ("shutter_servo", "servo_horn", "shutter_arm", "shutter_link"), "Shutter servo, horn, arm and link"),
    (20, ("metering_body",), "Metering housing: 4 holes with collars and spouts"),
    (21, ("spreader",), "Spreader: disc, cone, six curved vanes and sleeve; it turns"),
    (22, ("bearing_upper", "bearing_lower"), "Bearing 6805 (2)"),
    (23, ("disc_gear",), "Sleeve gear, 48 teeth"),
    (24, ("disc_pinion",), "Motor pinion, 16 teeth"),
    (25, ("base_cover",), "Base cover"),
    (26, ("motor_plate",), "Motor plate"),
    (27, ("disc_motor",), "Disc motor, geared DC"),
    (28, ("disc_hall",), "Hall switch under the disc gear, and 4 magnets in it"),
    (29, ("base_body",), "Base housing, pinned to the rod"),
    (30, ("battery_pack",), "Battery: two 18650 cells with their own protection, on a shelf above the board"),
    (31, ("charge_port",), "Charging port with a rubber cap, sideways under a hood"),
    (32, ("power_switch",), "Power switch: sealed toggle, sideways under its own hood"),
    (33, ("regulator",), "Regulator, 5 V, on the controller board"),
    (34, ("fuse_holder",), "Fuse, 3 A, in the battery lead"),
    (35, ("hall_switch",), "Hall switch in the top plate, and 8 magnets in the wheel"),
    (36, ("flywheel_ring",), "Flywheel ring: 4 mm stainless plate under the disc, held by 6 screws"),
]
MODULE = {
    "1  Hopper": ("Hopper", (4, 5, 6)),
    "2  Metering and its electronics": ("Metering", (7, 8, 30, 31, 32, 33, 34, 35, *range(9, 21))),
    "3  Spreader": ("Spreader", (21, 22, 23, 36)),
    "4  Base: disc motor and its speed sensor": ("Base", (24, 25, 26, 27, 28, 29)),
    "Rod: carries everything": ("Rod", (1, 2, 3)),
}
# which numbers each cut labels, and the side to look for the part on (L or R) where it matters
VIEW = {
    "A": {
        1: None,
        2: "R",
        4: "L",
        5: "L",
        6: "R",
        10: "L",
        11: "L",
        13: "R",
        14: "L",
        15: "L",
        17: "R",
        20: "L",
        3: "R",
        21: "L",
        22: "R",
        23: "L",
        24: "R",
        25: "L",
        26: "R",
        27: "R",
        28: "L",
        29: "L",
        36: "R",
    },
    "B": {6: "R", 11: "L", 14: "R", 15: "L", 16: "R", 18: "L", 20: "R", 21: "L", 22: "R", 23: "L", 25: "L", 29: "R"},
    "K": {
        31: "R",
        33: "R",
        30: "R",
        2: "R",
        5: "R",
        7: "R",
        8: "L",
        9: "R",
        10: "R",
        11: "R",
        12: "L",
        20: "L",
        21: "R",
        29: "R",
    },
}


def draw_cut(ax, faces):
    for f in faces:
        pts = f["pts"]
        ax.add_collection(
            PolyCollection(
                [[pts[i] for i in t] for t in f["tris"]],
                facecolors=f["color"],
                edgecolors=f["color"],
                linewidths=0.5,
                antialiaseds=False,
                zorder=2,
            )
        )
        ax.add_collection(LineCollection(f["lines"], colors=INK, linewidths=0.5, zorder=3, capstyle="round"))


def anchors(faces, wanted):
    """Where each numbered callout points in this view: its part's largest cut face on the wanted side."""
    out = {}
    for num, labels, _ in PARTS:
        if num not in wanted:
            continue
        mine = [f for f in faces if f["label"] in labels]
        if wanted[num]:
            mine = [f for f in mine if (f["centre"][0] < 0) == (wanted[num] == "L")] or mine
        if mine:
            best = max(mine, key=lambda f: f["area"])
            cx, cy = best["centre"]  # a hollow face's centre can lie in the hole: use the nearest triangle's
            mids = [tuple(sum(best["pts"][i][k] for i in t) / 3 for k in (0, 1)) for t in best["tris"]]
            out[num] = min(mids, key=lambda m: (m[0] - cx) ** 2 + (m[1] - cy) ** 2)
    return out


def balloons(ax, pts, x_left, x_right, lo, hi, gap, r):
    """Number each anchor from the nearer margin; balloons keep the anchors' order so leaders do not cross."""
    for xb, column in (
        (x_left, {n: p for n, p in pts.items() if p[0] < 0}),
        (x_right, {n: p for n, p in pts.items() if p[0] >= 0}),
    ):
        order = sorted(column, key=lambda n: -column[n][1])
        ys = [min(hi, column[n][1]) for n in order]
        for k in range(1, len(ys)):
            ys[k] = min(ys[k], ys[k - 1] - gap)
        if ys and ys[-1] < lo:
            ys[-1] = lo
            for k in range(len(ys) - 2, -1, -1):
                ys[k] = max(ys[k], ys[k + 1] + gap)
        for n, yb in zip(order, ys, strict=True):
            px, py = column[n]
            col = FEED if n in FEED_NUMS else INK
            ax.plot([px, xb], [py, yb], color=col, lw=0.8, zorder=5)
            ax.add_patch(Circle((px, py), r * 0.16, color=col, zorder=6))
            ax.add_patch(Circle((xb, yb), r, facecolor=PAPER, edgecolor=col, lw=1.1, zorder=7))
            ax.text(xb, yb, str(n), ha="center", va="center", fontsize=9.5, color=col, zorder=8, fontweight="bold")


def cable(ax, path, letter=None, at=None):
    ax.plot(*zip(*path, strict=True), color=CABLE, lw=1.8, ls=(0, (3, 2)), zorder=9)
    if letter:
        ax.add_patch(Rectangle((at[0] - 9, at[1] - 9), 18, 18, facecolor=PAPER, edgecolor=CABLE, lw=1.1, zorder=10))
        ax.text(at[0], at[1], letter, ha="center", va="center", fontsize=9.5, color=CABLE, zorder=11, fontweight="bold")


def frame(ax, xlim, ylim, title, note):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=15, color=INK, fontweight="bold", loc="left", pad=22)
    ax.text(0, 1.0, note, transform=ax.transAxes, fontsize=10.5, color=INK, va="bottom")


def parts_list(fig, x, y, used):
    for module, (group, nums) in MODULE.items():
        fig.patches.append(
            Rectangle((x, y - 0.004), 0.009, 0.016, transform=fig.transFigure, facecolor=GROUPS[group], edgecolor=INK, lw=0.6)
        )
        fig.text(x + 0.013, y, module, fontsize=12.5, color=INK, fontweight="bold", va="bottom")
        y -= 0.0200
        for num, _, name in PARTS:
            if num in nums and num in used:
                col = FEED if num in FEED_NUMS else INK
                fig.text(x + 0.010, y, f"{num}", fontsize=10.5, color=col, fontweight="bold", va="bottom", ha="right")
                fig.text(x + 0.015, y, name, fontsize=10.5, color=col, va="bottom")
                y -= 0.0170
        y -= 0.008
    return y


def sections(d):
    fig = plt.figure(figsize=(27, 15.6), dpi=140, facecolor=PAPER)
    c, info = d["const"], d["info"]
    top_z, plate_z = c["MET_Z"] + c["MET_H"], c["MET_Z"] + c["MET_H"] - c["PLATE_T"]
    used = {19, 31, 36}
    views = (
        ("A", "Section A-A, through two inlet slots", "Hopper to wheel pockets; the load cell and its cable chase."),
        ("B", "Section B-B, through two outlet slots", "Wheel pockets to funnels, then the four holes over the disc."),
        ("K", "Section K-K, along the cable channel", "Both sealed bays, the wheel's motor and pinion, the rod's cross hole."),
    )
    for k, (key, title, note) in enumerate(views):
        ax = fig.add_axes([0.012 + 0.248 * k, 0.02, 0.245, 0.87])
        faces = [f for f in d[key] if not (key != "A" and f["label"] == "hanging_eye")]  # the eye lies across the other cuts
        draw_cut(ax, faces)
        pts = anchors(faces, VIEW[key])
        used |= set(pts)
        balloons(ax, pts, -202, 202, 6, 646, 27, 11.5)
        frame(ax, (-220, 220), (-20, 678), title, note)
        if key == "A":
            for name, z in (
                ("1 HOPPER", c["HOP_Z"] + c["HOP_H"] / 2),
                ("2 METERING", c["MET_Z"] + c["MET_H"] / 2),
                ("3 SPREADER", c["DISC_Z"] + 22),
                ("4 BASE", c["BASE_H"] / 2),
            ):
                ax.text(-219, z, name, rotation=90, fontsize=9.5, color="#6b7785", va="center", ha="center")
            cable(ax, [(0, top_z - 2.5), (0, 16), (27, 13), (52, 5.5)], "d", (20, -9))
            cable(ax, [(120.5, plate_z + 22), (120.5, c["MET_Z"] + 25), (112, c["MET_Z"] + 25)], "c", (150, c["MET_Z"] + 62))
            ax.plot([129, 141], [c["MET_Z"] + 55, c["MET_Z"] + 62], color=CABLE, lw=0.8, zorder=9)
        if key == "K":
            y = top_z - 2.5
            cable(ax, [(0, y), (0, c["MET_Z"] - 40)])
            cable(ax, [(0, y), (100, y), (107, plate_z + 24), (114, plate_z + 44)], "a", (56, top_z + 24))
            ax.plot([56, 56], [top_z + 15, y + 2], color=CABLE, lw=0.8, zorder=9)
            cable(ax, [(0, y), (-100, y), (-103, plate_z + 12), (-103, plate_z + 60)], "b", (-34, top_z + 24))
            ax.plot([-28, -13], [top_z + 15, y + 2], color=CABLE, lw=0.8, zorder=9)
    fig.text(
        0.012,
        0.96,
        "AFD feeder, rod layout: four closed modules on one fixed hollow rod",
        fontsize=21,
        color=INK,
        fontweight="bold",
    )
    fig.text(
        0.012,
        0.936,
        f"Cut faces only, flat colour by module. {info['height']:.0f} mm tall, 240 mm across the disc. "
        f"Drawn with all {info['screws']} screws and pins, gear teeth, cable holes and the shutter's hangers.",
        fontsize=11.5,
        color=INK,
    )
    x = 0.762
    y = parts_list(fig, x, 0.955, used)
    for group, text in (
        ("Bought parts", "Bought parts: motors, boards, load cell, servo, bearings"),
        ("Screws and pins", f"Screws (M2, M3, M5) and cross pins: {info['screws']} in all"),
        ("Seals", "Gaskets under the two bay lids; rubber cap on the port"),
        ("Cables", "Cables, each through its own hole or channel"),
    ):
        fig.patches.append(
            Rectangle((x, y - 0.004), 0.009, 0.016, transform=fig.transFigure, facecolor=GROUPS[group], edgecolor=INK, lw=0.6)
        )
        fig.text(x + 0.013, y, text, fontsize=10.5, color=INK, va="bottom")
        y -= 0.0195
    y -= 0.006
    fig.text(x, y, "Power and cable route (dashed)", fontsize=12.5, color=CABLE, fontweight="bold", va="bottom")
    y -= 0.006
    for letter, text in (
        ("", "Power is the battery (30) in the electronics bay.\nNo cable comes in from outside."),
        ("a", "Channel in the top plate, from the electronics bay\nto the rod; the hopper's floor closes it"),
        ("b", "Through the rod's cross hole to the motor bay"),
        ("c", "Chase on the housing wall, bay to load cell"),
        ("d", "Down inside the rod, out through the boss to\nthe disc's motor and its Hall switch"),
    ):
        fig.text(x + 0.010, y, letter, fontsize=10.5, color=CABLE, fontweight="bold", va="top", ha="right")
        fig.text(x + 0.015, y, text, fontsize=10.5, color=INK, va="top")
        y -= 0.0170 * (1 + text.count("\n")) + 0.002
    fig.savefig(PRE / "rod_feeder_sections.png")
    plt.close(fig)


def slot_outline(deg, r0, r1, at):
    a0, a1 = math.radians(at - deg / 2), math.radians(at + deg / 2)
    arc = lambda r, s, e: [(r * math.cos(s + (e - s) * k / 12), r * math.sin(s + (e - s) * k / 12)) for k in range(13)]  # noqa: E731
    return arc(r0, a0, a1) + arc(r1, a1, a0) + [arc(r0, a0, a1)[0]]


def plans(d):
    fig = plt.figure(figsize=(27, 15.4), dpi=140, facecolor=PAPER)
    c, info, link = d["const"], d["info"], d["linkage"]
    p = lambda r, a: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))  # noqa: E731

    def tag(ax, xy, to, text, colour=INK):
        left = to[0] < xy[0]
        ax.plot([xy[0], to[0]], [xy[1], to[1]], color=colour, lw=0.8, zorder=9)
        ax.add_patch(Circle(xy, 1.8, color=colour, zorder=9))
        ax.text(
            to[0] + (-4 if left else 4),
            to[1],
            text,
            fontsize=10.5,
            color=colour,
            va="center",
            ha="right" if left else "left",
            zorder=9,
        )

    lim = ((-300, 300), (-168, 178))
    ax = fig.add_axes([0.003, 0.47, 0.33, 0.40])
    draw_cut(ax, d["C"])
    for a in (0, 90, 180, 270):
        ax.add_collection(
            LineCollection([slot_outline(c["SLOT_DEG"], c["SLOT_R0"], c["SLOT_R1"], a)], colors=FEED, linewidths=2.2, zorder=6)
        )
    for a in (45, 135, 225, 315):
        ax.add_collection(
            LineCollection(
                [slot_outline(c["SLOT_DEG"], c["SLOT_R0"], c["SLOT_R1"], a)],
                colors=INK,
                linewidths=1.6,
                linestyles=(0, (4, 2.5)),
                zorder=6,
            )
        )
    frame(ax, *lim, "Plan C-C, through the feed wheel", "Seen from above, at rest between two turns.")
    tag(ax, p(70, 0), (150, -50), "Inlet slot above (4):\nthis pocket is full", FEED)
    tag(ax, p(70, 45), (150, 110), "Outlet slot below (4):\nthis pocket has emptied")
    tag(ax, p(82, 18), (150, 32), "Land between slots: wider\nthan a pocket, so feed never\nruns straight through")
    tag(ax, p(114.5, 310), (150, -125), "Metering housing")
    tag(ax, p(121, c["MOTOR_DEG"] + 5), (-170, 20), "Wheel pinion, 36 teeth,\nin its bay")
    tag(ax, p(92.5, 160), (-160, 100), "Rim gear, 125 teeth")
    tag(ax, p(75, 247.5), (-160, -110), "Feed wheel, 8 pockets,\n20 mm thick")
    tag(ax, p(9.5, 235), (-60, -150), "Fixed hollow rod")
    ax.annotate(
        "", xy=p(130, 112), xytext=p(130, 68), arrowprops=dict(arrowstyle="->", color=INK, lw=1.4, connectionstyle="arc3,rad=0.2")
    )
    ax.text(*p(152, 90), "one turn: 45 deg", fontsize=10.5, color=INK, ha="center", va="center")
    mag_r = math.hypot(*c["HALL_AT"])
    for k in range(8):
        ax.add_patch(
            Circle(
                p(mag_r, c["HALL_DEG"] + 45 * k),
                c["MAGNET"][0] / 2,
                facecolor=GROUPS["Bought parts"],
                edgecolor=PAPER,
                lw=0.8,
                zorder=7,
            )
        )
    lead = d["cables"]["cable_hall"]
    ax.plot([q[0] for q in lead], [q[1] for q in lead], color=CABLE, lw=2.0, solid_capstyle="round", zorder=8)
    ax.add_patch(Circle(p(mag_r, c["HALL_DEG"]), 5.5, facecolor="none", edgecolor=CABLE, lw=2.0, zorder=9))
    tag(ax, p(mag_r + 5.5, c["HALL_DEG"]), (150, 74), "35  Hall switch in the top plate,\nover a magnet at every stop", CABLE)
    tag(ax, p(mag_r, c["HALL_DEG"] + 135), (-160, 150), "Magnet (8), one on each land")

    ax = fig.add_axes([0.335, 0.47, 0.33, 0.40])
    draw_cut(ax, d["D"])
    for name in ("cable_load_cell", "cable_servo"):
        pts = d["cables"][name]
        ax.plot([q[0] for q in pts], [q[1] for q in pts], color=CABLE, lw=2.0, solid_capstyle="round", zorder=7)
    frame(ax, *lim, "Plan D-D, through the weigh tray", "Seen from above. The tray touches only the load cell.")
    tag(ax, p(99, 45), (150, 115), "Funnel (4), each over\na hole to the disc")
    tag(ax, (70, 0), (150, -35), "Load cell, 1 kg: screwed to\nthe wall at one end, to the\ntray at the other")
    tag(ax, (120.5, 5), (150, 40), "Cable chase")
    tag(ax, p(66, 315), (150, -125), "Feed being weighed", FEED)
    tag(ax, (0, c["SERVO_AT"][1] + 8), (-160, 130), "Shutter servo,\nrides on the tray")
    tag(ax, p(93.9, 192), (-160, 20), "Hanger (4): the shutter\nrests on its foot")
    tag(ax, p(114.5, 215), (-160, -70), "Metering housing")
    tag(ax, p(17, 250), (-60, -150), "Hub, pinned to the rod")

    # the shutter and its linkage, drawn from the model's numbers: closed solid, open dashed
    ax = fig.add_axes([0.667, 0.47, 0.33, 0.40])
    frame(
        ax,
        *lim,
        "Plan E, the shutter and its linkage",
        "Seen from above. Solid: closed. Dashed: open, after the servo turns it 45 deg.",
    )
    ax.add_patch(Circle((0, 0), 92, facecolor="#bfe3dc", edgecolor=INK, lw=0.8, zorder=2))
    ax.add_patch(Circle((0, 0), 30, facecolor=PAPER, edgecolor=INK, lw=0.8, zorder=3))
    for a in (0, 90, 180, 270):
        ax.add_patch(Circle(p(c["PORT_R"], a), c["PORT_D"] / 2 + 1, facecolor=PAPER, edgecolor=INK, lw=0.8, zorder=3))
    for a in (45, 135, 225, 315):
        ax.add_patch(
            Circle(p(c["PORT_R"], a), c["PORT_D"] / 2, facecolor="none", edgecolor=FEED, lw=1.8, ls=(0, (4, 2.5)), zorder=4)
        )
    ax.add_patch(Circle((0, 0), c["HUB_R"], facecolor=GROUPS["Metering"], edgecolor=INK, lw=0.8, zorder=4))
    ax.add_patch(Circle((0, 0), c["ROD_OD"] / 2, facecolor=GROUPS["Rod"], edgecolor=INK, lw=0.8, zorder=5))
    ax.add_patch(Circle((0, 0), c["ROD_BORE"] / 2, facecolor=PAPER, edgecolor=INK, lw=0.8, zorder=6))
    s = c["SERVO_AT"]
    ax.add_patch(
        Rectangle((-6.1, s[1] + 5.7 - 11.4), 12.2, 22.8, facecolor=GROUPS["Bought parts"], edgecolor=INK, lw=0.8, zorder=5)
    )
    for state, style, alpha in (("open", (0, (4, 2.5)), 0.75), ("closed", "solid", 1.0)):
        pin, tip = link[state]
        ax.plot([pin[0], tip[0]], [pin[1], tip[1]], color=INK, lw=4.5, ls=style, alpha=alpha, solid_capstyle="round", zorder=7)
        ax.plot([s[0], tip[0]], [s[1], tip[1]], color="#7b8794", lw=4.5, ls=style, alpha=alpha, solid_capstyle="round", zorder=8)
        for q in (pin, tip):
            ax.add_patch(Circle(q, 3.2, facecolor=PAPER, edgecolor=INK, lw=1.1, zorder=9))
    ax.add_patch(Circle(s, 3.2, facecolor=INK, zorder=9))
    ax.annotate(
        "",
        xy=link["open"][0],
        xytext=link["closed"][0],
        arrowprops=dict(arrowstyle="->", color=INK, lw=1.4, connectionstyle="arc3,rad=0.35"),
    )
    pc, tc = link["closed"]
    tag(ax, (0, s[1] + 14), (-150, 140), "Servo, on the tray")
    tag(
        ax,
        ((s[0] + tc[0]) / 2, (s[1] + tc[1]) / 2),
        (-150, 95),
        f"Arm, {c['HORN']:.0f} mm:\nswings {info['servo_swing']:.0f} deg",
    )
    tag(ax, ((pc[0] + tc[0]) / 2, (pc[1] + tc[1]) / 2), (150, 120), f"Link, {c['LINK']:.0f} mm")
    tag(ax, pc, (150, 10), "Pin on the shutter:\nmoves 45 deg round the rod")
    tag(ax, p(66 + 24, 0), (150, -50), "Hole in the shutter (4)")
    tag(ax, p(66 + 22, 315), (150, -125), "Funnel mouth above (4):\nshut now, open after the turn", FEED)
    tag(ax, p(80, 200), (-150, -60), "Shutter ring, hung\nunder the tray")
    tag(ax, p(17, 250), (-60, -150), "Hub, pinned to the rod")

    # the spreader from above, and one vane from the side, drawn from the model's numbers
    lag = math.tan(math.radians(c["VANE_LAG_DEG"]))
    v_angle = lambda r: -math.degrees(lag * math.log(r / c["VANE_R0"]))  # noqa: E731
    radii = [c["VANE_R0"] + (c["VANE_R1"] - c["VANE_R0"]) * k / 40 for k in range(41)]
    ax = fig.add_axes([0.003, 0.01, 0.30, 0.40])
    frame(ax, *lim, "Plan F, the spreader from above", "Six curved vanes run from the sleeve, over the cone, to the rim.")
    ax.add_patch(Circle((0, 0), c["DISC_R"], facecolor="#c3cde6", edgecolor=INK, lw=0.8, zorder=2))
    ax.add_patch(Circle((0, 0), c["CONE_R"], facecolor="#9fafd6", edgecolor=INK, lw=0.8, zorder=3))
    ax.add_patch(Circle((0, 0), c["SLEEVE_OUT"], facecolor=GROUPS["Spreader"], edgecolor=INK, lw=0.8, zorder=5))
    ax.add_patch(Circle((0, 0), c["ROD_OD"] / 2, facecolor=GROUPS["Rod"], edgecolor=INK, lw=0.8, zorder=6))
    ax.add_patch(Circle((0, 0), c["ROD_BORE"] / 2, facecolor=PAPER, edgecolor=INK, lw=0.8, zorder=7))
    for k in range(c["VANES"]):
        a0 = 20 + 360 / c["VANES"] * k
        ax.plot(
            *zip(*[p(r, a0 + v_angle(r)) for r in radii], strict=True), color="#2c3f73", lw=3.2, solid_capstyle="round", zorder=4
        )
    for a in (45, 135, 225, 315):
        ax.add_patch(
            Circle(p(c["PORT_R"], a), c["FLOOR_HOLE_D"] / 2, facecolor="none", edgecolor=FEED, lw=1.8, ls=(0, (4, 2.5)), zorder=8)
        )
    ax.annotate(
        "", xy=p(132, 112), xytext=p(132, 68), arrowprops=dict(arrowstyle="->", color=INK, lw=1.4, connectionstyle="arc3,rad=0.2")
    )
    ax.text(*p(150, 90), "the disc turns this way", fontsize=10.5, color=INK, ha="center", va="center")
    tag(
        ax,
        p(100, 20 + v_angle(100)),
        (150, 60),
        f"Vane (6): {'trails' if c['VANE_LAG_DEG'] > 0 else 'leads'}\nthe radius by\n{abs(c['VANE_LAG_DEG']):.0f} deg",
    )
    tag(ax, p(c["VANE_R1"], 20 + v_angle(c["VANE_R1"])), (150, -20), "Ends 2 mm\nfrom the rim")
    tag(ax, p(66 + 22, 315), (150, -110), "Feed lands here,\nfrom the four\nholes above", FEED)
    tag(ax, p(40, 200), (-150, -90), f"Cone, {c['CONE_DEG']:.0f} deg slope,\n{2 * c['CONE_R']:.0f} mm across")
    tag(ax, p(30, 140 + v_angle(30)), (-150, 90), "Vane starts at\nthe sleeve, on\ntop of the cone")
    tag(ax, p(110, 250), (-150, -150), f"Disc, {2 * c['DISC_R']:.0f} mm")

    ax = fig.add_axes([0.305, 0.03, 0.255, 0.36])
    top = c["DISC_Z"] + c["DISC_FLOOR"]
    slope = math.tan(math.radians(c["CONE_DEG"]))
    surf = lambda r: top + max(0.0, c["CONE_R"] - r) * slope  # noqa: E731
    ax.set_xlim(-10, 150)
    ax.set_ylim(c["DISC_Z"] - 22, c["MET_Z"] + 30)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Side view of one vane, laid flat", fontsize=15, color=INK, fontweight="bold", loc="left", pad=22)
    note = "Right half of the spreader. The vane stands 20 mm tall on the cone's slope, then on the disc."
    ax.text(0, 1.0, note, transform=ax.transAxes, fontsize=10.5, color=INK, va="bottom")
    r0, r1, h, cr, so = c["VANE_R0"], c["VANE_R1"], c["VANE_H"], c["CONE_R"], c["SLEEVE_OUT"]
    vane_side = [(r0, surf(r0)), (cr, top), (r1, top), (r1, top + h), (cr, top + h), (r0, surf(r0) + h)]
    ax.add_patch(plt.Polygon(vane_side, facecolor="#2c3f73", edgecolor=INK, lw=0.8, zorder=3))
    body = [
        (cr - 4, c["DISC_Z"]),
        (c["DISC_R"], c["DISC_Z"]),
        (c["DISC_R"], top),
        (cr, top),
        (so, surf(so)),
        (so, surf(so) - 4.5),
    ]
    ax.add_patch(plt.Polygon(body, facecolor=GROUPS["Spreader"], edgecolor=INK, lw=0.8, zorder=4))
    z_lo = c["DISC_Z"] - 18
    ax.add_patch(
        Rectangle(
            (c["SLEEVE_IN"], z_lo),
            so - c["SLEEVE_IN"],
            surf(so) + 1.5 - z_lo,
            facecolor=GROUPS["Spreader"],
            edgecolor=INK,
            lw=0.8,
            zorder=4,
        )
    )
    ax.add_patch(
        Rectangle(
            (c["ROD_BORE"] / 2, z_lo),
            (c["ROD_OD"] - c["ROD_BORE"]) / 2,
            c["MET_Z"] + 12 - z_lo,
            facecolor=GROUPS["Rod"],
            edgecolor=INK,
            lw=0.8,
            zorder=2,
        )
    )
    ax.add_patch(
        Rectangle(
            (c["HUB_R"], c["MET_Z"]), c["MET_R"] - c["HUB_R"], 5, facecolor=GROUPS["Metering"], edgecolor=INK, lw=0.8, zorder=2
        )
    )
    lo, hi = c["PORT_R"] - c["FLOOR_HOLE_D"] / 2, c["PORT_R"] + c["FLOOR_HOLE_D"] / 2
    ax.add_patch(Rectangle((lo, c["MET_Z"] - 1), hi - lo, 7, facecolor=PAPER, edgecolor=PAPER, zorder=3))
    for x0 in (lo - 2.5, hi):
        ax.add_patch(Rectangle((x0, c["MET_Z"] - 8), 2.5, 13, facecolor=GROUPS["Metering"], edgecolor=INK, lw=0.8, zorder=4))
    for x0 in (lo + 8, c["PORT_R"], hi - 8):
        ax.annotate(
            "", xy=(x0, surf(x0) + h + 3), xytext=(x0, c["MET_Z"] - 10), arrowprops=dict(arrowstyle="->", color=FEED, lw=1.6)
        )
    ax.plot([0, 0], [c["DISC_Z"] - 22, c["MET_Z"] + 12], color=INK, lw=0.8, ls=(0, (8, 3, 2, 3)), zorder=1)
    ax.annotate("", xy=(r1 + 6, top), xytext=(r1 + 6, top + h), arrowprops=dict(arrowstyle="<->", color=INK, lw=1.0))
    ax.text(r1 + 9, top + h / 2, f"{h:.0f} mm", fontsize=10.5, color=INK, va="center")
    ax.text(c["PORT_R"], c["MET_Z"] + 10, "hole under the weigh tray", fontsize=10.5, color=INK, ha="center")
    ax.text(c["PORT_R"] + 30, (c["MET_Z"] + top + h) / 2, "feed falls onto\nthe vanes", fontsize=10.5, color=FEED, va="center")
    ax.text(92, c["DISC_Z"] - 9, "disc", fontsize=10.5, color=INK, ha="center")
    ax.text(84, top + h / 2, "vane", fontsize=10.5, color=PAPER, ha="center", va="center", zorder=6)
    ax.text(40, surf(40) - 14, "cone", fontsize=10.5, color=INK, ha="center")
    ax.text(-2, c["DISC_Z"] - 9, "rod", fontsize=10.5, color=INK, ha="right")

    # the Hall switch, cut along its lead: parallel to K-K, through the switch and the magnet under it
    ax = fig.add_axes([0.575, 0.03, 0.215, 0.36])
    plate_z, top_z = c["MET_Z"] + c["MET_H"] - c["PLATE_T"], c["MET_Z"] + c["MET_H"]
    hx = c["HALL_AT"][0]
    shown = ("metering_top", "feed_wheel", "hall_switch", "cable_hall", "hopper", "hopper_feed")
    draw_cut(ax, [f for f in d["H"] if f["label"] in shown or f["label"].startswith("magnet_")])
    ax.set_xlim(hx - 17, hx + 58)
    ax.set_ylim(plate_z - 16, top_z + 12)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Detail: the Hall switch", fontsize=15, color=INK, fontweight="bold", loc="left", pad=22)
    ax.text(
        0,
        1.0,
        "Cut along its lead, 6 mm beside Section K-K. The wheel is at a stop.",
        transform=ax.transAxes,
        fontsize=10.5,
        color=INK,
        va="bottom",
    )
    ax.add_patch(
        Rectangle((hx + 17, plate_z - 16), 41, top_z - plate_z + 28, facecolor=PAPER, edgecolor=PAPER, zorder=4)
    )  # room for the notes

    def note(xy, z, text, colour=INK):
        ax.plot([xy[0], hx + 19], [xy[1], z], color=colour, lw=0.8, zorder=9)
        ax.add_patch(Circle(xy, 0.28, color=colour, zorder=9))
        ax.text(hx + 19.8, z, text, fontsize=10.5, color=colour, va="center", ha="left", zorder=9)

    note((hx + 9, top_z + 1.5), top_z + 8.5, "Hopper floor: closes\nthe groove")
    note((hx + 10, plate_z + 5.5), top_z + 1, "Lead, in a side groove of\nthe cable channel, to the\nelectronics bay", CABLE)
    note((hx + 1.2, plate_z + 0.75), plate_z + 0.5, "35  Hall switch, flat in a\npocket in the top plate")
    note((hx + 2.2, plate_z - 0.35), plate_z - 5.5, "0.7 mm between them")
    note((hx + 1.5, plate_z - 2.2), plate_z - 11.5, "Magnet, 6 x 3 mm, glued in\nthe wheel: one on each of\nits 8 lands")
    ax.text(hx - 12, plate_z + 1.5, "top plate", fontsize=10.5, color=INK, va="center", zorder=9)
    ax.text(hx - 12, plate_z - 9, "feed wheel", fontsize=10.5, color=INK, va="center", zorder=9)

    snap = PRE / "_rod_outside.png"
    display = json.dumps({"mode": "shaded", "hidden": ["rod_feeder/hopper_feed"]})
    subprocess.run(
        [
            "cad",
            "model",
            "snapshot",
            DOC,
            str(snap),
            "--camera",
            "60:30",
            "--display",
            display,
            "--width",
            "1000",
            "--height",
            "1500",
        ],
        check=True,
        capture_output=True,
    )
    shot = Image.open(snap).convert("RGB")
    back = shot.getpixel((2, 2))  # the snapshot's backdrop becomes the sheet's white
    shot.putdata([(255, 255, 255) if max(abs(q - b) for q, b in zip(px, back, strict=True)) < 6 else px for px in shot.getdata()])
    ax = fig.add_axes([0.80, 0.01, 0.19, 0.41])
    ax.imshow(shot)
    ax.axis("off")
    ax.set_title("Outside view", fontsize=15, color=INK, fontweight="bold", loc="left", pad=22)
    ax.text(
        0,
        1.0,
        "Motors, gears, boards, scale and cables are all housed.",
        transform=ax.transAxes,
        fontsize=10.5,
        color=INK,
        va="bottom",
    )
    snap.unlink()
    fig.text(
        0.012,
        0.965,
        "AFD feeder, rod layout: the feed wheel, the weigh tray, the shutter and the outside",
        fontsize=21,
        color=INK,
        fontweight="bold",
    )
    fig.legend(
        handles=[Patch(facecolor=v, edgecolor=INK, label=k) for k, v in GROUPS.items()],
        loc="upper left",
        ncol=9,
        frameon=False,
        fontsize=10.5,
        bbox_to_anchor=(0.005, 0.937),
    )
    fig.text(
        0.012,
        0.945,
        f"Slots are {c['SLOT_DEG']:.0f} deg wide; a {info['slot_d']:.0f} mm circle fits in one. "
        f"One pocket holds {info['pocket_g']:.1f} g; one turn of 45 deg moves four pockets, {info['step_g']:.0f} g.",
        fontsize=11.5,
        color=INK,
    )
    fig.savefig(PRE / "rod_feeder_plans.png")
    plt.close(fig)


def power(d):
    """The electronics bay: cuts through the charging port and the switch, the bay from outside, a view, the power path."""
    fig = plt.figure(figsize=(30, 13.4), dpi=140, facecolor=PAPER)
    c = d["const"]
    b_in, depth = c["HOP_R"] + 0.6, c["BAY_DEPTH"]
    plate_z = c["MET_Z"] + c["MET_H"] - c["PLATE_T"]
    rim, wall_out, face = plate_z + 4 + c["BAY_INSIDE_H"], b_in + depth, b_in + depth - 8.5
    out, hy0, hy1 = c["HOOD"]
    s_out, sy0, sy1 = c["SWITCH_HOOD"]
    sw_deep, sw_w, sw_l, sw_bush, sw_lever, _ = c["SWITCH"]
    bump, switch_y = c["SWITCH_BUMP"], c["SWITCH_Y"]
    port_y, port_z, switch_z, shelf_z = c["PORT_Y"], rim - c["PORT_DROP"], rim - c["SWITCH_DROP"], plate_z + 94
    low, s_low = port_z - 20, switch_z - sw_l / 2 - 12
    bat = c["BATTERY"]
    turn = math.radians(-c["BAY_DEG"])  # cables are stored in the feeder's axes; the bay's own are turned by BAY_DEG
    along = lambda q: (q[0] * math.cos(turn) - q[1] * math.sin(turn), q[0] * math.sin(turn) + q[1] * math.cos(turn), q[2])  # noqa: E731
    dark, ghost = GROUPS["Bought parts"], "#7b8794"
    dashed = dict(facecolor="none", edgecolor=ghost, lw=1.2, ls=(0, (3, 2)), zorder=6)

    def tag(ax, xy, to, text, colour=INK):
        left = to[0] < xy[0]
        ax.plot([xy[0], to[0]], [xy[1], to[1]], color=colour, lw=0.8, zorder=9)
        ax.add_patch(Circle(xy, 1.1, color=colour, zorder=9))
        ax.text(
            to[0] + (-2.5 if left else 2.5),
            to[1],
            text,
            fontsize=10.5,
            color=colour,
            va="center",
            ha="right" if left else "left",
            zorder=9,
        )

    def bay_cut(box, key, title, note, hood_out):
        """One cut through the bay parallel to K-K: only the bay and what the cut passes through."""
        in_bay = {
            "metering_top",
            "board_bay_lid",
            "board_bay_gasket",
            "controller_board",
            "fuse_holder",
            "charge_port",
            "port_cap",
            "power_switch",
        }
        faces = [
            f
            for f in d[key]
            if (f["label"] in in_bay or f["label"].startswith(("screw_board", "cable_"))) and f["centre"][0] > b_in - 6
        ]
        ax = fig.add_axes(box)
        draw_cut(ax, faces)
        right, left = wall_out + hood_out + 16, b_in - 10
        frame(ax, (left - 78, right + 112), (plate_z - 16, rim + 22), title, note)
        ax.add_patch(Rectangle((b_in + 3.5, shelf_z + 3), bat[0], bat[2], **dashed))  # battery
        ax.add_patch(Rectangle((b_in + 2.5, shelf_z), depth - 5, 3, **dashed))  # shelf
        ax.add_patch(Rectangle((face - 20, plate_z + 30), 20, 51, **dashed))  # ESP32
        ax.text(b_in - 3, rim + 14, "hopper side", fontsize=10.5, color=ghost, ha="right")
        ax.text(wall_out + 3, rim + 14, "outside", fontsize=10.5, color=ghost, ha="left")
        tag(ax, (wall_out - 12, rim + 2.5), (right, rim + 13), "Lid, on its gasket")
        tag(ax, (face + 1, plate_z + 30), (right, plate_z + 26), "9  Controller board")
        tag(ax, (face - 10, plate_z + 60), (right, plate_z + 42), "ESP32 on its sockets (dashed)")
        tag(ax, (b_in + 16, shelf_z + 14), (left, rim - 28), "30  Battery (dashed)")
        tag(ax, (b_in + 12, shelf_z + 1.5), (left, rim - 44), "Shelf (dashed)")
        return ax, left, right

    # 1: a cut through the charging port
    ax, left, right = bay_cut(
        [0.003, 0.20, 0.265, 0.68],
        "P",
        "Cut through the charging port",
        f"Parallel to Section K-K, {port_y:.0f} mm to one side. Parts beside the cut are dashed.",
        out,
    )
    plug = dict(arrowstyle="->", color=CABLE, lw=1.8)
    ax.annotate("", xy=(wall_out + 11, port_z), xytext=(wall_out + out + 12, port_z), arrowprops=plug)
    tag(ax, (wall_out + out - 8, rim - 9.5), (right, rim - 2), "Hood: a sloping roof and two cheeks,\nopen in front and below")
    tag(ax, (wall_out + 6, port_z + 5), (right, rim - 18), "Rubber cap, on a tether: on\nwhenever the charger is off")
    tag(ax, (wall_out - 8, port_z), (right, rim - 34), "31  Charging port: DC barrel\njack, facing sideways")
    tag(ax, (wall_out + out + 8, port_z), (right, rim - 50), "The charger's plug goes in\nsideways, under the roof", CABLE)
    ax.add_patch(plt.Polygon([(wall_out, low), (wall_out + out, low), (wall_out + out, rim - 9), (wall_out, rim - 2)], **dashed))
    tag(ax, (wall_out + out - 6, low), (right, rim - 64), "Cheek (dashed, beside the cut)")
    tag(ax, (b_in + 8.5, shelf_z + 24), (left, rim - 12), "34  Fuse")
    tag(ax, (b_in + 19, rim - 6), (left, rim + 6), "Port's lead, to a splice\nby the fuse", CABLE)

    # 2: a cut through the power switch
    ax, left, right = bay_cut(
        [0.270, 0.20, 0.275, 0.68],
        "S",
        "Cut through the power switch",
        f"Parallel to Section K-K, {abs(switch_y):.0f} mm to the other side.",
        s_out,
    )
    face_x = wall_out + bump
    tag(ax, (wall_out + s_out - 8, rim - 9.5), (right, rim - 2), "Hood: longer than the port's,\nto cover the lever")
    tag(ax, (face_x - 2.5 + sw_bush + sw_lever - 2, switch_z), (right, rim - 17), "Lever: up is on, down is off")
    tag(ax, (face_x + 1.2, switch_z + 8), (right, rim - 29), "Nut, on a sealing washer")
    pocket = f"The wall steps out {bump:.0f} mm into a pocket\nthe switch's body fits: it cannot turn"
    tag(ax, (face_x - 1.2, switch_z - sw_l / 2 - 1.5), (right, rim - 43), pocket)
    tag(ax, (wall_out - 14, switch_z - 4), (right, rim - 59), "32  Power switch: sealed toggle,\nHoneywell 1TL1-2")
    ax.add_patch(
        plt.Polygon([(wall_out, s_low), (wall_out + s_out, s_low), (wall_out + s_out, rim - 9), (wall_out, rim - 2)], **dashed)
    )
    tag(ax, (wall_out + s_out - 6, s_low), (right, rim - 73), "Cheek (dashed, beside the cut)")
    lead_x = face_x - 2.5 - sw_deep - 1.6
    tag(ax, (lead_x, switch_z + 9), (left, rim - 8), "From the fuse, to the switch's\nscrew terminals", CABLE)
    tag(ax, (lead_x, switch_z - 12), (left, rim - 60), "From the switch\nto the board", CABLE)

    # 3: the bay seen from outside, outer wall drawn see-through. +y of the bay is on the right.
    ax = fig.add_axes([0.548, 0.20, 0.245, 0.68])
    frame(
        ax,
        (-140, 140),
        (plate_z - 16, rim + 22),
        "The bay from outside",
        "Outer wall, lid and board drawn see-through, with every cable in the bay.",
    )
    box = lambda y0, z0, w, h, fc, **kw: ax.add_patch(Rectangle((y0, z0), w, h, facecolor=fc, edgecolor=INK, lw=0.8, **kw))  # noqa: E731
    box(-56, plate_z, 112, rim - plate_z, GROUPS["Metering"], zorder=1)
    box(-53.5, plate_z + 4, 107, rim - plate_z - 4, PAPER, zorder=2)
    box(-42, shelf_z, 84, 3, GROUPS["Metering"], zorder=3)
    box(-bat[1] / 2, shelf_z + 3, bat[1], bat[2], dark, zorder=3)
    for k in (-1, 1):
        ax.add_patch(
            Rectangle((k * bat[1] / 4 - 14, shelf_z + 5), 28, bat[2] - 4, facecolor="none", edgecolor=PAPER, lw=0.8, zorder=4)
        )
    box(42, shelf_z + 6, 10, 34, dark, zorder=3)  # fuse holder
    for y0, z0, w, h in ((-50, plate_z + 9, 100, 80), (-14, plate_z + 30, 28, 51), (17.1, plate_z + 58, 17.8, 17.8)):
        ax.add_patch(Rectangle((y0, z0), w, h, facecolor="none", edgecolor=ghost, lw=1.2, ls=(0, (3, 2)), zorder=5))
    for pts in d["cables"].values():
        run = [along(q) for q in pts]
        run = [q for q in run if q[0] > b_in + 2 and q[2] > plate_z + 3]  # the part that lies inside this bay
        if len(run) > 1:
            ax.plot([q[1] for q in run], [q[2] for q in run], color=CABLE, lw=2.2, solid_capstyle="round", zorder=6)
    hood_fill = dict(facecolor="#bfe3dc", edgecolor=INK, lw=0.8, alpha=0.55, zorder=7)
    for y0, y1, bottom in ((hy0, hy1, low), (sy0, sy1, s_low)):
        ax.add_patch(Rectangle((y0, rim - 11.5), y1 - y0, 9.5, **hood_fill))  # roof, seen end on
        for edge in (y0, y1 - 2.5):
            ax.add_patch(Rectangle((edge, bottom), 2.5, rim - 11.5 - bottom, **hood_fill))  # cheeks
    ax.add_patch(Circle((port_y, port_z), 8.2, facecolor=dark, edgecolor=INK, lw=0.8, zorder=8))
    ax.add_patch(Circle((port_y, port_z), 5.6, facecolor=GROUPS["Seals"], edgecolor=INK, lw=0.8, zorder=9))
    box(switch_y - sw_w / 2, switch_z - sw_l / 2, sw_w, sw_l, dark, zorder=8)
    ax.add_patch(Circle((switch_y, switch_z), 8.5, facecolor=dark, edgecolor=INK, lw=0.8, zorder=9))
    ax.add_patch(Circle((switch_y, switch_z), 3.0, facecolor="#c8ced6", edgecolor=INK, lw=0.8, zorder=10))
    tag(ax, (port_y + 4, port_z + 3), (66, port_z + 16), "31  Charging port,\nunder its cap")
    tag(ax, (hy0 + 6, rim - 6), (66, rim + 14), "Port's hood")
    tag(ax, (47, shelf_z + 10), (66, shelf_z - 8), "34  Fuse")
    tag(ax, (30, plate_z + 64), (66, plate_z + 56), "33  Regulator, on the board")
    tag(ax, (44, plate_z + 20), (66, plate_z + 26), "9  Board (dashed),\nnearest to you")
    tag(ax, (switch_y - 6, switch_z + 6), (-66, switch_z + 14), "32  Power switch")
    tag(ax, (sy0 + 6, rim - 6), (-66, rim + 14), "Switch's hood")
    tag(ax, (-20, shelf_z + 14), (-66, shelf_z - 6), "30  Battery")
    tag(ax, (-10, plate_z + 40), (-66, plate_z + 44), "ESP32 (dashed)")
    tag(ax, (-44, plate_z + 9.5), (-66, plate_z + 22), "To the load cell and the\nservo, down the chase", CABLE)
    tag(ax, (0, plate_z + 6), (-66, plate_z - 8), "To both motors, along the channel", CABLE)

    # 4: looking at the bay's outer face, slightly from below
    snap = PRE / "_rod_hood.png"
    display = json.dumps({"mode": "shaded", "hidden": ["rod_feeder/hopper_feed"]})
    subprocess.run(
        [
            "cad",
            "model",
            "snapshot",
            DOC,
            str(snap),
            "--camera",
            "146:-12",
            "--display",
            display,
            "--width",
            "1500",
            "--height",
            "1950",
        ],
        check=True,
        capture_output=True,
    )
    shot = Image.open(snap).convert("RGB")
    back = shot.getpixel((2, 2))
    shot.putdata([(255, 255, 255) if max(abs(q - b) for q, b in zip(px, back, strict=True)) < 6 else px for px in shot.getdata()])
    shot = shot.crop((int(shot.width * 0.06), int(shot.height * 0.24), int(shot.width * 0.78), int(shot.height * 0.72)))
    ax = fig.add_axes([0.797, 0.20, 0.20, 0.68])
    ax.imshow(shot)
    ax.axis("off")
    ax.set_title("Looking at the bay", fontsize=15, color=INK, fontweight="bold", loc="left", pad=22)
    ax.text(
        0,
        1.0,
        "The switch's hood is nearest; the port's is at the far end.",
        transform=ax.transAxes,
        fontsize=10.5,
        color=INK,
        va="bottom",
    )
    snap.unlink()

    # 5: the power path
    ax = fig.add_axes([0.005, 0.01, 0.99, 0.16])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 12)
    ax.axis("off")
    ax.text(0.3, 11.2, "Power path", fontsize=15, color=INK, fontweight="bold", va="center")
    steps = [
        (10, "30  Battery", "two 18650 cells in series, 6.0 to 8.4 V,\nwith their own protection board"),
        (32, "34  Fuse", "3 A, inline in the battery's lead: it protects\nthe lead, the switch, the port and the board"),
        (54, "32  Power switch", "sealed toggle, sideways under its hood"),
        (76, "9  Controller board", "33 regulator: 5 V for the ESP32 and the servo;\nbattery voltage to both motors"),
    ]
    for k, (x, name, note) in enumerate(steps):
        ax.add_patch(Rectangle((x, 4.4), 14, 3.4, facecolor=PAPER, edgecolor=INK, lw=1.1))
        ax.text(x + 7, 6.1, name, fontsize=11.5, color=INK, fontweight="bold", ha="center", va="center")
        ax.text(x + 7, 3.8, note, fontsize=10, color=INK, ha="center", va="top")
        if k:
            ax.annotate("", xy=(x - 0.2, 6.1), xytext=(x - 7.8, 6.1), arrowprops=dict(arrowstyle="->", color=INK, lw=1.4))
    ax.add_patch(Rectangle((43, 8.6), 14, 3.0, facecolor=PAPER, edgecolor=INK, lw=1.1))
    ax.text(50, 10.1, "31  Charging port", fontsize=11.5, color=INK, fontweight="bold", ha="center", va="center")
    ax.annotate("", xy=(50, 6.2), xytext=(50, 8.6), arrowprops=dict(arrowstyle="<-", color=INK, lw=1.4))
    ax.text(
        58,
        10.1,
        "8.4 V charger for two cells in series (2S). It joins between the fuse and the switch,\n"
        "so the battery charges with the switch off, through the fuse and its own protection board.",
        fontsize=10,
        color=INK,
        va="center",
    )
    title = "AFD feeder, rod layout: power, the charging port and the switch"
    fig.text(0.012, 0.955, title, fontsize=21, color=INK, fontweight="bold")
    fig.text(
        0.012,
        0.928,
        "Everything electrical for power is in the sealed electronics bay. The only openings are the charging port and the "
        "switch, each facing sideways under a hood; the port has a rubber cap and the switch's lever is sealed.",
        fontsize=11.5,
        color=INK,
    )
    fig.savefig(PRE / "rod_feeder_power.png")
    plt.close(fig)


def gaps(d):
    """Close-ups of every gap feed can reach, with the sizes the model measured."""
    fig = plt.figure(figsize=(24, 6.8), dpi=140, facecolor=PAPER)
    c, g = d["const"], d["info"]["gaps"]
    z0 = c["MET_Z"]

    def panel(box, cut, xlim, ylim, title, note):
        ax = fig.add_axes(box)
        frame(ax, xlim, ylim, title, note)
        draw_cut(ax, d[cut])

        def tag(xy, z_text, text, colour=INK, left=False):
            to = (xlim[0] - 3 if left else xlim[1] + 3, z_text)
            ax.plot([xy[0], to[0]], [xy[1], to[1]], color=colour, lw=0.8, zorder=9, clip_on=False)
            ax.add_patch(Circle(xy, 0.35, color=colour, zorder=9))
            ax.text(
                to[0] + (-0.8 if left else 0.8),
                to[1],
                text,
                fontsize=10.5,
                color=colour,
                va="center",
                ha="right" if left else "left",
                zorder=9,
            )

        return tag

    tag = panel(
        (0.11, 0.07, 0.29, 0.62),
        "B",
        (26, 112),
        (z0 - 10, z0 + 34),
        "Under the weigh tray (Section B-B)",
        "One funnel, the shutter closed under it, and the hole in the housing floor.",
    )
    tag((89, z0 + 13.15), z0 + 24, f"Funnel mouth ends {g['funnel mouths to the shutter']:.1f} mm\nover the shutter", CABLE)
    tag(
        (91.3, z0 + 9.5),
        z0 + 14,
        f"Collar ends {g['shutter to the collars under it']:.1f} mm\nunder the shutter: feed\nis falling here",
        CABLE,
    )
    tag(
        (66 + c["FLOOR_HOLE_D"] / 2 - 6, z0 + 2.5),
        z0 + 4,
        f"Floor hole, {c['FLOOR_HOLE_D']:.0f} mm:\nwider than the shutter's hole",
    )
    tag((93.5, z0 - 4), z0 - 6, "Spout to the disc")
    tag((50, z0 + 24), z0 + 28, "Feed being weighed", FEED, left=True)
    tag((38, z0 + 11.5), z0 + 12, "Shutter ring, closed:\nit turns 45 deg to open", left=True)
    tag((39.8, z0 + 7), z0 + 1, "Collar, thin at the top:\nno crumb rests on it", left=True)

    tag = panel(
        (0.59, 0.07, 0.29, 0.62),
        "A",
        (30, 116),
        (z0 + 40, z0 + 84),
        "Round the feed wheel (Section A-A)",
        "One pocket under an inlet slot. The wheel rides on two thrust rings, 0.3 mm clear of its floor.",
    )
    tag((89.5, z0 + 76.45), z0 + 80, f"{g['wheel to the top plate']:.1f} mm between the wheel\nand a rim round the slot", CABLE)
    tag((89.4, z0 + 56.15), z0 + 48, "Thrust ring: the wheel rides\non it, and on one at its bore", CABLE)
    tag((100, z0 + 80), z0 + 68, "Top plate")
    tag((72, z0 + 80.5), z0 + 82, "Feed in the hopper", FEED, left=True)
    tag((40, z0 + 70), z0 + 72, "Feed wheel", left=True)
    tag((72, z0 + 62), z0 + 62, "Feed in one pocket", FEED, left=True)
    tag((45, z0 + 56.15), z0 + 56.5, f"{g['wheel to its floor']:.1f} mm under the wheel", CABLE, left=True)
    tag((40, z0 + 54), z0 + 50, "Wheel floor", left=True)

    fig.text(0.012, 0.925, "AFD feeder, rod layout: the gaps feed can reach", fontsize=21, color=INK, fontweight="bold")
    lo, hi, limit = c["PELLET_MIN"], c["PELLET_MAX"], 0.7 * c["PELLET_MIN"]
    note = (
        f"Sized for feed from {lo} to {hi:.0f} mm. Where feed lies against a gap it is 0.3 mm; the limit is {limit:.2f} mm, "
        "0.7 of the smallest feed. Under the shutter feed is falling, and the hole below is wider."
    )
    fig.text(0.012, 0.875, note, fontsize=11.5, color=INK)
    fig.savefig(PRE / "rod_feeder_gaps.png")
    plt.close(fig)


FIT_DOC = "b132ff63-52c1-59f7-bc1d-8985c686a52b"  # fit_test_apart in cad/layout/fit_test.py
FIT_PIECES = {  # number, name, what it is; the anchor is where its balloon points on the 1600 x 1200 snapshot
    "screws": (0, "Two M3 x 16 screws", "into inserts glued in the ears of 4", (522, 150)),
    "fit_top_plate": (1, "Top plate slice", "the inlet slot and its rim", (300, 285)),
    "fit_wheel": (2, "Feed wheel slice", "one pocket; rides on two thrust rings", (470, 520)),
    "fit_wheel_floor": (3, "Wheel floor slice", "sits on the ledge and on the post", (390, 640)),
    "fit_housing": (4, "Housing slice", "hub, floor, wall and ledge; a post for the test only", (560, 930)),
    "fit_tray": (5, "Weigh tray slice", "one funnel, two hangers; two feet for the test only", (1330, 560)),
    "fit_shutter": (6, "Shutter slice", "rests on the hangers and the two test feet", (1269, 943)),
}
FIT_STEPS = (
    ("Wheel stack: pieces 1 to 4", None),
    ("a", "Glue an M3 insert in each ear of 4. Set 3 on the ledge and the post."),
    ("b", "Set the wheel slice 2 on 3, put 1 on top and screw it down."),
    ("c", "Slide the wheel in and out. It should move without rubbing."),
    ("d", "Gap over the wheel, at the rim round the slot: 0.20 mm must go in, 0.35 mm must not."),
    ("e", "Gap under the wheel, between its two rings: the same."),
    ("Shutter stack: pieces 5 and 6", None),
    ("f", "Set 6 on the two hangers and the two test feet of 5. Press it near its inner edge."),
    ("g", "Turn it a little each way. It should not rub the funnel's mouth."),
    ("h", "Gap between the funnel's mouth and the shutter: 0.20 mm must go in, 0.35 mm must not."),
    ("No feeler gauge?", None),
    ("", "A sheet of printer paper is about 0.1 mm: two sheets must go in, four must not."),
    ("Then", None),
    ("", "Write what you measured in docs/print-fits.md. If a gap is off, change it in the model, not with a file."),
)


def fit_test():
    """The fit-test pieces lifted apart, numbered, with what to try on each."""
    note = json.loads((PRE / "_fit_test.json").read_text())
    by = {p["label"]: p for p in note["pieces"]}
    fig = plt.figure(figsize=(24, 13), dpi=140, facecolor=PAPER)
    snap = PRE / "_fit_test_apart.png"
    cmd = ["cad", "model", "snapshot", FIT_DOC, str(snap), "--camera", "240:25", "--width", "1600", "--height", "1200"]
    subprocess.run(cmd, check=True, capture_output=True)
    shot = Image.open(snap).convert("RGB")
    back = shot.getpixel((2, 2))
    shot.putdata([(255, 255, 255) if max(abs(q - b) for q, b in zip(px, back, strict=True)) < 6 else px for px in shot.getdata()])
    ax = fig.add_axes([0.01, 0.02, 0.56, 0.84])
    ax.imshow(shot)
    ax.axis("off")
    spots = {0: (700, 60), 1: (330, 100), 2: (120, 470), 3: (100, 575), 4: (300, 1130), 5: (1500, 330), 6: (1300, 1130)}
    for n, _, _, at in FIT_PIECES.values():
        to = spots[n]
        ax.plot([at[0], to[0]], [at[1], to[1]], color=INK, lw=0.9, zorder=5)
        ax.add_patch(Circle(at, 5, color=INK, zorder=6))
        ax.add_patch(Circle(to, 30, facecolor=PAPER, edgecolor=INK, lw=1.3, zorder=7))
        ax.text(
            *to,
            str(n) if n else "M3",
            fontsize=11 if n else 8.5,
            color=INK,
            ha="center",
            va="center",
            fontweight="bold",
            zorder=8,
        )

    x, y = 0.60, 0.845
    fig.text(x, y, "The pieces", fontsize=15, color=INK, fontweight="bold")
    y -= 0.045
    for key, (n, name, what, _) in FIT_PIECES.items():
        size = f"{' x '.join(str(v) for v in by[key]['size'])} mm, {by[key]['cm3']} cm3" if key in by else "bought"
        fig.text(x, y, str(n) if n else "M3", fontsize=11, color=INK, fontweight="bold")
        fig.text(x + 0.022, y, f"{name}: {what}", fontsize=11, color=INK)
        fig.text(x + 0.022, y - 0.02, size, fontsize=9.5, color="#52606d")
        y -= 0.048
    y -= 0.015
    fig.text(x, y, "What to try", fontsize=15, color=INK, fontweight="bold")
    y -= 0.04
    for mark, text in FIT_STEPS:
        if text is None:
            y -= 0.008
            fig.text(x, y, mark, fontsize=11, color=INK, fontweight="bold")
        else:
            fig.text(x, y, mark, fontsize=11, color=CABLE, fontweight="bold")
            fig.text(x + 0.022, y, text, fontsize=11, color=INK)
        y -= 0.027

    total = sum(p["cm3"] for p in note["pieces"])
    fig.text(0.012, 0.95, "AFD feeder, rod layout: the fit-test print", fontsize=21, color=INK, fontweight="bold")
    fig.text(
        0.012,
        0.915,
        f"Six pieces, {total} cm3 of resin. Each is a slice of the real part, so it prints at the real sizes. "
        f"They show the three {note['gaps']['wheel to its floor']:.1f} mm gaps that feed lies against; "
        f"the limit is {note['limit']:.2f} mm. Shown lifted apart.",
        fontsize=11.5,
        color=INK,
    )
    fig.savefig(PRE / "rod_feeder_fit_test.png")
    plt.close(fig)


if __name__ == "__main__":
    data = json.loads((PRE / "_rod_feeder_cuts.json").read_text())
    sections(data)
    plans(data)
    power(data)
    gaps(data)
    fit_test()
    print("wrote five sheets in", PRE)
