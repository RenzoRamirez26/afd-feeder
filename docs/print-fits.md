# Print fits (resin, Form 3L)

All printed parts are resin. Resin does not take press fits, so:

- Pins and threaded inserts are epoxied. The three 4 mm cross pins sit in 4.16 mm holes, 9 mm off the axis of the rod.
- Screws run in clearance holes 0.2 mm over size (`Kit.screw` in `cad/layout/rod_feeder.py`); threads are M3 heat-set
  inserts glued in, or the bought part's own threads (motors, load cell).
- The load cell (Adafruit 4540) has two tapped holes at each end, 5 and 20 mm from the end: an M4 pair at one end and
  an M5 pair at the other. Both mounts have 5.4 mm holes (a hole at 5 mm and a slot from 15 to 20 mm), so either end
  goes either way: use washers under the M4 screws. Try a screw in each end to find which is which.
- The wheel motor's gearbox has four M3 holes on a 28 mm circle, on the motor's diagonals, as drawn. Between them,
  on the same circle, are the heads of the gearbox's own four screws; the plate has a 6.8 mm relief for each, 3 mm deep.
  The drawing does not give the M3 holes' depth: probe one before choosing screw lengths (8 mm is drawn).
- The power switch (Honeywell 1TL1-2) sits in a pocket where the bay's outer wall steps out 6 mm: 16.7 x 29.4 mm for a
  body of 15.7 x 28.4 mm, so the switch cannot turn. Its body size is from distributors' listings: measure the switch
  before printing the top plate, and change `SWITCH` in `cad/layout/rod_feeder.py` if it differs. Put a sealing washer
  or an O-ring under its nut: the switch seals its own lever, not the hole. Mount it so that up is on.
- The charging jack (Switchcraft 721AU) goes in an 8.1 mm round hole. If it turns when the plug is pushed in, file
  the flat its bushing has into the hole, or bed the nut in a drop of glue.
- The disc motor's plate has M3 holes every 30° on a 31 mm circle; use the six that line up with the motor.
  Screws may go 3 mm into the gearbox face and no deeper.
- Four 6 x 3 mm magnets are glued into pockets in the underside of the disc's gear, flush, the same pole down on
  all four (an A3144 switches on a south pole: try one against the switch before gluing).
- The flywheel ring is not printed: it is laser cut from 4 mm stainless steel plate (304), 236 mm across with a
  200 mm bore and six 8.4 mm holes on a 218 mm circle (`FLY_*` in `cad/layout/rod_feeder.py`). It lies against the
  underside of the disc. Six bosses, 8 mm across and 3.8 mm tall, stand under the disc and centre it with 0.2 mm of
  play. Glue an M3 insert, 4 mm long, into each boss from below (drill the boss 4 mm; the hole must not come through
  the disc's top). Hold the ring with six M3 x 6 screws and 12 mm washers, with thread-locker. Deburr it: the
  feeder is handled from below. If the ring is left off, cut nothing: the bosses stay and do no harm.
- The shutter's arm is printed and screws to the servo's own horn with two M2 screws. The horn's holes are not in the
  model: lay the horn on the arm and drill through them.
- Bearings (6805-2RS) sit in pockets 0.06 mm over size, each open from one side so it can be fitted.
- Parts that slide over the rod have 0.1 to 0.15 mm on the radius.
- Gears: module 1.5, 0.15 mm backlash and 0.2 mm extra centre distance.

These are starting values. Measure the first prints and write the results here:

| Fit | Drawn | Measured | Keep or change |
|---|---|---|---|
| Rod in hub and base boss (25 mm) | +0.1 mm radius | | |
| 6805 bearing in the sleeve (37 mm) | +0.03 mm radius | | |
| Cross pin (4 mm) | +0.08 mm radius | | |
| M3 clearance hole | 3.2 mm | | |
| Wheel under the rim round an inlet slot | 0.3 mm (0.20 goes in, 0.35 does not) | | |
| Wheel's lands over its floor, between the two thrust rings | 0.3 mm (0.20 goes in, 0.35 does not) | | |
| Funnel mouth over the shutter | 0.3 mm (0.20 goes in, 0.35 does not) | | |
| Wheel slides between floor and rim | no rubbing | | |
| Shutter turns under the funnel mouth | no rubbing | | |
| Wheel gear mesh | 0.15 mm backlash | | |

## Fit test: print this first

`cad run cad/layout/fit_test.py` cuts six small pieces out of the real model and writes them to
`cad/exports/fit_test/` as STL files: 145 cm3 of resin in all. They show the three 0.3 mm gaps that feed lies
against. The sheet `cad/previews/rod_feeder_fit_test.png` numbers the pieces and lists what to try.

The same run writes `mouth_liner_24.stl`: an optional cup, 11 cm3, that drops into a funnel and narrows its mouth from
28 to 24 mm. It seats on the funnel's cone, so its mouth stays level with the funnel's. Four are needed, and only if
feed lands short (`docs/contract.md`). Print one first and use it for the drop test: 31 g of the largest pellet through
the funnel with and without it, twenty drops each, dry and damp, counting hang-ups.

- Keep supports off the faces that make the gaps: the underside of the top plate's rim, both faces of the wheel,
  the top of the wheel floor, the funnel's mouth and the top of the shutter.
- The post in the housing slice and the two inner feet on the tray slice are for the test only. They are not on the
  real parts.
- A slice cannot show whether a whole 180 mm wheel stays flat, and it does not test the 1 mm gap under the shutter.
  That gap depends on the height of the load cell: set it with a shim under the cell.
- If a gap is off, change the number in `cad/layout/rod_feeder.py` (`GAPS`) and print the slice again. If 0.3 mm cannot
  be held, the fallback is a wider gap with a felt or brush wiper.

## Hollow parts

Two parts are hollowed to save resin (about 0.6 L between them):

- **Hopper.** The four ridges and the skirt on its floor are shells with a 2.4 mm skin. Eight 6 mm holes in the
  underside let liquid resin drain and let the wash reach inside. Rinse through them until the wash runs clear, and
  let the inside dry before the final cure: resin left in a closed hollow can crack the part weeks later. The holes
  face the top plate once the hopper is screwed down, so feed cannot reach them.
- **Feed wheel.** Eight recesses open upward inside the pockets' radius, and eight open downward in the lands
  between pockets. They are open cups, so nothing is trapped. Both faces of the wheel still make 0.3 mm gaps:
  keep supports off the rims and the thrust rings.

The build volume is 335 x 200 x 300 mm. The hopper (296 mm tall) uses almost all of the height.
