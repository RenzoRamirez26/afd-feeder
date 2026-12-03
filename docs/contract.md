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
| Cables | ten, all drawn and checked for clashes: board to wheel motor and to the disc's driver (channel, rod bore), board to load cell and to servo (chase), board to Hall switch (side groove of the channel), and five inside the electronics bay | measured, *checked* |
| Cross pins | three 4 x 35 mm pins through the rod's wall, 9 mm off its axis, so the 12 mm bore stays clear for cables | measured, *checked* |
| Electronics bay | 40 mm deep inside the walls less 5: the ESP32 stands about 20 mm off the 100 x 80 mm board on its sockets | carrier board README; ESP32 height ASSUMPTION |
| Height | 627 mm to the top of the hanging eye; 240 mm across the disc | measured |
| Clashes | none among 80 parts (24 printed, 45 screws and pins, bought parts), teeth included | measured, *checked* |
| Print fit | all 24 printed parts fit the Form 3L; the upper rod length prints tilted | measured, *checked* |

## Metering

| Item | Value | Source |
|---|---|---|
| Method | by weight: the wheel turns until the tray holds the round, then the shutter releases it | user |
| Feed wheel | 20 mm thick, 8 pockets, 10 deg slots from 58 to 88 mm radius | measured |
| One pocket / one 45 deg turn | 3.1 g / 12.4 g at 0.45 g/cm3 and 90 % fill | measured volume; ASSUMPTION density and fill |
| One round | about 10 turns of the wheel, about 30 s; rounds landed between 121 and 125 g | firmware run on a PC with simulated hardware, not on the feeder |
| No straight-through path | 2 x 10 deg + 2 x 3 deg seal <= 45 deg; the lands cover 12.5 deg each side of a pocket | *checked* |
| Slot width | a 14 mm circle fits: 4.7 widths of a 3 mm pellet (rule used: 3 for a slot) | measured, *checked*; rule is an ASSUMPTION to test |
| Round holes below the tray | 44 mm = 14.7 widths of a 3 mm pellet, at 66 mm radius (55 % of the disc) | measured, *checked* |
| Holes in the housing floor | 50 mm, 4 mm wider than the shutter's holes. Each has a collar that rises to 1 mm under the shutter and thins to 0.6 mm at the top, and a spout below | measured, *checked* |
| Gaps beside resting feed | 0.3 mm each: the wheel's lands to its floor (the wheel rides on two thrust rings that tall, one at the bore and one outside the pockets); wheel to the 3 mm rims round the inlet slots under the top plate (0.7 mm elsewhere); funnel mouths to the shutter. The limit is 0.35 mm, 0.7 of the smallest feed | measured on the built parts, *checked*; the 0.7 is an ASSUMPTION to test |
| Gap beside falling feed | shutter to the collars, 1.0 mm. It cannot be smaller: the shutter is weighed and the collars are fixed | measured, *checked* |
| Weigh tray | four funnels, holds 168 g; a round plus one turn must fit | measured, *checked* |
| Weighed parts | tray, shutter, servo, horn and link touch only the load cell: 0.9 mm or more from everything else | measured, *checked* |
| Shutter | turns 45 deg; servo horn 17.9 mm, link 53.7 mm, servo swing 91 deg, never within 33 deg of locking | measured, *checked* |
| Wheel position | an A3144 Hall switch lies in a pocket in the top plate, 0.7 mm above the wheel; a 6 x 3 mm magnet in each of the wheel's 8 lands sits under it at every stop. Its lead runs in a side groove of the cable channel | measured, *checked*; switching distance from the datasheet, to test |
| Load cell | 1 kg bar, 80 x 12.7 x 12.7 mm | datasheet stand-in: check the part in hand |
| Hopper | 7.0 L = 3.1 kg to the refill mark; floor falls 40 deg to the slots | measured; ASSUMPTION pellets rest at 30 to 35 deg |
| Hopper level | counted, not weighed: full at each refill, less every gram the tray weighs | user |

## Drives

| Item | Value | Source |
|---|---|---|
| Wheel | geared NEMA 17 (5.18:1), 36-tooth pinion on a 125-tooth rim gear, module 1.5 | datasheet; gears measured |
| Disc | geared DC motor, 16-tooth pinion on a 48-tooth sleeve gear; sleeve on two 6805-2RS bearings | datasheet stand-ins |
| Vanes | six, curved: each leads the radius by 25 deg along its whole length (the disc turns anticlockwise seen from above). They start at the sleeve, stand 20 mm tall on the cone's slope, and run to 2 mm from the rim (106 mm long) | user (curved, full length, following the cone); the 25 deg, the count and the direction of the lean are ASSUMPTIONS. They lead because trailing vanes left gaps between four arcs in the model |
| Where feed should land | about midway between the feeder and the tank wall: 0.61 m out. It need not reach the wall | user |
| Disc speed and hanging height | one speed for every round: about 165 RPM with the disc 30 cm above the water lands a 2 mm pellet midway (197 RPM at 20 cm, 146 at 40 cm, 134 at 50 cm). The motor gives 100 to 300 RPM | model (`docs/model/RESULTS.md`), on assumed pellet properties: a starting point. Set the motor's duty on the bench; the board has no tachometer |
| Where a round lands | in a full ring 0.59 to 0.63 m out: every direction round the feeder gets feed, the thinnest 65 % of an even share. Small feed lands closer: at 165 RPM, 0.38 m for 0.5 mm crumble against 0.63 m for a 3 mm pellet | model; bouncing on the disc is left out. Check in the disc test |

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
- Whether the ring is as full as the model says, and whether leading vanes break pellets (a vane meets the feed at about 1.5 m/s). Swapping the disc motor's two wires runs the same vanes trailing, for comparison.
- 0.5 mm crumble needs about 324 RPM to land midway at 30 cm, more than the motor gives. Hang the feeder higher for crumble, or accept that it lands closer in.
- Whether splash reaches the port under the hood: test with the first print, with the cap on and with a plug in.
- Whether the 5 V rail holds when the shutter servo starts (it shares the regulator with the ESP32; 470 uF sits at its header).
- The servo's lead is the one cable that bridges to the weighed tray. Leave it slack and check it does not shift the tare.
- The protection board, fuse, switch and jack are stand-in sizes. Measure the parts in hand.
- Splash and dust sealing beyond the two bays; the gasket under the hopper is not drawn.
- Bought parts are stand-ins from datasheets. Measure the motors, servo and load cell before printing their mounts.
