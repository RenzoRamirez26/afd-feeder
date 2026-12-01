# CAD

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

For 3/16" to 9/32" AquaMax pellets (Pond Fish 4000, Sport Fish 600). Built with the text-to-cad `cad` tool
(build123d): `cad run cad/metering/large_set.py`. STEP and STL files are in `cad/exports/metering/`.

| Part | Size | Notes |
|---|---|---|
| `rotor` | Ø190 × 90 mm | 6 through-pockets of about 310 cm³ (≈125 g at 0.45 g/cm³, 90 % fill). 8 mm D bore, no set screw: the D-flat drives it and it lifts straight off for a rotor swap. One 6 × 3 mm magnet per spoke. Exported cap-down, as it prints |
| `housing` | Ø196 × 96 mm | Floor with the outlet port (48°, r 48–92 mm), a 0.3 mm recess for 3M 5423 UHMW tape, the gearbox mount, 4 lid lugs with glued M3 inserts, and the Hall sensor pocket (TO-92, 1 mm of wall to the rotor) |
| `top_plate` | Ø196 × 5 mm | Inlet port opposite the outlet; two bosses with glued M3 inserts for the flap clamp at the inlet's exit edge |
| `flap_clamp` | 40 × 10 × 4 mm | Clamps a 1.5 mm TPU or rubber strip that pushes pellets back into the pocket instead of letting the spoke cut them |

Checks run: SLA print check (Form 3L volume 335 × 200 × 300) and FDM/PETG (Ultimaker 215 × 215 × 300) pass;
no interference between rotor, housing and lid. Resin use is about 0.88 L for the set, so PETG on the Ultimaker is
the cheaper first print.

**Measure before printing:** the gearbox face (assumed 22 mm pilot, 4 × M3 on a 28 mm circle; the product page does not
give it) and the D-flat depth (assumed 0.5 mm). Both are named constants at the top of the script.
