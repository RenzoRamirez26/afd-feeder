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
REV = "G"
DATE = "2026-12-03"
AUTHOR = "Lorenzo"
TITLE = "Automated Food Dispenser"

REVISIONS = [
    ["A", "2026-09-28", "Initial release: full component list for prototype build", AUTHOR],
    ["B", "2026-11-09", "Model findings: 10 kg load cell; NEMA 17 option for the valve; fixed lower valve plate; "
                "anti-rotation suspension; two-cell battery with buck regulator", AUTHOR],
    ["C", "2026-12-01", "Second scale (1 kg LC2 + HX711 U7) to weigh each portion; geared NEMA 17 (5.18:1) for "
                        "the valve", AUTHOR],
    ["D", "2026-12-02", "Rod layout: four closed modules on one fixed hollow rod; feed wheel, weigh tray and shutter servo; "
                "one load cell (the second scale is dropped), hopper level counted from each refill; battery with "
                "protection board, fuse and charging port in a sealed bay; all printed parts in resin (Form 3L)", AUTHOR],
    ["E", DATE, "Named parts for the disc motor, its driver, the wheel motor, the servo and the load cell. The disc's "
                "speed is measured (Hall switch, four magnets) and held by the firmware; funnel mouths 24 mm", AUTHOR],
    ["F", DATE, "Named power parts: a battery pack with its own protection (no separate protection board), Pololu "
                "regulator, inline 3 A fuse, sealed toggle switch, charging jack. Funnel mouths 28 mm, with optional "
                "24 mm liners. Load cell and servo entries corrected from the makers' drawings", AUTHOR],
    ["G", DATE, "Steel flywheel ring under the disc, with its six screws, washers and inserts", AUTHOR],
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
        ["2.1", "DC gear motor", "Pololu 37D metal gearmotor, 6.25:1, 12 V (item 4747): 6 mm D-shaft, six M3 holes on "
                                 "a 31 mm circle. On the 2S battery it holds the disc at up to 248 RPM through the 3:1 "
                                 "gears", "1", "M1"],
        ["2.2", "Motor driver", "Pololu DRV8874 carrier (item 4035), socketed on the controller board: H-bridge, 2.1 A "
                                "continuous; one 10 k resistor sets its current limit to about 1.5 A", "1", "D1"],
        ["2.3", "Ball bearing", "6805-2RS (25 x 37 x 7 mm), sealed; the spreader's sleeve turns on two of them "
                                "round the fixed rod", "2", "BRG1-2"],
        ["2.4", "Disc gears", "Printed, module 1.5: 16-tooth pinion on the motor, 48-tooth gear bonded to the "
                              "sleeve (3:1)", "1 + 1", "-"],
        ["2.5", "Disc speed sensor", "A3144 Hall switch on the motor plate + 6 x 3 mm N52 magnets in the disc gear; "
                                     "the firmware holds the disc's speed with it", "1 + 4", "S2"],
        ["2.6", "Flywheel ring", "Laser cut, 304 stainless plate 4 mm: 236 mm across, 200 mm bore, six 8.4 mm holes "
                                 "on a 218 mm circle; about 394 g. Bolts under the disc so a round takes less of "
                                 "its speed. Optional: the firmware works without it", "1", "-"],
    ]),
    ("3. Motion: feed wheel and shutter", [
        ["3.1", "Stepper motor", "NEMA 17 with 5.18:1 planetary gearbox (STEPPERONLINE 17HS19-1684S-PG5): gearbox "
                "27.3 mm long, 8 mm D output shaft 20 mm long; gearbox limit 2 N·m", "1", "M2"],
        ["3.2", "Stepper driver", "TMC2208 StepStick, standalone STEP/DIR, 8 microsteps, set to 0.8 to 1.0 A RMS", "1", "D2"],
        ["3.3", "Home-position sensor", "A3144 Hall switch in the top plate + 6 x 3 mm N52 magnets in the wheel", "1 + 8", "S1"],
        ["3.4", "Wheel gears", "Printed, module 1.5: 36-tooth pinion on the gearbox shaft, 125-tooth rim gear on "
                               "the feed wheel (3.47:1)", "1 + 1", "-"],
        ["3.5", "Shutter servo", "FEETECH FS90MG micro servo (metal gear, 180 degrees) with a single-arm horn that "
                                 "fits it: the spline has 20 or 21 teeth by batch, and FEETECH's own sheet lists no horns "
                                 "in the bag, so buy from a seller that includes them. A printed 18 mm arm screws to "
                                 "the horn and turns the shutter 45 degrees through a 54 mm link", "1", "M3"],
        ["3.6", "Link pivots", "M2 shoulder screws or 3 mm pins at both ends of the shutter link", "2", "-"],
    ]),
    ("4. Power", [
        ["4.1", "Battery", "Tenergy AT31004: two 18650 cells in series, 7.4 V, 2600 mAh, 5 A, with its own protection "
                           "board (over-charge, over-discharge, over-current); 67 x 37 x 21 mm, bare leads", "1", "BAT1"],
        ["4.2", "Charger", "8.4 V (2S) lithium-ion charger, 1 A or less, with a barrel plug that fits the charging port. "
                           "There is no separate protection board: the pack has one", "1", "-"],
        ["4.3", "Voltage regulator", "Pololu D24V22F5 (item 2858): 5 V, 2.5 A, from 5.3 V up; five pins in a row. "
                                     "3.3 V comes from the ESP32 board", "1", "U4"],
        ["4.4", "Power switch", "Honeywell 1TL1-2 (MS24523-22): sealed metal toggle, two positions, stays where it is "
                                "put; 15/32 in bushing, screw terminals. With a sealing washer for its nut. Faces "
                                "sideways under its own hood", "1", "SW1"],
        ["4.5", "Fuse holder + fuses", "Littelfuse 0FHM0003ZXJT-F5 inline holder for MINI blade fuses, in the battery's "
                                       "positive lead, with 3 A fuses (it ships with 5 A: keep that as a spare for "
                                       "the bench)", "1 + 3", "F1"],
        ["4.6", "Charging port", "Switchcraft 721AU panel-mount DC barrel jack in an 8 mm hole, with a rubber cap; faces "
                                 "sideways under a hood. Check its pin size against the charger's plug", "1", "J6"],
    ]),
    ("5. Sensing", [
        ["5.1", "Load cell", "Bar type, 1 kg, 4-wire, 80 x 12.7 x 12.7 mm (Adafruit 4540 or equal); carries the weigh "
                             "tray and weighs every round. Two holes at each end, 5 and 20 mm in: an M4 pair at one "
                             "end, an M5 pair at the other. There is no hopper scale", "1", "LC1"],
        ["5.2", "Load cell amplifier", "HX711 module, 3.3 V supply", "1", "U5"],
    ]),
    ("6. Rigging & suspension", [
        ["6.1", "Suspension line or chain", "From the hanging eye on the rod's top to one anchor; site pending", "1", "-"],
        ["6.2", "Ceiling anchor", "Eye bolt rated 5x assembled mass, with matching wall/ceiling hardware", "1", "-"],
        ["6.3", "Quick-release link", "Carabiner or quick-link", "1", "-"],
    ]),
    ("7. Fasteners & mechanical hardware (counts from cad/layout/rod_feeder.py)", [
        ["7.1", "Heat-set threaded inserts", "M3, epoxied into the resin bosses (resin takes no press fit); six of them, 4 mm "
                                             "long, hold the flywheel ring", "40", "-"],
        ["7.2", "Socket cap screws M3", "x 6 mm: 12, x 8 mm: 6, x 10 mm: 8, x 12 mm: 8, x 16 mm: 6; stainless. Six of the "
                                        "x 6 mm hold the flywheel ring, each with a 12 mm washer", "40 + 6", "-"],
        ["7.3", "Socket cap screws M5 and M4", "x 20 mm: 2 (tray to load cell), x 25 mm: 2 (load cell to housing). "
                                               "Buy both sizes and washers: the cell's threads may be either", "4 + 4", "-"],
        ["7.4", "Screws M2", "x 8 mm: 2 (servo ears to the tray's posts); x 3 mm, or self-tapping cut flush: 2 "
                             "(printed arm to the servo's horn)", "4", "-"],
        ["7.5", "Dowel pins 4 x 35 mm", "Cross pins through the rod's wall, off centre so the bore stays clear: base boss and "
                                        "metering hub (2)", "3", "-"],
        ["7.6", "Gasket sheet", "1 mm silicone or EPDM: one frame under each bay lid, one ring under the hopper", "1 sheet", "-"],
        ["7.7", "Threadlocker", "Blue (medium), for screws into metal", "1", "-"],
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
    ("10. 3D-printed parts (resin, Form 3L, build 335 x 200 x 300 mm; all 25 fit)", [
        ["10.1", "Rod", "25 mm with a 12 mm bore, two lengths with cable holes, plus the hanging eye; the final "
                        "build uses a metal tube", "3", "-"],
        ["10.2", "Hopper, lid, fill cap", "191 x 296 mm ring round the rod, 7.0 L to the refill mark, sloped floor "
                                          "with four 10 degree slots", "3", "-"],
        ["10.3", "Metering housing", "232 mm, four 34 mm holes with spouts, hub, pinion bay, cable chase", "1", "-"],
        ["10.4", "Top plate with both bays", "Cable channel, four inlet slots, sealed tubs for the wheel motor "
                                             "and for the board with the battery above it; a hood for the port and one "
                                             "for the switch, with the switch's pocket; lids", "3", "-"],
        ["10.5", "Feed wheel and wheel floor", "8 pockets of 3.1 g, 20 mm thick, 125-tooth rim gear; floor with "
                                               "four outlet slots", "2", "-"],
        ["10.6", "Weigh tray, shutter, link, arm", "Four funnels with 28 mm mouths on one load cell; shutter ring "
                                                   "hung under the tray; the arm screws to the servo's horn", "4", "-"],
        ["10.6a", "Mouth liners (optional)", "A cup that drops into each funnel and makes its mouth 24 mm, for a slower "
                                             "release if feed lands short. Not counted in the 25", "4", "-"],
        ["10.7", "Spreader", "240 mm disc, hub cone, six curved vanes and the sleeve in one part; sleeve gear", "2", "-"],
        ["10.8", "Base", "Housing, cover, motor plate with the Hall switch's pedestal", "3", "-"],
        ["10.9", "Small parts", "Wheel pinion, disc pinion, two spacers on the rod", "4", "-"],
    ]),
    ("11. Tools & consumables (not installed)", [
        ["11.1", "Multimeter", "", "1", "-"],
        ["11.2", "Soldering iron", "", "1", "-"],
        ["11.3", "0.1 g scale", "Portion verification", "1", "-"],
        ["11.4", "Optical tachometer", "Checks the disc's Hall switch against a second reading", "1", "-"],
        ["11.5", "Calipers", "", "1", "-"],
    ]),
]

NOTES = """<b>Notes</b><br/>
1. The feed wheel keeps the NEMA 17 with a 5.18:1 gearbox from the pocket valve; the wheel is 20 mm thick instead of
98 mm, so the motor has torque in hand.<br/>
2. All printed parts are resin on the Form 3L. Resin takes no press fits, so pins and inserts are epoxied.<br/>
3. The feeder hangs from one eye on the rod's top. Check for twist when the disc spins up before trusting one line.<br/>
4. The hopper is not weighed. One 1 kg cell weighs each round in the tray, and the hopper level is counted down
from each refill: always refill to the same mark.<br/>
5. The disc's speed is measured and held by the firmware. One round carries off as much angular momentum as the disc
holds, so a fixed duty cannot keep the speed (docs/model/RESULTS.md, section 6).<br/>
6. The switch's body, the fuse holder's and the charging jack's were not read from a clean drawing: measure them
before printing the top plate. If the bearings prove stiff (over 100 mN·m), R3 on the controller board goes to 22 kΩ
and the fuse to 5 A (docs/model/RESULTS.md, section 6).<br/>
7. Add 10 to 15% spare on fasteners and consumables when ordering.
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
