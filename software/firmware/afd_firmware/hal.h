// Hardware abstraction layer. The main sketch only talks to these functions,
// so the same firmware runs on a bare ESP32 (hal_sim.cpp) and on the real
// feeder (hal_real.cpp). Which one compiles is set by SIMULATE_HARDWARE.
#pragma once
#include <Arduino.h>
#include <time.h>

void  hal_begin();
bool  hal_isSimulated();

// Load cells. Two scales: the hopper (how much food is left) and the bowl under
// the funnel outlet (how much food one portion actually was).
float hal_readGrams();          // hopper: tared, averaged reading
void  hal_tare();
float hal_readBowlGrams();      // bowl: tared, averaged reading; NAN if the HX711 is not answering
void  hal_tareBowl();

// Scatter disc motor
void  hal_motorSetDuty(uint8_t percent);   // 0..100

// Metering valve stepper
void  hal_stepperStep(int8_t dir);         // one (micro)step, dir = +1 forward / -1 back; enables the driver
void  hal_stepperRelease();                // driver off (the gearbox and pellet friction hold the rotor)
bool  hal_homeSensed();                    // true while a pocket magnet is over S1 (one magnet per pocket)

// Power
float hal_batteryVolts();

// Real-time clock (DS3231 on the real build). Returns false if no RTC.
bool  hal_rtcGet(struct tm &out);
bool  hal_rtcSet(const struct tm &in);

// Called from loop() so a simulation can advance; no-op on real hardware.
void  hal_tick(uint32_t nowMs, bool valveOpen, uint8_t motorDuty);
