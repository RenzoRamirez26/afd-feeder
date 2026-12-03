"""
Automated Food Dispenser — System Architecture diagram generator.

Run:  python make_architecture.py
Out:  an "output" folder created next to this script, containing
      AFD_System_Architecture.svg     (open in any browser, insert into docs)
      AFD_System_Architecture.drawio  (edit in draw.io / the VS Code
                                       "Draw.io Integration" extension)
      AFD_System_Architecture.pdf     (one landscape US Letter page)
The full paths are printed when it finishes, and the folder opens
automatically (set OPEN_FOLDER_WHEN_DONE = False to turn that off).

The SVG and .drawio need only the Python standard library. The PDF needs
ReportLab, installed once with:  pip install reportlab
(without it the other two files are still saved).

Every box, line and label is defined once in the data section below; all
outputs are generated from it, so edit the data and re-run rather than
hand-editing the outputs.
"""

import os
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

# Where files are saved: an "output" folder beside this script, no matter
# which folder VS Code's terminal happens to be in when you run it.
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
OPEN_FOLDER_WHEN_DONE = True

# ---------------------------------------------------------------- style --

W, H = 940, 750
Y0 = 70  # vertical offset of the diagram body below the title block

C = {
    "bg": "#ffffff", "ext": "#eef1f0", "ink": "#24333f", "fg": "#1a2430",
    "muted": "#5b6b78", "accent": "#2c5f7c", "food": "#b8791f",
    "power": "#b5483a", "line": "#c7d0ce",
}
MONO = "'IBM Plex Mono', Consolas, 'DejaVu Sans Mono', monospace"
SANS = "'IBM Plex Sans', 'Segoe UI', Helvetica, Arial, sans-serif"
DRAWIO_MONO = "Consolas"

TITLE = "Automated Food Dispenser System Architecture"
SUBTITLE = "Doc No. AFD-002  ·  Rev. D  ·  2026-12-03  ·  Prepared by Lorenzo"

# ----------------------------------------------------------------- data --

# External actors: id, x, y, w, h, name, role
EXTERNALS = [
    ("ceiling", 55, 20, 190, 50, "Ceiling / stand", "mechanical support"),
    ("phone", 300, 20, 170, 50, "Phone / browser", "user"),
    ("router", 500, 20, 180, 50, "WiFi router", "LAN + internet (NTP)"),
    ("tank", 660, 580, 240, 44, "Fish tank", "2,500 gal · about 8 ft across"),
]

BOUNDARY = (30, 110, 900, 440)
BOUNDARY_LABEL = "AFD FEEDER ASSEMBLY — SYSTEM BOUNDARY"

# Subsystem panels: id, x, y, w, h, title, [(dy, text, style)]
#   style: "n" normal, "b" bold/larger, "m" muted, "s" small muted note
PANELS = [  # Rev. B: the rod layout (cad/layout/rod_feeder.py). Item numbers follow the BOM (AFD-001).
    ("structure", 55, 140, 190, 120, "STRUCTURE & RIGGING", [
        (42, "6.1–6.3 line, anchor, link", "n"),
        (58, "10.1 fixed hollow rod", "n"),
        (74, "four modules pinned to it", "n"),
        (98, "cables run inside the rod", "s")]),
    ("power", 55, 300, 190, 150, "POWER", [
        (42, "BAT1 battery pack, 2 × 18650", "n"),
        (58, "its own protection; F1 3 A fuse", "n"),
        (74, "SW1 switch, charging port", "n"),
        (90, "U4 regulator, 5 V", "n"),
        (114, "out: 5 V to ESP32 and servo,", "s"),
        (128, "battery rail to the motors", "s")]),
    ("control", 330, 220, 230, 150, "CONTROL", [
        (44, "U1 ESP32", "b"),
        (62, "· feeding schedule, web API", "m"),
        (78, "· doses each round by weight", "m"),
        (94, "· counts the hopper down", "m"),
        (118, "U2 RTC (DS3231)", "b"),
        (134, "· keeps time without WiFi", "m")]),
    ("sensing", 330, 410, 230, 100, "SENSING", [
        (42, "LC1 load cell, 1 kg", "n"),
        (58, "carries the weigh tray", "n"),
        (74, "U5 HX711 amplifier", "n"),
        (90, "→ grams in the tray", "s")]),
    ("storage", 660, 140, 240, 80, "STORAGE", [
        (42, "10.2 hopper, 7.0 L (3.1 kg)", "n"),
        (60, "not weighed: counted from each refill", "s")]),
    ("metering", 660, 250, 240, 110, "METERING", [
        (42, "M2 geared stepper + U6 driver", "n"),
        (58, "10.5 feed wheel, S1 Hall switch", "n"),
        (74, "10.6 weigh tray, M3 servo shutter", "n"),
        (96, "→ releases one 123 g round", "s")]),
    ("scatter", 660, 390, 240, 110, "SCATTER", [
        (42, "M1 gear motor + D1 driver, S2 speed", "n"),
        (58, "two 6805 bearings", "n"),
        (74, "10.7 disc, cone, six vanes", "n"),
        (96, "→ throws feed midway to the wall", "s")]),
]
HUB = "control"  # drawn with an accent border

# Connections: kind, source, target, [points], bidirectional
#   kind: power | signal | food | mech
EDGES = [
    ("mech", "structure", "ceiling", [(150, 140), (150, 70)], False),
    ("mech", "structure", "storage", [(245, 180), (660, 180)], False),
    ("power", "power", "control", [(245, 340), (330, 300)], False),
    ("power", "power", "metering",
     [(245, 436), (290, 436), (290, 535), (630, 535), (630, 305), (660, 305)], False),
    ("power", "power", "scatter",
     [(245, 436), (290, 436), (290, 535), (630, 535), (630, 445), (660, 445)], False),
    ("signal", "phone", "control", [(385, 70), (400, 220)], True),
    ("signal", "router", "control", [(590, 70), (522, 220)], False),
    ("signal", "control", "metering", [(560, 280), (660, 280)], False),
    ("signal", "metering", "control", [(660, 330), (560, 330)], False),
    ("signal", "control", "scatter", [(560, 355), (605, 355), (605, 420), (660, 420)], False),
    ("signal", "sensing", "control", [(445, 410), (445, 370)], False),
    ("food", "storage", "metering", [(780, 220), (780, 250)], False),
    ("food", "metering", "scatter", [(780, 360), (780, 390)], False),
    ("food", "scatter", "tank", [(780, 500), (780, 580)], False),
]

# Line labels: text, x, y (baseline), color key, anchor
LABELS = [
    ("hangs from", 158, 96, "muted", "start"),
    ("carries every module", 290, 174, "muted", "start"),
    ("5V / 3.3V", 262, 352, "power", "start"),
    ("raw battery — motor rail", 330, 529, "power", "start"),
    ("dashboard — HTTP/JSON over WiFi", 380, 96, "fg", "end"),
    ("NTP time sync", 592, 96, "fg", "start"),
    ("STEP/DIR, servo", 568, 274, "fg", "start"),
    ("home (S1)", 568, 324, "fg", "start"),
    ("PWM / speed", 566, 350, "fg", "start"),
    ("tray weight", 452, 395, "fg", "start"),
    ("food", 788, 238, "food", "start"),
    ("one round, 123 g", 788, 378, "food", "start"),
    ("scattered feed", 788, 545, "food", "start"),
]

LINE_STYLE = {  # color, width, dash (SVG), drawio dash pattern
    "power": ("power", 2.4, None, None),
    "signal": ("ink", 1.2, None, None),
    "food": ("food", 2.0, "6 4", "6 4"),
    "mech": ("muted", 1.3, "1.5 3.5", "1 3"),
}

LEGEND_Y = 655
LEGEND = [  # kind, x, label
    ("power", 40, "power"),
    ("signal", 150, "signal / data"),
    ("food", 300, "food path"),
    ("mech", 430, "mechanical load"),
    ("boundary", 590, "system boundary"),
    ("external", 755, "external actor"),
]

# ------------------------------------------------------------------ SVG --

def svg_text(x, y, text, size=9.5, color="fg", anchor="start", family=MONO,
             weight="normal", spacing=None):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{C[color]}" text-anchor="{anchor}"{ls}>'
            f'{escape(text)}</text>')


def build_svg():
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
             f'width="{W}" height="{H}">')
    o.append(f'<title>{escape(TITLE)}</title>')
    o.append("<defs>")
    for kind, (ck, *_) in LINE_STYLE.items():
        o.append(f'<marker id="arr-{kind}" viewBox="0 0 10 10" refX="9" refY="5" '
                 f'markerUnits="userSpaceOnUse" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
                 f'<path d="M0,0 L10,5 L0,10 z" fill="{C[ck]}"/></marker>')
    o.append("</defs>")
    o.append(f'<rect width="{W}" height="{H}" fill="{C["bg"]}"/>')

    o.append(svg_text(30, 38, TITLE, 21, "fg", family=SANS, weight="600"))
    o.append(svg_text(30, 58, SUBTITLE, 10, "muted"))

    o.append(f'<g transform="translate(0,{Y0})">')

    for _, x, y, w, h, name, role in EXTERNALS:
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{C["ext"]}" '
                 f'stroke="{C["muted"]}" stroke-dasharray="4 3"/>')
        o.append(svg_text(x + w / 2, y + h / 2 - 3, name, 11, "fg", "middle"))
        o.append(svg_text(x + w / 2, y + h / 2 + 13, role, 9, "muted", "middle"))

    bx, by, bw, bh = BOUNDARY
    o.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="none" '
             f'stroke="{C["ink"]}" stroke-width="1.4" stroke-dasharray="8 5"/>')

    for pid, x, y, w, h, title, lines in PANELS:
        hub = pid == HUB
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{C["bg"]}" '
                 f'stroke="{C["accent"] if hub else C["line"]}" '
                 f'stroke-width="{1.6 if hub else 1.2}"/>')
        o.append(svg_text(x + 12, y + 20, title, 9, "accent", spacing="0.08em"))
        for dy, text, st in lines:
            size = {"b": 11, "n": 9.5, "m": 9.5, "s": 8.5}[st]
            color = "fg" if st in "bn" else "muted"
            o.append(svg_text(x + 12, y + dy, text, size, color))

    for kind, _s, _t, pts, bidir in EDGES:
        ck, sw, dash, _ = LINE_STYLE[kind]
        d = " ".join(("M" if i == 0 else "L") + f"{px},{py}" for i, (px, py) in enumerate(pts))
        da = f' stroke-dasharray="{dash}"' if dash else ""
        ms = f' marker-start="url(#arr-{kind})"' if bidir else ""
        o.append(f'<path d="{d}" fill="none" stroke="{C[ck]}" stroke-width="{sw}"{da}'
                 f'{ms} marker-end="url(#arr-{kind})"/>')

    for text, x, y, ck, anchor in LABELS:
        o.append(svg_text(x, y, text, 8.5, ck, anchor))

    # boundary label on top of any line that crosses it
    lw = len(BOUNDARY_LABEL) * 9 * 0.68 + 12
    o.append(f'<rect x="{bx + 10}" y="{by + 7}" width="{lw:.0f}" height="16" fill="{C["bg"]}"/>')
    o.append(svg_text(bx + 16, by + 18, BOUNDARY_LABEL, 9, "muted", spacing="0.08em"))

    # legend
    ly = LEGEND_Y
    for kind, x, label in LEGEND:
        if kind in LINE_STYLE:
            ck, sw, dash, _ = LINE_STYLE[kind]
            da = f' stroke-dasharray="{dash}"' if dash else ""
            o.append(f'<line x1="{x}" y1="{ly}" x2="{x + 30}" y2="{ly}" stroke="{C[ck]}" '
                     f'stroke-width="{sw}"{da}/>')
        elif kind == "boundary":
            o.append(f'<rect x="{x}" y="{ly - 7}" width="30" height="14" rx="3" fill="none" '
                     f'stroke="{C["ink"]}" stroke-width="1.4" stroke-dasharray="5 3"/>')
        elif kind == "external":
            o.append(f'<rect x="{x}" y="{ly - 7}" width="30" height="14" rx="3" '
                     f'fill="{C["ext"]}" stroke="{C["muted"]}" stroke-dasharray="4 3"/>')
        o.append(svg_text(x + 36, ly + 3.5, label, 9, "fg"))

    o.append("</g></svg>")
    return "\n".join(o)

# --------------------------------------------------------------- drawio --

def build_drawio():
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    n = [0]
    boxes = {}

    def nid():
        n[0] += 1
        return f"c{n[0]}"

    def vertex(value, style, x, y, w, h, cid=None):
        cid = cid or nid()
        cells.append(f'<mxCell id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" '
                     f'style="{style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
                     f'</mxCell>')
        return cid

    def text(value, x, y_base, size, color, anchor="start", bold=False, bg=False):
        w = len(value) * size * 0.62 + 6
        h = size * 1.5
        left = x - w if anchor == "end" else (x - w / 2 if anchor == "middle" else x)
        align = {"start": "left", "end": "right", "middle": "center"}[anchor]
        style = (f"text;html=1;fontFamily={DRAWIO_MONO};fontSize={size};fontColor={C[color]};"
                 f"align={align};verticalAlign=middle;spacing=0;resizable=1;"
                 f"fontStyle={1 if bold else 0};"
                 + (f"fillColor={C['bg']};" if bg else ""))
        vertex(value, style, round(left, 1), round(y_base - size * 1.05, 1), round(w, 1), h)

    # title
    text(TITLE, 30, 38, 20, "fg", bold=True)
    text(SUBTITLE, 30, 58, 10, "muted")

    # boundary first so it sits behind everything
    bx, by, bw, bh = BOUNDARY
    boxes["boundary"] = vertex(
        "", f"rounded=1;arcSize=2;fillColor=none;strokeColor={C['ink']};strokeWidth=1.4;"
            "dashed=1;dashPattern=8 5;", bx, by + Y0, bw, bh)

    for eid, x, y, w, h, name, role in EXTERNALS:
        val = (f'<font style="font-size:11px" color="{C["fg"]}">{name}</font><br>'
               f'<font style="font-size:9px" color="{C["muted"]}">{role}</font>')
        boxes[eid] = vertex(
            val, f"rounded=1;arcSize=12;html=1;whiteSpace=wrap;fillColor={C['ext']};"
                 f"strokeColor={C['muted']};dashed=1;dashPattern=4 3;fontFamily={DRAWIO_MONO};",
            x, y + Y0, w, h, eid)

    for pid, x, y, w, h, title, lines in PANELS:
        parts = [f'<font style="font-size:9px" color="{C["accent"]}">{escape(title)}</font><br>']
        for _dy, t, st in lines:
            size = {"b": 11, "n": 9.5, "m": 9.5, "s": 8.5}[st]
            color = C["fg"] if st in "bn" else C["muted"]
            parts.append(f'<font style="font-size:{size}px" color="{color}">{escape(t)}</font>')
        val = parts[0] + "<br>".join(parts[1:])
        hub = pid == HUB
        boxes[pid] = vertex(
            val, f"rounded=1;arcSize=4;html=1;whiteSpace=wrap;align=left;verticalAlign=top;"
                 f"spacingLeft=12;spacingTop=6;fillColor={C['bg']};"
                 f"strokeColor={C['accent'] if hub else C['line']};"
                 f"strokeWidth={1.6 if hub else 1.2};fontFamily={DRAWIO_MONO};",
            x, y + Y0, w, h, pid)

    geo = {e[0]: e[1:5] for e in EXTERNALS}
    geo.update({p[0]: p[1:5] for p in PANELS})

    def rel(cid, px, py):
        x, y, w, h = geo[cid]
        return max(0, min(1, (px - x) / w)), max(0, min(1, (py - y) / h))

    for kind, s, t, pts, bidir in EDGES:
        ck, sw, _, dpat = LINE_STYLE[kind]
        ex, ey = rel(s, *pts[0])
        nx, ny = rel(t, *pts[-1])
        style = (f"edgeStyle=none;html=1;rounded=0;strokeColor={C[ck]};strokeWidth={sw};"
                 f"endArrow=block;endFill=1;endSize=5;"
                 f"startArrow={'block' if bidir else 'none'};startFill=1;startSize=5;"
                 f"exitX={ex:.3f};exitY={ey:.3f};exitDx=0;exitDy=0;"
                 f"entryX={nx:.3f};entryY={ny:.3f};entryDx=0;entryDy=0;")
        if dpat:
            style += f"dashed=1;dashPattern={dpat};"
        mid = "".join(f'<mxPoint x="{px}" y="{py + Y0}"/>' for px, py in pts[1:-1])
        arr = f'<Array as="points">{mid}</Array>' if mid else ""
        cells.append(f'<mxCell id="{nid()}" style="{style}" edge="1" parent="1" '
                     f'source="{s}" target="{t}"><mxGeometry relative="1" as="geometry">'
                     f'{arr}</mxGeometry></mxCell>')

    for t, x, y, ck, anchor in LABELS:
        text(t, x, y + Y0, 8.5, ck, anchor)
    text(BOUNDARY_LABEL, bx + 16, by + Y0 + 18, 9, "muted", bg=True)

    ly = LEGEND_Y + Y0
    for kind, x, label in LEGEND:
        if kind in LINE_STYLE:
            ck, sw, _, dpat = LINE_STYLE[kind]
            style = f"endArrow=none;html=1;strokeColor={C[ck]};strokeWidth={sw};"
            if dpat:
                style += f"dashed=1;dashPattern={dpat};"
            cells.append(f'<mxCell id="{nid()}" style="{style}" edge="1" parent="1">'
                         f'<mxGeometry relative="1" as="geometry">'
                         f'<mxPoint x="{x}" y="{ly}" as="sourcePoint"/>'
                         f'<mxPoint x="{x + 30}" y="{ly}" as="targetPoint"/>'
                         f'</mxGeometry></mxCell>')
        elif kind == "boundary":
            vertex("", f"rounded=1;fillColor=none;strokeColor={C['ink']};strokeWidth=1.4;"
                       "dashed=1;dashPattern=5 3;", x, ly - 7, 30, 14)
        elif kind == "external":
            vertex("", f"rounded=1;fillColor={C['ext']};strokeColor={C['muted']};"
                       "dashed=1;dashPattern=4 3;", x, ly - 7, 30, 14)
        text(label, x + 36, ly + 3.5, 9, "fg")

    return ('<mxfile host="app.diagrams.net"><diagram name="System Architecture" id="afd-arch">'
            f'<mxGraphModel dx="{W}" dy="{H}" grid="1" gridSize="10" guides="1" tooltips="1" '
            f'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{W}" '
            f'pageHeight="{H}" background="{C["bg"]}" math="0" shadow="0"><root>'
            + "".join(cells) +
            '</root></mxGraphModel></diagram></mxfile>')

# ------------------------------------------------------------------ PDF --
# Drawn directly with ReportLab from the same data as the SVG, so it needs
# no browser or system graphics libraries.  Install once with:
#     pip install reportlab

def _pdf_font():
    """Register a Unicode monospace font if one is installed, else fall back
    to the built-in Courier (which lacks a few symbols, see _pdf_clean)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = [
        Path("C:/Windows/Fonts/consola.ttf"),                        # Windows
        Path("/Library/Fonts/Courier New.ttf"),                      # macOS
        Path("/System/Library/Fonts/Supplemental/Courier New.ttf"),  # macOS
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"), # Linux
    ]
    for p in candidates:
        if p.exists():
            try:
                pdfmetrics.registerFont(TTFont("DiagramMono", str(p)))
                return "DiagramMono", True
            except Exception:
                continue
    return "Courier", False


def _pdf_clean(text, unicode_font):
    text = text.replace("⌀", "dia.")
    if not unicode_font:
        text = text.replace("→", "->")
    return text


def build_pdf(path):
    import math

    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.pdfgen import canvas as pdfcanvas

    mono, uni = _pdf_font()
    page_w, page_h = landscape(letter)
    margin = 0.4 * 72
    s = min((page_w - 2 * margin) / W, (page_h - 2 * margin) / H)
    ox = (page_w - W * s) / 2
    oy = (page_h - H * s) / 2

    c = pdfcanvas.Canvas(str(path), pagesize=(page_w, page_h))
    c.setTitle(TITLE)
    c.setAuthor("Lorenzo")
    # Flip the y axis so all coordinates match the SVG (origin top-left).
    c.translate(ox, oy + H * s)
    c.scale(s, -s)

    def col(key):
        return HexColor(C[key])

    def text(x, y, t, size=9.5, color="fg", anchor="start", font=None, spacing=0):
        font = font or mono
        t = _pdf_clean(t, uni)
        width = c.stringWidth(t, font, size) + spacing * max(len(t) - 1, 0)
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        c.saveState()
        c.translate(x, y)
        c.scale(1, -1)
        c.setFillColor(col(color))
        c.setFont(font, size)
        if spacing:
            c.drawString(0, 0, t, charSpace=spacing)
        else:
            c.drawString(0, 0, t)
        c.restoreState()
        return width

    def rect(x, y, w, h, r, fill=None, stroke=None, width=1.0, dash=None):
        c.saveState()
        c.setLineWidth(width)
        c.setDash(dash or [])
        if fill:
            c.setFillColor(col(fill))
        if stroke:
            c.setStrokeColor(col(stroke))
        c.roundRect(x, y, w, h, r, stroke=1 if stroke else 0, fill=1 if fill else 0)
        c.restoreState()

    def arrowhead(tip, prev, color, size=9.0):
        dx, dy = tip[0] - prev[0], tip[1] - prev[1]
        L = math.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        bx_, by_ = tip[0] - ux * size, tip[1] - uy * size
        px, py = -uy * size * 0.5, ux * size * 0.5
        p = c.beginPath()
        p.moveTo(*tip)
        p.lineTo(bx_ + px, by_ + py)
        p.lineTo(bx_ - px, by_ - py)
        p.close()
        c.setFillColor(col(color))
        c.drawPath(p, stroke=0, fill=1)

    def polyline(pts, color, width, dash):
        c.saveState()
        c.setStrokeColor(col(color))
        c.setLineWidth(width)
        c.setDash(dash or [])
        p = c.beginPath()
        p.moveTo(*pts[0])
        for pt in pts[1:]:
            p.lineTo(*pt)
        c.drawPath(p, stroke=1, fill=0)
        c.restoreState()

    def dash_of(kind):
        d = LINE_STYLE[kind][2]
        return [float(v) for v in d.split()] if d else None

    rect(0, 0, W, H, 0, fill="bg")
    text(30, 38, TITLE, 21, "fg", font="Helvetica-Bold")
    text(30, 58, SUBTITLE, 10, "muted")

    c.translate(0, Y0)

    for _, x, y, w, h, name, role in EXTERNALS:
        rect(x, y, w, h, 6, fill="ext", stroke="muted", dash=[4, 3])
        text(x + w / 2, y + h / 2 - 3, name, 11, "fg", "middle")
        text(x + w / 2, y + h / 2 + 13, role, 9, "muted", "middle")

    bx, by, bw, bh = BOUNDARY
    rect(bx, by, bw, bh, 10, stroke="ink", width=1.4, dash=[8, 5])

    for pid, x, y, w, h, title, lines in PANELS:
        hub = pid == HUB
        rect(x, y, w, h, 6, fill="bg", stroke="accent" if hub else "line",
             width=1.6 if hub else 1.2)
        text(x + 12, y + 20, title, 9, "accent", spacing=0.72)
        for dy, t, st in lines:
            size = {"b": 11, "n": 9.5, "m": 9.5, "s": 8.5}[st]
            text(x + 12, y + dy, t, size, "fg" if st in "bn" else "muted")

    for kind, _s, _t, pts, bidir in EDGES:
        ck, sw, _, _ = LINE_STYLE[kind]
        polyline(pts, ck, sw, dash_of(kind))
        arrowhead(pts[-1], pts[-2], ck)
        if bidir:
            arrowhead(pts[0], pts[1], ck)

    for t, x, y, ck, anchor in LABELS:
        text(x, y, t, 8.5, ck, anchor)

    # boundary label on a knockout so lines crossing it stay readable
    lab = _pdf_clean(BOUNDARY_LABEL, uni)
    lw = c.stringWidth(lab, mono, 9) + 0.72 * (len(lab) - 1) + 12
    rect(bx + 10, by + 7, lw, 16, 0, fill="bg")
    text(bx + 16, by + 18, BOUNDARY_LABEL, 9, "muted", spacing=0.72)

    ly = LEGEND_Y
    for kind, x, label in LEGEND:
        if kind in LINE_STYLE:
            ck, sw, _, _ = LINE_STYLE[kind]
            polyline([(x, ly), (x + 30, ly)], ck, sw, dash_of(kind))
        elif kind == "boundary":
            rect(x, ly - 7, 30, 14, 3, stroke="ink", width=1.4, dash=[5, 3])
        elif kind == "external":
            rect(x, ly - 7, 30, 14, 3, fill="ext", stroke="muted", dash=[4, 3])
        text(x + 36, ly + 3.5, label, 9, "fg")

    c.showPage()
    c.save()
    return path


def open_folder(path):
    """Open the folder in Finder / File Explorer / the Linux file manager."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # only exists on Windows
        elif sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=False)
        else:
            subprocess.run(["xdg-open", str(path)], check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass  # opening the folder is a convenience; the files are saved either way


def save(name, content):
    path = OUTPUT_DIR / name
    path.write_text(content, encoding="utf-8")
    return path


if __name__ == "__main__":
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    saved = [
        save("AFD_System_Architecture.svg", build_svg()),
        save("AFD_System_Architecture.drawio", build_drawio()),
    ]

    try:
        saved.append(build_pdf(OUTPUT_DIR / "AFD_System_Architecture.pdf"))
    except ImportError:
        print("PDF skipped: ReportLab isn't installed. Run  pip install reportlab  "
              "and then run this script again.")

    print("Saved:")
    for p in saved:
        print(f"  {p}")

    if OPEN_FOLDER_WHEN_DONE:
        open_folder(OUTPUT_DIR)
