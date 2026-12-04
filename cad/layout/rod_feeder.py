"""AFD feeder, rod layout: four closed modules on one fixed hollow rod (Lorenzo's sketches of 2026-12-02).

  1 HOPPER      a ring round the rod; its floor sheds feed to four slots
  2 METERING    a thin feed wheel (8 pockets) carries feed from four inlet slots to four outlet slots, 45 deg on;
                under each outlet a funnel of the weigh tray, which hangs on one 1 kg load cell; a shutter under the
                tray, turned 45 deg by a small servo and a link, lets the four funnels empty through four holes.
                A Hall switch in the top plate reads a magnet on each land of the wheel: one is under it at every stop.
                Slots, pockets and the lands between them are sized so that no pocket is ever open to an inlet and
                an outlet at once: 4 slots in + 4 out in 360 deg leaves 45 deg for one slot, one pocket and two seals.
                Round 44 mm ports cannot do that at this radius (they span 39 deg), so these are 10 deg slots.
                Sized for feed from 0.5 to 3 mm. Where feed lies against a gap, the gap is 0.3 mm: under the
                wheel (it rides on two thrust rings that tall), at a rim round each inlet slot over the wheel,
                and where each funnel's mouth ends over the shutter. Under the shutter, feed is falling: each
                floor hole is wider than the shutter's hole, with a collar to 1 mm under the shutter (a weighed
                part may not come nearer a fixed one).
                The wheel's motor stands in one sealed bay on the module's top plate; the controller board
                and the battery (two 18650 cells) share the other.
  3 SPREADER    disc, hub cone and six curved vanes (they start on the cone and follow its slope) on a sleeve
                that turns on two bearings round the rod
  4 BASE        the disc's motor, gears and driver, pinned to the rod's lower end

The rod is fixed and hollow and carries everything; the feeder hangs from its top. For the prototype the rod is
resin, in two lengths joined inside the metering hub; the final build uses a metal tube.

POWER is the battery in the electronics bay (it has its own protection board), with its fuse and switch; the 5 V regulator is on the
controller board. The charging port (with a rubber cap) and the switch sit near the top of the bay's outer wall,
facing sideways under a hood. No cable enters from outside. CABLES run inside the rod: from the
electronics bay along a channel cut in the top plate (the hopper's floor closes it), through a cross hole into the
rod, across to the motor bay, and down to the base, where they leave through a hole in the rod and its boss.
The load cell's cable goes down a chase on the housing wall, from the electronics bay straight to the cell's
fixed end.

The hopper has no scale: the tray weighs every gram that leaves, so the level is counted down from each refill
(refill to the same mark every time).

Drawn: every screw, the cable holes and channels, involute gear teeth, the shutter's hangers and linkage, bay lids
with gaskets, the cables, and the Hall switch with its eight magnets. Not drawn: heat-set inserts, pinion set
screws, the gasket under the hopper.
Bought parts are datasheet stand-ins; check them against the parts in hand. Gears on the sleeve are bonded.

Units mm, +Z up, z = 0 at the bottom of the base. Angles from +X; inlets at 0/90/180/270, outlets at 45/135/225/315.
"""

import math

import build123d as bd

from cad import model

# ---- numbers the layout hangs on --------------------------------------------------------------------------------
PELLET_MIN, PELLET_MAX = 0.5, 3.0  # the design range: fry crumble to a 3 mm pellet (the feed in use is about 1.5 to 2 mm)
FLOOR_HOLE_D = 34.0  # the four holes in the housing floor, wider than the shutter's so falling feed never meets their edge
GAPS = {  # every gap feed can reach, mm
    "wheel to its floor": 0.3,
    "wheel to the top plate": 0.3,  # at the rims round the inlet slots; 0.7 everywhere else
    "funnel mouths to the shutter": 0.3,
    "shutter to the collars under it": 1.0,  # a weighed part beside a fixed one: it cannot be under 0.9
}
RESTING = ("wheel to its floor", "wheel to the top plate", "funnel mouths to the shutter")  # feed lies against these
RIM_W = 3.0  # width of the sealing rims under the top plate
RING_IN = 3.0  # the inner thrust ring under the wheel reaches this far out from the hub
GAP_PAIRS = {  # the two parts each gap lies between, measured on the built solids
    "wheel to its floor": ("lands", "wheel_floor"),  # the wheel between its two thrust rings, which ride on the floor
    "wheel to the top plate": ("feed_wheel", "metering_top"),
    "funnel mouths to the shutter": ("funnels", "shutter"),  # the funnels alone: the tray's hangers carry the shutter
    "shutter to the collars under it": ("shutter", "metering_body"),
}
# Funnel mouths: 9 widths of the largest pellet, and small on purpose. One round carries off as much angular momentum
# as the whole disc holds, so it must leave over 0.3 to 0.4 s, not 0.1 s, for the motor to keep the disc turning
# (docs/model/disc_drive.py). Narrower mouths slow it further but leave the ring of feed thinner in places.
PORT_D, PORT_R = 28.0, 66.0  # funnel mouths: centre 55 % of the disc radius. A drop-in liner makes them LINER_D
LINER_D, LINER_WALL, LINER_PLAY = 24.0, 2.0, 0.15  # the optional liner: its mouth, its wall, its play in the straight wall
FUNNEL_DEG = 40.0  # each funnel's wall rises at this slope from its mouth, then stands straight up to the deck
SHUTTER_R = 84.0  # the shutter's outer edge: 3 mm of ring outside its holes, so 28 mm is the widest mouth it takes
SLOT_DEG, SLOT_R0, SLOT_R1 = 10.0, 58.0, 88.0  # slots above the tray: hopper outlets, wheel pockets, wheel outlets
SEAL_DEG = 3.0  # land a pocket must overlap on each side while it passes from inlet to outlet
PORTION_G = 123.0  # one round of a feeding
INLETS, OUTLETS = (0, 90, 180, 270), (45, 135, 225, 315)
BULK_DENSITY, FILL = 0.45, 0.9

ROD_OD, ROD_BORE = 25.0, 12.0  # prototype: resin; final: metal tube
BRG_ID, BRG_OD, BRG_W = 25.0, 37.0, 7.0  # 6805-2RS, two of them
PIN_D = 4.0  # cross pins through hubs and rod
CABLE_W = 8.0  # width of every cable hole and channel
PIN_Y = 9.0  # the cross pins sit this far off the rod's axis, inside its wall, so the bore stays clear for cables

BASE_R, BASE_H = 85.0, 84.0
BASE_FACE_Z = 58.0  # the disc motor's face plate: its shaft tip then stops 0.5 mm under the base's cover
DISC_R, DISC_Z, DISC_FLOOR = 120.0, 88.0, 3.0
# Flywheel ring: stainless plate, laser cut, under the disc's floor and outside the base. It more than triples the
# disc's inertia, so a round takes less of its speed (docs/model/disc_drive.py). It can be left off: the firmware's
# constants work with it and without it.
FLY_OUT, FLY_IN, FLY_T = 118.0, 100.0, 4.0  # outer radius, inner radius, thickness
FLY_DENSITY = 8.0  # g/cm3, 304 stainless
FLY_SCREWS, FLY_BOLT_R = 6, 109.0  # the M3 screws that hold it, and their radius
CONE_R, CONE_DEG = 60.0, 40.0
SLEEVE_IN, SLEEVE_OUT = 16.0, 22.5
VANES, VANE_H, VANE_T = 6, 20.0, 2.4
VANE_R0, VANE_R1 = SLEEVE_OUT - 0.5, DISC_R - 2.0  # from the sleeve, up over the cone, out to the rim
# Each vane keeps one angle to the radius all along (a log spiral). Positive = it trails the radius, negative = it
# leads. The disc turns CCW. Leading vanes: feed drops at four fixed points, and trailing vanes threw it in four arcs
# with gaps between; vanes that lead spread each drop point's feed over more than a quarter turn (docs/model).
VANE_LAG_DEG = -25.0
DISC_GEAR_T, DISC_PINION_T = 48, 16
# Disc motor: Pololu 37D gearmotor, 6.25:1, 12 V (item 4747). Sizes from Pololu's dimension diagram.
MOTOR_37D = (36.8, 19.3, 34.8, 30.7)  # gearbox diameter and length, motor can diameter and length
MOTOR_SHAFT = (6.0, 22.5, 12.0, 6.5, 7.0)  # shaft diameter, its tip above the face; boss diameter, height; shaft's offset
MOTOR_HOLES = (31.0, 6)  # M3 holes in the face: circle, count. Which way the hexagon sits to the shaft is not drawn
DISC_MAGNETS, DISC_MAG_R = 4, 28.5  # magnets in the disc gear's underside, read by a Hall switch: the disc's speed
TACH_GAP = 1.0  # Hall switch to the magnets' faces
GEAR_M, PRESSURE_DEG, BACKLASH, CENTRE_EXTRA = 1.5, 20.0, 0.15, 0.2
GEAR_Z, GEAR_FACE = 70.0, 10.0  # the disc's gears

MET_Z, MET_H, MET_R = 161.0, 85.0, 116.0  # metering module: bottom, height, outer radius
PLATE_T = 8.0  # top plate; the cable channel is cut 5 deep into it
HUB_R = 20.0
WHEEL_H, WHEEL_R = 20.0, 90.0
WHEEL_SKIN = (2.4, 5.0)  # resin left under the inner recesses, and over the recesses in the lands
LIGHT_IN, LIGHT_LAND, LIGHT_WALL = (
    (26.0, 52.0),
    (61.0, 85.0),
    4.0,
)  # recesses: radii inside the pockets, radii in the lands, wall to a pocket
RIM_T, PINION_T = 125, 36  # wheel's rim gear and the motor's pinion
TRAY_H, FUNNEL_TOP_D = 30.0, 80.0
# Wheel motor: STEPPERONLINE 17HS19-1684S-PG5, from its datasheet drawing (a reseller's copy): four M3 on a 28 mm
# circle, on the motor's diagonals; 22 mm boss; the shaft's 20 mm is measured from the gearbox face. Between the M3
# holes, on the same circle, sit the heads of the gearbox's own four screws: the plate has a relief for each.
GEARBOX = (36.0, 27.3, 22.0, 2.0, 8.0, 20.0, 28.0)  # diameter, length; boss diameter, height; shaft diameter, length; hole circle
GEARBOX_PLATE = 4.0  # the last of the gearbox's length, at the motor, is a plate as wide as the motor (scaled off the drawing)
SERVO = (12.1, 22.5, 26.7)  # FEETECH FS90MG: width, length, height with its output shaft (spline: 20 or 21 teeth by batch)
CELL_HOLES = (5.0, 15.0, 20.0)  # Adafruit 4540: holes 5 and 20 mm from each end (M4 pair at one end, M5 at the other)
CELL = (80.0, 12.7, 12.7)  # 1 kg bar load cell
HALL_AT = (68.0, 5.7)  # the Hall switch, along the bay's axes: out from the rod, and to one side of the cable channel
MAGNET = (6.0, 3.0)  # N52 disc magnets in the wheel's top face, one on each land between pockets
BATTERY = (21.0, 67.0, 37.0)  # Tenergy AT31004: two 18650 cells in series with their own protection board; thick, long, tall
BAY_INSIDE_H = 138.0  # electronics bay: the board (80 tall) with the battery on a shelf above it
BAY_DEPTH = 40.0  # ... and deep enough for the ESP32, which stands 20 mm off the board on its sockets
# Charging port and power switch: in the bay's outer wall, facing sideways, one at each end of the bay beyond the
# battery's ends; heights are measured down from the bay's rim. Each has a hood.
PORT_Y, PORT_DROP = 45.0, 17.0
SWITCH_Y, SWITCH_DROP = -44.0, 28.0
HOOD = (32.0, 29.5, 56.0)  # the port's hood: how far it sticks out, and where its two cheeks stand across the bay
SWITCH_HOOD = (40.0, -56.0, -29.5)  # the switch's hood: longer, to cover the toggle's lever
JACK = (8.1, 11.0, 20.8, 16.5)  # Switchcraft 721AU: panel hole; body diameter, length behind the panel; nut across corners
# Honeywell 1TL1-2 (MS24523-22) sealed toggle. Sizes pieced together from distributors' listings, not a drawing:
SWITCH = (33.5, 15.7, 28.4, 12.5, 17.45, 12.3)  # behind the panel with its screw terminals; width; length along the
# lever's throw; bushing length; lever beyond the bushing; panel hole (15/32 in bushing)
SWITCH_BUMP = 6.0  # the wall steps out this far round the switch, so its body clears the bay's inner wall
BAY_DEG, MOTOR_DEG = 22.5, 202.5  # electronics bay and motor bay; the cable channel runs straight between them
HALL_DEG = BAY_DEG + math.degrees(math.atan2(HALL_AT[1], HALL_AT[0]))  # ... so a magnet sits here whenever the wheel is at rest
E_BODY = (65, 110, 155, 250, 295, 335)  # screws: top plate to housing
E_HOPPER = (80, 140, 260, 320)  # screws: hopper to top plate
STRAPS = (12, 102, 192, 282)  # the shutter's hangers
TABS = (88, 132, 272)  # keys that stop the wheel floor turning

# the shutter's linkage, all in plan: the servo's horn pulls a link pinned to the shutter
PIN_R, HORN, SERVO_AT = 33.0, 17.9, (0.0, 74.0)
LINK = math.sqrt(math.hypot(*SERVO_AT) ** 2 - (PIN_R + HORN) ** 2)  # link square to both cranks at mid stroke
PIN_MID = 90 - math.degrees(math.atan2(LINK, PIN_R + HORN))
PIN_CLOSED, PIN_OPEN = PIN_MID - 22.5, PIN_MID + 22.5

HOP_Z, HOP_H, HOP_R = MET_Z + MET_H, 296.0, 95.5  # as tall as the Form 3L prints in one piece
RIDGE_SLOPE = 40.0  # hopper floor slopes; pellets rest at about 30 to 35 deg
NOT_PRINTED = ("Bought parts", "Screws and pins", "Seals", "Cables")
HOP_SKIN = 2.4  # the ridges and skirt on the hopper's floor are hollow skins this thick, like its wall
DRAIN_D, DRAIN_R = 6.0, (40.0, 75.0)  # resin drain holes through the hopper's floor, two under each ridge
ROD_TOP = HOP_Z + HOP_H + 45.0

FORM_3L = (335.0, 200.0, 300.0)

MODULES = ("hopper", "metering", "spreader", "base", "rod")
GROUPS = {  # colour code, one colour per module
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
SCREW = {2: (1.9, 1.6), 3: (2.75, 3.0), 4: (3.5, 4.0), 5: (4.25, 5.0)}  # socket cap head: radius, height


# ---- small shapes ------------------------------------------------------------------------------------------------
def cyl(r, h, z0=0.0, x=0.0, y=0.0):
    return bd.Cylinder(r, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((x, y, z0))


def tube(r_in, r_out, h, z0=0.0):
    return cyl(r_out, h, z0) - cyl(r_in, h, z0)


def box(sx, sy, sz, x=0.0, y=0.0, z0=0.0):
    return bd.Box(sx, sy, sz, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((x, y, z0))


def turned(shape, deg):
    return shape.rotate(bd.Axis.Z, deg) if deg else shape


def pol(r, deg):
    return r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))


def at_angles(make, angles):
    out = None
    for a in angles:
        s = turned(make(), a)
        out = s if out is None else out + s
    return out


def at_ports(make, angles):
    """Union of make() placed at PORT_R on each angle."""
    return at_angles(lambda: make().translate((PORT_R, 0, 0)), angles)


def wedge(deg, h, z0, reach=200.0):
    """A pie slice +-deg/2 about +X, from the axis out to reach."""
    a = math.radians(deg / 2)
    with bd.BuildSketch() as sk:
        with bd.BuildLine():
            bd.Polyline(
                (0, 0), (reach * math.cos(a), -reach * math.sin(a)), (reach * math.cos(a), reach * math.sin(a)), close=True
            )
        bd.make_face()
    return bd.extrude(sk.sketch, h).translate((0, 0, z0))


def slot(h, z0, grow=0.0, deg=0.0):
    """One slot about +X: SLOT_DEG wide, SLOT_R0 to SLOT_R1; grow widens it radially (mm), deg angularly."""
    return tube(SLOT_R0 - grow, SLOT_R1 + grow, h, z0) & wedge(SLOT_DEG + deg, h, z0)


def slot_inscribed_d():
    """Largest circle that fits a slot: it sits against the outer arc and both sides."""
    k = math.sin(math.radians(SLOT_DEG / 2))
    return min(2 * SLOT_R1 * k / (1 + k), SLOT_R1 - SLOT_R0)


def tetra(points):
    """A solid with four flat faces through four points."""
    faces = [bd.Face(bd.Polyline(*[points[i] for i in tri], close=True)) for tri in ((0, 1, 2), (0, 1, 3), (1, 2, 3), (0, 2, 3))]
    solid = bd.Solid(bd.Shell(faces))
    assert solid.volume > 0, "tetra: faces do not close into a solid"
    return solid


def cone(r_bottom, r_top, h, z0):
    return bd.Cone(r_bottom, r_top, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).translate((0, 0, z0))


def funnel(z0, grow=0.0, upto=None):
    """Inside of one funnel, mouth at the origin: a cone at FUNNEL_DEG, then a straight wall up to the deck."""
    r0, r1 = PORT_D / 2, FUNNEL_TOP_D / 2
    cone_h = (r1 - r0) * math.tan(math.radians(FUNNEL_DEG))
    assert cone_h < TRAY_H, "the funnel's cone is taller than the tray"
    shape = cone(r0 + grow, r1 + grow, cone_h, z0) + cyl(r1 + grow, TRAY_H - cone_h, z0 + cone_h)
    return shape if upto is None else shape & cyl(r1 + grow + 1, upto, z0)


def mouth_liner(z0, grow=0.0):
    """An optional cup that drops into one funnel and makes its mouth LINER_D: (the cup, the space inside it).

    It seats on the funnel's cone, so its mouth sits level with the funnel's, and has LINER_PLAY round it in the
    straight wall and in the lip. Its own wall follows the funnel's, LINER_WALL inside it, all the way up to the deck,
    so its only step is at the top rim, where no feed rests. grow > 0 gives a fatter cup, for the planted fault.
    """
    r0, r1 = PORT_D / 2 + grow, FUNNEL_TOP_D / 2 + grow
    k = math.tan(math.radians(FUNNEL_DEG))
    cone_h = (FUNNEL_TOP_D - PORT_D) / 2 * k  # the funnel's own cone
    lip = 1.0 - GAPS["funnel mouths to the shutter"]
    outer = cone(r0, r1, cone_h, z0) + cyl(r0 - LINER_PLAY, lip, z0 - lip)
    outer += cyl(r1 - LINER_PLAY, TRAY_H - cone_h, z0 + cone_h)
    i0, i1 = LINER_D / 2, FUNNEL_TOP_D / 2 - LINER_PLAY - LINER_WALL
    in_h = (i1 - i0) * k  # the same slope inside
    assert in_h < TRAY_H, "the liner's cone is taller than the tray"
    inner = cone(i0, i1, in_h, z0) + cyl(i1, TRAY_H - in_h, z0 + in_h) + cyl(i0, lip, z0 - lip)
    return outer - inner, inner


def bar(p, q, width, h, z0):
    """A flat bar with round ends from p to q (plan points)."""
    length, deg = math.hypot(q[0] - p[0], q[1] - p[1]), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
    shape = box(length, width, h, length / 2, 0, z0) + cyl(width / 2, h, z0) + cyl(width / 2, h, z0, length)
    return turned(shape, deg).translate((p[0], p[1], 0))


def vane_angle(r):
    """Plan angle (deg) of a vane's centre line at radius r: VANE_LAG_DEG off the radius everywhere (negative leads)."""
    return -math.degrees(math.tan(math.radians(VANE_LAG_DEG)) * math.log(r / VANE_R0))


def surface_z(r, top):
    """Height of the spreader's upper surface at radius r: the cone's slope, then the flat disc."""
    return top + max(0.0, CONE_R - r) * math.tan(math.radians(CONE_DEG))


def vane(top, steps=28):
    """One curved vane: it stands VANE_H tall on the cone, follows its slope down, and runs out to the rim."""
    radii = [VANE_R0 + (VANE_R1 - VANE_R0) * k / steps for k in range(steps + 1)]
    half = lambda r: math.degrees(VANE_T / 2 / (r * math.cos(math.radians(VANE_LAG_DEG))))  # noqa: E731
    front = [pol(r, vane_angle(r) + half(r)) for r in radii]
    back = [pol(r, vane_angle(r) - half(r)) for r in reversed(radii)]
    with bd.BuildSketch() as sk:
        with bd.BuildLine():  # each flank is one smooth curve through its points, so a vane has two faces, not 56 facets
            bd.Spline(*front)
            bd.Line(front[-1], back[0])
            bd.Spline(*back)
            bd.Line(back[-1], front[0])
        bd.make_face()
    prism = bd.extrude(sk.sketch, 80).translate((0, 0, DISC_Z))
    low, high = surface_z(VANE_R0, top), surface_z(CONE_R, top)
    side = [(VANE_R0, low - 1), (CONE_R, high - 1), (VANE_R1, high - 1), (VANE_R1, high + VANE_H), (CONE_R, high + VANE_H)]
    with bd.BuildSketch(bd.Plane.XZ) as band:  # the vane's side view: 1 mm into the surface, VANE_H above it
        with bd.BuildLine():
            bd.Polyline(*side, (VANE_R0, low + VANE_H), close=True)
        bd.make_face()
    return prism & bd.revolve(band.sketch, bd.Axis.Z, 360)


def xcyl(r, length, x0, y, z):
    """A cylinder lying along +X from x0."""
    return bd.Cylinder(r, length, rotation=(0, 90, 0)).translate((x0 + length / 2, y, z))


def xz_prism(points, y0, y1):
    """A side-view outline (x, z) made solid from y0 to y1."""
    with bd.BuildSketch() as sk:
        with bd.BuildLine():
            bd.Polyline(*points, close=True)
        bd.make_face()
    return bd.extrude(sk.sketch, y1 - y0).rotate(bd.Axis.X, 90).translate((0, y1, 0))


def bay_pt(x, y, z):
    """A point given along the electronics bay (x out from the rod, y across) in the feeder's own axes."""
    a = math.radians(BAY_DEG)
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z)


def cable(points, d, label):
    """A cable as straight runs with round corners."""
    shape = None
    for p, q in zip(points, points[1:], strict=False):
        v = bd.Vector(*q) - bd.Vector(*p)
        run = bd.Solid.make_cylinder(d / 2, v.length, bd.Plane(origin=p, z_dir=v.normalized()))
        shape = run if shape is None else shape + run
    for p in points:
        shape += bd.Solid.make_sphere(d / 2).translate(p)
    return part(shape, label, "Cables")


def cable_routes():
    """Every cable as {label: (points, diameter)}, routed through the holes and channels made for it."""
    pz = MET_Z + MET_H - PLATE_T  # the top plate's underside; the bays' floors are 4 above it
    b_in, rim = HOP_R + 0.6, MET_Z + MET_H - PLATE_T + 4 + BAY_INSIDE_H
    face = b_in + BAY_DEPTH - 8.5  # the board's component side
    cd = pitch_r(RIM_T) + pitch_r(PINION_T) + CENTRE_EXTRA
    ch, mz = pz + 5.5, MET_Z  # the channel's centre line; the metering housing's floor
    port_z, switch_z = rim - PORT_DROP, rim - SWITCH_DROP
    sw_back = b_in + BAY_DEPTH - 2.5 + SWITCH_BUMP - SWITCH[0]  # the back of the switch, where its screw terminals are
    b = bay_pt
    # board -> wheel motor: along the channel, straight through the rod's cross hole, into the motor bay
    motor = [
        b(face - 2.5, 6, pz + 12),
        b(face - 8, 4, pz + 7),
        b(b_in + 6, 1.9, pz + 6),
        b(b_in - 3, 1.9, ch),
        b(-(cd - 26), 1.9, ch),
        b(-(cd - 20.25), 1.9, pz + 7),
        b(-(cd - 20.25), 1.9, pz + 25),  # up beside the gearbox, to the motor's leads under its mounting plate
    ]
    # board -> base: the disc motor's two leads and its Hall switch's three, as one cable along the channel, down the
    # rod's bore and out through the base's cable hole. It splits there.
    disc = [
        b(face - 2.5, -6, pz + 12),
        b(face - 8, -4, pz + 7),
        b(b_in + 6, -1.9, pz + 6.4),
        b(b_in - 3, -1.9, ch),
        b(0.5, -1.9, ch),
        b(0, -1.9, pz + 2),
        b(0, -1.9, 19),
        (3.0, -1.0, 16.0),
        (24.0, 0.0, 15.0),
        (27.0, 0.0, 13.0),
    ]
    # the two branches start a few mm from the trunk's end: the split is a joint under heat-shrink, not drawn
    disc_motor = [(29.5, -2.0, 10.5), (33.0, -3.0, 6.5), (50.0, -3.0, 5.5), (56.0, -3.0, 5.5)]  # under the motor, to its tabs
    # the Hall switch stands on a pedestal on the motor plate; its lead drops through a hole in the plate
    tach = [
        (28.5, 3.2, 14.5),
        (29.0, 5.0, 20.0),
        (31.5, 5.0, 50.0),
        (31.5, 5.0, BASE_FACE_Z + 4.5),
        (32.3, 3.0, GEAR_Z - TACH_GAP - 1.3),
        (32.3, 0.0, GEAR_Z - TACH_GAP - 1.3),
    ]
    # board -> load cell and board -> servo: down the chase on the housing wall
    cell = [b(face - 3, -38, pz + 12), (122.0, 0.0, pz + 9), (122.0, 0.0, mz + 25), (113.9, 0.0, mz + 25)]
    servo = [b(face - 3, -30, pz + 12), (119.0, 0.0, pz + 9), (119.0, 0.0, mz + 37), (110.5, 0.0, mz + 37)]
    servo += [(*pol(110.5, a), mz + 37) for a in (10, 20, 30, 40, 50, 60, 70, 80)]  # round the wall, clear of the tray
    servo += [(9.0, 100.0, mz + 37), (8.6, 86.0, mz + 37)]  # its last run is the slack lead to the tray's servo
    # inside the electronics bay: battery -> fuse; from the fuse's far end one lead to the charging port and one to the
    # switch; switch -> board. The port's lead joins the switch's at a splice by the fuse, not drawn.
    battery = [b(b_in + 14, 35.0, pz + 108), b(b_in + 10, 37, pz + 98.5), b(b_in + 8.5, 47, pz + 98.5)]
    port = [b(b_in + 19, PORT_Y, port_z + 6.9), b(b_in + 19, PORT_Y, pz + 137), b(b_in + 13.5, 49.5, pz + 137.2)]
    to_switch = [
        b(b_in + 8.5, 47, pz + 135.4),
        b(b_in + 9, 44, pz + 137),
        b(b_in + 9, -40, pz + 137),
        b(sw_back - 1.6, SWITCH_Y, pz + 131),
        b(sw_back - 1.6, SWITCH_Y, switch_z + 6),
    ]
    to_board = [
        b(sw_back - 1.6, SWITCH_Y, switch_z - 6),
        b(sw_back - 1.6, SWITCH_Y - 1, pz + 93),
        b(b_in + 20, SWITCH_Y - 2, pz + 88),
        b(face - 4, SWITCH_Y, pz + 84),
    ]
    # board -> Hall switch: along a side groove of the channel to the switch's pocket in the top plate
    hall = [
        b(face - 2.5, 14, pz + 12),
        b(face - 8, 12, pz + 7),
        b(b_in + 6, HALL_AT[1], pz + 6),
        b(b_in - 3, HALL_AT[1], ch),
        b(HALL_AT[0], HALL_AT[1], ch),
        b(HALL_AT[0], HALL_AT[1], pz + 4.2),
    ]
    return {
        "cable_wheel_motor": (motor, 3.0),
        "cable_base": (disc, 3.8),
        "cable_disc_motor": (disc_motor, 2.6),
        "cable_disc_tach": (tach, 2.0),
        "cable_load_cell": (cell, 2.5),
        "cable_servo": (servo, 2.5),
        "cable_battery_to_fuse": (battery, 2.5),
        "cable_port_to_fuse": (port, 2.5),
        "cable_fuse_to_switch": (to_switch, 2.5),
        "cable_switch_to_board": (to_board, 2.5),
        "cable_hall": (hall, 2.0),
    }


def cable_parts():
    return [cable(points, d, label) for label, (points, d) in cable_routes().items()]


def part(shape, label, group):
    shape.label, shape.color = label, GROUPS[group]
    shape.group = group
    return shape


def pitch_r(teeth):
    return GEAR_M * teeth / 2


def gear_points(z):
    """2D outline of an involute spur gear, CCW, a tooth centred on +X."""
    r = pitch_r(z)
    rb = r * math.cos(math.radians(PRESSURE_DEG))
    ra, rf = r + GEAR_M, r - 1.25 * GEAR_M
    half = (math.pi * GEAR_M / 2 - BACKLASH) / (2 * r)  # half tooth angle at the pitch circle
    phi0 = half + math.tan(math.radians(PRESSURE_DEG)) - math.radians(PRESSURE_DEG)  # flank angle at the base circle
    t_max = math.sqrt((ra / rb) ** 2 - 1)
    t_min = math.sqrt((rf / rb) ** 2 - 1) if rf > rb else 0.0  # big gears: the root is outside the base circle
    flank = [(rf, phi0)] if rf < rb else []  # (radius, angle from the tooth's centre)
    for i in range(7):
        t = t_min + (t_max - t_min) * i / 6
        flank.append((rb * math.sqrt(1 + t * t), phi0 - (t - math.atan(t))))
    pts = []
    for k in range(z):
        c = 2 * math.pi * k / z
        pts += [(rho * math.cos(c - a), rho * math.sin(c - a)) for rho, a in flank]
        pts += [(rho * math.cos(c + a), rho * math.sin(c + a)) for rho, a in reversed(flank)]
        a0, a1 = c + flank[0][1], c + 2 * math.pi / z - flank[0][1]
        pts += [(rf * math.cos(a0 + (a1 - a0) * j / 3), rf * math.sin(a0 + (a1 - a0) * j / 3)) for j in (1, 2)]
    return pts


def gear(teeth, bore_r, z0, face=GEAR_FACE):
    with bd.BuildSketch() as sk:
        with bd.BuildLine():
            bd.Polyline(*gear_points(teeth), close=True)
        bd.make_face()
    return bd.extrude(sk.sketch, face).translate((0, 0, z0)) - cyl(bore_r, face, z0)


class Kit:
    """Every screw and pin, with the hole each one needs. The holes are cut from all other parts at the end."""

    def __init__(self):
        self.items, self.cutters = [], []

    def _add(self, solid, cutter, label, weighed):
        solid = part(solid, label, "Screws and pins")
        solid.weighed = weighed
        self.items.append(solid)
        self.cutters.append(cutter)

    def screw(self, size, length, at, label, aim="down", weighed=False):
        """Socket cap screw. at = the seat under its head; aim = "down", "up", or the plan angle its shank points along."""
        head_r, head_h = SCREW[size]
        solid = cyl(head_r, head_h) + cyl(size / 2, length, -length)
        cutter = cyl(size / 2 + 0.1, length + 0.3, -length - 0.3)
        if aim == "up":
            solid, cutter = (s.rotate(bd.Axis.X, 180) for s in (solid, cutter))
        elif aim != "down":
            solid, cutter = (s.rotate(bd.Axis.Y, -90).rotate(bd.Axis.Z, aim) for s in (solid, cutter))
        self._add(solid.translate(at), cutter.translate(at), label, weighed)

    def pin(self, z, length, label):
        make = lambda r, n: bd.Cylinder(r, n, rotation=(0, 90, 0)).translate((0, PIN_Y, z))  # noqa: E731
        self._add(make(PIN_D / 2, length), make(PIN_D / 2 + 0.08, length + 0.4), label, False)

    def cut(self, parts):
        out = []
        for p in parts:
            box_p, shape = p.bounding_box(), p
            for c in self.cutters:
                b = c.bounding_box()
                if all(
                    lo <= hi
                    for lo, hi in (
                        (b.min.X, box_p.max.X),
                        (box_p.min.X, b.max.X),
                        (b.min.Y, box_p.max.Y),
                        (box_p.min.Y, b.max.Y),
                        (b.min.Z, box_p.max.Z),
                        (box_p.min.Z, b.max.Z),
                    )
                ):
                    shape = shape - c
            out.append(shape if shape is p else part(shape, p.label, p.group))
        return out


def linkage(pin_deg):
    """Plan positions of the shutter pin and the horn tip when the pin is at pin_deg."""
    s, mid = SERVO_AT, pol(1, PIN_MID)
    p = pol(PIN_R, pin_deg)
    d = math.hypot(p[0] - s[0], p[1] - s[1])
    a = (d * d + HORN**2 - LINK**2) / (2 * d)
    q = HORN**2 - a * a
    assert q > 0, f"shutter linkage cannot reach {pin_deg:.1f} deg"
    ux, uy = (p[0] - s[0]) / d, (p[1] - s[1]) / d
    both = [(s[0] + a * ux - k * math.sqrt(q) * uy, s[1] + a * uy + k * math.sqrt(q) * ux) for k in (1, -1)]
    t_mid = (s[0] - HORN * mid[0], s[1] - HORN * mid[1])
    side = lambda t: (t[0] - s[0]) * (p[1] - s[1]) - (t[1] - s[1]) * (p[0] - s[0])  # noqa: E731  same branch as mid stroke
    ref = (t_mid[0] - s[0]) * (pol(PIN_R, PIN_MID)[1] - s[1]) - (t_mid[1] - s[1]) * (pol(PIN_R, PIN_MID)[0] - s[0])
    t = next(c for c in both if side(c) * ref > 0)
    return p, t


def base_cable_hole():
    return box(20, CABLE_W, 12, 12, 0, 10)  # through the rod's wall and the boss, toward the motor


# ---- the modules -------------------------------------------------------------------------------------------------
def rod_parts(kit):
    joint, met_top = MET_Z + MET_H / 2, MET_Z + MET_H  # the two lengths meet inside the metering hub
    lower = tube(ROD_BORE / 2, ROD_OD / 2, joint - 8, 8) - base_cable_hole()
    upper = tube(ROD_BORE / 2, ROD_OD / 2, ROD_TOP - joint, joint)
    upper -= turned(box(40, CABLE_W, 9, 0, 0, met_top - 9), BAY_DEG)  # cross hole into the top plate's channel
    eye = bd.Torus(13, 4.5, rotation=(90, 0, 0)).translate((0, 0, ROD_TOP + 22.5)) + cyl(ROD_OD / 2, 6, ROD_TOP)
    for name, z in (("base", 35), ("hub_lower", MET_Z + 22), ("hub_upper", MET_Z + 64)):
        kit.pin(z, 35.0, f"pin_{name}")
    return [part(lower, "rod_lower", "Rod"), part(upper, "rod_upper", "Rod"), part(eye, "hanging_eye", "Rod")]


def base_parts(kit, plant=None):
    brg_z = 66.0  # lower bearing sits on the boss
    cd = pitch_r(DISC_GEAR_T) + pitch_r(DISC_PINION_T) + CENTRE_EXTRA
    face = BASE_FACE_Z
    box_d, box_l, can_d, can_l = MOTOR_37D
    shaft_d, shaft_tip, boss_d, boss_h, offset = MOTOR_SHAFT
    mx = cd + offset  # the motor's own axis: its shaft sits 7 mm off it, and here that is toward the rod
    assert face + shaft_tip <= BASE_H - 3 - 0.5, "the motor's shaft would reach the cover"
    assert face - box_l - can_l >= 3 + 4, "no room under the motor for its terminals"
    body = cyl(BASE_R, 3) + tube(BASE_R - 3, BASE_R, BASE_H - 6, 3)
    body += tube(ROD_OD / 2 + 0.1, HUB_R, brg_z - 9, 3) + tube(
        ROD_OD / 2 + 0.1, 14.5, 6, brg_z - 6
    )  # boss, neck for the inner race
    body -= base_cable_hole()
    body += at_angles(lambda: cyl(4.5, BASE_H - 6, 3, 78), (45, 135, 225, 315))  # posts for the cover's screws
    body += cyl(4, face - 3, 3, 72, 16) + cyl(4, face - 3, 3, 72, -16)  # posts for the motor plate
    cover = tube(SLEEVE_OUT + 2, BASE_R, 3, BASE_H - 3) + tube(SLEEVE_OUT + 2, SLEEVE_OUT + 4, 3, BASE_H)  # lip under the cone
    for a in (45, 135, 225, 315):
        kit.screw(3, 10, (*pol(78, a), BASE_H), f"screw_cover_{a}")
    motor = cyl(can_d / 2, can_l, face - box_l - can_l, mx) + cyl(box_d / 2, box_l, face - box_l, mx)
    motor += cyl(boss_d / 2, boss_h, face, cd) + cyl(shaft_d / 2, shaft_tip - boss_h, face + boss_h, cd)
    # motor plate: a hole for the boss, and M3 holes every 30 deg on the motor's circle, because the diagram does not
    # say which way its six holes sit to the shaft. The one beside the boss is left out.
    plate = box(53, 44, 3, 50.5, 0, face) - cyl(boss_d / 2 + 0.6, 3, face, cd)
    hole_r = MOTOR_HOLES[0] / 2
    for k in range(12):
        if k not in (3, 6, 9):  # 3 and 9 are the two screws drawn below; 6 would break into the boss's hole
            plate -= cyl(1.7, 3, face, mx + hole_r * math.cos(math.radians(30 * k)), hole_r * math.sin(math.radians(30 * k)))
    for y in (16, -16):
        kit.screw(3, 8, (72, y, face + 3), f"screw_plate_{'a' if y > 0 else 'b'}")
        kit.screw(3, 6, (mx, y * hole_r / 16, face + 3), f"screw_motor_{'a' if y > 0 else 'b'}")
    pinion = turned(gear(DISC_PINION_T, shaft_d / 2 + 0.1, GEAR_Z), 180 / DISC_PINION_T).translate(
        (cd, 0, 0)
    )  # a space faces the gear
    # the disc's speed: a Hall switch on a pedestal on the plate, under the magnets in the disc gear
    hall_z = GEAR_Z - TACH_GAP - 1.5 - (1.0 if plant == "tach" else 0.0)
    plate += box(5, 6, hall_z - (face + 3), DISC_MAG_R, 0, face + 3)
    plate -= cyl(1.6, 3, face, 31.5, 5.0)  # the switch's lead drops through here
    hall = box(4.1, 3.0, 1.5, DISC_MAG_R, 0, hall_z)  # A3144, face up
    return [
        part(body, "base_body", "Base"),
        part(cover, "base_cover", "Base"),
        part(plate, "motor_plate", "Base"),
        part(motor, "disc_motor", "Bought parts"),
        part(pinion, "disc_pinion", "Base"),
        part(hall, "disc_hall", "Bought parts"),
    ], brg_z


def spreader_parts(kit, brg_z):
    top = DISC_Z + DISC_FLOOR
    cone_h = (CONE_R - SLEEVE_OUT) * math.tan(math.radians(CONE_DEG))
    sleeve_top = top + cone_h + 1.5
    upper_brg = sleeve_top - BRG_W - 1.0
    disc = tube(CONE_R - 4, DISC_R, DISC_FLOOR, DISC_Z)
    shell = (
        cone(CONE_R, SLEEVE_OUT, cone_h, top)
        - cone(CONE_R - 3.7, SLEEVE_OUT - 3.7, cone_h, top - 0.01)
        - cyl(SLEEVE_OUT, 80, top)
    )
    sleeve = tube(SLEEVE_IN, SLEEVE_OUT, sleeve_top - 62, 62)
    sleeve -= cyl(BRG_OD / 2 + 0.03, brg_z + BRG_W - 62, 62)  # lower bearing pocket, open from below
    sleeve -= cyl(BRG_OD / 2 + 0.03, sleeve_top - upper_brg, upper_brg)  # upper bearing pocket, open from above
    body = disc + shell + sleeve
    for k in range(4):  # ribs tie the sleeve to the disc under the cone
        body += turned(box(CONE_R - 4 - SLEEVE_OUT + 2, 3, 10, (CONE_R - 4 + SLEEVE_OUT) / 2, 0, DISC_Z), 45 + 90 * k)
    body += at_angles(lambda: vane(top), [20 + 360 / VANES * k for k in range(VANES)])
    # flywheel ring: it lies against the disc's underside, located by six bosses that stand in its holes. A screw with
    # a wide washer goes up into each boss (insert glued in from below; the disc's top stays smooth) and clamps it.
    r_out, r_in, ring_t = FLY_OUT, FLY_IN, FLY_T
    count, bolt_r = FLY_SCREWS, FLY_BOLT_R
    ring_at = [30 + 360 / count * k for k in range(count)]
    boss_h, washer_t = ring_t - 0.2, 0.8
    assert r_in - BASE_R >= 5 and DISC_R - r_out >= 2, "the flywheel ring does not sit between the base and the disc's rim"
    body += at_angles(lambda: cyl(4.0, boss_h, DISC_Z - boss_h, bolt_r), ring_at)
    ring = tube(r_in, r_out, ring_t, DISC_Z - ring_t) - at_angles(lambda: cyl(4.2, ring_t, DISC_Z - ring_t, bolt_r), ring_at)
    washers = at_angles(lambda: tube(1.7, 6.0, washer_t, DISC_Z - ring_t - washer_t).translate((bolt_r, 0, 0)), ring_at)
    for k, a in enumerate(ring_at):
        kit.screw(3, 6, (*pol(bolt_r, a), DISC_Z - ring_t - washer_t), f"screw_ring_{k}", aim="up")
    disc_gear = gear(DISC_GEAR_T, SLEEVE_OUT, GEAR_Z)
    # the disc's speed: magnets in the gear's underside, one drawn over the Hall switch in the base
    root_r = pitch_r(DISC_GEAR_T) - 1.25 * GEAR_M
    assert DISC_MAG_R - MAGNET[0] / 2 - SLEEVE_OUT >= 2.5, "a tach magnet is too near the gear's bore"
    assert root_r - (DISC_MAG_R + MAGNET[0] / 2) >= 2.0, "a tach magnet is too near the gear's teeth"
    mag_at = [360 / DISC_MAGNETS * k for k in range(DISC_MAGNETS)]
    disc_gear -= at_angles(lambda: cyl(MAGNET[0] / 2 + 0.05, MAGNET[1], GEAR_Z, DISC_MAG_R), mag_at)
    disc_magnets = [
        part(turned(cyl(MAGNET[0] / 2, MAGNET[1], GEAR_Z, DISC_MAG_R), a), f"disc_magnet_{k}", "Bought parts")
        for k, a in enumerate(mag_at)
    ]
    bearings = [
        part(tube(BRG_ID / 2, BRG_OD / 2, BRG_W, z), name, "Bought parts")
        for name, z in (("bearing_lower", brg_z), ("bearing_upper", upper_brg))
    ]
    spacer = tube(ROD_OD / 2 + 0.15, 15, upper_brg - (brg_z + BRG_W), brg_z + BRG_W)
    collar = tube(ROD_OD / 2 + 0.15, 15, MET_Z - (upper_brg + BRG_W), upper_brg + BRG_W)
    return [
        part(body, "spreader", "Spreader"),
        part(disc_gear, "disc_gear", "Spreader"),
        part(ring, "flywheel_ring", "Bought parts"),
        part(washers, "flywheel_washers", "Bought parts"),
        *disc_magnets,
        *bearings,
        part(spacer, "rod_spacer", "Rod"),
        part(collar, "rod_collar", "Rod"),
    ], top


def bay(kit, name, radial, across, inner_r, deg, z0, inside_h, lid_at):
    """A sealed bay on the top plate: a tub with a 4 mm floor, a gasket and a screwed lid. Returns tub, cut, lid, gasket."""
    centre, rim = inner_r + radial / 2, z0 + 4 + inside_h
    tub = box(radial, across, 4 + inside_h, centre, 0, z0)
    hollow = box(radial - 5, across - 5, inside_h + 1, centre, 0, z0 + 4)
    lid = box(radial + 1.5, across + 3, 3, centre + 0.75, 0, rim + 1) + (  # no overhang on the hopper's side
        box(radial - 6, across - 6, 3, centre, 0, rim - 2) - box(radial - 10, across - 10, 3, centre, 0, rim - 2)
    )
    gasket = box(radial, across, 1, centre, 0, rim) - box(radial - 5, across - 5, 1, centre, 0, rim)
    for k, (dx, dy) in enumerate(lid_at):
        tub += box(8, 8, 12, centre + dx, dy, rim - 12)  # a boss outside the wall for each lid screw
        lid += box(8, 8, 3, centre + dx, dy, rim + 1)
        gasket += box(8, 8, 1, centre + dx, dy, rim)
        x, y = centre + dx, dy
        r, a = math.hypot(x, y), math.degrees(math.atan2(y, x)) + deg
        kit.screw(3, 12, (*pol(r, a), rim + 4), f"screw_{name}_lid_{k}")
    return turned(tub, deg), turned(hollow, deg), turned(lid, deg), turned(gasket, deg)


def metering_parts(kit):
    z, top_z = MET_Z, MET_Z + MET_H
    plate_z = top_z - PLATE_T
    cd = pitch_r(RIM_T) + pitch_r(PINION_T) + CENTRE_EXTRA
    bay_r = pitch_r(PINION_T) + 4
    inside = cyl(MET_R - 3, MET_H, z)
    place = lambda shape, deg: turned(shape, deg)  # noqa: E731

    # --- housing: floor with four holes and spouts, wall, hub, pinion bay, cable chase, screw ears
    body = tube(HUB_R, MET_R, 5, z) + tube(MET_R - 3, MET_R, plate_z - z, z) + tube(ROD_OD / 2 + 0.1, HUB_R, MET_H, z)
    hole_r = FLOOR_HOLE_D / 2
    body -= at_ports(lambda: cyl(hole_r, 5, z), OUTLETS)
    body += at_ports(lambda: tube(hole_r, hole_r + 2.5, 8, z - 8), OUTLETS)  # spouts
    collar_h = 10 - GAPS["shutter to the collars under it"] - 5  # up from the floor to just under the shutter
    # collars: feed that bounces stays in the hole. They thin to 0.6 mm at the top, so no crumb rests under the shutter
    body += at_ports(lambda: cone(hole_r + 2, hole_r + 0.6, collar_h, z + 5) - cyl(hole_r, collar_h, z + 5), OUTLETS)
    body += tube(MET_R - 6, MET_R - 3, 4, z + 48)  # ledge for the wheel's floor
    cell_x0, cell_x1 = 72 - CELL[0] / 2, 72 + CELL[0] / 2  # the cell lies along +X: free end by the hub, fixed end by the wall
    first, near, far = CELL_HOLES
    boss_x0 = SHUTTER_R + 3.5
    assert cell_x1 - far - 2.7 - boss_x0 >= 1.5, "the boss under the cell does not reach its farthest hole"
    body += box(cell_x1 - boss_x0, CELL[1], 13, (cell_x1 + boss_x0) / 2, 0, z + 5)  # boss under the cell's fixed end
    # the second screw's hole is a slot, because sellers' cells have it 10 or 15 mm from the first
    body -= box(far - near, 5.4, 18, cell_x1 - (far + near) / 2, 0, z) + cyl(2.7, 18, z, cell_x1 - near)
    pinion_room = place(cyl(bay_r, plate_z - (z + 52), z + 52, -cd), MOTOR_DEG - 180)
    body -= pinion_room  # the wall opens into the pinion bay
    body += (
        (place(cyl(bay_r + 3, plate_z - (z + 49), z + 49, -cd), MOTOR_DEG - 180) - pinion_room)
        - inside
        - tube(MET_R - 3, MET_R, MET_H, z)
    )
    body += box(11, 12, 65, 120.5, 0, z + 12) - box(8, CABLE_W, 62, 120.5, 0, z + 15) - inside  # chase: load cell and servo
    body -= box(9, CABLE_W, 21, 116.5, 0, z + 19)  # ... and its opening at the cell's fixed end
    # screw ears, each with a web into the wall: a round ear alone only touches the wall along a line
    body += at_angles(lambda: cyl(5, 12, plate_z - 12, MET_R + 5) + box(6, 10, 12, MET_R + 2, 0, plate_z - 12), E_BODY) - inside
    body -= turned(box(60, CABLE_W, 5, 0, 0, top_z - 5), BAY_DEG)  # the cable channel crosses the hub
    body -= at_angles(lambda: box(2.6, 6.4, plate_z - (z + 52), MET_R - 2.1, 0, z + 52), TABS)

    wheel_floor = tube(HUB_R + 0.3, MET_R - 3.3, 4, z + 52) - at_angles(lambda: slot(4, z + 52), OUTLETS)
    wheel_floor += at_angles(lambda: slot(2, z + 50, grow=2.5, deg=6) - slot(2, z + 50), OUTLETS)  # drip collars into the funnels
    wheel_floor += at_angles(lambda: box(2, 6, 4, MET_R - 2.5, 0, z + 52), TABS)

    ride = GAPS["wheel to its floor"]
    wz = z + 56 + ride
    gear_z = wz + (WHEEL_H - GEAR_FACE) / 2
    wheel = tube(HUB_R + 0.4, WHEEL_R, WHEEL_H, wz) + turned(gear(RIM_T, WHEEL_R - 1, gear_z), MOTOR_DEG - 180)
    wheel -= at_angles(lambda: slot(WHEEL_H, wz), range(0, 360, 45))
    # Lightening, none of it open to the feed. Inside the pockets' radius: eight blind recesses from the top, where
    # no rim passes. In each land: one blind recess from below, under a WHEEL_SKIN[1] top that keeps the face the
    # rims run over, and the magnets' seats, whole.
    low, top_skin = WHEEL_SKIN
    spokes = at_angles(lambda: box(LIGHT_IN[1] - LIGHT_IN[0] + 4, 6, WHEEL_H, sum(LIGHT_IN) / 2, 0, wz), range(0, 360, 45))
    inner_recess = tube(*LIGHT_IN, WHEEL_H - low, wz + low) - spokes
    wall_deg = math.degrees(LIGHT_WALL / LIGHT_LAND[0])
    land_deg = 45 - SLOT_DEG - 2 * wall_deg
    land_recess = at_angles(
        lambda: tube(*LIGHT_LAND, WHEEL_H - top_skin, wz) & wedge(land_deg, WHEEL_H, wz), [22.5 + 45 * k for k in range(8)]
    )
    pockets = at_angles(lambda: slot(WHEEL_H, wz), range(0, 360, 45))
    assert land_recess.distance(pockets) >= min(LIGHT_WALL, SLOT_R0 - LIGHT_IN[1]) - 1.0, (
        "a recess in a land is too near a pocket"
    )
    assert inner_recess.distance(pockets) >= SLOT_R0 - LIGHT_IN[1] - 0.05, "an inner recess is too near a pocket"
    assert LIGHT_IN[1] <= SLOT_R0 - RIM_W - 2, "an inner recess would pass under a sealing rim"
    assert top_skin >= MAGNET[1] + 1.5, "a land's top is too thin for its magnet"
    wheel = wheel - inner_recess - land_recess
    # position sensing: eight magnets in the wheel's top face, and a Hall switch in the top plate over one of them
    mag_r, mag_z = math.hypot(*HALL_AT), wz + WHEEL_H - MAGNET[1]
    mag_at = [HALL_DEG + 45 * k for k in range(8)]
    wheel -= at_angles(lambda: cyl(MAGNET[0] / 2 + 0.05, MAGNET[1], mag_z, mag_r), mag_at)
    # the wheel rides on two thrust rings, one at the bore and one outside the pockets: they set the gap under its
    # lands and keep crumbs from the bore and from the gear
    lands = wheel & tube(HUB_R + RING_IN + 0.2, SLOT_R1 + 0.6, WHEEL_H, wz)
    wheel += tube(HUB_R + 0.4, HUB_R + RING_IN, ride, wz - ride) + tube(SLOT_R1 + 0.8, WHEEL_R, ride, wz - ride)
    magnets = [
        part(turned(cyl(MAGNET[0] / 2, MAGNET[1], mag_z, mag_r), a), f"magnet_{k}", "Bought parts") for k, a in enumerate(mag_at)
    ]
    pinion = place(gear(PINION_T, 4.1, gear_z).translate((-cd, 0, 0)), MOTOR_DEG - 180)  # its tooth meets a space of the rim

    # --- top plate with both bays, the cable channel and the screw ears
    top = tube(HUB_R + 0.3, MET_R, PLATE_T, plate_z) - at_angles(lambda: slot(PLATE_T, plate_z), INLETS)
    rim_h = (plate_z - (wz + WHEEL_H)) - GAPS[
        "wheel to the top plate"
    ]  # a rim round each inlet slot, down to just over the wheel
    rim_deg = 2 * math.degrees(RIM_W / ((SLOT_R0 + SLOT_R1) / 2))
    top += at_angles(lambda: slot(rim_h, plate_z - rim_h, grow=RIM_W, deg=rim_deg) - slot(rim_h, plate_z - rim_h), INLETS)
    top += at_angles(lambda: cyl(5, PLATE_T, plate_z, MET_R + 5) + box(6, 10, PLATE_T, MET_R + 2, 0, plate_z), E_BODY)
    m_tub, m_cut, m_lid, m_gasket = bay(
        kit, "motor", 50, 50, cd - 25, MOTOR_DEG, plate_z, 84, [(15, 29), (-15, 29), (15, -29), (-15, -29)]
    )
    b_in = HOP_R + 0.6
    b_tub, b_cut, b_lid, b_gasket = bay(
        kit, "board", BAY_DEPTH, 112, b_in, BAY_DEG, plate_z, BAY_INSIDE_H, [(8, 60), (-8, 60), (8, -60), (-8, -60)]
    )
    top = top + m_tub + b_tub - m_cut - b_cut
    face = b_in + BAY_DEPTH - 8.5  # the board's component side, facing the hopper
    for y in (44, -44):  # four bosses the controller board screws to
        for dz in (15, 75):
            top += turned(box(4, 8, 8, b_in + BAY_DEPTH - 4.5, y, plate_z + dz), BAY_DEG)
            r, a = math.hypot(face, y), math.degrees(math.atan2(y, face)) + BAY_DEG
            kit.screw(3, 6, (*pol(r, a), plate_z + dz + 4), f"screw_board_{'a' if y > 0 else 'b'}{dz}", aim=BAY_DEG)
    top -= turned(box(200, CABLE_W, 5, 0, 0, top_z - 5), BAY_DEG)  # cable channel: rod to both bays, closed by the hopper's floor
    hx, hy = HALL_AT
    top -= turned(
        box(100 - (hx - 4), 3.4, 5, (100 + hx - 4) / 2, hy, top_z - 5), BAY_DEG
    )  # side groove for the Hall switch's lead
    top -= turned(box(4.6, 3.4, 3, hx, hy, plate_z), BAY_DEG)  # ... and the pocket the switch lies in, open to the wheel
    hall = turned(box(4.1, 3.0, 1.5, hx, hy, plate_z) + box(2.6, 0.6, 1.5, hx, hy, plate_z + 1.5), BAY_DEG)  # A3144, face down
    g_d, g_l, g_boss_d, g_boss_h, g_shaft_d, g_shaft_l, g_circle = GEARBOX
    top -= place(cyl(g_shaft_d / 2 + 2, 4, plate_z, -cd), MOTOR_DEG - 180)  # the motor's shaft, and a collar that may sit on it
    top -= place(cyl(g_boss_d / 2 + 0.15, g_boss_h + 0.1, plate_z + 4 - g_boss_h - 0.1, -cd), MOTOR_DEG - 180)  # its boss
    hole = g_circle / 2 / math.sqrt(2)
    # reliefs, open to the gearbox: the heads of its own four screws sit here, between the M3 holes, and may stand proud
    top -= place(
        cyl(3.4, 3, plate_z + 1, -cd + g_circle / 2, 0)
        + cyl(3.4, 3, plate_z + 1, -cd - g_circle / 2, 0)
        + cyl(3.4, 3, plate_z + 1, -cd, g_circle / 2)
        + cyl(3.4, 3, plate_z + 1, -cd, -g_circle / 2),
        MOTOR_DEG - 180,
    )
    top -= cyl(4.2, 4, plate_z, 120.5)  # down into the chase
    for a in E_BODY:
        kit.screw(3, 16, (*pol(MET_R + 5, a), top_z), f"screw_top_{a}")
    motor = (
        cyl(g_d / 2, g_l - GEARBOX_PLATE, plate_z + 4, -cd)
        + cyl(g_boss_d / 2, g_boss_h, plate_z + 4 - g_boss_h, -cd)
        + box(42.3, 42.3, 48 + GEARBOX_PLATE, -cd, 0, plate_z + 4 + g_l - GEARBOX_PLATE)
        + cyl(g_shaft_d / 2, g_shaft_l - g_boss_h, plate_z + 4 - g_shaft_l, -cd)
    )  # geared NEMA 17
    assert plate_z + 4 - g_shaft_l <= gear_z + 0.5, "the gearbox's shaft does not reach through the pinion"
    for k, (dx, dy) in enumerate(((hole, hole), (-hole, hole), (hole, -hole), (-hole, -hole))):
        r, a = math.hypot(-cd + dx, dy), math.degrees(math.atan2(dy, -cd + dx)) + MOTOR_DEG - 180
        kit.screw(3, 8, (*pol(r, a), plate_z), f"screw_wheel_motor_{k}", aim="up")
    # --- inside the electronics bay: board with its modules, battery on a shelf, fuse
    in_bay = lambda shape: turned(shape, BAY_DEG)  # noqa: E731  shapes are drawn with the bay along +X
    board = in_bay(box(2, 100, 80, face + 1, 0, plate_z + 9))
    esp32 = in_bay(box(20, 28, 51, face - 10, 0, plate_z + 30))  # ESP32 DevKit on its sockets: the tallest module
    regulator = in_bay(box(8, 17.8, 17.8, face - 4, 26, plate_z + 58))  # Pololu D24V22F5, 5 V, on the board (U4)
    shelf_z = plate_z + 94  # above the board: a shelf for the battery, with gaps at both ends for its leads
    top += in_bay(box(BAY_DEPTH - 5, 84, 3, b_in + BAY_DEPTH / 2, 0, shelf_z))
    battery = in_bay(box(*BATTERY, b_in + 2.5 + BATTERY[0] / 2 + 1, 0, shelf_z + 3))
    fuse = in_bay(box(12, 10, 34, b_in + 2.5 + 6, 47, shelf_z + 6))  # inline MINI blade-fuse holder, in the battery's lead
    # --- charging port and power switch: in the outer wall near the top, facing sideways, each under a hood (a sloping
    #     roof and two cheeks). Sideways, water cannot pool in them and a drop coming up from below has no straight way in.
    wall_out, rim = b_in + BAY_DEPTH, plate_z + 4 + BAY_INSIDE_H
    port_z, switch_z = rim - PORT_DROP, rim - SWITCH_DROP
    sw_deep, sw_w, sw_l, sw_bush, sw_lever, sw_hole = SWITCH
    jack_hole, jack_d, jack_l, jack_nut = JACK

    def hood(out, y0, y1, low):
        roof = xz_prism([(wall_out, rim - 2), (wall_out + out, rim - 9), (wall_out + out, rim - 11.5), (wall_out, rim - 4.5)], y0, y1)
        cheek = [(wall_out, low), (wall_out + out, low), (wall_out + out, rim - 9), (wall_out, rim - 2)]
        return roof + xz_prism(cheek, y0, y0 + 2.5) + xz_prism(cheek, y1 - 2.5, y1)

    top += in_bay(hood(*HOOD, port_z - 20) + hood(*SWITCH_HOOD, switch_z - sw_l / 2 - 12))
    # the wall steps out round the switch: a pocket its body fits with 0.5 mm to spare each side, so it cannot turn
    face_x = wall_out + SWITCH_BUMP  # the outside of the pocket's front wall, where the switch's nut sits
    top += in_bay(box(SWITCH_BUMP, SWITCH_HOOD[2] - SWITCH_HOOD[1], sw_l + 6, wall_out + SWITCH_BUMP / 2, sum(SWITCH_HOOD[1:]) / 2,
                      switch_z - sw_l / 2 - 3))
    top -= in_bay(box(SWITCH_BUMP, sw_w + 1, sw_l + 1, wall_out - 2.5 + SWITCH_BUMP / 2, SWITCH_Y, switch_z - sw_l / 2 - 0.5))
    top -= in_bay(xcyl(jack_hole / 2, 2.5, wall_out - 2.5, PORT_Y, port_z) + xcyl(sw_hole / 2, 2.5, face_x - 2.5, SWITCH_Y, switch_z))
    jack = in_bay(  # DC barrel jack: body inside, threaded nose through the wall, nut outside
        xcyl(jack_d / 2, jack_l, wall_out - 2.5 - jack_l, PORT_Y, port_z)
        + xcyl(jack_hole / 2 - 0.1, 8.5, wall_out - 2.5, PORT_Y, port_z)
        + xcyl(jack_nut / 2, 2.4, wall_out, PORT_Y, port_z)
    )
    cap = xcyl(5.6, 5, wall_out + 2.4, PORT_Y, port_z) - xcyl(jack_hole / 2, 3.6, wall_out + 2.4, PORT_Y, port_z)  # rubber cap ...
    cap += box(7.4, 2.5, 1, wall_out + 3.7, PORT_Y, port_z - 10.0) + box(
        1.2, 2.5, 4.8, wall_out + 6.8, PORT_Y, port_z - 9.0
    )  # and tether
    cap = in_bay(cap)
    switch = in_bay(  # sealed toggle: body with its screw terminals, bushing through the wall, nut, lever (drawn level)
        box(sw_deep, sw_w, sw_l, face_x - 2.5 - sw_deep / 2, SWITCH_Y, switch_z - sw_l / 2)
        + xcyl(sw_hole / 2 - 0.2, sw_bush, face_x - 2.5, SWITCH_Y, switch_z)
        + xcyl(8.5, 2.4, face_x, SWITCH_Y, switch_z)
        + xcyl(3.0, sw_lever, face_x - 2.5 + sw_bush, SWITCH_Y, switch_z)
    )
    assert face_x - 2.5 + sw_bush + sw_lever <= wall_out + SWITCH_HOOD[0] - 3, "the toggle's lever sticks out past its hood"
    assert face_x - 2.5 - sw_deep >= b_in + 2.5 + 5, "the switch's terminals are too near the bay's inner wall for their leads"
    # --- weighed group: tray of four funnels with its lug, hangers and servo posts; shutter; servo, horn and link.
    #     It may touch only the load cell.
    fz, wall = z + 14, 2.0
    deck_z = fz + TRAY_H - 2
    deck = tube(HUB_R + 2, 108, 2, deck_z) - at_ports(lambda: cyl(FUNNEL_TOP_D / 2, 2, deck_z), OUTLETS)
    servo_y = SERVO_AT[1] + 5.7  # the body's centre; the shaft sits 5.7 off it
    deck -= box(13.4, 24, 2, 0, servo_y, deck_z)
    # walls: 2 mm at the straight part; thicker round the mouth, where the shallow cone would otherwise be thin
    mouth_wall = wall + 0.6
    cone_h = (FUNNEL_TOP_D - PORT_D) / 2 * math.tan(math.radians(FUNNEL_DEG))
    outside = cone(PORT_D / 2 + mouth_wall, FUNNEL_TOP_D / 2 + wall, cone_h, fz) + cyl(
        FUNNEL_TOP_D / 2 + wall, TRAY_H - cone_h, fz + cone_h
    )
    funnels = at_ports(lambda: outside, OUTLETS) - at_ports(lambda: funnel(fz), OUTLETS)
    lip = 1.0 - GAPS["funnel mouths to the shutter"]  # each funnel's mouth reaches down to just over the shutter
    funnels += at_ports(lambda: tube(PORT_D / 2, PORT_D / 2 + mouth_wall, lip, fz - lip), OUTLETS)
    tray = deck + funnels + tube(106, 108, 4, deck_z + 2) + tube(HUB_R + 2, HUB_R + 4, 6, deck_z)
    cell_z = z + 18
    lug_x1 = cell_x0 + far + 5.0  # the lug covers both screws and stops short of the cell's bending section
    assert lug_x1 <= 72 - 13, "the tray's lug would stiffen the cell's bending section"
    tray += box(lug_x1 - cell_x0, CELL[1], deck_z - (cell_z + CELL[2]), (cell_x0 + lug_x1) / 2, 0, cell_z + CELL[2])  # lug
    tray -= box(far - near, 5.4, 40, cell_x0 + (far + near) / 2, 0, cell_z + CELL[2]) + cyl(
        2.7, 40, cell_z + CELL[2], cell_x0 + near
    )  # slot
    tray += at_angles(
        lambda: box(2.5, 8, deck_z - (z + 8), SHUTTER_R + 1.85, 0, z + 8) + box(8.1, 8, 2, SHUTTER_R - 0.95, 0, z + 8), STRAPS
    )  # hangers
    tray += box(6, 5, deck_z - (z + 28.5), 0, servo_y - 16.4, z + 28.5) + box(
        6, 5, deck_z - (z + 28.5), 0, servo_y + 16.4, z + 28.5
    )
    p, t = linkage(PIN_CLOSED)
    shutter = tube(30, SHUTTER_R, 3, z + 10) - at_ports(lambda: cyl(PORT_D / 2 + 1, 3, z + 10), INLETS)  # drawn closed
    shutter += cyl(2, 3.5, z + 13, *p)  # the pin the link pulls
    link = bar(p, t, 6, 1.5, z + 14) - cyl(2.2, 1.5, z + 14, *p) - cyl(1.7, 1.5, z + 14, *t)
    # The printed arm carries the link's pin. It screws to a bought horn that fits the servo, so nobody has to print
    # a spline in resin (20 or 21 teeth by batch): the two screws go through holes of the horn, wherever those are.
    arm = bar(SERVO_AT, t, 6, 1.5, z + 15.7) + cyl(1.5, 1.7, z + 14, *t)
    reach = math.hypot(t[0] - SERVO_AT[0], t[1] - SERVO_AT[1])
    along = lambda d: (SERVO_AT[0] + (t[0] - SERVO_AT[0]) * d / reach, SERVO_AT[1] + (t[1] - SERVO_AT[1]) * d / reach)  # noqa: E731
    horn = (tube(3.0, 3.6, 3.8, z + 17.2).translate((*SERVO_AT, 0)) + bar(SERVO_AT, along(14.0), 5, 1.5, z + 17.2)) - cyl(
        3.0, 5, z + 17.2, *SERVO_AT
    )
    for k, d in enumerate((6.0, 11.0)):
        kit.screw(2, 3, (*along(d), z + 18.7), f"screw_horn_{k}", weighed=True)
    s_w, s_l, s_h = SERVO
    servo = (
        cyl(3, 4.8, z + 17.2, *SERVO_AT) + box(s_w, s_l, s_h - 4.8, 0, servo_y, z + 22) + box(s_w, 32.2, 2.5, 0, servo_y, z + 26)
    )
    for k, dy in enumerate((-13.9, 13.9)):
        kit.screw(2, 8, (0, servo_y + dy, z + 26), f"screw_servo_{k}", aim="up", weighed=True)
    cell = box(*CELL, 72, 0, cell_z)
    # Drawn with M5 screws at the 15 mm spacing; an M4 cell takes M4 screws with washers in the same holes. Fixed
    # end: up from under the housing floor. Free end: down through the tray's deck and lug.
    for k, x in enumerate((cell_x1 - first, cell_x1 - far)):
        kit.screw(5, 25, (x, 0, z), f"screw_cell_fixed_{k}", aim="up")
    for k, x in enumerate((cell_x0 + first, cell_x0 + far)):
        kit.screw(5, 20, (x, 0, deck_z + 2), f"screw_cell_tray_{k}", weighed=True)

    fixed = [
        part(body, "metering_body", "Metering"),
        part(wheel_floor, "wheel_floor", "Metering"),
        part(wheel, "feed_wheel", "Metering"),
        part(pinion, "wheel_pinion", "Metering"),
        part(top, "metering_top", "Metering"),
        part(m_lid, "motor_bay_lid", "Metering"),
        part(b_lid, "board_bay_lid", "Metering"),
        part(m_gasket, "motor_bay_gasket", "Seals"),
        part(b_gasket, "board_bay_gasket", "Seals"),
        part(place(motor, MOTOR_DEG - 180), "wheel_motor", "Bought parts"),
        part(board, "controller_board", "Bought parts"),
        part(battery, "battery_pack", "Bought parts"),
        part(esp32, "esp32_module", "Bought parts"),
        part(regulator, "regulator", "Bought parts"),
        part(fuse, "fuse_holder", "Bought parts"),
        part(jack, "charge_port", "Bought parts"),
        part(switch, "power_switch", "Bought parts"),
        part(cap, "port_cap", "Seals"),
        part(cell, "load_cell", "Bought parts"),
        part(hall, "hall_switch", "Bought parts"),
        *magnets,
    ]
    weighed = [
        part(tray, "weigh_tray", "Metering"),
        part(shutter, "shutter", "Metering"),
        part(link, "shutter_link", "Metering"),
        part(arm, "shutter_arm", "Metering"),
        part(horn, "servo_horn", "Bought parts"),
        part(servo, "shutter_servo", "Bought parts"),
    ]
    return fixed, weighed, dict(funnel_z=fz, wheel_z=wz, deck_z=deck_z, funnels=funnels, lands=lands)


def hopper_parts(kit):
    z, inner = HOP_Z, HOP_R - 2.4
    shell = tube(inner, HOP_R, HOP_H, z) + tube(ROD_OD / 2 + 1, 16, HOP_H, z) + tube(16, inner, 3, z)
    # a roof between each pair of slots: two flat faces that fall RIDGE_SLOPE deg to the slots, so no feed rests there
    half, reach = math.radians(45 - SLOT_DEG / 2 - 2.5), 100.0
    top_h = reach * math.sin(half) * math.tan(math.radians(RIDGE_SLOPE))
    raw = tetra([(0, 0, 0), (reach, -reach * math.tan(half), 0), (reach, reach * math.tan(half), 0), (reach, 0, top_h)])
    roof = (raw.translate((0, 0, z + 3)) & cyl(inner, top_h + 1, z)) - cyl(16, top_h + 1, z)
    ridges = at_angles(lambda: roof, OUTLETS)
    skirt = cone(SLOT_R0, 16, 35, z + 3) - cyl(16, 40, z)  # sheds feed off the centre tube
    shell += ridges + skirt
    # The ridges and the skirt are skins HOP_SKIN thick, not solid: the same faces dropped straight down leave that
    # much resin measured square to the face. The hollow is closed to the feed; two holes through the floor under
    # each ridge let the resin drain, and the top plate covers them.
    drop_ridge = HOP_SKIN / math.cos(math.radians(RIDGE_SLOPE))
    drop_skirt = HOP_SKIN / math.cos(math.atan2(35, SLOT_R0 - 16))
    hollow = at_angles(lambda: raw.translate((0, 0, z + 3 - drop_ridge)), OUTLETS) + cone(SLOT_R0, 16, 35, z + 3 - drop_skirt)
    hollow = hollow & tube(16, inner, top_h + 40, z + 3)  # above the floor, between the centre tube and the wall
    shell -= hollow
    shell -= at_angles(lambda: cyl(DRAIN_D / 2, 3, z, DRAIN_R[0]) + cyl(DRAIN_D / 2, 3, z, DRAIN_R[1]), OUTLETS)
    shell -= at_angles(lambda: slot(3, z), INLETS)
    ears = at_angles(lambda: cyl(5.5, 5, z, HOP_R + 6) + box(7, 11, 5, HOP_R + 2.5, 0, z), E_HOPPER)
    shell += ears - cyl(inner, 5, z)  # screw ears, webbed into the wall
    for a in E_HOPPER:
        kit.screw(3, 10, (*pol(HOP_R + 6, a), z + 5), f"screw_hopper_{a}")
    lid_z = z + HOP_H
    lid = tube(ROD_OD / 2 + 1.5, HOP_R + 1.5, 3, lid_z) - cyl(38, 3, lid_z, 0, -55)
    cap = cyl(41, 2, lid_z + 3, 0, -55) + (cyl(37.6, 3, lid_z, 0, -55) - cyl(35.6, 3, lid_z, 0, -55))
    level = HOP_H - 12  # the refill mark
    feed = tube(16, inner, level - 3, z + 3) - ridges - skirt
    feed += at_angles(
        lambda: slot(PLATE_T + 2.6, z - PLATE_T + 0.4, grow=-0.2, deg=-0.6), INLETS
    )  # the feed standing in the slots
    skin = hollow.distance(feed)
    assert skin >= HOP_SKIN - 0.05, f"the hopper's hollow floor is only {skin:.2f} mm from the feed"
    drains = at_angles(lambda: cyl(DRAIN_D / 2, 4, z, DRAIN_R[0]) + cyl(DRAIN_D / 2, 4, z, DRAIN_R[1]), OUTLETS)
    reached = sum(1 for d in drains.solids() if (d & hollow) is not None and (d & hollow).volume > 1)
    assert reached == 2 * len(OUTLETS), f"only {reached} of the drain holes open into the hollow floor: resin would be trapped"
    return [part(shell, "hopper", "Hopper"), part(lid, "hopper_lid", "Hopper"), part(cap, "fill_cap", "Hopper")], part(
        feed, "hopper_feed", "Feed"
    )


def build(plant=None):
    """plant: None, or a fault to prove a check fails:
    "clash" (disc motor moved in), "touch" (a fin on the tray, 0.4 mm off the wall),
    "gap" (funnel mouths 1 mm above the shutter), "loose" (a crumb of the lid that touches nothing) or "tach" (the
    disc's Hall switch 1 mm too low)."""
    kit = Kit()
    owner = {}  # which module each part belongs to: the one whose function made it, screws and pins included

    def own(module, parts):
        owner.update({p.label: module for p in parts})
        owner.update({s.label: module for s in kit.items if s.label not in owner})

    rod = rod_parts(kit)
    own("rod", rod)
    base, brg_z = base_parts(kit, plant)
    own("base", base)
    spreader, disc_top = spreader_parts(kit, brg_z)
    own("spreader", spreader)
    fixed, weighed, m = metering_parts(kit)
    own("metering", fixed + weighed)
    hopper, hopper_feed = hopper_parts(kit)
    own("hopper", hopper)
    wz = m["wheel_z"]
    pocket_feed = at_angles(lambda: slot(WHEEL_H - 0.4, wz + 0.2, grow=-0.2, deg=-0.6), INLETS)
    one_funnel = funnel(0.0).volume / 1000  # cm3, measured from the solid
    tray_feed = at_ports(lambda: funnel(m["funnel_z"], grow=-0.1, upto=0.8 * TRAY_H), OUTLETS)
    feed = [hopper_feed, part(pocket_feed, "feed_in_pockets", "Feed"), part(tray_feed, "feed_in_tray", "Feed")]

    # ---- checks on the numbers ----
    assert PORT_D >= 6 * PELLET_MAX, "round ports under 6 pellet widths"
    assert slot_inscribed_d() >= 3 * PELLET_MAX, "slots under 3 pellet widths"
    wide = {name: GAPS[name] for name in RESTING if GAPS[name] > 0.7 * PELLET_MIN}
    assert not wide, f"gaps the smallest pellet could enter or wedge in: {wide}"
    assert FLOOR_HOLE_D >= PORT_D + 2 + 4, "falling feed could meet the edge of a floor hole"  # 2 mm wider all round
    assert 2 * SLOT_DEG + 2 * SEAL_DEG <= 45, "a pocket would be open to an inlet and an outlet at once"
    shut_deg = 2 * math.degrees(math.asin((PORT_D / 2 + 1) / PORT_R))  # the shutter's holes, and the funnel mouths, in degrees
    assert 90 - shut_deg >= shut_deg + 2 * SEAL_DEG, "the shutter cannot close the funnels"
    pocket_g = slot(WHEEL_H, 0).volume / 1000 * BULK_DENSITY * FILL  # measured from the slot solid
    step_g = 4 * pocket_g  # one 45 deg index empties four pockets
    funnel_cm3 = one_funnel
    assert FUNNEL_DEG >= 40, "the funnels' walls are shallower than the hopper's floor"
    assert 4 * funnel_cm3 * BULK_DENSITY >= PORTION_G + step_g, "the tray cannot hold one round plus one index"
    hopper_l = hopper_feed.volume / 1e6
    swing, worst = sweep_linkage()
    assert swing <= 120, f"the servo would have to turn {swing:.0f} deg"
    assert worst >= 30, f"the shutter linkage nearly locks: {worst:.0f} deg between link and crank"

    if plant == "clash":
        base = [part(b.translate((-12, 0, 0)), b.label, b.group) if b.label == "disc_motor" else b for b in base]
    if plant == "touch":
        fin = tube(107, MET_R - 3.4, 2, m["deck_z"] + 2)
        weighed = [part(w + fin, w.label, w.group) if w.label == "weigh_tray" else w for w in weighed]

    if plant == "loose":
        hopper = [part(h + box(2, 2, 2, 250, 0, 0), h.label, h.group) if h.label == "hopper_lid" else h for h in hopper]

    w_labels = {w.label for w in weighed} | {s.label for s in kit.items if s.weighed}
    solids = kit.cut(rod + base + spreader + fixed + weighed + hopper) + kit.items + cable_parts()
    # the cable down the rod's bore goes with the rod, the two it splits into with the base, the rest with the bays
    cable_owner = {"cable_base": "rod", "cable_disc_motor": "base", "cable_disc_tach": "base"}
    owner.update({s.label: cable_owner.get(s.label, "metering") for s in solids if s.group == "Cables"})
    assert {s.label for s in solids} == set(owner) and set(owner.values()) == set(MODULES), "a part belongs to no module"
    clashes = []
    for i, a in enumerate(solids):
        for b in solids[i + 1 :]:
            ba, bb = a.bounding_box(), b.bounding_box()
            if any(
                lo > hi
                for lo, hi in (
                    (ba.min.X, bb.max.X),
                    (bb.min.X, ba.max.X),
                    (ba.min.Y, bb.max.Y),
                    (bb.min.Y, ba.max.Y),
                    (ba.min.Z, bb.max.Z),
                    (bb.min.Z, ba.max.Z),
                )
            ):
                continue
            both = a & b  # None when the two share nothing
            v = both.volume if both is not None else 0.0
            if v > 1e-2:
                clashes.append(f"{a.label} x {b.label}: {v:.1f} mm3")
    assert not clashes, "clashes: " + "; ".join(clashes)

    loose = {s.label: len(s.solids()) for s in solids if s.group not in NOT_PRINTED and len(s.solids()) != 1}
    assert not loose, f"printed parts that are not one piece (part: pieces): {loose}"

    free = []  # the weighed group must touch nothing but its load cell
    for w in (s for s in solids if s.label in w_labels):
        for other in solids:
            if other.label in w_labels or other.label in ("load_cell", "cable_servo"):  # the servo's slack lead also bridges
                continue
            bw, bo = w.bounding_box(), other.bounding_box()
            if any(
                lo - hi > 3
                for lo, hi in (
                    (bw.min.X, bo.max.X),
                    (bo.min.X, bw.max.X),
                    (bw.min.Y, bo.max.Y),
                    (bo.min.Y, bw.max.Y),
                    (bw.min.Z, bo.max.Z),
                    (bo.min.Z, bw.max.Z),
                )
            ):
                continue
            gap = w.distance(other)
            if gap < 0.9:
                free.append(f"{w.label} is {gap:.2f} mm from {other.label}")
    assert not free, "weighed parts too close to fixed ones: " + "; ".join(free)

    by_label = {s.label: s for s in solids} | {"funnels": m["funnels"], "lands": m["lands"]}
    assert by_label["feed_wheel"].distance(by_label["wheel_floor"]) < 0.01, "the wheel's thrust rings do not reach its floor"
    if plant == "gap":  # funnel mouths left 1 mm above the shutter, as they were before the lips
        by_label["funnels"] = m["funnels"].translate((0, 0, 0.7))
    measured = {name: by_label[x].distance(by_label[y]) for name, (x, y) in GAP_PAIRS.items()}
    off = {name: f"{g:.2f} mm, not {GAPS[name]}" for name, g in measured.items() if abs(g - GAPS[name]) > 0.05}
    assert not off, f"gaps feed can reach differ from the ones declared: {off}"
    tach = by_label["disc_hall"].distance(by_label["disc_magnet_0"])
    assert abs(tach - TACH_GAP) <= 0.05, f"the disc's Hall switch is {tach:.2f} mm from its magnets, not {TACH_GAP}"

    info = dict(
        pocket_g=pocket_g,
        step_g=step_g,
        tray_g=4 * funnel_cm3 * BULK_DENSITY,
        hopper_l=hopper_l,
        slot_d=slot_inscribed_d(),
        gaps=measured,
        height=ROD_TOP + 40,
        disc_top=disc_top,
        wheel_ratio=RIM_T / PINION_T,
        disc_ratio=DISC_GEAR_T / DISC_PINION_T,
        servo_swing=swing,
        link_worst=worst,
        screws=len(kit.items),
        owner=owner,
    )
    return solids, feed, info


def sweep_linkage(steps=45):
    """The servo's swing over the shutter's 45 deg, and the worst angle between the link and either crank."""
    angles, worst = [], 180.0
    for k in range(steps + 1):
        p, t = linkage(PIN_CLOSED + (PIN_OPEN - PIN_CLOSED) * k / steps)
        angles.append(math.atan2(t[1] - SERVO_AT[1], t[0] - SERVO_AT[0]))
        for a, b in (
            ((p[0] - t[0], p[1] - t[1]), (SERVO_AT[0] - t[0], SERVO_AT[1] - t[1])),
            ((t[0] - p[0], t[1] - p[1]), (-p[0], -p[1])),
        ):
            mu = math.degrees(math.acos((a[0] * b[0] + a[1] * b[1]) / (math.hypot(*a) * math.hypot(*b))))
            worst = min(worst, mu, 180 - mu)
    return abs(math.degrees(angles[-1] - angles[0])), worst


def print_fit(shape):
    """How a part fits the Form 3L: square to the build volume (large discs stand on edge), tilted, or not at all."""
    b = shape.bounding_box()
    dims = sorted([b.max.X - b.min.X, b.max.Y - b.min.Y, b.max.Z - b.min.Z], reverse=True)
    lim = sorted(FORM_3L, reverse=True)
    if all(d <= m for d, m in zip(dims, lim, strict=True)):
        return "fits square" if dims[1] <= 200 else "fits on edge"
    long_, mid, short = dims
    for deg in range(5, 90, 5):  # tilt the two larger sizes against width and height
        t = math.radians(deg)
        if long_ <= 335 and mid * math.cos(t) + short * math.sin(t) <= 200 and mid * math.sin(t) + short * math.cos(t) <= 300:
            return f"tilted {deg} deg"
        if mid <= 200 and long_ * math.cos(t) + short * math.sin(t) <= 335 and long_ * math.sin(t) + short * math.cos(t) <= 300:
            return f"tilted {deg} deg"
    return "does not fit: split it"


def report(solids, info):
    printed = [s for s in solids if s.group not in ("Bought parts", "Screws and pins", "Seals", "Cables")]
    print(
        f"ROD FEEDER: {len(solids)} parts ({len(printed)} printed, {info['screws']} screws and pins), no clashes; "
        "the weighed group clears everything but the load cell and the servo's lead by 0.9 mm or more"
    )
    print(
        f"  height {info['height']:.0f} mm to the top of the hanging eye; hopper {info['hopper_l']:.1f} L = "
        f"{info['hopper_l'] * BULK_DENSITY:.1f} kg to the refill mark"
    )
    print(
        f"  one pocket {info['pocket_g']:.1f} g; one 45 deg index {info['step_g']:.0f} g; the tray holds {info['tray_g']:.0f} g"
    )
    print(
        f"  slots {SLOT_DEG:.0f} deg wide, a {info['slot_d']:.0f} mm circle fits = "
        f"{info['slot_d'] / PELLET_MAX:.1f} widths of a {PELLET_MAX:.0f} mm pellet; "
        f"seal {(45 - 2 * SLOT_DEG) / 2:.1f} deg each side"
    )
    gaps = "; ".join(f"{name} {g:.1f}" for name, g in info["gaps"].items())
    print(f"  gaps feed can reach, mm, measured: {gaps}; the smallest pellet is {PELLET_MIN} mm")
    print(f"  the first three lie beside resting feed and may be {0.7 * PELLET_MIN:.2f} at most; the last is beside falling feed")
    print(f"  wheel gear {info['wheel_ratio']:.2f}:1 after the gearbox; disc gear {info['disc_ratio']:.1f}:1")
    print(
        f"  shutter linkage: horn {HORN:.1f} mm, link {LINK:.1f} mm, servo swings {info['servo_swing']:.0f} deg, "
        f"never closer than {info['link_worst']:.0f} deg to locking"
    )
    for s in printed:
        print(f"  PRINT {s.label}: {print_fit(s)}; {s.volume / 1000:.0f} cm3")


def assembly(solids, feed, label, cut=None, turn=0.0):
    kids = []
    for s in solids + feed:
        shape = turned(s, turn) if turn else s
        if cut is not None:
            shape = shape & cut
        if shape is None or shape.volume < 1e-3:
            continue
        shape.label, shape.color = s.label, s.color
        kids.append(shape)
    asm = bd.Compound(children=kids)
    asm.label = label
    return asm


HALF = lambda: box(700, 350, 800, 0, 175, -50)  # noqa: E731  keeps y >= 0: the half behind the cut


def prove_checks_fail():
    """Plant five faults; each must stop the build."""
    for fault, words in (
        ("clash", "clashes"),
        ("touch", "too close"),
        ("loose", "not one piece"),
        ("gap", "gaps feed can reach"),
        ("tach", "Hall switch"),
    ):
        try:
            build(plant=fault)
        except AssertionError as err:
            assert words in str(err), f"planted {fault} tripped the wrong check: {err}"
            print(f"  planted fault '{fault}' caught: {str(err)[:110]}")
        else:
            raise SystemExit(f"planted fault '{fault}' was NOT caught: the check is blind")


@model
def rod_feeder():
    solids, feed, info = build()
    report(solids, info)
    prove_checks_fail()
    return assembly(solids, feed, "rod_feeder")


@model
def rod_feeder_section_cables():
    """Cut along the cable channel: both bays, the wheel's motor and pinion, the rod's cross hole."""
    solids, feed, _ = build()
    return assembly(solids, feed, "rod_feeder_section_cables", cut=HALF(), turn=-BAY_DEG)


@model
def rod_feeder_section_outlets():
    solids, feed, _ = build()
    return assembly(solids, feed, "rod_feeder_section_outlets", cut=HALF(), turn=-45.0)


if __name__ == "__main__":
    rod_feeder()
    rod_feeder_section_cables()
    rod_feeder_section_outlets()
