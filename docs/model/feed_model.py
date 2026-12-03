"""AFD feed delivery model, rod layout: from the hopper to where each pellet lands in the tank.

    python3 docs/model/feed_model.py        (or: make model)

Writes docs/model/RESULTS.md and three plots in docs/model/output/.

What it covers, in the order the feed travels:
  1. Feed budget      fish weight and count -> grams per feeding -> rounds of 123 g
  2. Slots and tray   Beverloo flow through a hopper slot (does a pocket fill before the wheel moves on?) and through
                      the four holes under the tray (how long a release takes); how long a round takes
  3. On the disc      a pellet pushed by a vane that keeps a fixed angle b to the radius (a log spiral; b > 0 where
                      the vane trails the radius, b < 0 where it leads, as drawn). Along the vane
                          r'' = w^2 r cos(b) (cos(b) + mu sin(b)) - 2 mu w r' - mu g cos(b)
                      which is the Patterson and Reece spinner equation when b = 0. The vane only pushes: where the
                      equation would have it pull, the pellet slides straight outward on the disc alone
                      (r'' = w^2 r - mu g) until it is fast enough to be back on the vane. On the cone, gravity's
                      pull down the slope is added.
  4. Flight           a thrown pellet with air drag that depends on its size and speed -> where it lands
  5. Coverage         feed drops at four fixed points: how far round the feeder each point's feed is spread, and
                      the disc speed that lands it midway between the feeder and the tank wall
  6. Hanging          how much the feeder may swing while the tray is weighed; how it turns when the disc starts
  7. Sensitivity      which uncertain input moves the landing radius most (= what to measure first)

Geometry comes from cad/layout/rod_feeder.py and timing from the firmware's config.h, so the model follows the
design. Every other input is listed in INPUTS with its source: user, CAD, firmware, datasheet or ASSUMPTION.
Not modelled: pellets bouncing where they land on the disc, pellets hitting each other, air moved by the disc and
its vanes, and floating pellets drifting after they land.
"""

from __future__ import annotations

import ast
import math
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np

G = 9.81
AIR_DENSITY, AIR_VISCOSITY = 1.2, 1.5e-5  # kg/m3, m2/s
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "output"


# ------------------------------------------------------------------ inputs --
def cad_constants(path):
    """Top-level numeric constants of a CAD script, read without importing build123d."""
    ns = {"math": math}
    for node in ast.parse(Path(path).read_text()).body:
        if isinstance(node, ast.Assign):
            try:
                exec(compile(ast.Module([node], []), str(path), "exec"), ns)  # noqa: S102
            except Exception:  # noqa: BLE001, S110
                pass  # anything that needs the CAD kernel
    return {k: v for k, v in ns.items() if k.isupper() and isinstance(v, (int, float))}


def firmware_constants(path):
    out = {}
    for name, value in re.findall(r"#define\s+(\w+)\s+(-?[\d.]+)[fFuUlL]*\b", Path(path).read_text()):
        out[name] = float(value)
    return out


CAD = cad_constants(ROOT / "cad/layout/rod_feeder.py")
FW = firmware_constants(ROOT / "software/firmware/afd_firmware/config.h")
SIZES = (0.0005, 0.0016, 0.0024, 0.003)  # the design range, with the two AquaMax sizes the facility may be using
SIZE_NAMES = {0.0005: "0.5 mm crumble", 0.0016: "1.6 mm (1/16 in)", 0.0024: "2.4 mm (3/32 in)", 0.003: "3 mm"}

# (value, unit, source, note). ASSUMPTION = replace with a measurement; the note says which test.
INPUTS = {
    "tank_diameter": (2.44, "m", "user", "about 8 ft across; the 2,500 gal volume is exact, the size approximate"),
    "target_fraction": (0.5, "", "user", "feed should land about midway between the feeder and the wall, not at the wall"),
    "wall_margin": (0.15, "m", "ASSUMPTION", "no feed nearer the tank wall than this"),
    "fish": (200, "", "user", "per tank: bass, tilapia, catfish or grass carp"),
    "feedings_week": (4, "", "user", "Sun, Mon, Wed, Fri"),
    "bucket_litres": (1.65, "L", "user", "4 in across, 8 in tall"),
    "bulk_density": (CAD["BULK_DENSITY"] * 1000, "kg/m3", "ASSUMPTION", "pour test: weigh one full bucket of the feed"),
    "slide_deg": (25.0, "deg", "ASSUMPTION", "tilt test: angle at which pellets slide on a resin print"),
    "pellet_d": (0.002, "m", "user", "Ramon: the largest pellet used was about 1.5 to 2 mm; the design range is 0.5 to 3"),
    "pellet_density": (1000.0, "kg/m3", "ASSUMPTION", "AquaMax 300 sinks, 400 half floats: weigh and measure 20 pellets"),
    "drag_shape": (1.8, "", "ASSUMPTION", "drag of a rough pellet over that of a smooth ball; set from the disc test"),
    "float_time": (300.0, "s", "ASSUMPTION", "float test: time until pellets sink in a bucket"),
    "disc_radius": (CAD["DISC_R"] / 1000, "m", "CAD", "rod_feeder.py"),
    "vane_end": (CAD["VANE_R1"] / 1000, "m", "CAD", "the vanes stop 2 mm from the rim"),
    "vane_lag_deg": (CAD["VANE_LAG_DEG"], "deg", "CAD", "each vane's angle to the radius; negative = it leads, as drawn"),
    "cone_radius": (CAD["CONE_R"] / 1000, "m", "CAD", "the cone's foot"),
    "cone_deg": (CAD["CONE_DEG"], "deg", "CAD", "the cone's slope"),
    "drop_radius": (CAD["PORT_R"] / 1000, "m", "CAD", "centre of each of the four holes under the tray"),
    "drop_d": (CAD["PORT_D"] / 1000, "m", "CAD", "funnel mouth; feed lands within this circle"),
    "round_grams": (FW["PORTION_GRAMS_NOMINAL"], "g", "firmware", "one round, dosed by weight in the tray"),
    "step_grams": (FW["STEP_GRAMS_NOMINAL"], "g", "firmware", "one 45 degree turn of the wheel: four pockets"),
    "disc_height": (0.30, "m", "ASSUMPTION", "disc above the water; the model recommends a range"),
    "motor_rpm_12v": (1600.0, "RPM", "datasheet", "Pololu 37D 6.25:1, item 4747: its own shaft, no load, 12 V"),
    "motor_stall_nm": (0.294, "N·m", "datasheet", "3.0 kg·cm at 12 V, extrapolated by Pololu"),
    "motor_stall_a": (5.5, "A", "datasheet", "at 12 V"),
    "motor_noload_a": (0.2, "A", "datasheet", "at 12 V"),
    "gear_ratio": (
        CAD["DISC_GEAR_T"] / CAD["DISC_PINION_T"],
        "",
        "CAD",
        "the disc turns this much slower than the motor's shaft",
    ),
    "gear_efficiency": (0.9, "", "ASSUMPTION", "one dry resin spur mesh"),
    "seal_drag": (
        0.05,
        "N·m",
        "ASSUMPTION",
        "two 6805-2RS bearings with contact seals; 0.01 to 0.15 tried. Measure with a string and weights",
    ),
    "vane_drag_cd": (1.5, "", "ASSUMPTION", "air drag coefficient of a vane"),
    "battery_low": (FW["BATTERY_LOW_VOLTS"], "V", "firmware", "dispensing locks out below this"),
    "battery_full": (8.4, "V", "datasheet", "two lithium-ion cells"),
    "current_limit": (1.47, "A", "datasheet", "DRV8874 carrier, R3 = 10 k, SLEEP at 3.3 V: 1.65 V over 1.13 V per A"),
    "disc_mass": (0.28, "kg", "CAD", "spreader and its gear, 236 cm3 of resin at 1.2 g/cm3; weigh the print"),
    "ring_mass": (
        math.pi * (CAD["FLY_OUT"] ** 2 - CAD["FLY_IN"] ** 2) * CAD["FLY_T"] * CAD["FLY_DENSITY"] / 1e6,
        "kg",
        "CAD",
        "flywheel ring under the disc: 4 mm stainless plate, 236 mm across, 200 mm bore; weigh it",
    ),
    "feeder_mass_empty": (5.3, "kg", "CAD", "3.0 L of printed parts at 1.2 g/cm3, about 1.2 kg bought, the ring; weigh it"),
    "feeder_gyration": (0.08, "m", "ASSUMPTION", "radius of gyration of the feeder about the rod; most mass is near 0.09 m"),
    "tray_tare_g": (190.0, "g", "CAD", "tray, shutter, servo and link: what the load cell carries empty"),
    "line_length": (1.0, "m", "ASSUMPTION", "site number; results are given for 0.5 to 2 m"),
    "weigh_error_g": (2.0, "g", "ASSUMPTION", "acceptable error on one 123 g round"),
    "beverloo_c": (0.58, "", "ASSUMPTION", "Beverloo constant, typical for free-flowing grains"),
    "beverloo_k": (1.4, "", "ASSUMPTION", "empty-annulus factor; up to 2 for cylinders"),
}
P = SimpleNamespace(**{k: v[0] for k, v in INPUTS.items()})
P.tank_radius = P.tank_diameter / 2
P.mu = math.tan(math.radians(P.slide_deg))
P.r_limit = P.tank_radius - P.wall_margin
P.r_target = P.tank_radius * P.target_fraction
P.rpm_min = 0.0  # the speed loop can hold any speed below the top one
DROP_ANGLES = (45.0, 135.0, 225.0, 315.0)  # the four holes (OUTLETS in rod_feeder.py)


# ------------------------------------------------------------ 1. feed budget --
def grams_per_feeding(fish_grams, pct_bw_day, fish=None, feedings_week=None):
    """Feed for one feeding, giving pct_bw_day of body weight per day averaged over the week."""
    fish = P.fish if fish is None else fish
    feedings_week = P.feedings_week if feedings_week is None else feedings_week
    return fish * fish_grams * pct_bw_day / 100 * 7 / feedings_week


def pct_bw_for_rounds(rounds, fish_grams):
    return rounds * P.round_grams * P.feedings_week / 7 / (P.fish * fish_grams) * 100


# ---------------------------------------------------------- 2. slots and tray --
def slot_geometry():
    return CAD["SLOT_R0"] / 1000, CAD["SLOT_R1"] / 1000, math.radians(CAD["SLOT_DEG"])


def slot_flow_kg_s(pellet_d=None):
    """Mass flow through one hopper slot (Beverloo, on its hydraulic diameter, shrunk by k*d on each side)."""
    d = P.pellet_d if pellet_d is None else pellet_d
    r_in, r_out, theta = slot_geometry()
    shrink = P.beverloo_k * d / 2
    ri, ro = r_in + shrink, r_out - shrink
    th = theta - 2 * shrink / ((ri + ro) / 2)
    if ro <= ri or th <= 0:
        return 0.0
    area = 0.5 * (ro**2 - ri**2) * th
    perimeter = 2 * (ro - ri) + (ri + ro) * th
    d_h = 4 * area / perimeter
    return P.beverloo_c * 4 / math.pi * P.bulk_density * math.sqrt(G) * area * math.sqrt(d_h)


def slot_min_width():
    r_in, r_out, theta = slot_geometry()
    return min(r_out - r_in, 2 * r_in * math.sin(theta / 2))


def slot_circle():
    """Diameter of the largest circle that fits in a slot (the CAD's own measure of its width)."""
    r_in, r_out, theta = slot_geometry()
    k = math.sin(theta / 2)
    return min(2 * r_out * k / (1 + k), r_out - r_in)


def hole_flow_kg_s(pellet_d=None):
    """Mass flow through one round hole under the tray (Beverloo)."""
    d = P.pellet_d if pellet_d is None else pellet_d
    return P.beverloo_c * P.bulk_density * math.sqrt(G) * max(P.drop_d - P.beverloo_k * d, 0.0) ** 2.5


def index_seconds():
    return FW["STEPS_PER_REV"] / FW["ROTOR_POCKETS"] * FW["STEP_INTERVAL_US"] * 1e-6


def turns_per_round():
    return math.ceil((P.round_grams - P.step_grams / 2) / P.step_grams)


def round_seconds():
    """One round: turn and weigh until the tray holds it, spin up, release, keep spinning, settle (firmware phases)."""
    filling = turns_per_round() * (index_seconds() + FW["INDEX_SETTLE_MS"] / 1000 + 0.2)
    release = 0.5 + (FW["TRAY_GONE_READS"] * 100 + FW["SHUTTER_CLEAR_MS"]) / 1000  # the shutter closes on weight
    return filling + (FW["MOTOR_RAMP_MS"] + FW["MOTOR_RUN_MS"] + FW["SETTLE_MS"]) / 1000 + release + 1.0


# -------------------------------------------------------------- 3. on the disc --
def dead_zone_radius(rpm, mu=None):
    """Inside this radius a pellet on the flat disc does not slide outward on its own."""
    mu = P.mu if mu is None else mu
    w = rpm * 2 * math.pi / 60
    return mu * G / w**2


def vane_exit(rpm, r0, mu=None, lag_deg=None, r_exit=None, cone=True, v0=None):
    """A pellet picked up by a vane at radius r0: (time on the disc, outward speed, speed along the rim, angle carried).

    The vane trails the radius by lag_deg (negative = it leads). `angle carried` is how far round the feeder the
    pellet has gone, in radians, when it leaves. r0, mu may be arrays. Entries that never start to move come back
    as NaN (a single pellet that never moves returns None).
    """
    mu = P.mu if mu is None else mu
    lag = math.radians(P.vane_lag_deg if lag_deg is None else lag_deg)
    r_exit = P.vane_end if r_exit is None else r_exit
    w = rpm * 2 * math.pi / 60
    scalar = np.ndim(r0) == 0 and np.ndim(mu) == 0
    r0a, mua = np.broadcast_arrays(np.atleast_1d(np.asarray(r0, dtype=float)), np.atleast_1d(np.asarray(mu, dtype=float)))
    r0a, mua = r0a.copy(), mua.copy()
    cb, sb, tb = math.cos(lag), math.sin(lag), math.tan(lag)
    alpha = math.radians(P.cone_deg)

    def accel(r, v):
        on_cone = (r < P.cone_radius) if cone else np.zeros(r.shape, dtype=bool)
        drive = np.where(on_cone, (w * w * r * math.cos(alpha) + G * math.sin(alpha)) * math.cos(alpha), w * w * r)
        floor = np.where(on_cone, np.maximum(G * math.cos(alpha) - w * w * r * math.sin(alpha), 0.0) * math.cos(alpha), G)
        push = 2 * w * v / cb - w * w * r * sb  # what the vane must push with to keep the pellet on its face
        moving = np.sign(v) + (v == 0)  # friction opposes the motion; at rest it opposes the drive
        on_vane = (drive * cb - mua * push * moving - mua * floor * moving) * cb
        free = drive - mua * floor * moving  # the vane would have to pull: the pellet slides straight out, clear of it
        return np.where(push > 0, on_vane, free)

    if v0 is None:  # the vane meets a pellet lying still: what is left of its speed along the vane after the knock
        v0 = w * r0a * np.sign(lag) * np.maximum(math.sin(abs(lag)) - mua * math.cos(abs(lag)), 0.0) * cb
    r, v = r0a.copy(), np.broadcast_to(np.asarray(v0, dtype=float), r0a.shape).copy()
    stuck = (accel(r, np.zeros_like(r)) <= 0) & (v <= 0)
    t = np.zeros_like(r)
    out_t, out_v = np.full(r.shape, np.nan), np.full(r.shape, np.nan)
    live = ~stuck
    dt = 0.01 / w
    for _ in range(int(60 * w / 0.01)):
        if not live.any():
            break
        k1r, k1v = v, accel(r, v)
        k2r, k2v = v + dt / 2 * k1v, accel(r + dt / 2 * k1r, v + dt / 2 * k1v)
        k3r, k3v = v + dt / 2 * k2v, accel(r + dt / 2 * k2r, v + dt / 2 * k2v)
        k4r, k4v = v + dt * k3v, accel(r + dt * k3r, v + dt * k3v)
        nr = r + dt / 6 * (k1r + 2 * k2r + 2 * k3r + k4r)
        nv = v + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        nr = np.maximum(nr, CAD["VANE_R0"] / 1000)  # the sleeve stops a pellet knocked inward
        nv = np.where(nr <= CAD["VANE_R0"] / 1000, np.maximum(nv, 0.0), nv)
        done = live & (nr >= r_exit)
        if done.any():
            frac = np.where(done, (r_exit - r) / np.where(nr > r, nr - r, 1.0), 0.0)
            out_t = np.where(done, t + frac * dt, out_t)
            out_v = np.where(done, v + frac * (nv - v), out_v)
            live = live & ~done
        r, v, t = np.where(live, nr, r), np.where(live, nv, v), np.where(live, t + dt, t)
    vt = w * r_exit - out_v * tb
    carried = w * out_t - tb * np.log(r_exit / r0a)
    if scalar:
        return None if math.isnan(out_t[0]) else (float(out_t[0]), float(out_v[0]), float(vt[0]), float(carried[0]))
    return out_t, out_v, vt, carried


# ------------------------------------------------------------------ 4. flight --
def pellet_mass_area(d=None, density=None):
    d = P.pellet_d if d is None else d
    density = P.pellet_density if density is None else density
    return density * math.pi * (d / 2) ** 2 * d, d * d  # a cylinder as long as it is wide; side-on area


def drag_cd(speed, d, shape=None):
    """Drag coefficient of a pellet: a smooth ball's (Schiller and Naumann) times a shape factor."""
    shape = P.drag_shape if shape is None else shape
    re = np.maximum(speed * d / AIR_VISCOSITY, 1e-6)
    ball = np.where(re < 1000, 24 / re * (1 + 0.15 * re**0.687), 0.44)
    return shape * ball


def flight(vx, vy, height, cd=None, d=None, density=None, shape=None, dt=1e-3):
    """Horizontal travel (dx, dy) of pellets leaving level at (vx, vy), falling `height`, with air drag.

    vx, vy may be arrays. cd=None uses the size- and speed-dependent drag; a number fixes it (0 = no air).
    Uses RK4; the last step is cut where the pellet meets the water.
    """
    d = P.pellet_d if d is None else d
    m, area = pellet_mass_area(d, density)
    s = np.zeros((6,) + np.shape(np.asarray(vx, dtype=float) + np.asarray(vy, dtype=float)))
    s[2] = height
    s[3], s[4] = vx, vy

    def f(q):
        speed = np.sqrt(q[3] ** 2 + q[4] ** 2 + q[5] ** 2)
        k = 0.5 * AIR_DENSITY * (drag_cd(speed, d, shape) if cd is None else cd) * area / m
        return np.array([q[3], q[4], q[5], -k * speed * q[3], -k * speed * q[4], -G - k * speed * q[5]])

    done = np.zeros(s.shape[1:], dtype=bool)
    out = np.zeros((2,) + s.shape[1:])
    for _ in range(int(10 / dt)):
        k1 = f(s)
        k2 = f(s + dt / 2 * k1)
        k3 = f(s + dt / 2 * k2)
        k4 = f(s + dt * k3)
        new = s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        landed = (new[2] <= 0) & ~done
        if np.any(landed):
            frac = np.where(landed, s[2] / np.maximum(s[2] - new[2], 1e-12), 0.0)
            out[0] = np.where(landed, s[0] + frac * (new[0] - s[0]), out[0])
            out[1] = np.where(landed, s[1] + frac * (new[1] - s[1]), out[1])
            done |= landed
        s = new
        if np.all(done):
            break
    return out[0], out[1]


def landing_radius(rpm, height=None, mu=None, r0=None, cd=None, d=None, density=None, lag_deg=None, shape=None):
    """Distance from the feeder's axis at which a pellet lands (None if it never leaves the disc)."""
    height = P.disc_height if height is None else height
    r0 = P.drop_radius if r0 is None else r0
    ex = vane_exit(rpm, r0, mu, lag_deg)
    if ex is None:
        return None
    _, vr, vt, _ = ex
    dx, dy = flight(vr, vt, height, cd, d, density, shape)
    return float(math.hypot(P.vane_end + dx, dy))


def ring(rpm, height=None, n=600, seed=1, d=None, lag_deg=None):
    """Monte Carlo landing points for one round: (x, y, distance from the axis).

    Feed falls at the four holes, anywhere within each funnel's mouth. A pellet lies where it fell until a vane
    reaches it, rides the vane, and flies. Friction and drag vary pellet to pellet.
    """
    height = P.disc_height if height is None else height
    rng = np.random.default_rng(seed)
    hole = np.radians(rng.choice(DROP_ANGLES, n))
    rho, psi = P.drop_d / 2 * np.sqrt(rng.uniform(0, 1, n)), rng.uniform(0, 2 * math.pi, n)
    px, py = P.drop_radius * np.cos(hole) + rho * np.cos(psi), P.drop_radius * np.sin(hole) + rho * np.sin(psi)
    r0, phi0 = np.hypot(px, py), np.arctan2(py, px)
    mus = P.mu * rng.uniform(0.8, 1.2, n)
    shapes = P.drag_shape * rng.uniform(0.7, 1.3, n)
    _, vr, vt, carried = vane_exit(rpm, r0, mus, lag_deg)
    keep = ~np.isnan(vr)
    dx, dy = flight(vr[keep], vt[keep], height, d=d, shape=shapes[keep])
    phi = phi0[keep] + carried[keep]  # where round the feeder the pellet leaves the vane
    x_local, y_local = P.vane_end + dx, dy
    x = x_local * np.cos(phi) - y_local * np.sin(phi)
    y = x_local * np.sin(phi) + y_local * np.cos(phi)
    return x, y, np.hypot(x, y)


def thinnest_direction(x, y, bins=36):
    """Feed in the 10 degree slice that gets least, as a share of an even split (1 = perfectly even, 0 = a gap)."""
    counts, _ = np.histogram(np.degrees(np.arctan2(y, x)) % 360, bins=bins, range=(0, 360))
    return float(counts.min() * bins / counts.sum())


def share_of_circle(x, y, bins=36):
    """Share of the directions round the feeder (in 10 degree slices) that get at least half an even share of feed."""
    counts, _ = np.histogram(np.degrees(np.arctan2(y, x)) % 360, bins=bins, range=(0, 360))
    return float(np.mean(counts >= 0.5 * counts.sum() / bins))


# ---------------------------------------------------------------- 5. coverage --
def rpm_start(r=None, mu=None):
    """Disc speed above which a pellet on the flat disc at radius r starts to slide outward."""
    r = P.cone_radius if r is None else r
    mu = P.mu if mu is None else mu
    return math.sqrt(mu * G / r) * 60 / (2 * math.pi)


def rpm_moves(r=None, lag_deg=None):
    """Lowest disc speed at which a pellet lying at radius r is moved outward once a vane reaches it."""
    r = P.drop_radius if r is None else r
    lo, hi = 5.0, 600.0
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if vane_exit(mid, r, lag_deg=lag_deg) is not None else (mid, hi)
    return hi


def rpm_for_radius(target=None, height=None, d=None, lag_deg=None, top=600.0):
    """Disc speed that lands the typical pellet at `target` metres (None if out of reach below `top` RPM)."""
    target = P.r_target if target is None else target
    land = lambda rpm: landing_radius(rpm, height, d=d, lag_deg=lag_deg)  # noqa: E731
    lo = rpm_moves(lag_deg=lag_deg) * 1.02  # just above where pellets start to move
    r_lo, r_hi = land(lo), land(top)
    if r_lo is None or r_hi is None or r_hi < target:
        return None
    if r_lo >= target:
        return lo
    hi = top
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if land(mid) < target else (lo, mid)
    return (lo + hi) / 2


# ----------------------------------------------------------------- 6. hanging --
def sway_error_fraction(theta_deg):
    """Largest error of a load cell on a swinging feeder: tension/weight runs from cos(theta) to 1 + theta^2."""
    th = math.radians(theta_deg)
    return th * th


def max_sway_deg(load_grams, error_grams):
    return math.degrees(math.sqrt(error_grams / load_grams))


def swing_period(line=None, com_below=0.35):
    line = P.line_length if line is None else line
    return 2 * math.pi * math.sqrt((line + com_below) / G)


def disc_inertia():
    return disc_only_inertia() + (P.round_grams / 1000) * P.drop_radius**2


def counter_turn_rpm(rpm, feed_kg=0.0):
    """Speed at which a feeder hung from one line, free to turn, spins the other way once the disc is at speed."""
    feeder = (P.feeder_mass_empty - P.disc_mass - P.ring_mass + feed_kg) * P.feeder_gyration**2
    return rpm * disc_inertia() / feeder


def spinup_torque(rpm):
    return disc_inertia() * rpm * 2 * math.pi / 60 / (FW["MOTOR_RAMP_MS"] / 1000)


# -------------------------------------------------------------- 6b. disc drive --
RPM = 2 * math.pi / 60


WIDE_MOUTH = 0.044  # m: the funnel mouths the design started with, before they were narrowed to slow the release
LINER_MOUTH = CAD["LINER_D"] / 1000  # m: the mouths with the optional liners dropped in
DRAGS = {"low": 0.01, "mid": 0.05, "high": 0.10}  # bearing seal drag, N m: the range tried. SKF's formula for two
# 61805-2RS1 gives about 0.09 to 0.10; measurements of similar sealed bearings at low speed run from 0.003 to 0.05
STIFF_DRAG = 0.15  # N m: stiffer than the range, to show what the firmware does then
EVEN_N = 60000  # pellets for the evenness figures: with 3,000 the thinnest direction scattered by 8 points either way


def motor():
    """Winding resistance (ohm), back-EMF constant (V s/rad) and torque constant (N m/A) at the motor's own shaft.
    The torque constant is smaller than the back-EMF constant by the gearbox's loss."""
    ohm = 12.0 / P.motor_stall_a
    ke = (12.0 - P.motor_noload_a * ohm) / (P.motor_rpm_12v * RPM)
    kt = P.motor_stall_nm / (P.motor_stall_a - P.motor_noload_a)
    return ohm, ke, kt


def vane_air_torque(rpm):
    r0, r1 = CAD["VANE_R0"] / 1000, P.vane_end
    return CAD["VANES"] * 0.5 * 1.2 * P.vane_drag_cd * CAD["VANE_H"] / 1000 * (rpm * RPM) ** 2 * (r1**4 - r0**4) / 4


def drive_volts(rpm, load):
    """Mean motor volts, and amps, that hold a disc speed against a load torque at the disc."""
    ohm, ke, kt = motor()
    amps = P.motor_noload_a + load / (P.gear_ratio * P.gear_efficiency * kt)
    return ke * rpm * P.gear_ratio * RPM + ohm * amps, amps


def drive_torque(rpm, volts, limit=None):
    """Torque at the disc, and amps, at a disc speed and mean motor volts; the driver may cap the amps."""
    ohm, ke, kt = motor()
    amps = (volts - ke * rpm * P.gear_ratio * RPM) / ohm
    if limit is not None:
        amps = max(-limit, min(limit, amps))
    return kt * (amps - P.motor_noload_a) * P.gear_ratio * P.gear_efficiency, amps


def disc_top_rpm(volts, drag=None):
    """Fastest the disc turns at these motor volts, with no feed on it."""
    drag = P.seal_drag if drag is None else drag
    lo, hi = 0.0, 1200.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if drive_torque(mid, volts)[0] > drag + vane_air_torque(mid) else (lo, mid)
    return lo


def printed_disc_inertia():
    return 0.5 * P.disc_mass * P.disc_radius**2


def ring_inertia():
    return 0.5 * P.ring_mass * (CAD["FLY_OUT"] ** 2 + CAD["FLY_IN"] ** 2) / 1e6


def disc_only_inertia():
    """The printed spreader and the flywheel ring bolted under it."""
    return printed_disc_inertia() + ring_inertia()


def round_momentum_share(rpm):
    """Angular momentum one round carries off, as a share of what the disc holds at that speed."""
    _, _, vt, _ = vane_exit(rpm, P.drop_radius)
    return P.round_grams / 1000 * float(vt) * P.vane_end / (disc_only_inertia() * rpm * RPM)


P.rpm_max = disc_top_rpm(P.battery_low)  # what the motor can hold on a low battery, through the gears


# -------------------------------------------------------------- 7. sensitivity --
def sensitivity(rpm=None):
    rpm = rpm_for_radius() if rpm is None else rpm
    base = landing_radius(rpm)
    half = P.drop_d / 2
    rows = []
    for label, kw_lo, kw_hi in [
        ("Sliding friction (tilt test), ±20 %", {"mu": P.mu * 0.8}, {"mu": P.mu * 1.2}),
        ("Disc height above the water, ±20 %", {"height": P.disc_height * 0.8}, {"height": P.disc_height * 1.2}),
        ("Disc speed, ±10 %", {"rpm": rpm * 0.9}, {"rpm": rpm * 1.1}),
        ("Vanes leading 25° or trailing 25° at the same speed", {"lag_deg": -25.0}, {"lag_deg": 25.0}),
        ("Air drag of the pellet's shape, ±50 %", {"shape": P.drag_shape * 0.5}, {"shape": P.drag_shape * 1.5}),
        ("Pellet density, ±20 %", {"density": P.pellet_density * 0.8}, {"density": P.pellet_density * 1.2}),
        ("Pellet size, 1.6 mm to 3 mm", {"d": 0.0016}, {"d": 0.003}),
        ("Pellet size, 0.5 mm crumble to 3 mm", {"d": 0.0005}, {"d": 0.003}),
        ("Where in the hole the pellet falls, inner to outer edge", {"r0": P.drop_radius - half}, {"r0": P.drop_radius + half}),
    ]:
        lo = landing_radius(**{"rpm": rpm, **kw_lo})
        hi = landing_radius(**{"rpm": rpm, **kw_hi})
        rows.append((label, lo, hi, abs(hi - lo)))
    return base, sorted(rows, key=lambda r: -r[3])


# -------------------------------------------------------------------- report --
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # validated with the dataviz palette checker


def style(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)


def plots(r):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    OUT.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 11,
            "font.family": "DejaVu Sans",
            "axes.titlecolor": INK,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
        }
    )
    rpms = np.arange(90, 361, 10)

    def limits(ax):
        ax.axhline(P.tank_radius, color=INK, linewidth=1)
        ax.annotate("tank wall", (92, P.tank_radius), xytext=(0, 4), textcoords="offset points", color=INK, fontsize=10)
        ax.axhline(P.r_target, color=MUTED, linewidth=1)
        note = "target: midway to the wall"
        ax.annotate(note, (92, P.r_target), xytext=(0, 4), textcoords="offset points", color=MUTED, fontsize=10)
        ax.axvspan(P.rpm_min, P.rpm_max, color="#000000", alpha=0.03)
        ax.set_xlim(90, 400)
        ax.set_ylim(0, 1.7)

    # 1. landing distance against disc speed: by disc height, and by pellet size
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(14, 5.2))
    for colour, h in zip(SERIES, (0.2, 0.3, 0.4, 0.5), strict=True):
        radii = [landing_radius(q, h) for q in rpms]
        ax.plot(rpms, radii, color=colour, linewidth=2, solid_capstyle="round", label=f"disc {h * 100:.0f} cm above the water")
        ax.annotate(f"{h * 100:.0f} cm", (rpms[-1], radii[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK)
    limits(ax)
    style(ax, "Disc speed (RPM); shaded = the motor's range in the BOM", "Landing distance from the centre (m)")
    ax.set_title(f"By disc height ({P.pellet_d * 1000:.0f} mm pellet)")
    ax.legend(frameon=False, loc="lower right", labelcolor=INK)
    nudge = {0.0005: 0, 0.0016: -7, 0.0024: 1, 0.003: 10}  # keep the end labels of the three close lines apart
    for colour, d in zip(SERIES, SIZES, strict=True):
        radii = [landing_radius(q, d=d) for q in rpms]
        bx.plot(rpms, radii, color=colour, linewidth=2, solid_capstyle="round", label=SIZE_NAMES[d])
        at, off = (rpms[-1], radii[-1]), (6, nudge[d])
        bx.annotate(f"{d * 1000:g} mm", at, xytext=off, textcoords="offset points", va="center", color=INK)
    limits(bx)
    style(bx, "Disc speed (RPM)", "Landing distance from the centre (m)")
    bx.set_title(f"By pellet size (disc {P.disc_height * 100:.0f} cm above the water)")
    bx.legend(frameon=False, loc="lower right", labelcolor=INK)
    fig.suptitle("Where pellets land", x=0.012, ha="left", color=INK, fontsize=15, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT / "landing_vs_speed.png", dpi=160)
    plt.close(fig)

    # 2. top view of the tank: one round with the vanes as drawn, and with the vanes the other way for comparison
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 8.0))
    t = np.linspace(0, 2 * math.pi, 400)
    for ax, colour, (name, row) in zip(axes, SERIES, r.lean.items(), strict=False):
        ax.plot(P.tank_radius * np.cos(t), P.tank_radius * np.sin(t), color=INK, linewidth=1.5)
        ax.plot(P.r_target * np.cos(t), P.r_target * np.sin(t), color=MUTED, linewidth=1)
        ax.fill(P.disc_radius * np.cos(t), P.disc_radius * np.sin(t), color=MUTED)
        x, y, _ = ring(row["rpm"], n=1500, seed=4, lag_deg=row["lag"])
        label = f"one round at {row['rpm']:.0f} RPM: {row['share'] * 100:.0f} % of directions get feed"
        ax.scatter(x, y, s=8, color=colour, linewidths=0, alpha=0.7, label=label)
        ax.set_aspect("equal")
        lim = P.tank_radius * 1.08
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        style(ax, "metres", "metres")
        ax.set_title(f"Vanes {name}")
        ax.annotate(
            "tank wall", (0, P.tank_radius), xytext=(0, 5), textcoords="offset points", ha="center", color=INK, fontsize=10
        )
        ax.annotate(
            "midway", (0, -P.r_target), xytext=(0, -13), textcoords="offset points", ha="center", color=MUTED, fontsize=10
        )
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.09), labelcolor=INK, markerscale=2.5)
    title = f"One round seen from above, disc {P.disc_height * 100:.0f} cm over the water"
    fig.suptitle(title, x=0.012, ha="left", color=INK, fontsize=15, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "tank_coverage.png", dpi=160)
    plt.close(fig)

    # 3. rounds per feeding against fish weight
    fig, ax = plt.subplots(figsize=(8, 5))
    weights = np.linspace(5, 500, 100)
    for colour, pct in zip(SERIES, (1, 2, 3), strict=False):
        rounds = grams_per_feeding(weights, pct) / P.round_grams
        ax.plot(weights, rounds, color=colour, linewidth=2, solid_capstyle="round", label=f"{pct} % of body weight a day")
    marks = (
        (FW["ROUNDS_HALF_BUCKET"], "half a bucket: 3 rounds"),
        (FW["ROUNDS_FULL_BUCKET"], "one bucket: 6 rounds"),
        (FW["MAX_ROUNDS"], f"firmware limit: {FW['MAX_ROUNDS']:.0f} rounds"),
    )
    for n, text in marks:
        ax.axhline(n, color=MUTED, linewidth=1)
        ax.annotate(text, (500, n), xytext=(0, 4), textcoords="offset points", ha="right", color=MUTED, fontsize=10)
    style(ax, "Average fish weight (g), 200 fish, 4 feedings a week", "Rounds per feeding")
    ax.set_title("How much feed a feeding needs as the fish grow")
    ax.set_ylim(0, 30)
    ax.set_xlim(0, 500)
    ax.legend(frameon=False, loc="upper left", labelcolor=INK)
    fig.tight_layout()
    fig.savefig(OUT / "feed_budget.png", dpi=160)
    plt.close(fig)


def lean_name(lag):
    return f"trailing {lag:.0f}°" if lag > 0 else f"leading {-lag:.0f}°" if lag < 0 else "straight"


def results():
    """Every number the report states, in one place (the tests and RESULTS.md both read it)."""
    r = SimpleNamespace()
    r.half_bucket_g = P.bucket_litres / 2 * P.bulk_density
    r.rounds_half = r.half_bucket_g / P.round_grams
    r.budget = [
        (w, [grams_per_feeding(w, pct) / P.round_grams for pct in (1, 2, 3)], pct_bw_for_rounds(3, w), pct_bw_for_rounds(6, w))
        for w in (5, 25, 50, 100, 250, 500)
    ]
    r.pocket_g = P.step_grams / 4
    r.slot_flow = {d: slot_flow_kg_s(d) for d in SIZES}
    r.fill_s = {d: r.pocket_g / 1000 / f for d, f in r.slot_flow.items()}
    r.slot_widths = {d: slot_min_width() / d for d in SIZES}
    r.slot_mm = slot_min_width() * 1000
    r.slot_circle_mm = slot_circle() * 1000
    r.index_s = index_seconds()
    r.hole_s = {d: P.round_grams / 4 / 1000 / hole_flow_kg_s(d) for d in SIZES}
    r.turns = turns_per_round()
    r.round_s = round_seconds()
    r.feeding_s = {n: n * r.round_s + (n - 1) * FW["ROUND_GAP_S"] for n in (3, 6)}
    r.bw_half_100 = pct_bw_for_rounds(3, 100)
    r.rounds_250_15 = grams_per_feeding(250, 1.5) / P.round_grams
    r.week_kg_250_15 = grams_per_feeding(250, 1.5) * P.feedings_week / 1000
    r.hopper_kg = FW["HOPPER_FULL_GRAMS"] / 1000
    r.rpm_moves = rpm_moves()
    r.heights = (0.2, 0.3, 0.4, 0.5)
    r.rpm_target = {h: rpm_for_radius(height=h) for h in r.heights}
    r.rpm_run = r.rpm_target[P.disc_height]
    r.rpm_by_size = {d: rpm_for_radius(d=d) for d in SIZES}
    r.land_by_size = {d: landing_radius(r.rpm_run, d=d) for d in SIZES}
    r.on_disc = {rpm: vane_exit(rpm, P.drop_radius) for rpm in (100, 150, 200, 250, 300)}
    r.run_exit = vane_exit(r.rpm_run, P.drop_radius)
    r.strike = r.rpm_run * 2 * math.pi / 60 * (P.drop_radius + P.drop_d / 2)  # vane speed where it meets the outermost feed
    r.landing = {h: {rpm: landing_radius(rpm, h) for rpm in (100, 150, 200, 250, 300)} for h in r.heights}
    r.by_size = {d: {rpm: landing_radius(rpm, d=d) for rpm in (100, 200, 300)} for d in SIZES}
    x, y, rad = ring(r.rpm_run, n=3000, seed=1)
    r.band = np.percentile(rad, [10, 50, 90])
    r.farthest = float(rad.max())
    x, y, _ = ring(r.rpm_run, n=EVEN_N, seed=1)
    r.share, r.thinnest = share_of_circle(x, y), thinnest_direction(x, y)
    drawn = P.drop_d  # the same ring through the wider mouths the design started with, and through the liners
    r.thinnest_other = {}
    for mouth in (WIDE_MOUTH, LINER_MOUTH):
        P.drop_d = mouth
        r.thinnest_other[mouth] = thinnest_direction(*ring(r.rpm_run, n=EVEN_N, seed=1)[:2])
    P.drop_d = drawn
    r.thinnest_wide = r.thinnest_other[WIDE_MOUTH]
    r.lean = {}  # the vanes as drawn, and the other way, each at the speed that lands its feed midway
    lags = (P.vane_lag_deg, -P.vane_lag_deg) if P.vane_lag_deg else (0.0,)
    for lag in lags:
        rpm = rpm_for_radius(lag_deg=lag)
        x, y, rad = ring(rpm, n=EVEN_N, seed=1, lag_deg=lag)
        name = lean_name(lag) + (" (as drawn)" if lag == P.vane_lag_deg else " (the other way)")
        r.lean[name] = dict(lag=lag, rpm=rpm, share=share_of_circle(x, y), thinnest=thinnest_direction(x, y))
    r.sway_round = max_sway_deg(P.round_grams + P.tray_tare_g, P.weigh_error_g)
    r.periods = {length: swing_period(length) for length in (0.5, 1.0, 2.0)}
    r.counter = {name: counter_turn_rpm(r.rpm_run, kg) for name, kg in (("empty", 0.0), ("full", r.hopper_kg))}
    r.torque = spinup_torque(r.rpm_run)
    r.momentum_share = round_momentum_share(r.rpm_run)
    r.momentum_share_bare = r.momentum_share * disc_only_inertia() / printed_disc_inertia()
    r.release_s = {d: r.hole_s[d] for d in SIZES}
    r.top_rpm = {v: disc_top_rpm(v) for v in (P.battery_low, 7.4, P.battery_full)}
    r.hold = {name: drive_volts(r.rpm_run, drag + vane_air_torque(r.rpm_run)) for name, drag in DRAGS.items()}
    import disc_drive  # imported here: it imports this module

    r.drive = disc_drive.results(r.rpm_run)
    r.sens_base, r.sens = sensitivity(r.rpm_run)
    return r


def write_report(r):
    lines = []
    w = lines.append
    w("# Feed delivery model: results\n")
    w(
        "Generated by `docs/model/feed_model.py` (`make model`). Do not edit by hand: change an input in the script "
        "and run it again. Geometry is read from `cad/layout/rod_feeder.py` and timing from `config.h`.\n"
    )
    w(
        "Numbers marked ASSUMPTION are placeholders until the bench tests below are done. Nothing here has been "
        "checked against real feed yet.\n"
    )

    w("## What the model says about the design\n")
    cm = P.disc_height * 100
    speeds = ", ".join(f"{r.rpm_target[h]:.0f} RPM at {h * 100:.0f} cm" for h in r.heights)
    w(
        f"1. **Aim for the middle of the tank.** Midway between the feeder and the wall is {P.r_target:.2f} m out. "
        f"With the disc {cm:.0f} cm above the water, a {P.pellet_d * 1000:.0f} mm pellet lands there at about "
        f"{r.rpm_run:.0f} RPM. The motor turns the disc through {P.gear_ratio:.0f}:1 gears and can hold up to "
        f"{P.rpm_max:.0f} RPM on a low battery. The hanging height is free: {speeds}. The firmware runs one disc "
        "speed and holds it with a Hall switch on the disc gear (items 12 and 13).\n"
    )
    names = list(r.lean)
    now, before = r.lean[names[0]], r.lean[names[-1]]
    w(
        f"2. **The feed lands in {'a full ring' if now['share'] > 0.99 else 'a ring, thinner in places'}.** "
        f"Feed drops at four fixed points. With the vanes {names[0]}, each "
        f"point's feed is spread over more than a quarter turn, so the four overlap: {now['share'] * 100:.0f} % of the "
        f"directions round the feeder get at least half an even share, and the thinnest direction gets "
        f"{now['thinnest'] * 100:.0f} %. The band is {r.band[0]:.2f} to {r.band[2]:.2f} m out, and the farthest pellet "
        f"lands {(P.tank_radius - r.farthest) * 100:.0f} cm short of the wall. The funnel mouths are "
        f"{P.drop_d * 1000:.0f} mm: narrow enough that a round leaves slowly enough for the motor (item 12), wide "
        f"enough that no direction gets less than half a share. Mouth size trades the two: "
        f"{WIDE_MOUTH * 1000:.0f} mm mouths give {r.thinnest_wide * 100:.0f} % in the thinnest direction, the optional "
        f"{LINER_MOUTH * 1000:.0f} mm liners {r.thinnest_other[LINER_MOUTH] * 100:.0f} %. These figures are from "
        f"{EVEN_N:,} simulated pellets.\n"
    )
    if len(names) > 1:
        w(
            f"   With the vanes {names[-1]}, feed lands in four arcs with gaps: {before['share'] * 100:.0f} % of the "
            "directions. A vane that trails the radius brings feed from the inner and the outer side of a drop point "
            "out in nearly the same direction; a vane that leads sends them apart. That is why the vanes now lead. "
            "Bouncing on the disc is not modelled and would even the ring further.\n"
        )
    w(
        f"3. **Leading vanes strike the feed harder.** At {r.rpm_run:.0f} RPM a vane meets the outermost feed at "
        f"{r.strike:.1f} m/s. That is slow, but check for broken pellets in the disc test. Setting DISC_FORWARD to 0 "
        "in config.h runs the same vanes trailing, for comparison.\n"
    )

    def midway(d):
        rpm = r.rpm_by_size[d]
        if rpm is None:
            return f"{SIZE_NAMES[d]}: out of reach"
        return f"{SIZE_NAMES[d]}: {rpm:.0f} RPM" + (" (more than this motor gives)" if rpm > P.rpm_max else "")

    slow = ", ".join(midway(d) for d in SIZES)
    w(
        f"4. **Small feed lands closer.** At {r.rpm_run:.0f} RPM a 3 mm pellet lands {r.land_by_size[0.003]:.2f} m out and "
        f"a 0.5 mm crumble {r.land_by_size[0.0005]:.2f} m, because air slows small pieces more. Speed that lands each "
        f"size midway: {slow}. Set the disc speed with the feed in use.\n"
    )
    w(
        f"5. **Pellets on the flat of the disc do not move below about {r.rpm_moves:.0f} RPM.** Friction and the "
        f"vane's push hold them until then. Pellets that land on the cone slide off it at any speed: its "
        f"{P.cone_deg:.0f}° slope is steeper than the {P.slide_deg:.0f}° sliding angle.\n"
    )
    w(
        f"6. **A pellet is on the disc for about {r.run_exit[0]:.2f} s** once a vane reaches it. The tray empties "
        f"through its four holes in about {max(r.hole_s.values()):.1f} s once the shutter is open. The firmware weighs "
        f"the tray while it empties and closes the shutter {FW['SHUTTER_CLEAR_MS'] / 1000:.1f} s after "
        f"{FW['TRAY_GONE_READS']:.0f} readings in a row show under {FW['TRAY_GONE_GRAMS']:.0f} g, or after "
        f"{FW['RELEASE_MS'] / 1000:.1f} s if the tray never reads empty (feed hanging in a funnel, which the weighing "
        f"after the disc stops then reports). The disc spins {FW['MOTOR_RUN_MS'] / 1000:.1f} s more, which is ample; "
        "the disc test can shorten it.\n"
    )
    w(
        f"7. **A slot fills a pocket fast enough.** A pocket of {r.pocket_g:.1f} g fills in about "
        f"{max(r.fill_s[d] for d in SIZES[1:]) * 1000:.0f} ms or less for pellets; the wheel takes {r.index_s:.1f} s per "
        f"turn. The slot is {r.slot_mm:.0f} mm wide at its inner end ({r.slot_widths[0.003]:.1f} widths of a 3 mm pellet) "
        f"and a {r.slot_circle_mm:.0f} mm circle fits in it. "
        "The flow formula is for free-flowing grains. A 0.5 mm crumble can stick together and bridge, which the "
        "formula does not see: test it with real crumble.\n"
    )
    w(
        f"8. **Half a bucket suits fish of about 100 g.** It gives {r.bw_half_100:.1f} % of body weight a day at that "
        f"size. At 250 g and 1.5 % a day a feeding would be {r.rounds_250_15:.0f} rounds (the firmware allows "
        f"{FW['MAX_ROUNDS']:.0f}) and a week {r.week_kg_250_15:.1f} kg, more than the {r.hopper_kg:.1f} kg the hopper "
        "holds. The design follows what the facility feeds today; this shows where it would run out if they fed by "
        "body weight.\n"
    )
    w(
        f"9. **Weigh only when the feeder hangs still.** For an error under {P.weigh_error_g:.0f} g on one round, the "
        f"swing must be under {r.sway_round:.1f}°. Averaging the reading over one full swing "
        f"({r.periods[1.0]:.1f} s on a 1 m line) removes most of it.\n"
    )
    w(
        f"10. **Hung from one line, the feeder turns when the disc starts.** Nothing stops it turning about the rod. "
        f"With the disc at {r.rpm_run:.0f} RPM the feeder turns the other way at about {r.counter['empty']:.0f} RPM empty "
        f"and {r.counter['full']:.0f} RPM full, and stops when the disc stops. That winds the line. Two lines to the "
        "eye, or a hook that cannot turn, hold it still.\n"
    )
    w(
        f"11. **A round takes about {r.round_s:.0f} s** ({r.turns} turns of the wheel), and a feeding "
        f"{r.feeding_s[3] / 60:.1f} min for three rounds or {r.feeding_s[6] / 60:.1f} min for six, with "
        f"{FW['ROUND_GAP_S']:.0f} s between rounds. Watch how long the fish take to clear one round and set the gap to that. "
        "Sinking feed (AquaMax 300) needs a shorter gap than floating feed.\n"
    )

    drv = r.drive
    w(
        f"12. **The disc must be driven while a round leaves.** One round carries off {r.momentum_share * 100:.0f} % of "
        f"the angular momentum the disc holds at {r.rpm_run:.0f} RPM with the {P.ring_mass * 1000:.0f} g flywheel ring "
        f"bolted under it ({r.momentum_share_bare * 100:.0f} % without the ring). Through {P.drop_d * 1000:.0f} mm mouths it "
        f"leaves in {drv.release_fast:.2f} s (0.5 mm feed, the fastest) to {drv.release:.2f} s (3 mm pellets), and for "
        f"that time the motor must give about {drv.feed_torque * 1000:.0f} mN·m more than the "
        f"{P.seal_drag * 1000:.0f} mN·m the bearings take. The driver's current limit allows "
        f"{drv.stall_torque * 1000:.0f} mN·m in all, so the disc still slows while a round leaves. Through the first "
        "44 mm mouths a round left in about 0.1 s, faster than any motor this size can answer.\n"
    )
    w(
        "13. **A fixed duty cannot hold the speed; a loop can.** Battery volts and bearing drag both move the speed a "
        f"fixed duty gives: from {drv.fixed_rpm[0]:.0f} to {drv.fixed_rpm[1]:.0f} RPM with no feed, and with a round "
        f"leaving, its middle 80 % lands anywhere from {drv.fixed_round_land[0]:.2f} to {drv.fixed_round_land[1]:.2f} m "
        f"out. The firmware reads the disc's speed from a Hall switch, holds it, and adds a boost when it opens the "
        f"shutter: the middle 80 % of a round then lands {drv.boost_land[0]:.2f} to {drv.boost_land[1]:.2f} m out "
        f"(target {P.r_target:.2f} m) across battery volts, bearing drag from {DRAGS['low'] * 1000:.0f} to "
        f"{DRAGS['high'] * 1000:.0f} mN·m and every feed size; the disc dips to {drv.boost_low[0]:.0f} RPM at worst. "
        f"While spinning up it peaks at {drv.peak_rpm:.0f} RPM at most, and the shutter opens "
        f"{drv.open_s[0]:.1f} to {drv.open_s[1]:.1f} s after the motor starts, once the reading has stayed within "
        f"{FW['DISC_RPM_BAND'] * 100:.0f} % of the set speed for {FW['DISC_SETTLE_MS'] / 1000:.1f} s. "
        f"Holding {r.rpm_run:.0f} RPM takes {r.hold['low'][1]:.2f} to {r.hold['high'][1]:.2f} A; a jammed disc would draw "
        f"{P.battery_full / motor()[0]:.1f} A, which the driver limits to {P.current_limit:.2f} A. Details in section 6.\n"
    )

    w("## Measure these first\n")
    w(
        f"How far the landing point moves when one input changes ({r.rpm_run:.0f} RPM, disc {cm:.0f} cm up, "
        f"{P.pellet_d * 1000:.0f} mm pellet, baseline {r.sens_base:.2f} m). The top rows are the ones to measure carefully.\n"
    )
    w("| Input | Landing distance, low to high | Change |")
    w("|---|---|---|")
    for label, lo, hi, delta in r.sens:
        w(f"| {label} | {lo:.2f} to {hi:.2f} m | {delta * 100:.0f} cm |")
    w("")

    w("## 1. Feed budget\n")
    w(
        f"Half a bucket is {r.half_bucket_g:.0f} g, or {r.rounds_half:.1f} rounds of {P.round_grams:.0f} g. "
        "Rounds per feeding to give a share of body weight per day, averaged over the week:\n"
    )
    w("| Average fish weight | 1 % a day | 2 % a day | 3 % a day | 3 rounds give | 6 rounds give |")
    w("|---|---|---|---|---|---|")
    for weight, rounds, pct3, pct6 in r.budget:
        w(f"| {weight} g | {rounds[0]:.1f} | {rounds[1]:.1f} | {rounds[2]:.1f} | {pct3:.1f} % a day | {pct6:.1f} % a day |")
    w("\n![Rounds per feeding against fish weight](output/feed_budget.png)\n")

    w("## 2. Slots and tray\n")
    w("| Feed | Flow through one slot | Time to fill one pocket | Slot's inner end | Tray empties in |")
    w("|---|---|---|---|---|")
    for d in SIZES:
        w(
            f"| {SIZE_NAMES[d]} | {r.slot_flow[d] * 1000:.0f} g/s | {r.fill_s[d] * 1000:.0f} ms | "
            f"{r.slot_widths[d]:.1f} widths | {r.hole_s[d]:.2f} s |"
        )
    w("")

    w("## 3. On the disc\n")
    w(f"A pellet that falls at the centre of a hole, {P.drop_radius * 1000:.0f} mm from the axis:\n")
    w("| Disc speed | Time on the disc | Leaves at (outward / along rim) |")
    w("|---|---|---|")
    for rpm, ex in r.on_disc.items():
        w(f"| {rpm} RPM | {ex[0]:.2f} s | {ex[1]:.1f} / {ex[2]:.1f} m/s |" if ex else f"| {rpm} RPM | does not move | |")
    w("\nThe vanes each way, each at the speed that lands its feed midway:\n")
    w("| Vanes | Disc speed | Directions that get feed | Thinnest direction, share of even |")
    w("|---|---|---|---|")
    for name, row in r.lean.items():
        w(f"| {name} | {row['rpm']:.0f} RPM | {row['share'] * 100:.0f} % | {row['thinnest'] * 100:.0f} % |")
    w("\n![Top view of the tank: one round with the vanes each way](output/tank_coverage.png)\n")

    w("## 4. Where pellets land\n")
    w(
        f"Distance from the centre, in metres, for a {P.pellet_d * 1000:.0f} mm pellet. Midway is {P.r_target:.2f} m "
        f"and the tank wall {P.tank_radius:.2f} m.\n"
    )
    w(
        "| Disc above the water | "
        + " | ".join(f"{rpm} RPM" for rpm in (100, 150, 200, 250, 300))
        + " | Speed that lands it midway |"
    )
    w("|---|" + "---|" * 6)
    for h in r.heights:
        cells = " | ".join(f"{r.landing[h][rpm]:.2f}" for rpm in (100, 150, 200, 250, 300))
        w(f"| {h * 100:.0f} cm | {cells} | {r.rpm_target[h]:.0f} RPM |")
    w(f"\nBy feed size, with the disc {cm:.0f} cm above the water:\n")
    w("| Feed | 100 RPM | 200 RPM | 300 RPM | Speed that lands it midway |")
    w("|---|---|---|---|---|")
    for d in SIZES:
        mid = f"{r.rpm_by_size[d]:.0f} RPM" if r.rpm_by_size[d] else "out of reach"
        w(f"| {SIZE_NAMES[d]} | " + " | ".join(f"{r.by_size[d][rpm]:.2f}" for rpm in (100, 200, 300)) + f" | {mid} |")
    w("\n![Landing distance against disc speed](output/landing_vs_speed.png)\n")

    w("## 5. Hanging\n")
    w("| Line length | Swing period |")
    w("|---|---|")
    for length in (0.5, 1.0, 2.0):
        w(f"| {length} m | {r.periods[length]:.1f} s |")
    w(
        f"\nReaching {r.rpm_run:.0f} RPM in {FW['MOTOR_RAMP_MS'] / 1000:.1f} s takes {r.torque * 1000:.0f} mN·m, "
        "which the hanger has to hold if the feeder is not to turn.\n"
    )

    w("## 6. Disc drive\n")
    ohm, ke, kt = motor()
    w(
        f"Motor at its own shaft: {ohm:.2f} Ω, {ke:.4f} V·s/rad, {kt:.4f} N·m/A. Every N·m of load at the disc costs "
        f"{drv.droop:.0f} RPM at a fixed duty. Disc inertia {disc_only_inertia() * 1e3:.2f} g·m²: the printed spreader "
        f"{printed_disc_inertia() * 1e3:.2f} and the steel ring {ring_inertia() * 1e3:.2f} (from the CAD; weigh both). "
        "The motor's own rotor adds flywheel effect that is not counted.\n"
    )
    w("| Bearing drag | Motor volts for the run speed | Amps | Duty at low / 7.4 V / full battery |")
    w("|---|---|---|---|")
    for name, (volts, amps) in r.hold.items():
        duties = " / ".join(f"{volts / b * 100:.0f} %" for b in (P.battery_low, 7.4, P.battery_full))
        w(f"| {name}, {DRAGS[name] * 1000:.0f} mN·m | {volts:.2f} V | {amps:.2f} A | {duties} |")
    tops = ", ".join(f"{rpm:.0f} RPM at {v:.1f} V" for v, rpm in r.top_rpm.items())
    w(f"\nFastest the disc turns at full duty with mid drag: {tops}.\n")
    w(
        f"One round, simulated at the four corners of battery ({P.battery_low} and {P.battery_full} V) and bearing drag "
        f"({DRAGS['low'] * 1000:.0f} and {DRAGS['high'] * 1000:.0f} mN·m). A round leaves over {drv.release_fast:.2f} s "
        f"(0.5 mm feed) to {drv.release:.2f} s (3 mm pellets) through the mouths as drawn; 0.10 s is the first 44 mm "
        "mouths and 2.50 s a slow release, for comparison. The two loop rows follow `afd_firmware.ino` step for step, "
        "with the speed read from Hall pulses as `tach.h` reads them.\n"
    )
    w("| Round leaves over | Control | Lowest speed | Middle 80 % of the round lands | Peak current |")
    w("|---|---|---|---|---|")
    for row in drv.table:
        w(
            f"| {row['release']:.2f} s | {row['label']} | {row['low'][0]:.0f} to {row['low'][1]:.0f} RPM | "
            f"{row['land'][0]:.2f} to {row['land'][1]:.2f} m | {row['amps']:.2f} A |"
        )
    assert not drv.cancelled, f"the firmware cancelled a round inside the range it is built for: {drv.cancelled}"
    w(
        "\n`DISC_VOLTS_PER_RPM`, `DISC_VOLTS_OFFSET` and `DISC_BOOST_VOLTS` in `config.h` are this model's numbers "
        f"({drv.volts_per_rpm:.4f} V per RPM, {drv.volts_offset:.2f} V, {drv.boost_volts:.2f} V, the last sized on the "
        f"{P.pellet_d * 1000:.0f} mm pellet); `tests/test_feed_model.py` fails if they drift apart.\n"
    )
    w("What the firmware does when an estimate is wrong:\n")
    stiff = ", ".join(f"{d * 1000:.0f}" for d in drv.drag_ok) or "none of the values tried"
    w(
        f"- **Stiffer bearings.** The current limit gives {drv.stall_torque * 1000:.0f} mN·m at the disc. At "
        f"{STIFF_DRAG * 1000:.0f} mN·m of drag a round still goes out, but the motor has little left for the feed: the "
        f"middle 80 % lands {drv.stiff_land[0]:.2f} to {drv.stiff_land[1]:.2f} m out. With R3 changed from 10 kΩ to "
        f"22 kΩ (limit {drv.high_limit:.1f} A) it lands {drv.stiff_land_high[0]:.2f} to {drv.stiff_land_high[1]:.2f} m "
        f"out; that also calls for the 5 A fuse. Rounds still go out at (mN·m): {stiff}; beyond that the disc does not "
        "start and the firmware reports a jam. Measure the drag before choosing."
    )
    w(
        f"- **The ring left off.** The same firmware constants work without it: "
        f"{'every round still goes out' if drv.bare_ok else 'SOME ROUNDS ARE CANCELLED'}, landing "
        f"{drv.bare_land[0]:.2f} to {drv.bare_land[1]:.2f} m out, with the disc dipping to {drv.bare_low:.0f} RPM. "
        f"With the ring it lands {drv.boost_land[0]:.2f} to {drv.boost_land[1]:.2f} m out and dips to "
        f"{drv.boost_low[0]:.0f} RPM. The ring costs {P.ring_mass * 1000:.0f} g, a slower start (the ramp is "
        f"{FW['MOTOR_RAMP_MS'] / 1000:.1f} s) and {r.torque * 1000:.0f} mN·m of twist on the hanger while the disc "
        "speeds up."
    )
    w(
        f"- **No pulse from the Hall switch.** The round "
        f"{'still goes out' if drv.dead_ok else 'IS CANCELLED'} at the model's duty, with a warning: it lands "
        f"{drv.dead_land[0]:.2f} to {drv.dead_land[1]:.2f} m out, as a fixed duty does.\n"
    )

    w("## Inputs\n")
    w("| Input | Value | Source | Note |")
    w("|---|---|---|---|")
    for key, (value, unit, source, note) in INPUTS.items():
        w(f"| {key} | {value:g} {unit} | {source} | {note} |")
    w("")

    w("## Bench tests that replace the assumptions\n")
    w("| Test | Gives | Needs |")
    w("|---|---|---|")
    w("| Pour test | bulk_density | the feeding bucket, a kitchen scale |")
    w("| Tilt test | slide_deg | any Form 3L print, phone angle app |")
    w("| Pellet check | pellet_d, pellet_density, which AquaMax bag | calipers, scale, 20 pellets |")
    w("| Float test | float_time | bucket of water, timer |")
    w("| Disc test | where feed lands, whether the ring is full, broken pellets | the printed spreader, a tarp, a tape |")
    w("| Feeding watch | how long the fish take to clear one round (sets the gap between rounds) | a timer at the tank |")
    w("")

    w("## Not modelled\n")
    w("- Pellets bouncing where they land on the disc, or after they land in the water; floating pellets drifting.")
    w("- Pellets hitting each other, and the air the disc and its vanes drag round with them.")
    w("- How a pellet on the cone meets a vane: the cone is treated as the flat disc with gravity's pull down its slope added.")
    w("- Whether 0.5 mm crumble flows or sticks: the flow formula assumes free-flowing grains.")
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    res = results()
    plots(res)
    write_report(res)
    print(f"wrote {HERE / 'RESULTS.md'} and 3 plots in {OUT}")
