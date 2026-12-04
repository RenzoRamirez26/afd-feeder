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
| Modules | hopper; metering and its electronics; spreader; base with the disc's motor and its speed sensor | user (sketches, 2026-12-02) |
| Rod | fixed, hollow, carries all four modules; hangs from its top; cables inside. 25 mm with a 12 mm bore. Resin for the prototype, metal for the final build | user; sizes ASSUMPTION |
| Nothing in the open | motors, gears, boards, load cell and cables are inside housings; both bays sealed with a gasket and a screwed lid | user |
| Power | battery: a Tenergy AT31004 pack (two 18650 cells in series, 67 x 37 x 21 mm, with its own protection board) in the sealed electronics bay on a shelf above the board. A 3 A blade fuse in an inline holder sits in the battery's lead, so it protects the lead, the switch and the charging port as well as the board. The 5 V regulator (Pololu D24V22F5) is on the controller board. No cable comes in from outside | user (3 A, inline); pack and regulator from their makers' pages; carrier board README |
| Charging port and switch | in the bay's outer wall near the top, facing sideways, one at each end of the bay beyond the battery, each under its own hood (a sloping roof and two cheeks). The port is a Switchcraft 721AU barrel jack in an 8.1 mm hole, with a rubber cap on a tether. The switch is a sealed metal toggle, Honeywell 1TL1-2 (MS24523-22): its 15/32 in bushing goes through a 12.3 mm hole, and its body sits in a pocket where the wall steps out 6 mm, so it cannot turn and its screw terminals clear the bay's inner wall by 7.5 mm. Up is on | user (hooded, not facing down, because of splash; a metal toggle of the aviation kind). The switch's body size is pieced together from distributors' listings, not a drawing: measure it before printing. The jack's body is from its drawing, partly read |
| Cables | eleven, all drawn and checked for clashes: board to wheel motor (channel); one five-core cable from the board to the base (channel, rod bore), which splits there to the disc motor and to the disc's Hall switch; board to load cell and to servo (chase); board to the wheel's Hall switch (side groove of the channel); and four inside the electronics bay: battery to fuse, fuse to switch, charging port to a splice by the fuse, switch to board | measured, *checked* |
| Cross pins | three 4 x 35 mm pins through the rod's wall, 9 mm off its axis, so the 12 mm bore stays clear for cables | measured, *checked* |
| Electronics bay | 40 mm deep inside the walls less 5: the ESP32 stands about 20 mm off the 100 x 80 mm board on its sockets | carrier board README; ESP32 height ASSUMPTION |
| Height | 627 mm to the top of the hanging eye; 240 mm across the disc | measured |
| Clashes | none among 120 parts (25 printed, 51 screws and pins, bought parts), teeth included | measured, *checked* |
| Print fit | all 25 printed parts fit the Form 3L, and each is one connected piece; the upper rod length prints tilted | measured, *checked* |

## Metering

| Item | Value | Source |
|---|---|---|
| Method | by weight: the wheel turns until the tray holds the round, then the shutter releases it | user |
| When the shutter closes | when the tray reads empty: three readings in a row under 12 g, then 0.3 s for the last pellets to fall clear, and never sooner than 0.4 s after it opened. In the simulation that is 0.9 s after it opens. If the tray never reads empty it closes after 2.5 s, as before, and the weighing after the disc stops reports what stayed | reviewer's idea, user's go-ahead (2026-12-03); firmware run on a PC with simulated hardware (a bridged funnel and a planted fault included), not on the feeder. The 12 g threshold is an ASSUMPTION about how steady the scale reads while the disc turns |
| Feed wheel | 20 mm thick, 8 pockets, 10 deg slots from 58 to 88 mm radius | measured |
| One pocket / one 45 deg turn | 3.1 g / 12.4 g at 0.45 g/cm3 and 90 % fill | measured volume; ASSUMPTION density and fill |
| One round | about 10 turns of the wheel, about 30 s; rounds landed between 121 and 125 g | firmware run on a PC with simulated hardware, not on the feeder |
| No straight-through path | 2 x 10 deg + 2 x 3 deg seal <= 45 deg; the lands cover 12.5 deg each side of a pocket | *checked* |
| Slot width | a 14 mm circle fits: 4.7 widths of a 3 mm pellet (rule used: 3 for a slot) | measured, *checked*; rule is an ASSUMPTION to test |
| Funnel mouths below the tray | 28 mm = 9 widths of a 3 mm pellet, at 66 mm radius (55 % of the disc). A round leaves in 0.31 s (0.5 mm feed) to 0.43 s (3 mm pellets): slowly enough for the disc's motor to answer, and wide enough that no direction round the feeder gets less than half an even share. An optional printed liner drops into each funnel and narrows its mouth to 24 mm; 28 mm is the widest the shutter takes | measured, *checked*; the times are from a hopper-flow formula, to test. User: evenness need only be decent |
| Holes in the housing floor | 34 mm, 4 mm wider than the shutter's holes. Each has a collar that rises to 1 mm under the shutter and thins to 0.6 mm at the top, and a spout below | measured, *checked* |
| Gaps beside resting feed | 0.3 mm each: the wheel's lands to its floor (the wheel rides on two thrust rings that tall, one at the bore and one outside the pockets); wheel to the 3 mm rims round the inlet slots under the top plate (0.7 mm elsewhere); funnel mouths to the shutter. The limit is 0.35 mm, 0.7 of the smallest feed | measured on the built parts, *checked*; the 0.7 is an ASSUMPTION to test |
| Gap beside falling feed | shutter to the collars, 1.0 mm. It cannot be smaller: the shutter is weighed and the collars are fixed | measured, *checked* |
| Weigh tray | four funnels, holds 171 g (151 g with the liners); a round plus one turn must fit. Each funnel's wall rises at 40 deg from its mouth (the hopper floor's slope), then stands straight | measured, *checked*; ASSUMPTION pellets rest at 30 to 35 deg |
| Weighed parts | tray, shutter, servo, horn, arm and link touch only the load cell: 0.9 mm or more from everything else | measured, *checked* |
| Shutter | turns 45 deg; outer radius 84 mm, which leaves 3 mm of ring outside its 30 mm holes. Printed arm 17.9 mm, link 53.7 mm, servo swing 91 deg, never within 33 deg of locking | measured, *checked* |
| Shutter servo | FEETECH FS90MG: 22.5 x 12.1 x 26.7 mm, ear holes 27.7 mm apart, 180 deg over 500 to 2500 us, horn screw M2.5. The spline has 20 or 21 teeth depending on the batch (FEETECH's own sheet says 20, sellers' say 21), so the printed arm screws to a horn that fits the servo in hand and no spline is printed. FEETECH's sheet lists no horns in the bag: buy from a seller that includes them | maker's specification sheet (drawing seen by two reviewers); the horn's hole positions are not known: drill the arm through them |
| Wheel position | an A3144 Hall switch lies in a pocket in the top plate, 0.7 mm above the wheel; a 6 x 3 mm magnet in each of the wheel's 8 lands sits under it at every stop. Its lead runs in a side groove of the cable channel | measured, *checked*; switching distance from the datasheet, to test |
| Load cell | 1 kg bar, 80 x 12.7 x 12.7 mm (Adafruit 4540). Two tapped holes at each end, 5 and 20 mm from the end: an M4 pair at one end and an M5 pair at the other. The mounts have M5 clearance holes (a hole at 5 mm, a slot from 15 to 20 mm), so either end goes either way; use washers under the M4 screws. The fixed end bolts up through the housing floor, the free end down through the tray | Adafruit's datasheet drawing (seen by two reviewers). Which end is M4 is not marked: try a screw |
| Hopper | 7.0 L = 3.1 kg to the refill mark; floor falls 40 deg to the slots | measured; ASSUMPTION pellets rest at 30 to 35 deg |
| Hopper level | counted, not weighed: full at each refill, less every gram the tray weighs | user |

## Drives

| Item | Value | Source |
|---|---|---|
| Wheel | STEPPERONLINE 17HS19-1684S-PG5 (NEMA 17, 5.18:1): gearbox 36 mm across and 27.3 mm long, the last 4 mm of that a plate as wide as the motor; 22 mm boss; 8 mm D-shaft reaching 20 mm from the gearbox face; four M3 holes on a 28 mm circle, on the motor's diagonals. The heads of the gearbox's own four screws sit between them on the same circle: the plate has a relief for each. 36-tooth pinion on a 125-tooth rim gear, module 1.5 | the part's datasheet drawing, a reseller's copy (seen by two reviewers); the 4 mm plate is scaled off it. Depth of the M3 holes not given: probe one. Check whether the four screw heads stand proud |
| Disc motor | Pololu 37D gearmotor, 6.25:1, 12 V (item 4747): 36.8 mm across, 50 mm long, 6 mm D-shaft 7 mm off its axis, six M3 holes on a 31 mm circle. 16-tooth pinion on a 48-tooth sleeve gear, so the disc turns a third as fast as the motor's shaft; sleeve on two 6805-2RS bearings | Pololu's dimension diagram. Which way the six holes sit to the shaft is not drawn: the plate has holes every 30 deg |
| Disc speed sensor | an A3144 Hall switch on a pedestal on the motor plate, 1.0 mm under four 6 x 3 mm magnets in the disc gear's underside | measured, *checked*; switching distance from the datasheet, to test |
| Disc driver | Pololu DRV8874 carrier (item 4035) in a socket on the controller board: 2.1 A continuous, current limit set to about 1.5 A by one 10 k resistor (R3), current-sense output read by the ESP32. That limit allows 190 mN·m at the disc | Pololu's product page; limit by calculation. Pin order from Pololu's labelled top view, underside silkscreen and schematic |
| Vanes | six, curved: each leads the radius by 25 deg along its whole length (the disc turns anticlockwise seen from above). They start at the sleeve, stand 20 mm tall on the cone's slope, and run to 2 mm from the rim (106 mm long) | user (curved, full length, following the cone); the 25 deg, the count and the direction of the lean are ASSUMPTIONS. They lead because trailing vanes left gaps between four arcs in the model |
| Where feed should land | about midway between the feeder and the tank wall: 0.61 m out. It need not reach the wall | user |
| Disc speed and hanging height | one speed for every round: about 165 RPM with the disc 30 cm above the water lands a 2 mm pellet midway (197 RPM at 20 cm, 146 at 40 cm, 134 at 50 cm). The motor can hold up to 248 RPM at the disc on a low battery. The firmware measures the disc and holds the speed: a fixed duty would give 108 to 221 RPM across battery volts and bearing drag | model (`docs/model/RESULTS.md`), on assumed pellet properties and an assumed bearing drag of 10 to 100 mN·m: a starting point. SKF's formula puts the two bearings near 100 mN·m; measurements of similar bearings run lower |
| Flywheel ring | a 4 mm stainless steel ring, 236 mm across with a 200 mm bore (394 g), flat against the underside of the disc, outside the base. Six bosses on the disc stand in six 8.4 mm holes in the ring and centre it; an M3 x 6 screw with a 12 mm washer goes up into an insert glued in each boss. It gives the disc 3.3 times the inertia, so a round takes 30 % of its angular momentum where it took all of it. It can be left off: the firmware's constants work both ways | reviewer's idea, user's go-ahead (2026-12-03); drawn and *checked* for clashes; mass and inertia by calculation from the drawn size. Laser cut (a SendCutSend-type part): not yet priced or checked against a cutter's rules |
| One round against the disc | for the 0.3 to 0.4 s a round takes to leave, the feed wants about 94 mN·m on top of the bearings' drag. The firmware ramps the disc up over 2.5 s without overshoot (174 RPM at most), opens the shutter only once the reading has stayed within 5 % of 165 RPM for 0.3 s (2.8 to 3.4 s after the motor starts), and adds a boost as it opens. With the ring the disc dips to 154 RPM at worst and the middle 80 % of the round lands 0.57 to 0.64 m out, for every feed size. Without the ring: 140 RPM and 0.52 to 0.64 m. At a fixed duty it would land 0.12 to 0.77 m out. With bearings stiffer than the range (150 mN·m) it still lands 0.52 to 0.62 m out with the ring. Speeding the ring up puts 50 mN·m of twist on the hanger for 2.5 s | model (`docs/model/disc_drive.py`), which follows the firmware step for step and reads the speed from Hall pulses as the feeder does; the printed disc's inertia from the CAD mass: weigh the print and the ring |
| Where a round lands | in a full ring 0.59 to 0.63 m out at steady speed. It is uneven but decent: the thinnest direction gets 54 % of an even share and every direction at least half (44 mm mouths would give 76 %, the 24 mm liners 42 %). Small feed lands closer: at 165 RPM, 0.38 m for 0.5 mm crumble against 0.63 m for a 3 mm pellet | model, 60,000 simulated pellets; bouncing on the disc is left out. Check in the disc test |

## Not checked yet

- **Battery life.** By the model the feeder as drawn lasts about 1.4 days, not the week required: the firmware never sleeps and about 25 mA stays on even if it did. The answer is decided (a clock-run switch on the whole battery and a 7,800 mAh pack, `docs/design/power.md`) but not built into the board, firmware, CAD or BOM, and no current has been measured. First measurement: a meter in place of the fuse, feeder idle; the model says about 70 mA.
- Whether the DS3231's alarm pin pulls low while the clock runs on its coin cell alone. The power switch depends on it and the datasheet is not plain; it is the first breadboard test.
- The A3144 Hall switches are specified from 4.5 V and run from 3.3 V. Whether they switch cleanly there is untested; Rev F should feed them 5 V.
- Q2 (IRF9540N) is specified only at 10 V of gate drive and gets 6.0 to 8.4 V. A rough estimate is 0.4 Ohm on a low pack, which could sag the supply when both motors run. Measure the drop across it at 2 A.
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
- Whether feed lands short more than the model says. The model's cure is the 24 mm liners: a round then leaves in 0.45 to 0.68 s, at the cost of a thinner ring (42 %). Whether 3 mm pellets bridge in a 24 mm mouth (8 widths) is a drop test: one funnel, 31 g, twenty drops, dry and damp.
- The bearings' drag is the estimate that matters most: above about 100 mN·m the driver's current limit, not the loop, sets how far the disc slows. Measure it first (a string round the rim and small weights: 85 g holds 100 mN·m). The disc's inertia and the motor's rotor matter little; more helps. The loop's gains come from the model: check them with fixed-duty steps on the bench.
- Whether the four magnets in the disc gear are evenly enough spaced for a speed read from one gap between pulses. If the reading ripples, set `DISC_TACH_INTERVALS` to 2.
- Whether the disc's Hall switch reads cleanly beside the motor's leads in one cable. The board filters it and the firmware ignores pulses under 10 ms apart.
- Whether a funnel wall at 40 deg empties fully. Feed left in the tray is weighed and reported, so it would show.
- 0.5 mm crumble needs about 324 RPM to land midway at 30 cm, more than the motor gives on a low battery (248 RPM; 330 on a full one). Hang the feeder higher for crumble, or accept that it lands closer in.
- Whether splash reaches the port under the hood: test with the first print, with the cap on and with a plug in.
- Whether the 5 V rail holds when the shutter servo starts (it shares the regulator with the ESP32; 470 uF sits at its header).
- The servo's lead is the one cable that bridges to the weighed tray. Leave it slack and check it does not shift the tare.
- The fuse holder's body is a stand-in size, and the switch's and the jack's bodies were not read from a clean drawing. Measure the three parts in hand before printing the top plate.
- Whether the toggle can be worked with wet fingers under its hood, and whether its lever wants a guard against knocks.
- Splash and dust sealing beyond the two bays; the gasket under the hopper is not drawn.
- The gearbox's face and the load cell's holes are now from the makers' drawings, read by two reviewers working apart but from the same two files. Still unknown: the servo horn's holes, the depth of the gearbox's M3 holes, and whether its four screw heads stand proud.
- The regulator's pin order (PG, EN, VIN, GND, VOUT from the corner) is as two published footprints have it; Pololu's own picture was not read. The names are printed on the module: check them against `REGULATOR_PINS` before soldering it.
- The controller board is routed (Rev E) and passes KiCad's DRC, but none has been made. The HX711 and DS3231 modules' hole spacing is still to be measured against the board.
- How much the tray's reading shakes while the disc turns. The shutter closes when three readings in a row show under 12 g (`TRAY_GONE_GRAMS`). If the reading shakes more than that, the shutter falls back to closing after 2.5 s, or closes early and the weighing afterwards reports the feed that stayed. Watch `releaseMs` on the first rounds; `RELEASE_ON_WEIGHT 0` turns it off.
- Whether the ring runs true. It is centred by six printed bosses with 0.2 mm of play, and its screws go into glued inserts 5 mm deep in resin. Check the screws after the first hour of running; use thread-locker.
- Whether the line the feeder hangs from winds up under 50 mN·m of twist for 2.5 s at each start. A two-point hanger or a swivel that does not turn freely settles it.
