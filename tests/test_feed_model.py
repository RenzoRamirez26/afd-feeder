"""
Checks the feed delivery model (docs/model/feed_model.py) against answers known another way:
closed-form cases, independent step-by-step integrations, and simple conservation and ordering rules.
"""

import importlib.util
import math
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")  # the model needs numpy and matplotlib (requirements.txt);
pytest.importorskip("matplotlib")  # where CI installs neither, these tests are skipped

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("feed_model", ROOT / "docs/model/feed_model.py")
m = importlib.util.module_from_spec(spec)
sys.modules["feed_model"] = m  # disc_drive.py imports the model by this name: give it this copy
sys.path.insert(0, str(ROOT / "docs/model"))
spec.loader.exec_module(m)


def test_constants_come_from_the_cad_and_firmware():
    assert m.CAD["DISC_R"] == 120 and m.CAD["CONE_R"] == 60
    assert m.CAD["VANE_LAG_DEG"] == -25, "the vanes lead the radius: trailing vanes left gaps between four arcs"
    assert m.CAD["PORT_R"] == 66 and m.CAD["PORT_D"] == 28, "28 mm mouths: slow enough to drive, even enough round the ring"
    assert m.CAD["LINER_D"] == 24 and m.LINER_MOUTH == 0.024, "the optional liners narrow the mouths to 24 mm"
    assert m.P.gear_ratio == 3, "the disc turns a third as fast as the motor's shaft"
    assert m.CAD["PELLET_MIN"] == 0.5 and m.CAD["PELLET_MAX"] == 3.0
    assert m.FW["ROTOR_POCKETS"] == 8 and m.FW["ROUND_GAP_S"] == 120
    assert m.P.round_grams == 123 and m.P.step_grams == pytest.approx(12.4)
    assert m.index_seconds() == pytest.approx(28778 / 8 * 300e-6)
    assert m.turns_per_round() == 10


def test_step_weight_matches_the_slot_the_cad_draws():
    # four pockets, each one slot of the wheel, at the CAD's own bulk density and fill
    r_in, r_out, theta = m.slot_geometry()
    pocket_cm3 = 0.5 * (r_out**2 - r_in**2) * theta * m.CAD["WHEEL_H"] / 1000 * 1e6
    step = 4 * pocket_cm3 * m.CAD["BULK_DENSITY"] * m.CAD["FILL"]
    assert step == pytest.approx(m.P.step_grams, abs=0.1)


def test_straight_vane_without_friction_matches_the_textbook_answer():
    # with mu = 0 on a flat disc the pellet follows r = r0 cosh(w t): exit time and speed are closed-form
    rpm, r0, big_r = 200.0, 0.06, 0.12
    w = rpm * 2 * math.pi / 60
    t, vr, vt, carried = m.vane_exit(rpm, r0, mu=0.0, lag_deg=0.0, r_exit=big_r, cone=False)
    assert t == pytest.approx(math.acosh(big_r / r0) / w, rel=1e-4)
    assert vr == pytest.approx(w * math.sqrt(big_r**2 - r0**2), rel=1e-4)
    assert vt == pytest.approx(w * big_r)
    assert carried == pytest.approx(w * t)  # a straight vane carries the pellet round exactly as far as the disc turns


@pytest.mark.parametrize(("rpm", "mu", "r0"), [(120, 0.47, 0.07), (200, 0.47, 0.066), (300, 0.6, 0.09), (150, 0.3, 0.07)])
def test_straight_vane_with_friction_matches_an_independent_integration(rpm, mu, r0):
    # integrate r'' = w^2 r - mu g - 2 mu w r' in small steps, with no use of the model's integrator
    w = rpm * 2 * math.pi / 60
    r, v, t, dt = r0, 0.0, 0.0, 1e-6
    while r < 0.118:
        a = w * w * r - mu * m.G - 2 * mu * w * v
        v += a * dt
        r += v * dt
        t += dt
    t_model, vr_model, _, _ = m.vane_exit(rpm, r0, mu=mu, lag_deg=0.0, cone=False)
    assert t_model == pytest.approx(t, rel=2e-3)
    assert vr_model == pytest.approx(v, rel=2e-3)


@pytest.mark.parametrize(("rpm", "mu", "lag"), [(200, 0.47, 25.0), (150, 0.35, 25.0), (250, 0.47, -25.0), (200, 0.3, 40.0)])
def test_leaning_vane_matches_an_independent_integration(rpm, mu, lag):
    # the same piecewise rule, stepped directly: on the vane when it has to push, straight out when it would pull
    w, b, r0 = rpm * 2 * math.pi / 60, math.radians(lag), 0.07
    cb, sb = math.cos(b), math.sin(b)
    r, t, dt = r0, 0.0, 1e-6
    v = w * r0 * math.copysign(1, lag) * max(math.sin(abs(b)) - mu * math.cos(abs(b)), 0.0) * cb
    while r < 0.118:
        push = 2 * w * v / cb - w * w * r * sb
        sign = 1.0 if v >= 0 else -1.0
        a = (w * w * r * cb - mu * push * sign - mu * m.G * sign) * cb if push > 0 else w * w * r - mu * m.G * sign
        v += a * dt
        r += v * dt
        t += dt
    t_model, vr_model, vt_model, carried = m.vane_exit(rpm, r0, mu=mu, lag_deg=lag, cone=False)
    assert t_model == pytest.approx(t, rel=3e-3)
    assert vr_model == pytest.approx(v, rel=3e-3)
    assert vt_model == pytest.approx(w * 0.118 - v * math.tan(b), rel=3e-3)
    assert carried == pytest.approx(w * t - math.tan(b) * math.log(0.118 / r0), rel=3e-3, abs=1e-3)


def test_a_trailing_vane_throws_less_far_round_than_a_leading_one():
    trailing = m.vane_exit(200, 0.066, lag_deg=25.0)  # the lean is given: this must not depend on the CAD's
    straight = m.vane_exit(200, 0.066, lag_deg=0.0)
    leading = m.vane_exit(200, 0.066, lag_deg=-25.0)
    assert trailing[2] < straight[2] < leading[2]  # speed along the rim
    assert straight[2] == pytest.approx(200 * 2 * math.pi / 60 * m.P.vane_end)


def test_pellet_inside_the_dead_zone_of_the_flat_disc_does_not_move():
    rpm = 100.0
    edge = m.dead_zone_radius(rpm, mu=0.47)
    assert m.vane_exit(rpm, edge * 0.9, mu=0.47, lag_deg=0.0, cone=False) is None  # a straight vane adds no hold
    assert m.vane_exit(rpm, edge * 1.1, mu=0.47, lag_deg=0.0, cone=False) is not None
    assert m.vane_exit(rpm, edge * 1.1, mu=0.47, lag_deg=-25.0, cone=False) is None  # a leading vane holds it longer
    assert m.rpm_start(edge, mu=0.47) == pytest.approx(rpm)


def test_the_cone_sheds_pellets_at_any_speed():
    assert m.P.cone_deg > m.P.slide_deg
    assert m.vane_exit(30.0, 0.04) is not None  # on the cone, far below the speed the flat disc needs
    assert m.vane_exit(30.0, 0.066) is None  # on the flat at the same speed


def test_arrays_give_the_same_answers_as_single_pellets():
    r0 = np.array([0.045, 0.066, 0.088])
    mu = np.array([0.40, 0.47, 0.55])
    t, vr, vt, carried = m.vane_exit(220, r0, mu)
    for k in range(3):
        one = m.vane_exit(220, float(r0[k]), float(mu[k]))
        assert (t[k], vr[k], vt[k], carried[k]) == pytest.approx(one, rel=1e-9)


def test_flight_without_drag_is_a_parabola():
    dx, dy = m.flight(2.0, 3.0, 0.3, cd=0.0)
    t = math.sqrt(2 * 0.3 / m.G)
    assert float(dx) == pytest.approx(2.0 * t, rel=1e-4)
    assert float(dy) == pytest.approx(3.0 * t, rel=1e-4)


@pytest.mark.parametrize("d", [0.0005, 0.002, 0.003])
def test_flight_with_drag_matches_an_independent_integration(d):
    # step the drag equations directly, in all three directions, with no use of the model's integrator
    vx, vy, vz, x, y, z, dt = 1.4, 2.5, 0.0, 0.0, 0.0, 0.3, 1e-6
    mass, area = m.pellet_mass_area(d)
    while z > 0:
        speed = math.sqrt(vx * vx + vy * vy + vz * vz)
        k = 0.5 * m.AIR_DENSITY * float(m.drag_cd(speed, d)) * area / mass
        vx, vy, vz = vx - k * speed * vx * dt, vy - k * speed * vy * dt, vz - (m.G + k * speed * vz) * dt
        x, y, z = x + vx * dt, y + vy * dt, z + vz * dt
    dx, dy = m.flight(1.4, 2.5, 0.3, d=d)
    assert float(dx) == pytest.approx(x, rel=2e-3)
    assert float(dy) == pytest.approx(y, rel=2e-3)


def test_drag_coefficient_follows_the_ball_curve():
    # a smooth ball: about 1.1 at Reynolds 100 and 0.44 above 1000 (Schiller and Naumann)
    assert float(m.drag_cd(100 * m.AIR_VISCOSITY / 0.001, 0.001, shape=1.0)) == pytest.approx(1.09, abs=0.02)
    assert float(m.drag_cd(5000 * m.AIR_VISCOSITY / 0.003, 0.003, shape=1.0)) == pytest.approx(0.44)
    assert float(m.drag_cd(3.0, 0.002)) == pytest.approx(m.P.drag_shape * float(m.drag_cd(3.0, 0.002, shape=1.0)))


def test_drag_shortens_the_throw_and_small_feed_lands_closer():
    no_drag = m.landing_radius(250, cd=0.0)
    drag = m.landing_radius(250)
    assert drag < no_drag
    assert m.landing_radius(250, density=1500) > drag
    by_size = [m.landing_radius(250, d=d) for d in m.SIZES]
    assert by_size == sorted(by_size)


def test_landing_distance_grows_with_speed_and_height():
    radii = [m.landing_radius(rpm) for rpm in (100, 150, 200, 250, 300)]
    assert radii == sorted(radii)
    assert m.landing_radius(200, height=0.5) > m.landing_radius(200, height=0.2)


def test_speed_for_a_radius_is_the_inverse_of_landing_radius():
    for target in (0.4, 0.6, 0.8):
        rpm = m.rpm_for_radius(target)
        assert m.landing_radius(rpm) == pytest.approx(target, abs=2e-3)
    for d in (0.0016, 0.003):
        assert m.landing_radius(m.rpm_for_radius(d=d), d=d) == pytest.approx(m.P.r_target, abs=2e-3)
    assert m.rpm_for_radius(5.0) is None  # no disc speed throws a pellet 5 m


def test_the_target_is_midway_and_inside_the_motor_range():
    assert m.P.r_target == pytest.approx(m.P.tank_radius / 2)
    for h in (0.2, 0.3, 0.4, 0.5):
        assert m.P.rpm_min <= m.rpm_for_radius(height=h) <= m.P.rpm_max
    assert m.rpm_for_radius(height=0.5) < m.rpm_for_radius(height=0.2)  # higher up, a slower disc reaches as far


def test_pellets_start_to_move_where_the_search_says():
    rpm = m.rpm_moves()
    assert m.vane_exit(rpm * 1.02, m.P.drop_radius) is not None
    assert m.vane_exit(rpm * 0.98, m.P.drop_radius) is None


def test_trailing_vanes_leave_four_arcs_and_leading_vanes_fill_the_ring(monkeypatch):
    x, y, radius = m.ring(205, n=3000, seed=3, lag_deg=25.0)
    assert radius.min() > m.P.disc_radius  # everything leaves the disc
    counts, _ = np.histogram(np.degrees(np.arctan2(y, x)) % 360, bins=36, range=(0, 360))
    again = np.roll(counts, 9)  # four drop points: the pattern repeats every quarter turn
    assert np.corrcoef(counts, again)[0, 1] > 0.9
    assert m.share_of_circle(x, y) < 0.8 and m.thinnest_direction(x, y) < 0.1
    # 20,000 pellets: with 3,000 the thinnest direction scatters by 8 points either way, which once passed for a result
    x, y, radius = m.ring(165, n=20000, seed=3, lag_deg=-25.0)
    drawn = m.thinnest_direction(x, y)
    assert m.share_of_circle(x, y) == 1.0 and drawn > 0.45, "28 mm mouths: every direction gets at least half a share"
    assert radius.max() < m.P.r_limit  # and nothing near the wall
    monkeypatch.setattr(m.P, "drop_d", m.WIDE_MOUTH)  # wider mouths spread each drop point's feed more evenly ...
    x, y, radius = m.ring(165, n=20000, seed=3, lag_deg=-25.0)
    assert m.share_of_circle(x, y) == 1.0 and m.thinnest_direction(x, y) > max(0.65, drawn + 0.1)
    monkeypatch.setattr(m.P, "drop_d", m.LINER_MOUTH)  # ... and the liners' narrower ones less
    x, y, radius = m.ring(165, n=20000, seed=3, lag_deg=-25.0)
    assert 0.3 < m.thinnest_direction(x, y) < drawn - 0.05


def test_share_of_circle_on_known_patterns():
    angles = np.radians(np.arange(0, 360, 0.5) + 0.25)
    assert m.share_of_circle(np.cos(angles), np.sin(angles)) == 1.0
    half = angles[angles < math.pi]
    assert m.share_of_circle(np.cos(half), np.sin(half)) == pytest.approx(0.5)
    assert m.thinnest_direction(np.cos(angles), np.sin(angles)) == pytest.approx(1.0)
    assert m.thinnest_direction(np.cos(half), np.sin(half)) == 0.0


def test_feed_budget_round_trip():
    grams = m.grams_per_feeding(100, 1.0)  # 200 fish x 100 g x 1 % x 7 days / 4 feedings
    assert grams == pytest.approx(350)
    assert m.pct_bw_for_rounds(grams / m.P.round_grams, 100) == pytest.approx(1.0)


def test_slot_flow_drops_for_larger_pellets_and_fills_a_pocket_in_time():
    flows = [m.slot_flow_kg_s(d) for d in m.SIZES]
    assert flows == sorted(flows, reverse=True) and flows[-1] > 0
    assert m.P.step_grams / 4 / 1000 / flows[-1] < m.index_seconds()
    assert m.slot_circle() * 1000 == pytest.approx(14.1, abs=0.1)  # the CAD reports the same circle


def test_tray_empties_inside_the_time_the_shutter_is_open_but_not_all_at_once():
    times = [m.P.round_grams / 4 / 1000 / m.hole_flow_kg_s(d) for d in m.SIZES]
    assert max(times) < m.FW["RELEASE_MS"] / 1000 / 3
    assert min(times) > 0.25, "a round that leaves faster than this takes the disc's speed with it"


def test_sway_limit_round_trip():
    limit = m.max_sway_deg(313, 2.0)
    assert m.sway_error_fraction(limit) * 313 == pytest.approx(2.0)


def test_counter_turn_conserves_angular_momentum():
    rpm = m.counter_turn_rpm(300.0)
    feeder = (m.P.feeder_mass_empty - m.P.disc_mass - m.P.ring_mass) * m.P.feeder_gyration**2
    assert rpm * feeder == pytest.approx(300.0 * m.disc_inertia())
    assert m.counter_turn_rpm(300.0, feed_kg=3.1) < rpm  # a full hopper turns more slowly


def test_report_and_plots_are_written(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HERE", tmp_path)
    monkeypatch.setattr(m, "OUT", tmp_path / "output")
    res = m.results()
    m.plots(res)
    m.write_report(res)
    text = (tmp_path / "RESULTS.md").read_text()
    assert "ASSUMPTION" in text and "Measure these first" in text and "lands in a full ring" in text
    assert "## 6. Disc drive" in text and "speed loop" in text and "when an estimate is wrong" in text
    for name in ("landing_vs_speed.png", "tank_coverage.png", "feed_budget.png"):
        assert (tmp_path / "output" / name).stat().st_size > 10_000


# ---- disc drive: the motor, its gears, and the firmware's speed loop --------------------------------------------
@pytest.fixture(scope="module")
def drive():
    import disc_drive

    return disc_drive, disc_drive.results()


def test_motor_model_reproduces_the_makers_six_volt_figures():
    ohm, ke, kt = m.motor()
    assert (6.0 - 0.15 * ohm) / ke / m.RPM == pytest.approx(800, rel=0.05)  # Pololu: 800 RPM with no load at 6 V
    assert 6.0 / ohm == pytest.approx(3.0, rel=0.10)  # and 3.0 A stalled
    assert 0.7 < kt / ke < 0.9, "the gearbox's loss, as a share of an ideal motor's torque"


def test_drive_volts_and_drive_torque_are_inverses():
    volts, amps = m.drive_volts(165.0, 0.07)
    torque, amps_back = m.drive_torque(165.0, volts)
    assert torque == pytest.approx(0.07) and amps_back == pytest.approx(amps)
    assert m.drive_torque(0.0, 8.4, limit=m.P.current_limit)[1] == m.P.current_limit  # a jam sits at the driver's limit


def test_one_round_takes_about_all_the_printed_discs_angular_momentum_and_a_third_with_the_ring():
    share = m.round_momentum_share(165.0)
    assert share == pytest.approx(0.3, abs=0.08)
    assert share * m.disc_only_inertia() / m.printed_disc_inertia() == pytest.approx(1.0, abs=0.2)
    assert m.P.ring_mass == pytest.approx(0.39, abs=0.03) and m.ring_inertia() > 2 * m.printed_disc_inertia()


def test_the_motor_has_speed_in_hand_on_a_low_battery_with_stiff_bearings():
    assert m.disc_top_rpm(m.P.battery_low, m.DRAGS["high"]) > 1.15 * m.FW["DISC_RPM"]
    assert m.P.rpm_max == pytest.approx(m.disc_top_rpm(m.P.battery_low))


def test_firmware_drive_constants_are_the_models(drive):
    _, d = drive
    assert m.FW["DISC_RPM"] == pytest.approx(m.rpm_for_radius(), abs=3), "config.h runs the disc at the model's speed"
    assert m.FW["DISC_VOLTS_PER_RPM"] == pytest.approx(d.volts_per_rpm, rel=0.03)
    assert m.FW["DISC_VOLTS_OFFSET"] == pytest.approx(d.volts_offset, rel=0.05)
    assert m.FW["DISC_BOOST_VOLTS"] == pytest.approx(d.boost_volts, rel=0.15)
    assert m.FW["DISC_MAGNETS"] == m.CAD["DISC_MAGNETS"], "the firmware counts the magnets the gear has"
    idle = m.drive_volts(m.FW["DISC_RPM"], m.DRAGS["high"] + m.vane_air_torque(m.FW["DISC_RPM"]))[1]
    assert idle < m.FW["MOTOR_JAM_AMPS"] < m.P.current_limit, "holding the speed must read below a jam, and a jam below the limit"
    assert idle < m.FW["MOTOR_JAM_AMPS"] < m.P.current_limit, "holding the speed reads below a jam, and a jam below the limit"
    assert m.FW["MOTOR_DUTY_MAX"] == 100, "holding the speed on a low battery with stiff bearings takes over 80 %"


def test_fixed_duty_misses_and_the_firmware_holds(drive):
    _, d = drive
    assert d.fixed_land[1] - d.fixed_land[0] > 0.3, "battery and bearing drag move a fixed duty's landing point"
    assert d.fixed_round_land[1] - d.fixed_round_land[0] > 0.4, "and a round leaving moves it further"
    assert not d.cancelled, "the firmware throws every round inside the range it is built for"
    assert 0.50 < d.boost_land[0] and d.boost_land[1] < 0.66, "the firmware keeps the round near midway (0.61 m)"
    assert d.boost_low[0] > 0.8 * m.FW["DISC_RPM"], "the same floor the PC harness checks"
    assert d.loop_land[0] < d.boost_land[0], "the boost earns its place"
    dump = next(row for row in d.table if row["release"] == 0.1 and row["mode"] == "fw")
    assert dump["low"][0] > 0.75 * m.FW["DISC_RPM"], "with the ring, even a round dumped in 0.1 s leaves the disc its speed"
    assert max(row["amps"] for row in d.table) <= m.P.current_limit + 1e-9


def test_the_firmware_does_not_overshoot_and_opens_the_shutter_only_when_settled(drive):
    dd, d = drive
    assert d.peak_rpm < 1.12 * m.FW["DISC_RPM"], "the same ceiling the PC harness checks"
    assert d.open_s[1] < m.FW["DISC_SPINUP_TIMEOUT_MS"] / 1000 - 1.0, "the settle wait leaves room before the spin-up limit"
    for vbat in (m.P.battery_low, m.P.battery_full):
        run = dd.firmware_round(vbat, m.P.seal_drag, d.release)
        at_open = next(rpm for t, rpm, *_ in run.rows if t >= run.t_open)
        assert at_open == pytest.approx(m.FW["DISC_RPM"], rel=0.06)
        assert run.t_open >= (m.FW["MOTOR_RAMP_MS"] + m.FW["DISC_SETTLE_MS"]) / 1000


def test_the_firmware_with_wrong_estimates(drive):
    dd, d = drive
    assert m.STIFF_DRAG in d.drag_ok, "bearings half again as stiff as the range: the round still goes out"
    assert d.stiff_land[0] < d.stiff_land_high[0], "and a higher current limit brings it back toward midway"
    assert d.bare_ok and d.dead_ok, "the same constants throw every round with the ring left off"
    assert d.bare_land[0] > 0.48 and d.bare_land[1] < 0.66 and d.bare_low < d.boost_low[0], "the ring holds the speed better"
    bare = dd.firmware_round(m.P.battery_low, m.DRAGS["high"], 0.1, inertia=m.printed_disc_inertia() / m.disc_only_inertia())
    assert dd._summary(bare.rows)[0] < 0.7 * m.FW["DISC_RPM"], "without it, a round dumped in 0.1 s takes the disc's speed"
    stalled = dd.firmware_round(m.P.battery_full, 2 * d.stall_torque, d.release)
    assert stalled.cancelled == "jam" and stalled.t_open is None, "drag beyond the motor's torque at the limit is a jam"
    blind = dd.firmware_round(7.4, m.P.seal_drag, d.release, dead_tach=True)
    assert blind.open_loop and blind.t_open == pytest.approx((m.FW["MOTOR_RAMP_MS"] + m.FW["DISC_TACH_WAIT_MS"]) / 1000, abs=0.05)


def test_the_simulation_settles_where_the_steady_state_says(drive):
    dd, _ = drive
    duty0 = m.drive_volts(165.0, m.P.seal_drag + m.vane_air_torque(165.0))[0] / 7.4
    trace = dd.simulate("open", 8.4, m.DRAGS["low"], 0.68, duty0, 165.0)
    ramp = m.FW["MOTOR_RAMP_MS"] / 1000
    before_release = [rpm for t, rpm, _, flow in trace if ramp + 2.3 < t < ramp + 2.5 and not flow]
    assert before_release[-1] == pytest.approx(m.disc_top_rpm(duty0 * 8.4, m.DRAGS["low"]), abs=1.5)
