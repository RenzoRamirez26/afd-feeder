#!/usr/bin/env python3
"""Places the signal tracks and saves them in routes.json, which gen_kicad.py writes into the board.

Run it after a part moves or a net changes:

    cad run hardware/pcb/route_board.py     # needs text-to-cad's `cad` (it fetches its own KiCad)
    python3 hardware/pcb/gen_kicad.py
    cad kicad_pcb drc hardware/pcb/afd_controller.kicad_pcb

The power tracks are not made here: they are drawn by hand in gen_kicad.py (hand_routes). This script writes a
copy of the board with those tracks alone into a temporary folder, has the router place the rest round them in the
order below, reads the result back and keeps what the router added. The routed copy is in the format of the KiCad
that cad runs (a nightly) and is thrown away; the board in this folder stays in KiCad 8's format.
"""
import json
import sys
import tempfile
from pathlib import Path

from cad.kicad import route

from cad import kicad_pcb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_kicad as gen  # noqa: E402, I001

BACK = {"B.Cu": 1, "F.Cu": 2}  # signals keep to the back; a millimetre on the front costs two
PLAN = (
    # the stepper's coils: 1 mm, on the back only, because the disc motor's pair crosses them on the front
    [{"net": n, "width": 1.0, "layers": ["B.Cu"], "vias": 0} for n in ("ST_1B", "ST_1A", "ST_2A", "ST_2B")]
    # short links between neighbours, before the long nets wall them in
    + [{"net": n, "width": 0.3} for n in ("RST_SLP", "SERVO_SIG", "DRV_VREF", "DRV_CS", "VBAT_SENSE")]
    # 3.3 V before the long signals: placed last it boxed two ground pins in, each left with one spoke to the pour
    + [{"net": "3V3", "width": 0.5}]
    + [{"net": n, "width": 0.3} for n in ("MOTOR_PWM", "MOTOR_CS", "MOTOR_DIR", "MOTOR_SLEEP", "DISC_TACH", "HALL",
                                           "STEP_EN", "STEP", "DIR", "MS1", "MS2", "HX_DT", "HX_SCK", "SDA", "SCL",
                                           "SERVO_PWM")]
)
VIA_COST = 10  # a via costs as much as 10 mm of track on the back. Of 27 plans tried (3.3 V first, early or last; via
# cost 4, 6 or 10; front cost 1.5, 2 or 3) this one passes DRC with the fewest vias


def key(a, b):
    return tuple(sorted(((round(a[0], 2), round(a[1], 2)), (round(b[0], 2), round(b[1], 2)))))


def main():
    nets = gen.collect_nets()
    with tempfile.TemporaryDirectory() as tmp:
        board = Path(tmp) / f"{gen.NAME}.kicad_pcb"
        board.write_text(gen.pcb(nets, router=False))
        (Path(tmp) / f"{gen.NAME}.kicad_pro").write_text(gen.project())
        with kicad_pcb.edit(str(board)) as b:
            routed = route(b, PLAN, layers=BACK, via_cost=VIA_COST)
            b.refill_zones()
        print("\n".join(routed.human_lines()))
        if routed.failed:
            raise SystemExit("not every connection was routed: routes.json is unchanged")
        drc = kicad_pcb.drc(str(board))  # on the copy, whose pours were just refilled
        errors = [line for line in drc.human_lines() if line.startswith("error")]
        if errors:
            raise SystemExit("\n".join(errors) + "\nDRC errors: routes.json is unchanged")
        hand = {key(a, b) for _, _, _, pts in gen.hand_routes() for a, b in zip(pts, pts[1:], strict=False)}
        saved = kicad_pcb.read(str(board))
        segments = []
        for t in saved.tracks:
            if t.arc:
                raise SystemExit("the router made an arc, which this script does not save")
            for a, b in zip(t.points, t.points[1:], strict=False):
                if key(a, b) not in hand:
                    segments.append([t.net, t.layer, round(t.width, 3), *(round(v, 3) for v in (*a, *b))])
        vias = [[v.net, round(v.at[0], 3), round(v.at[1], 3), round(v.diameter, 3), round(v.drill, 3)] for v in saved.vias]
    segments.sort()
    vias.sort()
    text = json.dumps({"segments": segments, "vias": vias}, separators=(",", ":"))
    (HERE / "routes.json").write_text(text.replace("],[", "],\n[") + "\n")
    print(f"routes.json: {len(segments)} segments, {len(vias)} vias")


if __name__ == "__main__":
    main()
