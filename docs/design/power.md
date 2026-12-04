# Power: how long the battery lasts, and the plan to make it a week

**Nothing here is measured.** Every figure comes from a datasheet, a maker's page or a guess, and
[`docs/model/POWER.md`](../model/POWER.md) says which. The model is `docs/model/power_budget.py` (`make power`);
`tests/test_power_budget.py` holds this page to it.

## The finding

The feeder as designed lasts about 1.4 days on a charge, not a week.

- The requirement is 7 days between charges. On the 2,600 mAh pack that allows 13.9 mA on average.
- The firmware keeps Wi-Fi connected and never sleeps. Idle, the feeder draws about 70 mA at the battery.
- The Senior Design I slides said "about 9 days, with everything asleep between feedings". No model stood
  behind that figure, and the firmware has no sleep code.
- The motors do not matter here: twelve rounds a week are under 2 % of the budget.

## How it was worked out

Four separate estimates were made of the same board, each for a different way out, and each built its own table
of consumers from the netlist and the datasheets. They put today's draw at 65 to 72 mA and today's life at 1.3 to
1.4 days. A fifth pass then tried to break the option that won; its findings are under *What can go wrong* below.

## The options

Days are typical, with the worst case in brackets, on the 2,600 mAh pack unless a pack is named.

| Option | Days | Why it was kept or dropped |
|---|---|---|
| Firmware today | 1.4 (0.7) | The starting point |
| Firmware only, Wi-Fi always up: slower clock, a loop that rests, scale and servo signal off | 2.1 (1.1) | Dropped. The page stays reachable at any moment, but it is nowhere near a week |
| The same with automatic light sleep | 3.4 (1.6) | Dropped. It needs a custom build of the ESP32 libraries, and still falls short |
| ESP32 in deep sleep, board as routed | 3.8 (1.7) | Dropped. About 25 mA stays on whatever the ESP32 does: see below |
| A bigger pack, firmware unchanged | 7 days needs about 13,000 mAh | Dropped. That is five times the cells, a new bay, about half a kilogram more on the line and an overnight charge |
| A supply cable at 12 V | no limit | Dropped. "No cable enters from outside" was decided on 2026-12-02 |
| A switch, run by the clock, on the 5 V regulator only | 10 (5.9) with the page up 30 min a day | Dropped. The stepper driver is fed straight from the battery and keeps drawing about 7 mA |
| **A switch, run by the clock, on the whole battery** | **32 (17)** with the page up 30 min a day | **Chosen** |
| **The same with a 7,800 mAh pack** | **15 (7.5)** with the page up 08:00 to 17:00 on weekdays | **Chosen** |

### Why sleep alone is not enough on Rev E

With the ESP32 in deep sleep these parts are still powered, because nothing on the board can switch them off:

| Part | mA at the battery |
|---|---|
| TMC2208 stepper driver, outputs off (it has no standby pin) | 7.0 |
| Two A3144 Hall switches | 7.0 |
| The DevKit's own 3.3 V regulator, power LED and USB chip | 5.6 |
| Shutter servo with no signal | 3.2 |
| Clock module with its LED | 1.2 |
| 5 V regulator with no load | 1.0 |

That is about 25 mA against a budget of 13.9 mA.

## The decision

1. **A power switch run by the clock, on the whole battery.** Between wake-ups everything is off except the
   DS3231, which runs on its coin cell. The clock's alarm, or a wake button on the enclosure, turns the feeder on.
2. **The pack becomes the Tenergy 31031: 2S3P, 7,800 mAh**, 109 x 70 x 19 mm, 266 g, own protection board
   (cut-off under 6.0 V, trip at 11 ± 3 A), bare leads, listed at $89.99 on 2026-12-04. With it the page can stay
   up through the working day and the feeder still holds a week in the worst case.

Decided by Lorenzo on 2026-12-04. **Neither is in the board, the firmware, the CAD or the bill of materials yet**:
this page is the record to build them from.

### What the person at the tank gets

- The page is up during each feeding and a few minutes after, through a set window (the working day, with the
  bigger pack), and after a press of the wake button, about 5 to 10 seconds later.
- "Feed now" works whenever the page is up.
- Lost: opening the page at any moment, and the minute-by-minute history, which lives in memory the ESP32 loses
  each time it is switched off. A coarser log in flash replaces it.

## The switch

Reference numbers are placeholders until board Rev F.

| Part | Value | Between | What it does |
|---|---|---|---|
| Q3 | Vishay SUP53P06-20, P-MOSFET, TO-220 | battery (after Q2) and VBAT, where the SW1 header is | The switch. 25 mOhm at -4.5 V on its gate |
| R9 | 22 k | Q3's gate and source | Holds the switch off |
| Q4, R20 | 2N3904, 2.2 k | gate, through R20, to ground | Pulls the gate down: switch on |
| Q5 | 2N3904 | INV to ground, base on WAKE_N | Turns the wake line the right way up |
| R15, R21 | 470 k, 220 k | battery to WAKE_N; WAKE_N to ground | Keep Q5 on, so the switch stays off. R21 keeps the clock's alarm pin under 2.7 V if Q5's base joint ever opens (its limit is 5.5 V) |
| R14, R16 | 100 k, 22 k | battery to INV; INV to Q4's base | Turn Q4 on when Q5 lets go |
| R13 | 47 k | ESP32 GPIO 23 to Q4's base | "Stay awake": the ESP32 holds the switch on, and lets go to switch itself off |
| C9, 1 k | 22 uF, low leakage | WAKE_N to ground | A press, or connecting the battery, holds the switch on for about a second: long enough for the ESP32 to start and take over |
| SW2 | sealed push button | WAKE_N to ground | Wake button, in the enclosure wall |
| DS3231 INT/SQW | open drain | to WAKE_N | The alarm. Unconnected on Rev E |

Also on the board: the ZS-042 clock module's four 4.7 k pull-ups come off (one of them ties the alarm pin to the
3.3 V rail, which is dead while the feeder is off and would hold it awake for good), and two 4.7 k pull-ups for
SDA and SCL go on the board instead. The SW1 header stays, across Q3, as a bypass for the bench.

### How it behaves

1. **Off.** The alarm pin is open. R15 keeps Q5 on, which holds Q4 and Q3 off. The pack gives about 90 uA.
2. **Wake.** The alarm or the button pulls WAKE_N low. Q5 lets go, R14 turns Q4 on, Q4 pulls Q3's gate down.
3. **Hold.** The ESP32 starts and raises GPIO 23 before anything else, so power no longer hangs on the alarm.
4. **Work.** It feeds, serves the page, saves the hopper count.
5. **Off again.** It sets the next alarm, reads it back, clears the alarm flag, and drops GPIO 23.

Bias currents in each state at 6.0, 7.4 and 8.4 V are in section 5 of `POWER.md`. A set alarm flag keeps the
feeder on, so a fault here fails towards "on and retrying", not "off and silent".

### What can go wrong, and the rule that answers it

A missed feeding is the worst outcome, so these are firmware rules, not suggestions.

| What | Rule |
|---|---|
| The ESP32 hangs with the switch held on, and the pack drains at about 70 mA | A watchdog resets it; after three failed starts it switches off and waits for the next alarm |
| An alarm fires while the page is up, and shutting down clears it unserved | Check the alarm flags on every pass of the loop; feed first, clear after |
| A crash in the middle of a feeding | Clear the flag only when the feeding is done and saved; count retries in flash |
| The next alarm is never set, or is set in the past | Alarm 2 is a fixed daily backstop that is never rewritten; alarm 1 is set, read back, and only then is the old flag cleared |
| The coin cell is dead or loose: the clock stops, nothing wakes, and the pack stays full | Fresh cell at each refill season; check the clock's stopped-oscillator flag at every start and show it on the page |
| An alarm lands in the second after GPIO 23 drops | Wait two seconds after dropping it, then restart |
| The clock does not answer on I2C | Fall back to the ESP32's own timer in deep sleep (about 25 mA, so days, not weeks) and show a fault |
| A wet or stuck button holds the feeder on | Notice a wake line that stays low and report it |
| Damp across the high-value resistors | Coat the board; the values above pass with 1 MOhm of leakage |

### Prove it on a breadboard before Rev F is ordered

Use the real clock module with its pull-ups removed and a coin cell, a bench supply at 6.0 V and then 8.4 V, a
microamp meter, and a 3 A load on the switched side. Set alarm 1 a minute ahead, write the control register
(alarms on, interrupt on, on-battery output on), clear the flags, drop the hold pin. It passes if:

- off, the supply gives 110 uA or less and the switched side is under 0.1 V;
- the alarm turns the switch on **with the clock's own supply pin at 0 V**. The datasheet is not plain about
  alarms on the coin cell, so this is the one thing that could sink the design;
- the switch drops under 100 mV at 3 A;
- with the ESP32 held in reset, power stays on while the flag is set and goes off when it is cleared;
- it stays off with 1 MOhm from the gate to ground;
- twenty cycles run clean.

## The first measurement on the real feeder

Pull the blade fuse, put a multimeter on its 10 A range across the holder, and read the current with the feeder
idle and Wi-Fi joined. The model says about 70 mA. Then unplug the socketed parts one at a time: the stepper
driver should take about 7 mA with it, each Hall switch about 3.5.

## Three other things this turned up

- **The A3144 Hall switches are run below their rating.** The datasheet's supply range is 4.5 to 24 V and the
  board gives them 3.3 V. Feed them from 5 V (their outputs are open collector and already pulled up to 3.3 V),
  or change the part. For Rev F.
- **Q2, the reverse-polarity MOSFET, is weakly driven.** The IRF9540N is specified only with 10 V on its gate and
  gets 6.0 to 8.4 V. A rough estimate puts it near 0.4 Ohm on a low pack, which would sag the supply when both
  motors run. Use the same part as Q3. For Rev F.
- **Below 6.6 V the firmware only stops feeding.** Everything else keeps drawing until the pack's own cut-off.
  With the switch, the firmware can turn the feeder off instead.

## Not done yet

- Board Rev F, the firmware's wake and shutdown, and the tests for both.
- The battery bay. The shelf is 35 x 84 mm with about 55 mm above the board; the new pack is 109 x 70 x 19 mm, so
  the bay must grow. Its mass (167 g more) sits off the rod's axis, opposite the motor bay.
- The bill of materials, the architecture diagram and `contract.md`, which still describe the 2,600 mAh pack.
- Charging: the new pack's standard charge is 1.5 A, about six hours.

## Sources

- Espressif, ESP32 datasheet (power modes) and the low-power Wi-Fi guide:
  <https://docs.espressif.com/projects/esp-idf/en/v5.4.1/esp32/api-guides/low-power-mode/low-power-mode-wifi.html>
- Trinamic TMC2202/2208/2224 datasheet, rev 1.14:
  <https://www.analog.com/media/en/technical-documentation/data-sheets/TMC2202_TMC2208_TMC2224_datasheet_rev1.14.pdf>
- Allegro A3141-4 datasheet: <https://www.elecrow.com/download/A3141-2-3-4-Datasheet.pdf>
- Pololu D24V22F5: <https://www.pololu.com/product/2858>
- Maxim DS3231 datasheet: <https://www.analog.com/media/en/technical-documentation/data-sheets/DS3231.pdf>
- Vishay SUP53P06-20: <https://www.vishay.com/docs/68633/sup53p06-20.pdf>
- Infineon IRF9540N: <https://www.infineon.com/assets/row/public/documents/24/49/infineon-irf9540npbf-datasheet-en.pdf>
- Tenergy 31031:
  <https://power.tenergy.com/at-tenergy-li-ion-18650-7-4v-7800mah-rechargeable-battery-pack-w-pcb-2s3p-57-72wh-5a-rate>

The datasheets were read through a tool that returns a summary of each page, not the page itself, and some
figures were written from memory. `POWER.md` marks each input as read, recalled, calculated or a guess.
