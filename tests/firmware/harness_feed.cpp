// harness_feed.cpp - whole feedings on simulated hardware: dose, hopper count, snag, jam, empty hopper, reboot.
#include "harness.h"

int main() {
  srand(1);                                  // the same weighing noise on every run and every C library
  setup();
  for (int i = 0; i < 1000; i++) loop();
  puts("== one round");
  float c0 = lastGrams; float g = runFeeding(1);
  CHECK(g > 123 - 8 && g < 123 + 8, "one round lands within 8 g of 123 g");
  CHECK(fabs((c0 - lastGrams) - g) < 1.5, "the hopper count dropped by what was thrown");
  puts("== half a bucket: 3 rounds, shortfall carried over");
  c0 = lastGrams; g = runFeeding(3);
  CHECK(g > 369 - 8 && g < 369 + 8, "three rounds land within 8 g of 369 g (one turn of the wheel is 12 g)");
  CHECK(lastError.length() == 0, "no error");
  puts("== snag (pellet caught, back-off frees it)");
  inject("k"); g = runFeeding(1);
  CHECK(g > 123 - 8 && g < 123 + 8 && lastError.length() == 0, "snag cleared, round completed");
  puts("== jam (stuck for good)");
  inject("j"); g = runFeeding(1);
  CHECK(strstr(lastError.c_str(), "jam"), "jam reported");
  CHECK(phase == IDLE && motorDuty == 0, "everything stopped after the jam");
  puts("== next feeding after the jam throws what the stopped round left in the tray");
  g = runFeeding(1);
  CHECK(g > 123 - 8 && g < 123 + 8 && lastError.length() == 0, "round completed");
  puts("== empty hopper");
  inject("e"); g = runFeeding(3);
  CHECK(strstr(lastError.c_str(), "no feed reached the tray"), "empty hopper reported after turns that add no weight");
  CHECK(roundsLeft == 0, "remaining rounds cancelled");
  puts("== refill to the mark, press Refilled");
  inject("r"); lastGrams = HOPPER_FULL_GRAMS; lastRefill = 1; saveHopper();
  lastGrams = 0; loadHopper();
  CHECK(fabs(lastGrams - HOPPER_FULL_GRAMS) < 0.01, "the count survives a reboot");
  g = runFeeding(6);
  CHECK(g > 738 - 8 && g < 738 + 8, "a full bucket (6 rounds) lands within 8 g of 738 g");
  printf("%s\n", fails ? "FEED HARNESS FAILED" : "FEED HARNESS PASSED");
  return fails;
}
