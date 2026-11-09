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
