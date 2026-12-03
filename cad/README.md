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
