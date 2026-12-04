# CAD

## Rod layout (current design): `cad/layout/rod_feeder.py`

Four closed modules on one fixed hollow rod: hopper, metering with its electronics, spreader, base. Built with the
text-to-cad `cad` tool (build123d, `uv tool install cad`):

```
cad run cad/layout/rod_feeder.py          # builds the model and runs its checks
cad run cad/scripts/rod_feeder_cuts.py    # cuts it with five planes
cad run cad/layout/fit_test.py            # the fit-test pieces: checks them and writes cad/exports/fit_test/*.stl
python3 cad/scripts/rod_feeder_sheet.py   # draws the five sheets in cad/previews/ (rod_feeder_*.png)
```

The build stops if two parts share volume, if a weighed part comes within 0.9 mm of a fixed one, if a pocket could be
open to an inlet and an outlet at once, if the shutter linkage nears locking, if a gap that feed lies against is wide
enough for the smallest feed (0.5 mm), if a printed part is more than one piece, or if the disc's Hall switch is not
1.0 mm under its magnets. Five planted faults prove the first two checks, the gap check, the one-piece check and the
Hall switch check can fail. The motors, the servo, the load cell and the power parts (battery pack, regulator,
charging jack, toggle switch) are drawn as the named parts in `docs/contract.md`. Under the disc is a laser-cut
steel flywheel ring on six screws (`docs/print-fits.md`). The fit test also builds the
optional 24 mm mouth liner and stops if it does not seat in its funnel; a sixth planted fault proves that check. The numbers and their sources are in `docs/contract.md`.

### The four modules, their drawings and the exploded view

```
cad run cad/layout/modules.py             # hopper, metering, spreader, base and rod as models of their own
cad run cad/scripts/module_drawings.py    # docs/drawings/AFD_module_drawings.pdf, 12 A2 sheets
cad run cad/scripts/exploded_view.py      # the exploded view's edges and faces, into cad/previews/_exploded.*
python3 cad/scripts/exploded_sheet.py     # docs/drawings/AFD_exploded_view.svg, .pdf and .png
cad run cad/scripts/spreader_drive_view.py   # the spreader's drive, turning: 90 frames of edges, into cad/previews/
python3 cad/scripts/spreader_drive_film.py   # docs/drawings/AFD_spreader_drive.gif and .mp4, and a still (.svg, .png)
```

`modules.py` draws nothing new: it sorts the feeder's 120 parts into the module whose function made them and stops
if a part is in none or in two, or if the five together are not the whole feeder. Each module keeps its place on the
rod (z = 0 is the underside of the base). The models are in `cad/exports/modules/` as GLB files; the STEP files are
written beside them by the same command and are not kept in git.

| Module | Parts | Printed | Bought | Screws and pins | Size, mm | On the rod, z |
|---|---|---|---|---|---|---|
| Hopper | 7 | 3 | 0 | 4 | 194 x 211 x 306 | 241 to 547 |
| Metering and its electronics | 72 | 11 | 20 | 30 | 330 x 237 x 234 | 153 to 387 |
| Spreader | 18 | 4 | 8 | 6 | 240 x 240 x 99 | 62 to 161 |
| Base | 16 | 4 | 2 | 8 | 170 x 170 x 87 | 0 to 87 |
| Rod | 7 | 3 | 0 | 3 | 35 x 25 x 619, and its cable | 8 to 627 |

The drawing set has, for each module, one sheet with top, front, right and isometric views and one sheet for each
section through the rod's axis, with the main parts named; the rod is on one sheet. Views are projected from the
models and dimensions are measured from them. They give no tolerances, the outside views have no hidden lines, the
sections are not hatched, and cables are left off. Nothing has been built from them.

The exploded view pulls the feeder apart along the rod in 27 levels (`LEVELS` in `modules.py`), in three columns so
the sheet stays readable. It is about one thing, the path a portion of feed takes: the parts the feed touches in navy
with flat tints, every other part in grey, and the feed itself as a see-through amber band from the fill cap to the
spreader's vanes, with a numbered lowercase label and one line of facts for each level. It is all vector, in named layers, so it opens in Illustrator or Inkscape with every line
editable. The style, the decisions behind it and its pass/fail checklist are in
[`docs/design/exploded_view.md`](../docs/design/exploded_view.md); the first version is kept beside it as
`AFD_exploded_view_v1` and `_v2`.

The second step is plain Python: it needs `numpy`, `opencv-python-headless` and `pillow`, `rsvg-convert` for the
PDF and PNG, and the Inter font (without Inter it estimates label widths and says so).

![Exploded view](../docs/drawings/AFD_exploded_view.png)

The animation shows the spreader's drive: the disc motor's pinion (16 teeth) turns the sleeve gear (48 teeth), and the
disc, its vanes and the flywheel ring turn with it round the fixed rod. The cover and the disc are lifted along the
rod so the gears show. One loop is half a turn of the disc in 90 frames, played about 20 times slower than the 165 RPM
the firmware holds. The film script stops unless the loop joins without a jump and the teeth of the two gears never
overlap. It also needs `ffmpeg`. Each of the two steps takes about five minutes.

![Spreader drive](../docs/drawings/AFD_spreader_drive.gif)

![Sections](previews/rod_feeder_sections.png)
![Plans](previews/rod_feeder_plans.png)
![Power](previews/rod_feeder_power.png)
![Gaps](previews/rod_feeder_gaps.png)

### Fit test

Six slices of the real parts, to print before the 180 mm parts (`docs/print-fits.md` says what to try):

![Fit test](previews/rod_feeder_fit_test.png)

The scripts below are the earlier mock-ups and the pocket valve (`cad/metering/large_set.py`), which the rod layout
supersedes.

## Earlier parts

Parametric parts written as CadQuery scripts. Every dimension is a named value at the
top of its script; change it and re-run to regenerate the STEP (for Shapr3D or Fusion 360)
and STL (for a slicer). Units are millimetres.

```
pip install cadquery
python scripts/flinger_disc_mockup.py     # -> scripts/output/AFD_flinger_disc_mockup.step/.stl
python scripts/valve_plate_mockup.py
python scripts/funnel_mockup.py
python scripts/flinger_disc_drawing.py    # dimensioned drawing (needs matplotlib)
python scripts/afd_parts.py               # early sample parts: 200 mm discs, small valve, bracket
```

After regenerating, copy the files you want to keep from `scripts/output/` into `exports/`
and commit them. `scripts/output/` itself is ignored by git.

## Parts

| Script | Part | State |
|---|---|---|
| flinger_disc_mockup.py | Scatter disc, 350 mm, 5 backward-curved vanes, 10 mm base | mockup |
| valve_plate_mockup.py | Valve rotor plate, 340 mm, four 40° wedge ports | mockup; ports must narrow to ~22° per the model |
| funnel_mockup.py | Four-outlet funnel, 350 mm top, 30 mm outlets at 87.5 mm radius | mockup; centre slope likely too shallow |
| flinger_disc_drawing.py | Orthographic drawing of the disc, 1:2.5 on 11x17 | current |
| afd_parts.py | First sample parts at smaller scale | superseded |

## Not yet modelled

- Fixed lower valve plate (four 30 mm drops offset 45° from the funnel outlets)
- Central support cylinder with bearing seat
- Housing, hopper lid, electronics enclosure
- Motor mounts for the chosen valve motor (NEMA 17 or 28BYJ-48)
- Load cell mount in the suspension load path
- Split lines and alignment features for the 350 mm parts (printer bed is 220 to 256 mm)

## Metering section, large rotor set (`cad/metering/large_set.py`)

For 3/16" to 9/32" AquaMax pellets (Pond Fish 4000, Sport Fish 600). Rim-driven (layout B, decided 2026-12-01).
Built with the text-to-cad `cad` tool (build123d, installed with `uv tool install cad`): `cad run cad/metering/large_set.py`.
STEP and STL files are in `cad/exports/metering/`; the assembly preview is `cad/previews/metering_large_assembly.png`.

| Part | Size | Notes |
|---|---|---|
| `rotor` | Ø184 (Ø190.5 over the gear teeth) × 98 mm | 6 through-pockets of about 310 cm³ (≈125 g at 0.45 g/cm³, 90 % fill). 125-tooth module-1.5 gear band on the rim with a 45° print skirt, 608ZZ bearing in the hub, one 6 × 3 mm magnet per spoke. Exported cap-down, as it prints |
| `pinion` | 18 teeth, 10.1 mm face | On the gearbox's 8 mm D shaft. 125/18 = 6.94:1 on top of the 5.18:1 gearbox (36:1 total) |
| `housing` | Ø196.5 × 106 mm, 231 mm long with the motor tab | 7 mm floor with the outlet port, a 0.3 mm recess for 3M 5423 UHMW tape and a boss for the 8 × 30 mm dowel axle; pinion window in the wall; motor tab with gearbox mount; lid lugs; Hall sensor pocket |
| `top_plate` | Ø196.5 × 5 mm | Inlet port opposite the outlet; two bosses for the flap clamp |
| `chute` | 115 × 110 × 89 mm | 40° duct from the off-centre outlet to a spout on the feeder's centre line, onto the disc. Screws to four glued inserts in the floor |
| `flap_clamp` | 40 × 10 × 4 mm | Clamps the 1.5 mm TPU or rubber anti-pinch strip |

Gear check at the motor's stall torque (1.9 N·m, a hard jam): 141 N on the teeth, Lewis bending stress 30 MPa in
the pinion and 20 MPa in the rim gear, against about 46–50 MPa for Tough 2000 resin or PETG. The pinion is the
intended weak point: a 6 cm³ part, cheap to reprint, that protects the gearbox and the rotor.

Checks run: SLA print check (Form 3L volume 335 × 200 × 300) and FDM/PETG (Ultimaker 215 × 215 × 300); no overlap
between housing, rotor, pinion, lid and chute. The rotor passes with zero overhangs, but the checker's self-intersection
pass stops at 1000 faces and the gear has about 2500, so that pass is reported as not run. The chute needs supports
under its sloped floor; print it flange-down. The gear mesh was checked at one rotor position.

**Measure before printing:** the gearbox face (assumed 22 mm pilot, 4 × M3 on a 28 mm circle) and the D-flat depth
(assumed 0.5 mm). Both are named constants at the top of the script.

## License

The CAD model, its scripts and its exports are licensed under [CERN-OHL-P-2.0](../LICENSES/CERN-OHL-P-2.0.txt).
Copyright (c) 2026 Lorenzo Ramirez and Ramon Reyes.
