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
#define PIN_HOME_SENSOR   13   // S1 Hall switch, open collector, pulled up (active LOW)
#define PIN_HX711_DOUT    32   // U5, hopper scale (LC1, 10 kg)
#define PIN_HX711_SCK     33
#define PIN_HX711B_DOUT   16   // U7, bowl scale (LC2, 1 kg) under the funnel outlet
#define PIN_HX711B_SCK    17
#define PIN_BATTERY_ADC   34   // through a 100k / 33k divider

// ---- feeder constants ----------------------------------------------------
#define HOPPER_FULL_GRAMS   5000.0f  // what 100% means
#define PORTION_GRAMS_NOMINAL 12.2f  // one index, for the dashboard; measured value replaces it
// Valve drive: STEPPERONLINE 17HS15-1684S-PG5 / 17HS19-1684S-PG5, NEMA 17 with a 5.18:1 planetary
// gearbox, on a TMC2208 in standalone STEP/DIR mode. JP1 (MS1) and JP2 (MS2) both to GND = 8 microsteps.
// The gearbox drives the rotor's rim through an 18-tooth pinion on a 125-tooth rim gear (6.94:1), so a
// caught pellet loads the gearbox with only 1/6.94 of the rotor torque. Set the TMC2208 to about 0.8 A RMS.
#define MOTOR_FULL_STEPS    200
#define MICROSTEPS          8
#define PINION_TEETH        18
#define RIM_TEETH           125
#define STEPS_PER_REV       57556L   // rotor steps per turn: 200 x 8 x 5.18 x 125 / 18
#define ROTOR_POCKETS       6        // large rotor set (125 g pockets); 8 for the small set (10 g)
#define STEPS_PER_INDEX     (STEPS_PER_REV / ROTOR_POCKETS)   // one pocket
#define INDEX_LEAD_STEPS    (STEPS_PER_INDEX * 9 / 10)       // open-loop part; the Hall switch finishes it
#define HOME_SEARCH_STEPS   (STEPS_PER_INDEX / 4)            // creep this far looking for the next magnet
#define STEP_INTERVAL_US    300      // ~3.5 RPM at the rotor (one pocket in ~2.9 s), ~124 RPM at the motor
// Jam handling: a pellet caught at a pocket edge. Back the rotor off and try again before giving up.
#define JAM_RETRIES         3
#define JAM_BACKOFF_STEPS   (STEPS_PER_REV * 5 / 360)        // 5 degrees of rotor
#define MOTOR_DUTY_MAX      70       // % PWM, keeps the disc under the throw limit; calibrate
#define MOTOR_RAMP_MS       1500
#define MOTOR_RUN_MS        3000
#define SETTLE_MS           2000     // let the swing die down before weighing
#define LOADCELL_SAMPLES    16
#define PORTION_MIN_GRAMS   (PORTION_GRAMS_NOMINAL * 0.5f)  // less than this in the bowl = feed did not drop
#define BOWL_EMPTY_GRAMS    1.0f     // after scattering the bowl should read within this of zero

#define BATTERY_DIVIDER     (133.0f / 33.0f)
#define BATTERY_LOW_VOLTS   6.6f     // 3.3 V per cell on a 2S pack
#define BATTERY_WARN_VOLTS  6.8f

#define MAX_SCHEDULE        12
#define MDNS_HOSTNAME       "afd"           // dashboard answers at http://afd.local
#define NTP_SERVER          "pool.ntp.org"
#define TZ_INFO             "EST5EDT,M3.2.0,M11.1.0"   // US Eastern
