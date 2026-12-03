#!/usr/bin/env python3
"""Checks the routed board from the generator's own numbers, with no KiCad needed.

    python3 hardware/pcb/check_board.py

It reads the parts, pads and tracks from gen_kicad.py (and routes.json) and checks that
  1. every net but ground is one connected piece of copper that reaches each of its pads;
  2. copper of different nets keeps the clearance of its net class, on each side, and tracks keep clear of other
     nets' pads, the mounting holes and the board's edge;
  3. each power track is wide enough for its current (IPC-2221, 35 um copper, 10 C rise);
  4. every track runs at a multiple of 45 degrees.

What it does not check: the ground pours (whether every ground pin reaches them, and their thermal spokes). KiCad's
DRC does, after the pours are filled: see README.md. tests/test_board_routes.py runs these checks and plants faults.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_kicad as gen  # noqa: E402

CLEARANCE = {"Power": 0.3, "Default": 0.2}
POWER = {"GND", "VBAT", "BAT_RAW", "BAT_P", "5V", "MOTOR_A", "MOTOR_B", "ST_1A", "ST_1B", "ST_2A", "ST_2B"}
# amps each net must carry, and why
AMPS = {
    "BAT_RAW": 3.0, "BAT_P": 3.0, "VBAT": 3.0,  # the fuse in the battery's lead
    "MOTOR_A": 1.5, "MOTOR_B": 1.5,  # the disc driver's current limit
    "ST_1A": 1.2, "ST_1B": 1.2, "ST_2A": 1.2, "ST_2B": 1.2,  # the most a TMC2208 gives a coil
    "5V": 1.5,  # a stalled servo and the ESP32
    "3V3": 0.3,  # the sensors, from the ESP32's own regulator
}
EDGE, HOLE_R = 0.5, 1.6


def amps(width_mm, rise_c=10.0, copper_um=35.0):
    area_mil2 = (width_mm / 0.0254) * (copper_um / 25.4)
    return 0.048 * rise_c**0.44 * area_mil2**0.725


def clearance(net_a, net_b):
    return max(CLEARANCE["Power" if n in POWER else "Default"] for n in (net_a, net_b))


def point_segment(p, a, b):
    ax, ay, bx, by = *a, *b
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def _crosses(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def segment_segment(a, b, c, d):
    if _crosses(a, b, c, d):
        return 0.0
    return min(point_segment(a, c, d), point_segment(b, c, d), point_segment(c, a, b), point_segment(d, a, b))


def segment_square(a, b, centre, half):
    """Distance from a segment to a square pad (sides along the axes)."""
    cx, cy = centre
    corners = [(cx - half, cy - half), (cx + half, cy - half), (cx + half, cy + half), (cx - half, cy + half)]
    if any(abs(p[0] - cx) <= half and abs(p[1] - cy) <= half for p in (a, b)):
        return 0.0
    return min(segment_segment(a, b, corners[k], corners[(k + 1) % 4]) for k in range(4))


def pad_gap(pad, a, b):
    """Distance from a segment's centre line to a pad's copper. pad = (ref, number, net, (x, y), half size, shape)."""
    _, _, _, at, half, shape = pad
    return segment_square(a, b, at, half) if shape == "rect" else point_segment(at, a, b) - half


def pads():
    """[(ref, number, net or None, (x, y), half size, shape)]"""
    out = []
    for ref, _, kind, pins, _ in gen.PARTS:
        x, y, _ = gen.PLACE[ref]
        for (px, py, _, size, shape), (num, _, net) in zip(gen.FOOTPRINTS[kind]["pads"], pins, strict=True):
            out.append((ref, num, net, (x + px, y + py), size / 2, shape))
    return out


def check(segments=None, vias=None):
    """Returns a list of findings; empty means every check passed."""
    if segments is None:
        segments, vias = gen.tracks()
    found, all_pads = [], pads()
    x0, y0, x1, y1 = gen.BOARD

    # 4. angles
    for net, layer, _, a, b in segments:
        angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 45
        if min(angle, 45 - angle) > 0.5:
            found.append(f"angle: {net} on {layer} from {a} to {b} is not at a multiple of 45 degrees")

    # 3. width for current
    for net, _, width, a, _ in segments:
        if net in AMPS and amps(width) < AMPS[net]:
            found.append(f"width: {net} is {width} mm at {a}, good for {amps(width):.1f} A; it carries {AMPS[net]} A")

    # 2. clearances
    for i, (net, layer, width, a, b) in enumerate(segments):
        for pad in all_pads:
            ref, num, pad_net = pad[:3]
            gap = pad_gap(pad, a, b) - width / 2
            if pad_net != net and gap < clearance(net, pad_net or net) - 1e-6:
                found.append(f"clearance: {net} on {layer} is {gap:.2f} mm from {ref}.{num} ({pad_net or 'no net'})")
        for net2, layer2, width2, c, d in segments[i + 1 :]:
            if layer2 == layer and net2 != net:
                gap = segment_segment(a, b, c, d) - (width + width2) / 2
                if gap < clearance(net, net2) - 1e-6:
                    found.append(f"clearance: {net} and {net2} on {layer} are {gap:.2f} mm apart near {a}")
        for vnet, vx, vy, size, _ in vias:
            gap = point_segment((vx, vy), a, b) - width / 2 - size / 2
            if vnet != net and gap < clearance(net, vnet) - 1e-6:
                found.append(f"clearance: {net} on {layer} is {gap:.2f} mm from a via of {vnet} at ({vx}, {vy})")
        for hx, hy in gen.HOLES:
            if point_segment((hx, hy), a, b) - width / 2 - HOLE_R < EDGE:
                found.append(f"hole: {net} is too near the mounting hole at ({hx}, {hy})")
        for px, py in (a, b):
            if min(px - x0, x1 - px, py - y0, y1 - py) - width / 2 < EDGE:
                found.append(f"edge: {net} is within {EDGE} mm of the board's edge at ({px}, {py})")
    for vnet, vx, vy, size, _ in vias:
        for pad in all_pads:
            ref, num, pad_net = pad[:3]
            gap = pad_gap(pad, (vx, vy), (vx, vy)) - size / 2
            if pad_net != vnet and gap < clearance(vnet, pad_net or vnet) - 1e-6:
                found.append(f"clearance: a via of {vnet} is {gap:.2f} mm from {ref}.{num}")

    # 1. each net is one piece and reaches its pads
    for net in sorted({pad[2] for pad in all_pads if pad[2] and pad[2] != "GND"}):
        groups = pieces(
            [(layer, a, b) for n, layer, _, a, b in segments if n == net],
            [(f"{ref}.{num}", at) for ref, num, n, at, _, _ in all_pads if n == net],
            [(vx, vy) for n, vx, vy, _, _ in vias if n == net],
        )
        if len(groups) > 1:
            found.append(f"open: {net} is in {len(groups)} pieces: " + " | ".join(", ".join(g) for g in groups))
    return found


def pieces(net_segments, net_pads, net_vias):
    """The pads of one net, grouped by the copper that joins them. One group means the net is whole."""
    parent = list(range(len(net_segments) + len(net_pads) + len(net_vias)))

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for k, (layer, a, b) in enumerate(net_segments):
        for m, (layer2, c, d) in enumerate(net_segments[:k]):
            if layer == layer2 and segment_segment(a, b, c, d) <= 0.01:  # an end on the other, or crossing it
                parent[find(k)] = find(m)
        for m, (_, at) in enumerate(net_pads):  # a pad's hole joins both sides
            if point_segment(at, a, b) <= 0.05:
                parent[find(k)] = find(len(net_segments) + m)
        for m, at in enumerate(net_vias):
            if point_segment(at, a, b) <= 0.05:
                parent[find(k)] = find(len(net_segments) + len(net_pads) + m)
    groups = {}
    for m, (name, _) in enumerate(net_pads):
        groups.setdefault(find(len(net_segments) + m), []).append(name)
    return list(groups.values()) if len(net_pads) > 1 else []


def main():
    segments, vias = gen.tracks()
    found = check(segments, vias)
    length = sum(math.dist(a, b) for _, _, _, a, b in segments)
    print(f"{len(segments)} track segments ({length:.0f} mm), {len(vias)} vias")
    print("\n".join(found) if found else "every net but ground is connected; clearances, widths and angles pass")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
