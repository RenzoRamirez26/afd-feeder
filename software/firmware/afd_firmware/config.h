// AFD firmware configuration. Everything you might tune lives here.
#pragma once

// 1 = no hardware attached: sensors and motors are simulated in hal_sim.cpp.
//     Flash this to a bare ESP32 to develop the firmware and dashboard.
// 0 = real hardware through hal_real.cpp (needs the HX711 and RTClib libraries).
#define SIMULATE_HARDWARE 1

// ---- pins (real hardware only) -------------------------------------------
#define PIN_MOTOR_PWM     25   // D1 -> M1 gear motor (MOSFET gate or TB6612 PWM)
#define PIN_STEPPER_IN1   26   // ULN2003 IN1..IN4 -> M2 28BYJ-48
#define PIN_STEPPER_IN2   27
#define PIN_STEPPER_IN3   14
#define PIN_STEPPER_IN4   12
#define PIN_HOME_SENSOR   13   // S1 Hall switch, open collector, pulled up (active LOW)
#define PIN_HX711_DOUT    32   // U5, hopper scale (LC1, 10 kg)
#define PIN_HX711_SCK     33
#define PIN_HX711B_DOUT   16   // U7, bowl scale (LC2, 1 kg) under the funnel outlet
#define PIN_HX711B_SCK    17
#define PIN_BATTERY_ADC   34   // through a 100k / 33k divider

// ---- feeder constants ----------------------------------------------------
#define HOPPER_FULL_GRAMS   5000.0f  // what 100% means
#define PORTION_GRAMS_NOMINAL 12.2f  // one index, for the dashboard; measured value replaces it
#define STEPS_PER_REV       2048     // 28BYJ-48 half-step
#define STEPS_PER_INDEX     (STEPS_PER_REV / 4)  // 90 degrees: one pocket set
#define STEP_INTERVAL_US    1500     // ~15 RPM
#define HOME_TIMEOUT_MS     5000     // no home pulse within this = jam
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
