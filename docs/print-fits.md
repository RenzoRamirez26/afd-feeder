# Print fits (resin, Form 3L)

All printed parts are resin. Resin does not take press fits, so:

- Pins and threaded inserts are epoxied. The three 4 mm cross pins sit in 4.16 mm holes, 9 mm off the axis of the rod.
- Screws run in clearance holes 0.2 mm over size (`Kit.screw` in `cad/layout/rod_feeder.py`); threads are M3 heat-set
  inserts glued in, or the bought part's own threads (motors, load cell).
- The load cell's screws are drawn as M5 in 5.4 mm holes and slots, so an M4 cell fits too: use M4 screws with washers.
  Each end has a hole 5 mm from the bar's end and a slot from 15 to 20 mm, for cells with holes 10 or 15 mm apart.
- The wheel motor's gearbox is drawn with four M3 holes on a 28 mm circle. Four dimples at 45° between them mark
  where to drill if the holes of the part in hand sit the other way.
- The disc motor's plate has M3 holes every 30° on a 31 mm circle; use the six that line up with the motor.
  Screws may go 3 mm into the gearbox face and no deeper.
- Four 6 x 3 mm magnets are glued into pockets in the underside of the disc's gear, flush, the same pole down on
  all four (an A3144 switches on a south pole: try one against the switch before gluing).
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
