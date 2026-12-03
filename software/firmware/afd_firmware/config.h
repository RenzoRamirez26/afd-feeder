// AFD firmware configuration. Everything you might tune lives here.
#pragma once

// 1 = no hardware attached: sensors and motors are simulated in hal_sim.cpp.
//     Flash this to a bare ESP32 to develop the firmware and dashboard.
// 0 = real hardware through hal_real.cpp (needs the HX711 and RTClib libraries).
#define SIMULATE_HARDWARE 1

// ---- pins (real hardware only) -------------------------------------------
#define PIN_MOTOR_PWM     25   // D1 -> M1 gear motor (MOSFET gate or TB6612 PWM)
#define PIN_STEPPER_STEP  26   // U6 TMC2208 StepStick -> M2 geared NEMA 17
#define PIN_STEPPER_DIR   27
#define PIN_STEPPER_EN    14   // LOW = driver on
#define PIN_HOME_SENSOR   13   // S1 Hall switch, open collector, pulled up (active LOW); 8 magnets on the wheel
#define PIN_HX711_DOUT    32   // U5, the weigh tray's scale (LC1, 1 kg bar cell). There is no hopper scale.
#define PIN_HX711_SCK     33
#define PIN_SERVO         18   // M3 shutter servo (MG90S), 50 Hz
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
#define RELEASE_MS          2500     // shutter open this long with the disc at speed; four 44 mm holes empty in about 1 s
#define MOTOR_DUTY_MAX      70       // % PWM. Set on the bench so feed lands midway to the tank wall (about 165 RPM)
#define MOTOR_RAMP_MS       1500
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
