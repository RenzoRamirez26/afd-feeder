// tach.h - the disc's speed from its Hall switch's pulses.
// Shared by the real hardware (hal_real.cpp) and the PC simulation (hal_sim.cpp), so the speed loop is tested
// against the same kind of reading it gets on the feeder: nothing until the second pulse, then one figure per pulse.
#pragma once
#include <Arduino.h>
#include "config.h"

// edge: the times, in microseconds, of the last DISC_TACH_INTERVALS + 1 pulses, newest last. count: pulses so far.
// Returns the speed over the newest DISC_TACH_INTERVALS gaps; 0 with fewer than two pulses or none for TACH_STALE_US.
inline float tachRpm(const uint32_t *edge, uint32_t count, uint32_t nowUs) {
  const int last = DISC_TACH_INTERVALS;
  if (count < 2 || nowUs - edge[last] > TACH_STALE_US) return 0.0f;
  uint32_t n = count - 1 < (uint32_t)DISC_TACH_INTERVALS ? count - 1 : (uint32_t)DISC_TACH_INTERVALS;
  uint32_t span = edge[last] - edge[last - n];
  return span ? 60.0e6f * n / DISC_MAGNETS / span : 0.0f;
}
