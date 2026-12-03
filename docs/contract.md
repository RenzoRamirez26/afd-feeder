# Design contract: AFD feeder, rod layout

What the design must do, and where each number comes from. Sources: **user** (the team or the DSU staff said so),
**datasheet**, **measured** (from the CAD solids or a test), **ASSUMPTION** (a guess to replace with a measurement).
The model is `cad/layout/rod_feeder.py`; it asserts the numbers marked *checked*.

## Job

| Item | Value | Source |
|---|---|---|
| Tank | 2,500 gal, about 8 ft across and 4 ft deep | user |
| Fish | about 200 per tank. The facility keeps bass, tilapia, catfish and grass carp, and also crawfish and shrimp | user |
| Feed | Purina AquaMax. The largest pellet used was about 1.5 to 2 mm, for every fish including the bass | user (Ramon) |
| Feed, likely product | Fingerling Starter 300 (1/16 in = 1.6 mm, sinks) or Grower 400 (3/32 in = 2.4 mm, about half floats) | Purina's size list; the bag's name is not confirmed |
| Design range | feed from 0.5 mm (fry crumble) to 3 mm | user |
| Feedings | Sun, Mon, Wed, Fri at 08:00; half a bucket each (bucket 4 in across, 8 in tall) | user |
| Half a bucket | 0.37 kg = 3 rounds of 123 g | measured bucket size, ASSUMPTION bulk density 0.45 g/cm3 |
| Refill | every Thursday, always to the same mark; supervisors top up before holidays | user |
| Printing | resin only, Form 3L, 335 x 200 x 300 mm | user |

## Layout

| Item | Value | Source |
|---|---|---|
| Modules | hopper; metering and its electronics; spreader; base with the disc's motor and driver | user (sketches, 2026-12-02) |
| Rod | fixed, hollow, carries all four modules; hangs from its top; cables inside. 25 mm with a 12 mm bore. Resin for the prototype, metal for the final build | user; sizes ASSUMPTION |
| Nothing in the open | motors, gears, boards, load cell and cables are inside housings; both bays sealed with a gasket and a screwed lid | user |
| Power | battery: two 18650 cells in series, in the sealed electronics bay on a shelf above the board, with its protection board and fuse. The 5 V regulator is on the controller board. No cable comes in from outside | user; carrier board README |
| Charging port and switch | near the top of the bay's outer wall, the port above the switch, both facing sideways under a hood (a sloping roof and two cheeks that reach 12 mm below the switch). The port has a rubber cap on a tether | user (a hooded port at the top; not facing down, because of splash); sizes ASSUMPTION |
| Cables | twelve, all drawn and checked for clashes: board to wheel motor (channel); one five-core cable from the board to the base (channel, rod bore), which splits there to the disc motor and to the disc's Hall switch; board to load cell and to servo (chase); board to the wheel's Hall switch (side groove of the channel); and five inside the electronics bay | measured, *checked* |
| Cross pins | three 4 x 35 mm pins through the rod's wall, 9 mm off its axis, so the 12 mm bore stays clear for cables | measured, *checked* |
| Electronics bay | 40 mm deep inside the walls less 5: the ESP32 stands about 20 mm off the 100 x 80 mm board on its sockets | carrier board README; ESP32 height ASSUMPTION |
| Height | 627 mm to the top of the hanging eye; 240 mm across the disc | measured |
| Clashes | none among 114 parts (25 printed, 45 screws and pins, bought parts), teeth included | measured, *checked* |
| Print fit | all 25 printed parts fit the Form 3L, and each is one connected piece; the upper rod length prints tilted | measured, *checked* |

## Metering

| Item | Value | Source |
|---|---|---|
| Method | by weight: the wheel turns until the tray holds the round, then the shutter releases it | user |
| Feed wheel | 20 mm thick, 8 pockets, 10 deg slots from 58 to 88 mm radius | measured |
| One pocket / one 45 deg turn | 3.1 g / 12.4 g at 0.45 g/cm3 and 90 % fill | measured volume; ASSUMPTION density and fill |
| One round | about 10 turns of the wheel, about 30 s; rounds landed between 121 and 125 g | firmware run on a PC with simulated hardware, not on the feeder |
| No straight-through path | 2 x 10 deg + 2 x 3 deg seal <= 45 deg; the lands cover 12.5 deg each side of a pocket | *checked* |
| Slot width | a 14 mm circle fits: 4.7 widths of a 3 mm pellet (rule used: 3 for a slot) | measured, *checked*; rule is an ASSUMPTION to test |
| Funnel mouths below the tray | 24 mm = 8 widths of a 3 mm pellet, at 66 mm radius (55 % of the disc). Small on purpose: a round then leaves in 0.5 to 0.7 s instead of 0.1 s, slowly enough for the disc's motor to keep its speed | measured, *checked*; the times are from a hopper-flow formula, to test |
| Holes in the housing floor | 30 mm, 4 mm wider than the shutter's holes. Each has a collar that rises to 1 mm under the shutter and thins to 0.6 mm at the top, and a spout below | measured, *checked* |
| Gaps beside resting feed | 0.3 mm each: the wheel's lands to its floor (the wheel rides on two thrust rings that tall, one at the bore and one outside the pockets); wheel to the 3 mm rims round the inlet slots under the top plate (0.7 mm elsewhere); funnel mouths to the shutter. The limit is 0.35 mm, 0.7 of the smallest feed | measured on the built parts, *checked*; the 0.7 is an ASSUMPTION to test |
| Gap beside falling feed | shutter to the collars, 1.0 mm. It cannot be smaller: the shutter is weighed and the collars are fixed | measured, *checked* |
| Weigh tray | four funnels, holds 157 g; a round plus one turn must fit. Each funnel's wall rises at 40 deg from its mouth (the hopper floor's slope), then stands straight | measured, *checked*; ASSUMPTION pellets rest at 30 to 35 deg |
| Weighed parts | tray, shutter, servo, horn, arm and link touch only the load cell: 0.9 mm or more from everything else | measured, *checked* |
| Shutter | turns 45 deg; outer radius 84 mm. Printed arm 17.9 mm, link 53.7 mm, servo swing 91 deg, never within 33 deg of locking | measured, *checked* |
| Shutter servo | FEETECH FS90MG: 22.5 x 12.1 x 26.7 mm, 180 deg over 500 to 2500 us, 21-tooth spline. The printed arm screws to the horn that comes with it, so no spline is printed | maker's specification sheet; the horn's hole positions are not known: drill the arm through them |
| Wheel position | an A3144 Hall switch lies in a pocket in the top plate, 0.7 mm above the wheel; a 6 x 3 mm magnet in each of the wheel's 8 lands sits under it at every stop. Its lead runs in a side groove of the cable channel | measured, *checked*; switching distance from the datasheet, to test |
| Load cell | 1 kg bar, 80 x 12.7 x 12.7 mm (Adafruit 4540). At each end: one hole 5 mm from the end and a slot from 15 to 20 mm, both M5 clearance, because sellers' cells have the second hole 10 or 15 mm from the first and M4 or M5 threads. The fixed end bolts up through the housing floor, the free end down through the tray | bar size from the seller; hole patterns from an open-source table of measured cells and one seller's page: check the part in hand |
| Hopper | 7.0 L = 3.1 kg to the refill mark; floor falls 40 deg to the slots | measured; ASSUMPTION pellets rest at 30 to 35 deg |
| Hopper level | counted, not weighed: full at each refill, less every gram the tray weighs | user |

## Drives

| Item | Value | Source |
|---|---|---|
| Wheel | STEPPERONLINE 17HS19-1684S-PG5 (NEMA 17, 5.18:1): gearbox 27.3 mm long, 8 mm D-shaft 20 mm long; 36-tooth pinion on a 125-tooth rim gear, module 1.5 | lengths from the seller. The face (four M3 on a 28 mm circle, 22 mm boss) is the 36 mm planetary family's, not read from this part's drawing: knock-outs at 45 deg cover the other way round |
| Disc motor | Pololu 37D gearmotor, 6.25:1, 12 V (item 4747): 36.8 mm across, 50 mm long, 6 mm D-shaft 7 mm off its axis, six M3 holes on a 31 mm circle. 16-tooth pinion on a 48-tooth sleeve gear, so the disc turns a third as fast as the motor's shaft; sleeve on two 6805-2RS bearings | Pololu's dimension diagram. Which way the six holes sit to the shaft is not drawn: the plate has holes every 30 deg |
| Disc speed sensor | an A3144 Hall switch on a pedestal on the motor plate, 1.0 mm under four 6 x 3 mm magnets in the disc gear's underside | measured, *checked*; switching distance from the datasheet, to test |
| Disc driver | Pololu DRV8874 carrier (item 4035) on the controller board: 2.1 A continuous, current limit set to about 1.5 A by one 10 k resistor, current-sense output read by the ESP32 | Pololu's product page; limit by calculation. Its pin order on the board is NOT confirmed |
| Vanes | six, curved: each leads the radius by 25 deg along its whole length (the disc turns anticlockwise seen from above). They start at the sleeve, stand 20 mm tall on the cone's slope, and run to 2 mm from the rim (106 mm long) | user (curved, full length, following the cone); the 25 deg, the count and the direction of the lean are ASSUMPTIONS. They lead because trailing vanes left gaps between four arcs in the model |
| Where feed should land | about midway between the feeder and the tank wall: 0.61 m out. It need not reach the wall | user |
| Disc speed and hanging height | one speed for every round: about 165 RPM with the disc 30 cm above the water lands a 2 mm pellet midway (197 RPM at 20 cm, 146 at 40 cm, 134 at 50 cm). The motor can hold up to 248 RPM at the disc on a low battery. The firmware measures the disc and holds the speed: a fixed duty would give 108 to 214 RPM across battery volts and bearing drag | model (`docs/model/RESULTS.md`), on assumed pellet properties and an assumed bearing drag of 20 to 100 mN·m: a starting point |
| One round against the disc | a round carries off as much angular momentum as the disc holds at 165 RPM. With the loop and the 24 mm mouths the disc dips to 135 to 144 RPM while a round leaves, and the middle 80 % of the round lands 0.51 to 0.64 m out (154 to 165 RPM and 0.58 to 0.63 m at best with the firmware's boost). At a fixed duty it would dip to 92 to 178 RPM and land 0.19 to 0.73 m out | model (`docs/model/disc_drive.py`); disc inertia from the CAD mass: weigh the print |
| Where a round lands | in a ring 0.59 to 0.63 m out at steady speed. No direction is empty, but the ring is uneven: the thinnest direction gets about a third of an even share (with the earlier 44 mm mouths it was 65 %). Small feed lands closer: at 165 RPM, 0.38 m for 0.5 mm crumble against 0.63 m for a 3 mm pellet | model; bouncing on the disc is left out. Check in the disc test |

## Not checked yet

- Whether a resin rod carries the hanging load (about 3.1 kg of feed plus the feeder).
- Which AquaMax bag the facility uses. 300 sinks and 400 about half floats, which changes how long the fish need between rounds.
- Whether 0.3 mm running gaps can be held on a 180 mm resin wheel and a resin shutter. Print the fit test first. If they rub, the fallback is a wider gap with a felt or brush wiper.
- Whether fry crumble flows through the 14 mm slots without bridging. Fine feed can stick together where pellets do not.
- Crumbs that bounce through the 1 mm gap under the shutter stay on the housing floor. Whether they pile up enough to touch the weighed shutter is a bench test; they need a way to be cleaned out.
- Dust is smaller than every gap. It can settle in the wheel's recesses, which face the top plate and the wheel floor across 0.3 mm; whether enough collects to matter is a bench test.
- Whether the hollow hopper floor drains and cures cleanly on the Form 3L (eight 6 mm drain holes), and whether a 2.4 mm skin under 3.1 kg of feed is stiff enough. No stress check has been run on it.
- Pellets over 3 mm are not a design case. By the rule of 3 widths the slots pass up to 4.7 mm; the 9/32 in (7.1 mm) pellet would not pass.
- The moving parts between their drawn positions: the wheel while it turns, the disc while it spins.
- Whether the ring is as full as the model says, and whether leading vanes break pellets (a vane meets the feed at about 1.5 m/s). Setting `DISC_FORWARD` to 0 in `config.h` runs the same vanes trailing, for comparison.
- Whether the thinner directions of the ring matter to the fish. If they do, 28 mm mouths give 56 % in the thinnest direction and a round in about 0.4 s, or the mouths go back to 44 mm and the shutter opens part-way.
- The bearings' drag and the disc's inertia are estimates, and so are the loop's gains. Tune `DISC_KP` and `DISC_KI` on the bench.
- Whether the disc's Hall switch reads cleanly beside the motor's leads in one cable. The board filters it and the firmware ignores pulses under 10 ms apart.
- Whether a funnel wall at 40 deg empties fully. Feed left in the tray is weighed and reported, so it would show.
- 0.5 mm crumble needs about 324 RPM to land midway at 30 cm, more than the motor gives on a low battery (248 RPM; 330 on a full one). Hang the feeder higher for crumble, or accept that it lands closer in.
- Whether splash reaches the port under the hood: test with the first print, with the cap on and with a plug in.
- Whether the 5 V rail holds when the shutter servo starts (it shares the regulator with the ESP32; 470 uF sits at its header).
- The servo's lead is the one cable that bridges to the weighed tray. Leave it slack and check it does not shift the tare.
- The protection board, fuse, switch and jack are stand-in sizes. Measure the parts in hand.
- Splash and dust sealing beyond the two bays; the gasket under the hopper is not drawn.
- The motors, servo and load cell are now named parts, but measure each before printing its mount: the gearbox's face, the load cell's holes and the servo horn's holes were not read from a drawing.
