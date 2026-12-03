// AFD firmware configuration. Everything you might tune lives here.
#pragma once

// 1 = no hardware attached: sensors and motors are simulated in hal_sim.cpp.
//     Flash this to a bare ESP32 to develop the firmware and dashboard.
// 0 = real hardware through hal_real.cpp (needs the HX711 and RTClib libraries).
#define SIMULATE_HARDWARE 1

// ---- pins (real hardware only) -------------------------------------------
#define PIN_MOTOR_PWM     25   // U8 DRV8874 EN: the disc motor's speed (phase/enable mode)
#define PIN_MOTOR_DIR     17   // U8 PH: its direction
#define PIN_MOTOR_SLEEP   4    // U8 SLEEP: HIGH wakes the driver; its 3.3 V is also the current limit's reference
#define PIN_MOTOR_CS      35   // U8 current sense through R7/C7, about 1.13 V per amp (ADC1)
#define PIN_DISC_TACH     16   // Hall switch under the disc gear, open collector, pulled up; DISC_MAGNETS pulses a turn
#define PIN_STEPPER_STEP  26   // U6 TMC2208 StepStick -> M2 geared NEMA 17
#define PIN_STEPPER_DIR   27
#define PIN_STEPPER_EN    14   // LOW = driver on
#define PIN_HOME_SENSOR   13   // S1 Hall switch, open collector, pulled up (active LOW); 8 magnets on the wheel
#define PIN_HX711_DOUT    32   // U5, the weigh tray's scale (LC1, 1 kg bar cell). There is no hopper scale.
#define PIN_HX711_SCK     33
#define PIN_SERVO         18   // M3 shutter servo (FEETECH FS90MG), 50 Hz
#define PIN_BATTERY_ADC   34   // through a 100k / 33k divider

// ---- feeder constants ----------------------------------------------------
// Rod layout (cad/layout/rod_feeder.py): hopper -> feed wheel -> weigh tray -> shutter -> four holes -> disc.
// The hopper is not weighed. Its level is COUNTED: set to HOPPER_FULL_GRAMS when someone refills it to the
// mark and presses "Refilled", then reduced by every gram the tray weighs. Always refill to the same mark.
#define HOPPER_FULL_GRAMS   3100.0f  // what 100% means: 7.0 L to the refill mark at 0.45 g/cm3
#define PORTION_GRAMS_NOMINAL 123.0f // one round of a feeding, dosed by weight in the tray
#define STEP_GRAMS_NOMINAL  12.4f    // one 45 degree turn of the wheel: four 3.1 g pockets
#define TRAY_MAX_GRAMS      150.0f   // never load the tray past this (it holds about 168 g)
#define TRAY_EMPTY_GRAMS    2.0f     // after a release the tray should read within this of zero

// ---- feeding schedule (DSU aquaponics: fed Sun, Mon, Wed, Fri; refilled every Thursday) -------------
// Thursday has no feeding, and the unattended weekend comes right after the refill, with Friday's visit as a
// check. Supervisors top the hopper up before holidays.
// One bucket (4 in across, 8 in tall) holds about 1.65 L = 0.74 kg. A feeding is a whole number of rounds of
// PORTION_GRAMS_NOMINAL, thrown with a pause between rounds, because AquaMax floats and then sinks.
// What a round misses or overshoots (the wheel moves feed about 12 g at a time) is carried into the next round.
#define DAY_SUN 0x01
#define DAY_MON 0x02
#define DAY_TUE 0x04
#define DAY_WED 0x08
#define DAY_THU 0x10
#define DAY_FRI 0x20
#define DAY_SAT 0x40
#define DEFAULT_DAYS        (DAY_SUN | DAY_MON | DAY_WED | DAY_FRI)
#define ROUNDS_HALF_BUCKET  3        // 369 g, today's ration at about 200 tilapia
#define ROUNDS_FULL_BUCKET  6        // 738 g
#define DEFAULT_ROUNDS      ROUNDS_HALF_BUCKET
#define MAX_ROUNDS          12
#define ROUND_GAP_S         120      // pause between rounds of one feeding
#define REFILL_WDAY         4        // Thursday (tm_wday, Sunday = 0)
#define REFILL_HOUR         12       // the hopper is topped up by noon
#define SPARE_FEEDINGS      1        // keep one extra feeding in hand, in case the refill slips a day
// Wheel drive: STEPPERONLINE 17HS15-1684S-PG5 / 17HS19-1684S-PG5, NEMA 17 with a 5.18:1 planetary
// gearbox, on a TMC2208 in standalone STEP/DIR mode. JP1 (MS1) and JP2 (MS2) both to GND = 8 microsteps.
// The gearbox drives the wheel's rim through a 36-tooth pinion on a 125-tooth rim gear (3.47:1), so a
// caught pellet loads the gearbox with only 1/3.47 of the wheel torque. Set the TMC2208 to about 0.8 A RMS.
#define MOTOR_FULL_STEPS    200
#define MICROSTEPS          8
#define PINION_TEETH        36
#define RIM_TEETH           125
#define STEPS_PER_REV       28778L   // wheel steps per turn: 200 x 8 x 5.18 x 125 / 36
#define ROTOR_POCKETS       8        // eight 3.1 g pockets; one index is 45 degrees and empties four of them
#define STEPS_PER_INDEX     (STEPS_PER_REV / ROTOR_POCKETS)   // one 45 degree turn
#define INDEX_LEAD_STEPS    (STEPS_PER_INDEX * 9 / 10)       // open-loop part; the Hall switch finishes it
#define HOME_SEARCH_STEPS   (STEPS_PER_INDEX / 4)            // creep this far looking for the next magnet
#define STEP_INTERVAL_US    300      // ~7 RPM at the wheel (one 45 degree turn in ~1.1 s), ~124 RPM at the motor
// Jam handling: a pellet caught at a slot edge. Back the wheel off and try again before giving up.
#define JAM_RETRIES         3
#define JAM_BACKOFF_STEPS   (STEPS_PER_REV * 5 / 360)        // 5 degrees of wheel
// Dosing by weight: turn, let the tray settle, weigh, and stop when the round's weight is in the tray.
#define INDEX_SETTLE_MS     700      // after each turn, before the tray is read
#define MAX_INDEXES_PER_ROUND 24     // a round needs about 10: stop and report rather than turn forever
#define EMPTY_INDEXES       3        // this many turns in a row with almost nothing = hopper empty or feed bridged
#define STEP_MIN_GRAMS      (STEP_GRAMS_NOMINAL * 0.25f)
// Shutter servo: pulse widths for closed and open. The horn swings 91 degrees; set both on the bench.
#define SERVO_CLOSED_US     1000
#define SERVO_OPEN_US       2000
#define RELEASE_MS          2500     // the longest the shutter stays open; four 28 mm mouths empty in under 0.5 s
#define RELEASE_ON_WEIGHT   1        // 1 = close the shutter once the tray reads empty; 0 = always wait RELEASE_MS
#define TRAY_GONE_GRAMS     12.0f    // "empty" while the disc runs: a tenth of a round, because the reading shakes then
#define TRAY_GONE_READS     3        // ... on this many readings in a row (the HX711 gives 10 a second with its
                                     // RATE pad low, as most modules ship; one set to 80 a second needs about 12)
#define SHUTTER_CLEAR_MS    300      // then this long for the last pellets to fall clear of the shutter
#define RELEASE_MIN_MS      400      // and never sooner than this after it opened
// Disc speed. One round carries off as much angular momentum as the whole disc holds, and bearing drag and battery
// volts both move the speed a fixed duty gives, so the firmware measures the disc and holds it (docs/model/disc_drive.py).
#define DISC_RPM            165      // lands a 2 mm pellet midway to the tank wall with the disc 30 cm up (docs/model)
#define DISC_MAGNETS        4        // in the disc gear, read by the Hall switch on PIN_DISC_TACH
#define DISC_FORWARD        1        // 1 = the vanes lead the radius; 0 turns the disc the other way, to compare
#define DISC_VOLTS_PER_RPM  0.0217f  // model: motor volts per disc RPM (Pololu 37D 6.25:1 through the 16:48 gears)
#define DISC_VOLTS_OFFSET   1.16f    // model: volts that just overcome bearing drag (mid estimate); the loop trims it
#define DISC_BOOST_VOLTS    1.37f    // added while the round leaves: the firmware knows when it opens the shutter
#define DISC_BOOST_MS       350      // about as long as a round takes to leave; longer only speeds the disc up afterwards
#define DISC_KP             0.4f     // % duty per RPM of error
#define DISC_KI             1.2f     // % duty per RPM of error, per second
#define DISC_GAIN_VOLTS     7.4f     // battery volts the two gains are set at: the loop scales its trim to keep them there
#define DISC_RPM_BAND       0.05f    // the shutter opens once the disc has read within 5 % of DISC_RPM ...
#define DISC_SETTLE_MS      300      // ... for this long without a break, so never on the way up or mid-overshoot
#define DISC_SPINUP_TIMEOUT_MS 9000  // give up if it has not settled by then (with the ring, bearings at 170 mN.m take 7.4 s)
#define DISC_TACH_INTERVALS 1        // speed is read over this many gaps between pulses. 1 = newest, least lag; use 2 if
                                     // the reading ripples because the magnets are not evenly spaced
#define TACH_STALE_US       500000UL // no pulse for this long reads as stopped
#define DISC_TACH_WAIT_MS   1000     // no pulse at all this long after the ramp = the Hall switch is not reading
#define TACH_DEBOUNCE_US    10000    // pulses closer than this are noise: at 330 RPM they come 45 ms apart
#define MOTOR_AMPS_PER_VOLT (1.0f / 1.13f)   // the DRV8874 carrier's current-sense scale
#define MOTOR_JAM_AMPS      1.3f     // the driver limits at about 1.5 A (R3) ...
#define MOTOR_JAM_MS        1500     // ... this much for this long with no pulse from the Hall switch is a jam
#define MOTOR_DUTY_MAX      100      // % PWM: the loop needs up to 83 % on a low battery with stiff bearings
#define MOTOR_RAMP_MS       2500     // long enough for the flywheel ring; it also halves the twist on the hanging line
#define MOTOR_RUN_MS        2500     // keep spinning this long after the shutter closes; set from the disc test
#define SETTLE_MS           2000     // let the swing die down before weighing
#define LOADCELL_SAMPLES    16

#define BATTERY_DIVIDER     (133.0f / 33.0f)
#define BATTERY_LOW_VOLTS   6.6f     // 3.3 V per cell on a 2S pack
#define BATTERY_WARN_VOLTS  6.8f

#define MAX_SCHEDULE        12
#define MDNS_HOSTNAME       "afd"           // dashboard answers at http://afd.local
#define NTP_SERVER          "pool.ntp.org"
#define TZ_INFO             "EST5EDT,M3.2.0,M11.1.0"   // US Eastern
