// Hardware abstraction layer. The main sketch only talks to these functions,
// so the same firmware runs on a bare ESP32 (hal_sim.cpp) and on the real
// feeder (hal_real.cpp). Which one compiles is set by SIMULATE_HARDWARE.
#pragma once
#include <Arduino.h>
#include <time.h>

void  hal_begin();
bool  hal_isSimulated();

// One load cell: the weigh tray under the feed wheel. It says how much feed each round really was.
// The hopper has no scale; the sketch counts its level down from each refill.
float hal_readTrayGrams();      // tared, averaged reading; NAN if the HX711 is not answering
void  hal_tareTray();           // zero it with the tray empty

// Scatter disc motor
void  hal_motorSetDuty(uint8_t percent);   // 0..100

// Feed wheel stepper
void  hal_stepperStep(int8_t dir);         // one (micro)step, dir = +1 forward / -1 back; enables the driver
void  hal_stepperRelease();                // driver off (the gearbox and pellet friction hold the wheel)
bool  hal_homeSensed();                    // true while a pocket magnet is over S1 (one magnet per pocket)

// Shutter under the weigh tray
void  hal_shutter(bool open);              // open = the four funnels empty onto the disc

// Power
float hal_batteryVolts();

// Real-time clock (DS3231 on the real build). Returns false if no RTC.
bool  hal_rtcGet(struct tm &out);
bool  hal_rtcSet(const struct tm &in);

// Called from loop() so a simulation can advance; no-op on real hardware.
void  hal_tick(uint32_t nowMs, uint8_t motorDuty);
