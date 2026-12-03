"""Disc drive under load: one round through the disc motor, its gears and the firmware's speed loop.

    python3 docs/model/disc_drive.py     # prints the tables; feed_model.py puts them in RESULTS.md

Why this exists: one round carries off about as much angular momentum as the printed disc holds (a third of it with
the steel ring bolted under), and battery volts and bearing drag both change the speed a fixed duty gives. This
steps the disc through a round, 1 ms at a time, with a fixed duty, with the duty scaled by battery volts, and with
the firmware's loop.

firmware_round() follows afd_firmware.ino step for step: the same constants from config.h, a control pass every
20 ms, whole-percent duty, a speed reading built from Hall pulses the way tach.h builds it (nothing until the second
pulse), the integrator held while the reference ramps, the shutter opening only once the reading has stayed in band,
the jam rule and the spin-up limit. The first version of this model let the loop see a smoother reading and opened
the shutter a second after the ramp, and so hid an overshoot of 40 to 70 RPM. If you change the loop in the .ino,
change it here too.
"""

import math
from types import SimpleNamespace

import feed_model as fm

P, FW, RPM = fm.P, fm.FW, fm.RPM
J = fm.disc_only_inertia()
MAGNETS = int(FW["DISC_MAGNETS"])
MODES = (
    ("open", "fixed duty"),
    ("ff", "duty scaled by battery volts"),
    ("loop", "speed loop, no boost"),
    ("fw", "speed loop and boost: the firmware"),
)
_VT, _LAND = {}, {}


def _table(cache, fn, rpm):
    """Linear interpolation in a table filled on first use: the feed model's functions are slow to call per step."""
    rpm = max(0.0, min(359.9, rpm))
    lo = int(rpm // 5) * 5
    for g in (lo, lo + 5):
        if g not in cache:
            cache[g] = fn(g)
    return cache[lo] + (cache[lo + 5] - cache[lo]) * (rpm - lo) / 5


def _vt(g):
    out = fm.vane_exit(g, P.drop_radius) if g > 1 else None
    return float(out[2]) if out else g * RPM * P.vane_end  # too slow for the model: take the rim's own speed


def _land(g):
    r = fm.landing_radius(g) if g > 20 else None
    return P.vane_end if r is None else float(r)  # too slow to throw: it falls off the rim


def land(rpm):
    return _table(_LAND, _land, rpm)


def feed_torque(rpm, kg_s):
    """Torque that gives the feed its angular momentum: flow x tangential exit speed x exit radius."""
    return kg_s * _table(_VT, _vt, rpm) * P.vane_end if kg_s else 0.0


def steady_rpm(volts, drag):
    return fm.disc_top_rpm(volts, drag)


def _plant_step(w, duty, vbat, drag, flow, inertia, dt):
    """One time step of the disc: (new speed in rad/s, amps). duty is 0 to 1."""
    rpm = w / RPM
    torque, amps = fm.drive_torque(rpm, duty * vbat, P.current_limit)
    load = drag + fm.vane_air_torque(rpm) + feed_torque(rpm, flow) if rpm > 0.5 or torque > drag else torque
    return max(0.0, w + (torque - load) / inertia * dt), amps


def simulate(mode, vbat, drag, release_s, duty0, target, dt=1e-3):
    """One round with no speed loop: ramp up, release the feed over release_s, run on. Rows of (t, rpm, amps, flow).

    mode "open" holds duty0; "ff" scales it by battery volts. The shutter opens 2.5 s after the ramp, by when the
    disc with its ring has settled.
    """
    assert mode in ("open", "ff"), "the loop's rounds are firmware_round()"
    ramp, t_open = FW["MOTOR_RAMP_MS"] / 1000, FW["MOTOR_RAMP_MS"] / 1000 + 2.5
    kg_s = P.round_grams / 1000 / release_s
    w = t = 0.0
    out = []
    while t < t_open + release_s + 1.5:
        flow = kg_s if t_open <= t < t_open + release_s else 0.0
        duty = duty0 * (7.4 / vbat if mode == "ff" else 1.0) * min(1.0, t / ramp)
        w_next, amps = _plant_step(w, max(0.0, min(1.0, duty)), vbat, drag, flow, J, dt)
        out.append((t, w / RPM, amps, flow))
        w, t = w_next, t + dt
    return out


def firmware_round(vbat, drag, release_s, boost=True, inertia=1.0, dead_tach=False, target=None, dt=1e-3):
    """One round as afd_firmware.ino runs it. Returns rows of (t, rpm, amps, flow, duty %), when the shutter opened
    (None if it never did), why the round was cancelled (None if it was not), and whether it ran without the sensor.

    drag and inertia (a multiple of the disc's own) are the TRUE plant; the firmware's feed-forward stays at the
    constants in config.h, which assume mid drag.
    """
    target = float(FW["DISC_RPM"]) if target is None else target
    ramp, ctl = FW["MOTOR_RAMP_MS"] / 1000, 0.02
    kp, ki, gain_v = FW["DISC_KP"], FW["DISC_KI"], FW["DISC_GAIN_VOLTS"]
    ff_k, ff_0 = FW["DISC_VOLTS_PER_RPM"], FW["DISC_VOLTS_OFFSET"]
    boost_v, boost_s = (FW["DISC_BOOST_VOLTS"] if boost else 0.0), FW["DISC_BOOST_MS"] / 1000
    band, settle_s, limit_s = FW["DISC_RPM_BAND"], FW["DISC_SETTLE_MS"] / 1000, FW["DISC_SPINUP_TIMEOUT_MS"] / 1000
    wait_s, stale_s, gaps = FW["DISC_TACH_WAIT_MS"] / 1000, FW["TACH_STALE_US"] / 1e6, int(FW["DISC_TACH_INTERVALS"])
    jam_a, jam_s, duty_max = FW["MOTOR_JAM_AMPS"], FW["MOTOR_JAM_MS"] / 1000, FW["MOTOR_DUTY_MAX"]
    kg_s = P.round_grams / 1000 / release_s
    w = t = integ = angle = 0.0
    duty, edges, count = 0, [], 0
    t_open = cancelled = in_band = jam_since = None
    jam_count, open_loop, next_ctl, rows = 0, False, 0.0, []
    while cancelled is None and t < (limit_s + 0.5 if t_open is None else t_open + release_s + 1.0):
        rpm = w / RPM
        if t >= next_ctl:  # one pass of discDrive(), then the phase logic of loop()
            next_ctl += ctl
            ramping = t_open is None and t < ramp
            ref = target * min(1.0, t / ramp) if t_open is None else target
            boosting = t_open is not None and t - t_open < boost_s
            vb = max(vbat, 5.0)
            pct = (ff_0 + ff_k * ref + (boost_v if boosting else 0.0)) / vb * 100
            if count < 2 or t - edges[-1] > stale_s:
                reading = 0.0  # tach.h: nothing until the second pulse, and nothing once the pulses stop
            else:
                n = min(count - 1, gaps)
                reading = 60.0 * n / MAGNETS / (edges[-1] - edges[-1 - n])
            if not open_loop:
                trim = integ
                if reading > 0:
                    err = ref - reading
                    if not ramping:
                        integ = max(-40.0, min(40.0, integ + ki * err * ctl))
                    trim = kp * err + integ
                pct += trim * gain_v / vb
            duty = int(max(0.0, min(float(duty_max), pct)))
            amps_now = abs(fm.drive_torque(rpm, duty / 100 * vbat, P.current_limit)[1])
            if amps_now < jam_a or count != jam_count:  # not straining, or a magnet has passed: not a jam
                jam_since, jam_count = None, count
            elif jam_since is None:
                jam_since = t
            if jam_since is not None and t - jam_since >= jam_s:
                cancelled = "jam"
            elif t_open is None and not ramping:
                if not open_loop and count == 0 and t >= ramp + wait_s:
                    open_loop = True  # no pulse at all: feed anyway, on the feed-forward alone
                in_band = (t if in_band is None else in_band) if abs(reading - target) <= band * target else None
                if open_loop or (in_band is not None and t - in_band >= settle_s):
                    t_open = t
                elif t >= limit_s:
                    cancelled = "timeout"
        flow = kg_s if t_open is not None and t_open <= t < t_open + release_s else 0.0
        w_next, amps = _plant_step(w, duty / 100, vbat, drag, flow, J * inertia, dt)
        angle += w_next * dt
        if angle >= 2 * math.pi / MAGNETS:  # a magnet passes the Hall switch
            angle -= 2 * math.pi / MAGNETS
            if not dead_tach:
                edges = (edges + [t])[-(gaps + 1) :]
                count += 1
        rows.append((t, rpm, amps, flow, duty))
        w, t = w_next, t + dt
    return SimpleNamespace(rows=rows, t_open=t_open, cancelled=cancelled, open_loop=open_loop)


def _summary(rows):
    """Lowest speed while the feed leaves, where its middle 80 % lands, and the peak current."""
    during = [row for row in rows if row[3] > 0]
    pts = sorted(land(row[1]) for row in during[:: max(1, len(during) // 70)])
    return min(row[1] for row in during), (pts[len(pts) // 10], pts[len(pts) * 9 // 10]), max(row[2] for row in rows)


def results(target=None):
    target = float(FW["DISC_RPM"]) if target is None else target
    r = SimpleNamespace()
    ohm, ke, kt = fm.motor()
    r.droop = ohm / (kt * ke) / RPM / P.gear_ratio / (P.gear_ratio * P.gear_efficiency)
    r.volts_per_rpm = ke * P.gear_ratio * RPM
    r.volts_offset = fm.drive_volts(0.0, P.seal_drag)[0]
    times = {d: P.round_grams / 4 / 1000 / fm.hole_flow_kg_s(d) for d in (*fm.SIZES, P.pellet_d)}
    r.release, r.release_fast = round(max(times.values()), 2), round(min(times.values()), 2)  # 3 mm pellets; 0.5 mm crumble
    r.release_design = round(times[P.pellet_d], 2)  # the pellet in use: the boost is sized on it
    r.feed_torque = feed_torque(target, P.round_grams / 1000 / r.release_design)
    r.boost_volts = fm.drive_volts(target, P.seal_drag + r.feed_torque)[0] - fm.drive_volts(target, P.seal_drag)[0]
    duty0 = fm.drive_volts(target, P.seal_drag + fm.vane_air_torque(target))[0] / 7.4
    corners = [(v, d) for v in (P.battery_low, P.battery_full) for d in (fm.DRAGS["low"], fm.DRAGS["high"])]
    fixed = [steady_rpm(duty0 * v, d) for v, d in corners]
    r.fixed_rpm, r.fixed_land = (min(fixed), max(fixed)), (land(min(fixed)), land(max(fixed)))
    r.table, r.peaks, r.opens, r.cancelled = [], [], [], []
    for release in (0.1, r.release_fast, r.release, 2.5):
        for mode, label in MODES:
            lows, lands, amps = [], [], []
            for vbat, drag in corners:
                if mode in ("open", "ff"):
                    rows = simulate(mode, vbat, drag, release, duty0, target)
                else:
                    run = firmware_round(vbat, drag, release, boost=mode == "fw", target=target)
                    if run.cancelled or run.t_open is None:
                        r.cancelled.append((release, mode, vbat, drag, run.cancelled))
                        continue
                    rows = run.rows
                    if mode == "fw":
                        r.peaks.append(max(row[1] for row in rows if row[0] < run.t_open))
                        r.opens.append(run.t_open)
                low, where, peak = _summary(rows)
                lows.append(low)
                lands += list(where)
                amps.append(peak)
            row = dict(
                release=release, mode=mode, label=label, low=(min(lows), max(lows)), land=(min(lands), max(lands)), amps=max(amps)
            )
            r.table.append(row)
    feeds = (r.release_fast, r.release)  # the design range of feed, through the mouths as drawn
    pick = lambda mode, key: [row[key] for row in r.table if row["release"] in feeds and row["mode"] == mode]  # noqa: E731
    span = lambda pairs: (min(p[0] for p in pairs), max(p[1] for p in pairs))  # noqa: E731
    r.fixed_round_land = span(pick("open", "land"))
    r.loop_land, r.loop_low = span(pick("loop", "land")), span(pick("loop", "low"))
    r.boost_land, r.boost_low = span(pick("fw", "land")), span(pick("fw", "low"))
    r.peak_rpm, r.open_s = max(r.peaks), (min(r.opens), max(r.opens))
    r.stall_torque = kt * (P.current_limit - P.motor_noload_a) * P.gear_ratio * P.gear_efficiency
    # what the firmware does when an estimate is wrong: stiffer bearings, a heavier rotor, a dead sensor
    volts = (P.battery_low, P.battery_full)
    r.drag_ok = [d for d in (0.15, 0.17, 0.20, 0.30) if all(firmware_round(v, d, r.release).t_open for v in volts)]
    bare_j = fm.printed_disc_inertia() / J  # the flywheel ring left off
    bare = [firmware_round(v, d, rel, inertia=bare_j) for v, d in corners for rel in feeds]
    r.bare_ok = all(run.t_open is not None for run in bare)
    r.bare_land = span([_summary(run.rows)[1] for run in bare if run.t_open is not None])
    r.bare_low = min(_summary(run.rows)[0] for run in bare if run.t_open is not None)
    span_of = lambda runs: span([_summary(run.rows)[1] for run in runs if run.t_open is not None])  # noqa: E731
    r.stiff_land = span_of([firmware_round(v, fm.STIFF_DRAG, rel) for v in volts for rel in feeds])
    limit, r.high_limit = P.current_limit, 3.3 * 22 / 32 / 1.13  # R3 = 22 k: VREF 2.27 V over 1.13 V per amp
    P.current_limit = r.high_limit
    r.stiff_land_high = span_of([firmware_round(v, fm.STIFF_DRAG, rel) for v in volts for rel in feeds])
    P.current_limit = limit
    dead = [firmware_round(v, d, r.release, dead_tach=True) for v, d in corners]
    r.dead_ok = all(run.open_loop and run.t_open is not None for run in dead)
    r.dead_land = span([_summary(run.rows)[1] for run in dead if run.t_open is not None])
    return r


if __name__ == "__main__":
    out = results()
    print(f"speed lost per N m at the disc, fixed duty: {out.droop:.0f} RPM")
    print(f"a round leaves in {out.release_fast:.2f} s (0.5 mm feed) to {out.release:.2f} s (3 mm pellets)")
    print(
        f"firmware constants: {out.volts_per_rpm:.4f} V per RPM, offset {out.volts_offset:.2f} V, boost {out.boost_volts:.2f} V"
    )
    for row in out.table:
        print(
            f"  {row['release']:.2f} s  {row['label']:36} {row['low'][0]:4.0f} to {row['low'][1]:4.0f} RPM   "
            f"{row['land'][0]:.2f} to {row['land'][1]:.2f} m   {row['amps']:.2f} A"
        )
    print(f"spin-up peak {out.peak_rpm:.0f} RPM; shutter opens after {out.open_s[0]:.2f} to {out.open_s[1]:.2f} s")
    print(f"rounds cancelled in the table: {out.cancelled}")
    print(f"still throws at bearing drag of (N m): {out.drag_ok}; stall torque at the limit {out.stall_torque:.2f} N m")
    print(f"without the ring: ok={out.bare_ok}, lands {out.bare_land[0]:.2f} to {out.bare_land[1]:.2f} m, low {out.bare_low:.0f}")
    print(f"dead Hall switch: ok={out.dead_ok}, lands {out.dead_land[0]:.2f} to {out.dead_land[1]:.2f} m")
