"""Disc drive under load: one round through the disc motor, its gears and the firmware's speed loop.

    python3 docs/model/disc_drive.py     # prints the tables; feed_model.py puts them in RESULTS.md

Why this exists: one round carries off about as much angular momentum as the whole disc holds, and battery volts
and bearing drag both change the speed a fixed duty gives. This steps the disc through a round, 1 ms at a time,
with a fixed duty, with the duty scaled by battery volts, and with the firmware's loop (config.h DISC_KP, DISC_KI,
fed by a Hall switch that gives DISC_MAGNETS pulses a turn).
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
    ("pi", "speed loop"),
    ("pi+ff", "speed loop + boost at release"),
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


def simulate(mode, vbat, drag, release_s, duty0, target, dt=1e-3):
    """One round: ramp up, release the round's feed over release_s, run on. Returns (t, rpm, amps, flow) rows."""
    ramp, t_open = FW["MOTOR_RAMP_MS"] / 1000, FW["MOTOR_RAMP_MS"] / 1000 + 1.0
    kg_s = P.round_grams / 1000 / release_s
    kp, ki = FW["DISC_KP"] / 100, FW["DISC_KI"] / 100  # the firmware's gains are in % duty
    w = t = integ = angle = measured = 0.0
    edges, out = [], []
    while t < t_open + release_s + 1.5:
        rpm = w / RPM
        flow = kg_s if t_open <= t < t_open + release_s else 0.0
        ref = target * min(1.0, t / ramp)
        if mode == "open":
            duty = duty0 * min(1.0, t / ramp)
        elif mode == "ff":
            duty = duty0 * 7.4 / vbat * min(1.0, t / ramp)
        else:
            known = feed_torque(target, flow) if mode == "pi+ff" else 0.0
            duty = fm.drive_volts(ref, P.seal_drag + known)[0] / vbat
            err = ref - measured
            integ = max(-0.4, min(0.4, integ + ki * err * dt))
            duty += kp * err + integ
        duty = max(0.0, min(1.0, duty))
        torque, amps = fm.drive_torque(rpm, duty * vbat, P.current_limit)
        load = drag + fm.vane_air_torque(rpm) + feed_torque(rpm, flow) if rpm > 0.5 or torque > drag else torque
        w = max(0.0, w + (torque - load) / J * dt)
        angle += w * dt
        if angle >= 2 * math.pi / MAGNETS:  # a magnet passes the Hall switch
            angle -= 2 * math.pi / MAGNETS
            edges = (edges + [t])[-(MAGNETS + 1) :]
            if len(edges) > 1:  # mean over the pulses in hand, up to one full turn: what hal_discRpm() returns
                measured = (len(edges) - 1) / MAGNETS / (edges[-1] - edges[0]) * 60
        out.append((t, rpm, amps, flow))
        t += dt
    return out


def results(target=None):
    target = float(FW["DISC_RPM"]) if target is None else target
    r = SimpleNamespace()
    ohm, ke, kt = fm.motor()
    r.droop = ohm / (kt * ke) / RPM / P.gear_ratio / (P.gear_ratio * P.gear_efficiency)
    r.volts_per_rpm = ke * P.gear_ratio * RPM
    r.volts_offset = fm.drive_volts(0.0, P.seal_drag)[0]
    mouths = max(P.round_grams / 4 / 1000 / fm.hole_flow_kg_s(d) for d in fm.SIZES)
    r.release = round(mouths, 2)  # the slowest feed in the design range, through the mouths as drawn
    r.feed_torque = feed_torque(target, P.round_grams / 1000 / r.release)
    r.boost_volts = fm.drive_volts(target, P.seal_drag + r.feed_torque)[0] - fm.drive_volts(target, P.seal_drag)[0]
    duty0 = fm.drive_volts(target, P.seal_drag + fm.vane_air_torque(target))[0] / 7.4
    corners = [(v, d) for v in (P.battery_low, P.battery_full) for d in (fm.DRAGS["low"], fm.DRAGS["high"])]
    fixed = [steady_rpm(duty0 * v, d) for v, d in corners]
    r.fixed_rpm, r.fixed_land = (min(fixed), max(fixed)), (land(min(fixed)), land(max(fixed)))
    r.table = []
    for release in (0.1, r.release, 2.5):
        for mode, label in MODES:
            lows, lands, amps = [], [], []
            for vbat, drag in corners:
                tr = simulate(mode, vbat, drag, release, duty0, target)
                during = [row for row in tr if row[3] > 0]
                pts = sorted(land(row[1]) for row in during[::10])
                lows.append(min(row[1] for row in during))
                lands += [pts[len(pts) // 10], pts[len(pts) * 9 // 10]]
                amps.append(max(row[2] for row in tr))
            row = dict(
                release=release, mode=mode, label=label, low=(min(lows), max(lows)), land=(min(lands), max(lands)), amps=max(amps)
            )
            r.table.append(row)
    r.loop_land = next(row["land"] for row in r.table if row["release"] == r.release and row["mode"] == "pi")
    r.boost_land = next(row["land"] for row in r.table if row["release"] == r.release and row["mode"] == "pi+ff")
    r.loop_low = next(row["low"] for row in r.table if row["release"] == r.release and row["mode"] == "pi")
    r.stall_torque = kt * (P.current_limit - P.motor_noload_a) * P.gear_ratio * P.gear_efficiency
    return r


if __name__ == "__main__":
    out = results()
    print(f"speed lost per N m at the disc, fixed duty: {out.droop:.0f} RPM; a round leaves in {out.release:.2f} s")
    print(
        f"firmware constants: {out.volts_per_rpm:.4f} V per RPM, offset {out.volts_offset:.2f} V, boost {out.boost_volts:.2f} V"
    )
    for row in out.table:
        print(
            f"  {row['release']:.2f} s  {row['label']:30} {row['low'][0]:4.0f} to {row['low'][1]:4.0f} RPM   "
            f"{row['land'][0]:.2f} to {row['land'][1]:.2f} m   {row['amps']:.2f} A"
        )
