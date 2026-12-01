"""
AFD bill of materials generator (ReportLab).

Run:  python generate_bom.py        ->  output/AFD_Bill_of_Materials.pdf
Needs:  pip install reportlab

Edit the SECTIONS list and re-run. Keep the revision history current.
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parent / "output"

DOC_NO = "AFD-001"
REV = "C"
DATE = "2026-12-01"
AUTHOR = "Lorenzo"
TITLE = "Automated Food Dispenser"

REVISIONS = [
    ["A", "2026-09-28", "Initial release: full component list for prototype build", AUTHOR],
    ["B", "2026-11-09", "Model findings: 10 kg load cell; NEMA 17 option for the valve; fixed lower valve plate; "
                "anti-rotation suspension; two-cell battery with buck regulator", AUTHOR],
    ["C", DATE, "Second scale (1 kg LC2 + HX711 U7) to weigh each portion; geared NEMA 17 (5.18:1) for the valve; "
                "UHMW plate liner, anti-pinch flap, one magnet per pocket; rim-gear drive with 608ZZ bearing and dowel axle", AUTHOR],
]

SCOPE = ("Components for a rope-suspended, motorized tank feeder: a static support cylinder, "
         "anti-rotation suspension, a hopper and a portion bowl each weighed by a load cell, a rotary pocket valve "
         "(rotor between a fixed upper and lower plate), and a curved-vane scatter disc. "
         "Fasteners and consumables are listed at category level; quantities marked "
         "\"per design\" are finalized from the CAD assembly. Prices are to be filled in from quotes.")

HEADER_ROW = ["Item", "Component", "Specification / notes", "Qty", "Ref."]

# The README shows page 1 of the PDF (docs/images/bom_page1.png); re-render it
# after changing SECTIONS.
SECTIONS = [
    ("1. Control & compute", [
        ["1.1", "Microcontroller", "ESP32 DevKit (WROOM-32): Wi-Fi, scheduler, web server, motor control", "1", "U1"],
        ["1.2", "Real-time clock", "DS3231 module, 3.3 V, with backup cell", "1", "U2"],
        ["1.3", "Controller board", "Perfboard or custom PCB carrying U1, U2, drivers and connectors", "1", "PCB1"],
    ]),
    ("2. Motion: scatter disc drive", [
        ["2.1", "DC gear motor", "6 or 12 V to match battery, 100 to 300 RPM, D-shaft; torque > 0.2 N·m", "1", "M1"],
        ["2.2", "Motor driver", "Logic-level MOSFET (IRLZ44N) with flyback diode, or TB6612 board", "1", "D1"],
        ["2.3", "Ball bearing", "Sealed (2RS), sized to support cylinder OD; supports disc hub", "1-2", "BRG1"],
        ["2.4", "Thrust washer", "Between disc hub and cylinder shoulder", "1", "TW1"],
    ]),
    ("3. Motion: rotary pocket valve", [
        ["3.1", "Stepper motor", "NEMA 17 with 5.18:1 planetary gearbox (STEPPERONLINE 17HS15-1684S-PG5 or "
                "17HS19-1684S-PG5), 8 mm D output shaft; gearbox limit 2 N·m", "1", "M2"],
        ["3.2", "Stepper driver", "TMC2208 StepStick, standalone STEP/DIR, 8 microsteps, set to 0.8 to 1.0 A RMS", "1", "D2"],
        ["3.3", "Home-position sensor", "A3144 Hall switch + 6 x 3 mm N52 magnets, one per rotor pocket (6 large set, 8 small set)", "1 + 14", "S1"],
        ["3.4", "Plate liner", "UHMW-PE film tape (e.g. 3M 5423) on the lower valve plate; halves feed drag, resists wear", "1 roll", "-"],
        ["3.5", "Anti-pinch flap", "Thin TPU or rubber strip at the hopper outlet edge; pushes pellets aside instead of cutting them", "1 per rotor set", "-"],
        ["3.6", "Rotor bearing and axle", "608ZZ ball bearing (8 x 22 x 7) and 8 x 30 mm steel dowel pin", "1 + 1", "-"],
        ["3.7", "Drive pinion", "Printed 18-tooth module-1.5 pinion on the gearbox shaft; drives the 125-tooth rim gear (6.94:1)", "1", "-"],
    ]),
    ("4. Power", [
        ["4.1", "Battery", "Two branded 18650 cells (Samsung, LG, Molicel) in series, 7.4 V nominal", "2", "BAT1"],
        ["4.2", "Protection / charge", "2S BMS board + 2S charger (TP4056 is single-cell only)", "1", "U3"],
        ["4.3", "Voltage regulator", "Buck converter 6 to 8.4 V in, 5 V out (logic); 3.3 V from ESP32 board", "1", "U4"],
        ["4.4", "Power switch", "Panel-mount sealed toggle", "1", "SW1"],
        ["4.5", "Fuse holder + fuse", "Inline, sized to motor stall current", "1", "F1"],
    ]),
    ("5. Sensing", [
        ["5.1", "Load cell", "Bar type, 10 kg, 4-wire; a full hopper weighs about 5 kg", "1", "LC1"],
        ["5.2", "Load cell amplifier", "HX711 module, 3.3 V supply (hopper scale)", "1", "U5"],
        ["5.3", "Load cell", "Bar type, 1 kg, 4-wire; under the bowl at the funnel outlet, weighs each portion", "1", "LC2"],
        ["5.4", "Load cell amplifier", "HX711 module, 3.3 V supply (bowl scale)", "1", "U7"],
    ]),
    ("6. Rigging & suspension", [
        ["6.1", "Suspension lines", "Three braided nylon lines to separate anchors (resists counter-rotation)", "3", "-"],
        ["6.2", "Ceiling anchors", "Eye bolts rated 5x assembled mass, with matching wall/ceiling hardware", "3", "-"],
        ["6.3", "Quick-release links", "Carabiner or quick-link, one per line", "3", "-"],
    ]),
    ("7. Fasteners & mechanical hardware", [
        ["7.1", "Heat-set threaded inserts", "M3, for printed bosses", "per design", "-"],
        ["7.2", "Machine screws", "M3 x 8 / 12 / 16 mm, stainless", "per design", "-"],
        ["7.3", "Lock nuts", "M3 nylon-insert", "per design", "-"],
        ["7.4", "Washers", "M3 nylon", "per design", "-"],
        ["7.5", "Standoffs", "M3 nylon, for PCB and brackets", "per design", "-"],
        ["7.6", "Threadlocker", "Blue (medium), for screws into metal", "1", "-"],
    ]),
    ("8. Cabling & connectors", [
        ["8.1", "Hookup wire", "Silicone-insulated, 22 AWG signal / 18 AWG motor", "as needed", "-"],
        ["8.2", "Connectors", "JST-XH, for serviceable disconnects at motors and sensors", "as needed", "-"],
        ["8.3", "Heat shrink", "Assorted", "as needed", "-"],
        ["8.4", "Solder and flux", "", "as needed", "-"],
        ["8.5", "Cable ties", "Small", "as needed", "-"],
    ]),
    ("9. Sealing & environmental protection", [
        ["9.1", "Silicone sealant", "100% silicone, aquarium-safe", "1", "-"],
        ["9.2", "Cable grommets", "Rubber, for sealed wire entries", "as needed", "-"],
        ["9.3", "O-ring or foam strip", "Enclosure lid and hopper lid seals", "as needed", "-"],
        ["9.4", "Conformal coating", "Spray, for PCB humidity resistance", "1", "-"],
    ]),
    ("10. 3D-printed parts", [
        ["10.1", "Housing / hopper", "Translucent PETG, 3 mm wall; split for 220 mm bed", "1 set", "-"],
        ["10.2", "Scatter disc", "PETG, 350 mm, 5 backward-curved vanes; split with alignment pins", "1", "-"],
        ["10.3", "Funnel", "PETG, four 30 mm outlets at 87.5 mm radius", "1", "-"],
        ["10.4", "Valve rotor plate", "PETG, 340 mm, four ports about 22 degrees wide", "1", "-"],
        ["10.5", "Valve lower plate", "PETG, fixed, four 30 mm drops offset 45 degrees from the funnel outlets", "1", "-"],
        ["10.6", "Central support cylinder", "PETG, static member from suspension to disc bearing", "1", "-"],
        ["10.7", "Electronics enclosure", "PETG, sealed lid, drain hole, grommet ports", "1", "-"],
    ]),
    ("11. Tools & consumables (not installed)", [
        ["11.1", "Multimeter", "", "1", "-"],
        ["11.2", "Soldering iron", "", "1", "-"],
        ["11.3", "0.1 g scale", "Portion verification", "1", "-"],
        ["11.4", "Optical tachometer", "Disc speed calibration", "1", "-"],
        ["11.5", "Calipers", "", "1", "-"],
    ]),
]

NOTES = """<b>Notes</b><br/>
1. Rev. B listed a NEMA 17 because the 28BYJ-48 had about half the needed torque. Rev. C fixes the motor as a NEMA 17
with a 5.18:1 gearbox: the rotor resized for the DSU tanks drags 0.24 to 0.34 N·m of feed, near a plain NEMA 17's limit.<br/>
2. Item 10.5 (fixed lower plate) is new: metering is by pocket volume, not by timed opening.<br/>
3. Suspension changed from one rope and swivel to three lines, because a free swivel lets the housing
counter-rotate when the disc spins.<br/>
4. A full hopper holds about 5 kg of feed, so the load cell is 10 kg, not 1 to 5 kg.<br/>
5. Add 10 to 15% spare on fasteners and consumables when ordering.
"""

# ----------------------------------------------------------------- styles --
styles = getSampleStyleSheet()
title_style = ParagraphStyle("T", parent=styles["Title"], fontSize=16, leading=19, spaceAfter=2,
                             alignment=TA_LEFT, fontName="Helvetica-Bold")
subtitle_style = ParagraphStyle("S", parent=styles["Normal"], fontSize=9, leading=12,
                                textColor=colors.HexColor("#555555"))
section_style = ParagraphStyle("H", parent=styles["Heading2"], fontSize=11.5, leading=14, spaceBefore=14,
                               spaceAfter=6, fontName="Helvetica-Bold", textColor=colors.HexColor("#1a1a1a"))
cell_style = ParagraphStyle("C", parent=styles["Normal"], fontSize=8.3, leading=10.5)
cell_bold = ParagraphStyle("CB", parent=cell_style, fontName="Helvetica-Bold")
notes_style = ParagraphStyle("N", parent=styles["Normal"], fontSize=8.6, leading=12)

PAGE_W, PAGE_H = letter
MARGIN = 0.65 * inch


def header_footer(c: canvas.Canvas, doc):
    c.saveState()
    c.setStrokeColor(colors.HexColor("#1a1a1a")); c.setLineWidth(1.1)
    c.line(MARGIN, PAGE_H - 0.55 * inch, PAGE_W - MARGIN, PAGE_H - 0.55 * inch)
    c.setFont("Helvetica-Bold", 8.5); c.setFillColor(colors.HexColor("#1a1a1a"))
    c.drawString(MARGIN, PAGE_H - 0.45 * inch, TITLE)
    c.setFont("Helvetica", 8); c.setFillColor(colors.HexColor("#555555"))
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 0.45 * inch, f"Doc No. {DOC_NO}   Rev. {REV}")
    c.setLineWidth(0.6); c.setStrokeColor(colors.HexColor("#999999"))
    c.line(MARGIN, 0.55 * inch, PAGE_W - MARGIN, 0.55 * inch)
    c.setFont("Helvetica", 7.5); c.setFillColor(colors.HexColor("#777777"))
    c.drawString(MARGIN, 0.4 * inch, f"Prepared by {AUTHOR}   |   {DATE}")
    c.drawRightString(PAGE_W - MARGIN, 0.4 * inch, f"Page {doc.page}")
    c.drawCentredString(PAGE_W / 2, 0.4 * inch, "Bill of Materials")
    c.restoreState()


def make_table(rows, col_widths):
    data = [[Paragraph(f"<b>{c}</b>", cell_bold) for c in rows[0]]]
    data += [[Paragraph(c, cell_style) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b2b29")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9c9c2")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f2")]),
    ]))
    return t


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "AFD_Bill_of_Materials.pdf"
    story = [Paragraph(TITLE, title_style),
             Paragraph(f"Bill of Materials &nbsp;&middot;&nbsp; Document No. {DOC_NO} &nbsp;&middot;&nbsp; "
                       f"Revision {REV} &nbsp;&middot;&nbsp; {DATE} &nbsp;&middot;&nbsp; Prepared by {AUTHOR}",
                       subtitle_style),
             Spacer(1, 4),
             make_table([["Rev", "Date", "Description", "Author"]] + REVISIONS,
                        [0.5 * inch, 0.9 * inch, 4.05 * inch, 1.35 * inch]),
             Spacer(1, 10), Paragraph("Scope: " + SCOPE, notes_style), Spacer(1, 6)]
    widths = [0.42 * inch, 1.55 * inch, 3.05 * inch, 0.7 * inch, 1.08 * inch]
    for heading, rows in SECTIONS:
        story.append(KeepTogether([Paragraph(heading, section_style), make_table([HEADER_ROW] + rows, widths)]))
    story += [Spacer(1, 14), Paragraph(NOTES, notes_style)]
    doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=0.75 * inch, bottomMargin=0.75 * inch,
                            title=f"{TITLE} - Bill of Materials", author=AUTHOR)
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return path


if __name__ == "__main__":
    print("Saved", build())
