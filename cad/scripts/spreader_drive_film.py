"""The spreader's drive, turning: step 2 of 2, the film.

    cad run cad/scripts/spreader_drive_view.py      # step 1: edges and triangles, into cad/previews/_spreader_drive.*
    python3 cad/scripts/spreader_drive_film.py      # step 2: this file, plain Python, no CAD kernel
    python3 cad/scripts/spreader_drive_film.py 0 7  # ... or only those frames, as PNG stills in cad/previews/

Writes docs/drawings/AFD_spreader_drive.gif and .mp4, and the first frame as .svg and .png. It needs ffmpeg as well as
what exploded_sheet.py needs, and takes about five minutes. Each frame is drawn the way the
exploded view is (exploded_sheet.py, the "housings" variant): flat tints traced from a depth buffer, the exact
hidden-line edges from step 1 in three weights, light blue for the base housing and light red for everything else.

Checked before anything is written:
  the loop joins: the frame half a turn on is the first frame again;
  the gears mesh: in every frame the pinion's and the sleeve gear's teeth share no area seen from above.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "scripts"))
import exploded_sheet as sh  # noqa: E402, I001

PRE, OUT = ROOT / "cad" / "previews", ROOT / "docs" / "drawings"
F = sh.F
SIZE = 1080  # the film is square, px
PX = 2.15  # film px per model mm
R = sh.R  # depth-buffer px per model mm
FPS, LOOPS = 25, 6  # 25 a second is a rate a GIF can keep exactly; the MP4 plays the loop LOOPS times, the GIF for ever
HAIR, MEDIUM, PROFILE, PROFILE_OFF = 0.8, 1.4, 3.0, 2.0  # line weights at this size, px
TITLE, NAME, SMALL = 52, 27, 19  # type sizes, px
NAVY, PAPER, MUTED = sh.NAVY, sh.PAPER, sh.MUTED
TONES = (sh.SKY, sh.BLUSH)  # the housing, everything else
CONFIG = ROOT / "software" / "firmware" / "afd_firmware" / "config.h"
DISC_RPM = int(re.search(r"#define\s+DISC_RPM\s+(\d+)", CONFIG.read_text()).group(1))  # the speed the firmware holds
LEVELS = ("disc", "cover", "gear", "pinion", "base", "rod")  # a heavy outline goes round each of these
X_TEXT = 700  # labels start here, px
PITCH = 66  # least distance between two labels, px


def turned(verts, pivot, degrees):
    """Vertices turned about the vertical line through pivot."""
    a = np.radians(degrees)
    c, s = np.cos(a), np.sin(a)
    out = verts.astype(np.float64).copy()
    x, y = out[:, 0] - pivot[0], out[:, 1] - pivot[1]
    out[:, 0], out[:, 1] = pivot[0] + c * x - s * y, pivot[1] + s * x + c * y
    return out


class Film:
    def __init__(self):
        self.meta = meta = json.loads((PRE / "_spreader_drive.json").read_text())
        data = np.load(PRE / "_spreader_drive.npz")
        self.parts, self.view = meta["parts"], meta["view"]
        self.rest = [(data[f"v{k}"], data[f"t{k}"]) for k in range(len(self.parts))]
        self.axes, self.o = np.asarray(self.view["axes"]), np.asarray(self.view["o"])
        group = [p["group"] for p in self.parts]
        self.level_of = np.array([LEVELS.index("disc" if g == "disc_fixed" else g) for g in group] + [-1], dtype=np.int16)
        self.fam_of = np.array([0 if p["label"] in sh.HOUSINGS else 1 for p in self.parts] + [0])
        self.still = None
        every = np.vstack([self.project(verts) for a in np.linspace(0, 360, 25) for verts, _ in self.posed(a)])
        self.lo, self.hi = every.min(0) - 6.0, every.max(0) + 6.0
        self.x_off = 96.0
        self.y_off = (SIZE - (self.hi[1] - self.lo[1]) * PX) / 2
        fits = self.y_off > 20 and self.x_off + (self.hi[0] - self.lo[0]) * PX < X_TEXT - 40
        assert fits, "the drawing does not fit the film"

    # ---- where things are
    def posed(self, angle):
        """Every part's triangles with the disc turned by angle."""
        out = []
        for p, (verts, tris) in zip(self.parts, self.rest, strict=True):
            g = self.meta["groups"][p["group"]]
            out.append((turned(verts, self.meta["pivots"][g["about"]], angle * g["rate"]) if g["about"] else verts, tris))
        return out

    def project(self, xyz):  # model mm to view mm
        return np.asarray(xyz, dtype=np.float64) @ self.axes + self.o

    def film(self, uv):  # view mm to film px
        uv = np.asarray(uv, dtype=np.float64)
        return np.stack([(uv[..., 0] - self.lo[0]) * PX + self.x_off, (self.hi[1] - uv[..., 1]) * PX + self.y_off], axis=-1)

    def at(self, deg, r, z, pivot=(0.0, 0.0)):  # a point given about the rod (or another pivot), in film px
        a = np.radians(deg)
        return self.film(self.project((pivot[0] + r * np.cos(a), pivot[1] + r * np.sin(a), z)))

    def buffer(self, angle):
        """Which part and face is in front at every point. The parts that stand still are drawn once and kept."""
        posed = self.posed(angle)
        turns = [bool(self.meta["groups"][p["group"]]["about"]) for p in self.parts]
        ids = {moves: np.array([k for k, t in enumerate(turns) if t == moves] + [-1]) for moves in (False, True)}

        def drawn(moves):
            meshes = [posed[k] for k in ids[moves][:-1]]
            buf = sh.depth_buffer(meshes, self.axes, self.o, self.view["direction"], frame=(self.lo, self.hi))
            return dict(buf, part=ids[moves][buf["part"]])

        if self.still is None:
            self.still = drawn(False)
        a, b = self.still, drawn(True)
        front = b["depth"] > a["depth"]
        return {key: np.where(front, b[key], a[key]) for key in ("part", "tone", "depth")}

    # ---- one frame
    def drawing(self, angle, lines):
        """The fills and lines of one frame, as SVG rows, and its buffer."""
        buf = self.buffer(angle)
        part, depth = buf["part"], buf["depth"]
        height, width = part.shape
        seen = part >= 0
        level = self.level_of[part]
        shade = np.where(seen, buf["tone"] + 1 + 5 * self.fam_of[part], 0).astype(np.uint8)
        scale = PX / R

        def place(pixels):
            return np.asarray(pixels, dtype=np.float64) * scale + (self.x_off, self.y_off)

        def pixel(uv):
            uv = np.asarray(uv, dtype=np.float64)
            col = np.clip(((uv[..., 0] - self.lo[0]) * R).astype(int), 0, width - 1)
            row = np.clip(((self.hi[1] - uv[..., 1]) * R).astype(int), 0, height - 1)
            return row, col

        clean = cv2.medianBlur(shade, 3)
        clean[~seen] = 0
        fills = []
        for f in (0, 1):  # a mid tone under each family closes hairline gaps
            mask = (clean > 5 * f) & (clean <= 5 * f + 5)
            if not mask.any():
                continue
            fills += [(TONES[f][2], d) for d in sh.traced(mask, place, eps=0.6)]
            for t in range(5):
                if TONES[f][t] != TONES[f][2]:
                    fills += [(TONES[f][t], d) for d in sh.traced(clean == 5 * f + t + 1, place)]

        weights = {0: [], 1: [], 2: [], 3: []}  # hairline, medium, profile of the other parts, profile of the housing
        for kind in ("sharp", "outline", "smooth"):
            for poly in lines[kind]:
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
                weight[(la == -1) & (lb == -1)] = 2  # too thin for the buffer: its edge against the paper
                if len(weight) >= 5:  # one stray sample does not change a line's weight
                    smooth = np.sort(np.stack([np.roll(weight, s) for s in (-2, -1, 0, 1, 2)]), axis=0)[2]
                    smooth[:2], smooth[-2:] = weight[:2], weight[-2:]
                    weight = smooth
                front = np.where(depth[ra, ca] >= depth[rb, cb], part[ra, ca], part[rb, cb])
                housing = (front >= 0) & (self.fam_of[front] == 0)
                weight = np.where((weight == 2) & housing, 3, weight)
                for a, b in sh.runs(weight):
                    weights[int(weight[a])].append(self.film(dense[a : b + 1]))

        def strokes(polys, width_px, dash=None):
            extra = f' stroke-dasharray="{dash}"' if dash else ""
            head = f'fill="none" stroke="{NAVY}" stroke-width="{width_px}" stroke-linecap="round" stroke-linejoin="round"{extra}'
            return [f'<path {head} d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in p) + '"/>' for p in polys]

        # the rod's axis, where the paper shows between the lifted parts
        x_axis = self.project((0.0, 0.0, 0.0))[0]
        along = np.linspace((x_axis, self.hi[1] - 2), (x_axis, self.lo[1] + 2), int((self.hi[1] - self.lo[1]) * R))
        r, c = pixel(along)
        bare = ~seen[r, c] & ~seen[r, np.clip(c - 3, 0, width - 1)] & ~seen[r, np.clip(c + 3, 0, width - 1)]
        axis = [self.film(np.stack([along[a], along[b - 1]])) for a, b in sh.runs(bare) if bare[a] and (b - a) > 6 * R]

        rows = [
            '<g id="fill">',
            *[
                f'<path fill="{c}" stroke="{c}" stroke-width="0.7" stroke-linejoin="round" fill-rule="evenodd" d="{d}"/>'
                for c, d in fills
            ],
            "</g>",
            '<g id="lines">',
            *strokes(weights[0], HAIR),
            *strokes(weights[1], MEDIUM),
            *strokes(axis, 1.1, "16 5 3 5"),
            *strokes(weights[2], PROFILE_OFF),
            *strokes(weights[3], PROFILE),
            "</g>",
        ]
        return rows, buf

    # ---- what stays the same in every frame
    def overlay(self, buf):
        lift = self.meta["lift"]
        turn = self.view["turn"]
        side = 45.0  # the direction that runs to the right on the film
        px, py = self.meta["pivots"]["pinion"]
        floor = F["DISC_Z"] + F["DISC_FLOOR"] + lift["disc"]
        pinion_deg = np.degrees(np.arctan2(py, px))
        rpm = (self.meta["sweep"] / 360.0) / (self.meta["frames"] / FPS) * 60.0
        slower = DISC_RPM / rpm
        labels = [  # (name, one line of facts, the point its leader ends on)
            ("spreader disc", f"{F['VANES']} vanes · turns round the rod", self.at(side, F["DISC_R"] - 10, floor)),
            ("flywheel ring", "steel, screwed under the disc", self.at(side - 62, 117.0, F["DISC_Z"] - 2 + lift["disc"])),
            ("rod", "fixed · the feeder hangs from it", self.at(side, F["ROD_OD"] / 2 - 1, 192.0)),
            ("cover", "lifted here to show the gears", self.at(side, F["BASE_R"] - 8, 87.0 + lift["cover"])),
            ("sleeve gear", f"{F['DISC_GEAR_T']} teeth · on the disc's sleeve", self.at(side + 40, 29.0, 80.0)),
            ("pinion", f"{F['DISC_PINION_T']} teeth · on the disc motor", self.at(0, 0, 80.0, (px, py))),
            ("base housing", "holds the disc motor", self.at(side, F["BASE_R"], 30.0)),
        ]
        rows, last = ['<g id="annotation">'], -1e9
        for name, spec, dot in labels:
            y = max(dot[1], last + PITCH)
            last = y
            shelf = X_TEXT - 14
            if y - dot[1] > 0.5:  # the label had to move down: a level shelf, then straight to the point
                bend = min(dot[0] + (y - dot[1]), shelf - 12)
                leader = f"M{shelf:.1f} {y:.1f}L{bend:.1f} {y:.1f}L{dot[0]:.1f} {dot[1]:.1f}"
            else:
                leader = f"M{shelf:.1f} {y:.1f}L{dot[0]:.1f} {y:.1f}"
            rows.append(f'<path d="{leader}" fill="none" stroke="{PAPER}" stroke-width="3.2"/>')
            rows.append(f'<path d="{leader}" fill="none" stroke="{NAVY}" stroke-width="1"/>')
            rows.append(f'<circle cx="{dot[0]:.1f}" cy="{dot[1]:.1f}" r="3.4" fill="{NAVY}" stroke="{PAPER}" stroke-width="1"/>')
            rows.append(sh.text(X_TEXT, y + NAME * 0.35, name, NAME, 500, NAVY))
            rows.append(sh.text(X_TEXT, y + NAME * 0.35 + SMALL * 1.45, spec, SMALL, 400, MUTED))
            assert sh.text_width(spec, SMALL, 400) < SIZE - X_TEXT - 16, f"the line under {name} runs off the film"
        rows.append("</g>")

        def arrow(points):  # a curved arrow along film points, with a paper edge so it reads on any fill
            d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points[:-1])
            tip, back = points[-1], points[-3]
            way = (tip - back) / np.linalg.norm(tip - back)
            n = np.array([-way[1], way[0]])
            a, b, c = tip + way * 4, tip - way * 13 + n * 8, tip - way * 13 - n * 8
            head = f"M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}L{c[0]:.1f} {c[1]:.1f}Z"
            return [
                f'<path d="{d}" fill="none" stroke="{PAPER}" stroke-width="7" stroke-linecap="round"/>',
                f'<path d="{head}" fill="{PAPER}" stroke="{PAPER}" stroke-width="5" stroke-linejoin="round"/>',
                f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="2.6" stroke-linecap="round"/>',
                f'<path d="{head}" fill="{NAVY}"/>',
            ]

        disc_arc = np.array([self.at(d, F["DISC_R"] + 16, floor) for d in np.linspace(100, 158, 24)])
        pinion_arc = np.array([self.at(d, 27.0, 81.0, (px, py)) for d in np.linspace(pinion_deg + 62, pinion_deg - 62, 24)])
        rows += ['<g id="turning">', *arrow(disc_arc), *arrow(pinion_arc), "</g>"]

        base_y = SIZE - 56
        rows += [
            '<g id="title-block">',
            sh.text(X_TEXT, 92, "Spreader", TITLE, 600, NAVY, spacing=-0.025),
            sh.text(X_TEXT, 92 + TITLE * 1.06, "drive", TITLE, 600, NAVY, spacing=-0.025),
            sh.text(X_TEXT, base_y - SMALL * 4.5, f"the pinion turns {self.meta['ratio']:.0f} times", SMALL, 400, NAVY),
            sh.text(X_TEXT, base_y - SMALL * 3.0, "for each turn of the disc", SMALL, 400, NAVY),
            sh.text(X_TEXT, base_y - SMALL * 1.5, f"shown about {slower:.0f}× slower than {DISC_RPM} RPM", SMALL, 400, MUTED),
            sh.text(X_TEXT, base_y, "gaps not to scale · not built yet", SMALL, 400, MUTED),
            "</g>",
        ]
        assert abs(turn) < 90 and pinion_deg < side, "the pinion is not on the near side: its label would cross the gear"
        return rows

    def svg(self, body):
        return "\n".join(
            [
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}" viewBox="0 0 {SIZE} {SIZE}" '
                f'font-family="{sh.FONT}">',
                f"<title>{sh.PRODUCT}, the spreader's drive</title>",
                f'<rect width="{SIZE}" height="{SIZE}" fill="{PAPER}"/>',
                *body,
                "</svg>",
            ]
        )

    # ---- checks
    def loop_joins(self):
        """The share of the picture that differs between the first frame and the turn's end: 0 for a perfect loop."""
        a, b = self.buffer(0.0), self.buffer(self.meta["sweep"])
        differ = (self.level_of[a["part"]] != self.level_of[b["part"]]) | (a["tone"] != b["tone"])
        return differ.mean()

    def teeth_overlap(self, angle, offset=0.0, px_mm=24.0):
        """Area the two gears share seen from above, mm2, with the pinion turned offset degrees off its place."""
        gear = [k for k, p in enumerate(self.parts) if p["label"] == "disc_gear"][0]
        pinion = [k for k, p in enumerate(self.parts) if p["label"] == "disc_pinion"][0]
        pivot = self.meta["pivots"]["pinion"]
        posed = self.posed(angle)
        shapes = [posed[gear], (turned(posed[pinion][0], pivot, offset), posed[pinion][1])]
        centre, half = np.asarray(pivot) * 0.75, 26.0  # a window round where the teeth meet
        masks = []
        for verts, tris in shapes:
            mask = np.zeros((int(2 * half * px_mm),) * 2, dtype=np.uint8)
            top = verts[:, 2] > verts[:, 2].max() - 0.5  # the top face is the tooth outline
            flat = ((verts[:, :2] - (centre - half)) * px_mm).astype(np.int32)
            keep = top[tris].all(axis=1)
            cv2.fillPoly(mask, list(flat[tris[keep]]), 1)
            masks.append(cv2.erode(mask, np.ones((3, 3), np.uint8)))  # one pixel in from each outline
        return float((masks[0] & masks[1]).sum()) / px_mm**2


def main(only=None):
    film = Film()
    n, sweep = film.meta["frames"], film.meta["sweep"]
    angles = [sweep * f / n for f in range(n)]

    differ = film.loop_joins()
    assert differ < 0.002, f"the loop would jump: {differ:.2%} of the picture differs after {sweep:.0f} degrees"
    worst = max(film.teeth_overlap(a) for a in angles)
    planted = film.teeth_overlap(0.0, offset=180.0 / F["DISC_PINION_T"])  # half a tooth off: this must overlap
    assert planted > 5.0, "the gear check cannot see teeth that clash"
    assert worst < 0.5, f"the gears' teeth overlap by {worst:.1f} mm2 in some frame"
    print(f"checks: loop differs {differ:.3%}; teeth overlap at most {worst:.2f} mm2 (half a tooth off: {planted:.0f} mm2)")

    first_rows, first_buf = film.drawing(angles[0], film.meta["lines"][0])
    over = film.overlay(first_buf)
    chosen = range(n) if only is None else only
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for f in chosen:
            rows = first_rows if f == 0 else film.drawing(angles[f], film.meta["lines"][f])[0]
            svg = tmp / f"f{f:03d}.svg"
            svg.write_text(film.svg(rows + over))
            if f == 0 and only is None:
                OUT.mkdir(parents=True, exist_ok=True)
                (OUT / "AFD_spreader_drive.svg").write_text(svg.read_text())
            png = (PRE / f"_spreader_drive_{f:03d}.png") if only is not None else tmp / f"f{f:03d}.png"
            subprocess.run(["rsvg-convert", "-w", str(SIZE), "-o", str(png), str(svg)], check=True)
            print(f"  frame {f + 1}/{n}", flush=True)
        if only is not None:
            return
        OUT.mkdir(parents=True, exist_ok=True)
        stem = OUT / "AFD_spreader_drive"
        (tmp / "f000.png").replace(stem.with_suffix(".png"))
        subprocess.run(["cp", str(stem.with_suffix(".png")), str(tmp / "f000.png")], check=True)
        quiet = ["ffmpeg", "-y", "-loglevel", "error"]
        part = tmp / "part.mp4"
        subprocess.run(
            [*quiet, "-stream_loop", str(LOOPS - 1), "-framerate", str(FPS), "-i", str(tmp / "f%03d.png"), "-c:v", "libx264",
             "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(part)],
            check=True,
        )  # fmt: skip
        part.replace(stem.with_suffix(".mp4"))
        palette = "split[a][b];[a]palettegen=max_colors=48:stats_mode=diff[p];[b][p]paletteuse=dither=none"
        gif = tmp / "part.gif"
        subprocess.run(
            [*quiet, "-framerate", str(FPS), "-i", str(tmp / "f%03d.png"), "-vf", palette, "-loop", "0", str(gif)], check=True
        )
        gif.replace(stem.with_suffix(".gif"))
    rpm = (sweep / 360.0) / (n / FPS) * 60.0
    sizes = ", ".join(f"{s} {stem.with_suffix(s).stat().st_size // 1024} kB" for s in (".gif", ".mp4", ".svg", ".png"))
    print(f"wrote docs/drawings/AFD_spreader_drive: {n} frames, {SIZE} px, the disc at {rpm:.1f} RPM; {sizes}")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or None)
