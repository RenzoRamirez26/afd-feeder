// harness_disc.cpp - the disc's speed loop on simulated hardware. The simulated Hall switch gives pulses, read the
// way the feeder reads them (tach.h), so a loop that overshoots or opens the shutter too soon fails here.
#include "harness.h"

int main() {
  srand(1);
  setup();
  for (int i = 0; i < 1000; i++) loop();
  puts("== disc speed held while a round leaves");
  float g = runFeeding(1);
  CHECK(g > 123 - 8 && g < 123 + 8 && lastError.length() == 0, "round completed");
  printf("  spin-up peak %.0f RPM, %.0f when the shutter opened, lowest %.0f while the round left, mean %.1f\n",
         spinUpPeakRpm, shutterOpenRpm, releaseLowRpm, lastDiscRpm);
  CHECK(spinUpPeakRpm < DISC_RPM * 1.12f, "the disc never read more than 12 % over DISC_RPM while spinning up");
  CHECK(fabsf(shutterOpenRpm - DISC_RPM) <= DISC_RPM * 0.06f, "the shutter opened with the disc within 6 % of DISC_RPM");
  CHECK(releaseLowRpm > DISC_RPM * 0.80f, "the disc stayed above 80 % of DISC_RPM while the round left");
  CHECK(lastDiscRpm > DISC_RPM * 0.93f && lastDiscRpm < DISC_RPM * 1.07f, "mean disc speed during the release within 7 % of DISC_RPM");
  puts("== the shutter closes when the tray reads empty, not after a fixed time");
  printf("  shutter open %u ms, tray read empty after %ld ms, %.1f g in the tray when it closed\n",
         shutterOpenMs, (long)lastReleaseMs, trayAtCloseGrams);
  CHECK(lastReleaseMs > 300 && lastReleaseMs < 900, "the tray was seen to empty between 0.3 and 0.9 s after the shutter opened");
  CHECK(shutterOpenMs >= RELEASE_MIN_MS && shutterOpenMs < 1400, "the shutter closed within 1.4 s, well before RELEASE_MS");
  CHECK(trayAtCloseGrams < 1.0f, "the tray was empty when the shutter closed: nothing was pinched");
  puts("== a funnel bridges: the shutter waits the full time, then the weighing reports what hangs");
  inject("h"); g = runFeeding(1);
  printf("  shutter open %u ms, %.1f g in the tray when it closed, thrown %.1f g\n", shutterOpenMs, trayAtCloseGrams, lastPortion);
  CHECK(shutterOpenMs >= RELEASE_MS && shutterOpenMs < RELEASE_MS + 50, "the shutter stayed open for RELEASE_MS");
  CHECK(lastReleaseMs == -1, "no release time is reported when the tray was not seen to empty");
  CHECK(strstr(lastError.c_str(), "feed left in the tray"), "the feed that hangs is reported");
  CHECK(lastPortion > 123 - 31 - 8 && lastPortion < 123 - 31 + 8, "only what left the tray is counted as thrown");
  inject("h"); g = runFeeding(1);
  CHECK(lastError.length() == 0 && lastPortion > 123 - 8 && lastPortion < 123 + 8 && trayAtCloseGrams < 1.0f,
        "funnel cleared: the next round tops the tray up, throws a full round and clears the error");
  puts("== Hall switch unplugged: the round still goes out, at a fixed duty, and says so");
  inject("t"); g = runFeeding(1);
  CHECK(g > 123 - 8 && g < 123 + 8, "round thrown");
  CHECK(strstr(lastError.c_str(), "disc speed sensor"), "the missing sensor is reported");
  CHECK(lastDiscRpm != lastDiscRpm, "no speed is reported when none was measured");
  inject("t"); g = runFeeding(1);
  CHECK(g > 123 - 8 && g < 123 + 8 && lastError.length() == 0 && lastDiscRpm == lastDiscRpm, "sensor back: normal round, error cleared");
  puts("== disc jammed: cycle stops, shutter stays shut, feed stays in the tray");
  float c0 = lastGrams;
  inject("d"); g = runFeeding(1);
  CHECK(strstr(lastError.c_str(), "disc jammed"), "jam reported");
  CHECK(phase == IDLE && motorDuty == 0, "motor off after the jam");
  CHECK(trayPrev > 100, "the round is still in the tray");
  puts("== next feeding throws the round the jam left, without turning the wheel");
  g = runFeeding(1);
  CHECK(lastError.length() == 0 && lastPortion > 100, "round completed");
  CHECK(fabs((c0 - lastGrams) - 123) < 10, "the hopper count dropped once for that round, not twice");
  printf("%s\n", fails ? "DISC HARNESS FAILED" : "DISC HARNESS PASSED");
  return fails;
}
