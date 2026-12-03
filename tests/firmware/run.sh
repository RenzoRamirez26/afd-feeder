#!/bin/sh
# Builds the firmware for a PC against stub Arduino headers and runs it through whole feedings on simulated hardware.
#
#   tests/firmware/run.sh                 both harnesses; exits 0 if every check passes
#   PLANT=early tests/firmware/run.sh     plants a fault (the shutter opens before the disc has settled) and exits 0
#                                         only if the disc harness catches it
#   PLANT=windup tests/firmware/run.sh    plants another (the loop trims on a reading of 0 and winds up while ramping,
#                                         as it did before December 2026): the disc overshoots
#
# Needs g++ and ArduinoJson. ARDUINOJSON=<its folder> uses a copy you have; otherwise v7.4.2 is cloned from GitHub
# into the build folder. BUILD_DIR=<folder> keeps the build; otherwise a temporary folder is used.
# It never reads secrets.h: the build uses secrets.h.example.
set -e
here=$(cd "$(dirname "$0")" && pwd)
fw=$(cd "$here/../../software/firmware/afd_firmware" && pwd)
build=${BUILD_DIR:-$(mktemp -d)}
aj=${ARDUINOJSON:-$build/ArduinoJson}
[ -d "$aj/src" ] || git clone -q --depth 1 --branch v7.4.2 https://github.com/bblanchon/ArduinoJson "$aj"
rm -rf "$build/fw" && mkdir -p "$build/fw"
for f in config.h hal.h tach.h dashboard_html.h hal_real.cpp hal_sim.cpp; do cp "$fw/$f" "$build/fw/"; done
cp "$fw/afd_firmware.ino" "$build/fw/main.cpp"
cp "$fw/secrets.h.example" "$build/fw/secrets.h"
sed -i 's/^#define SIMULATE_HARDWARE .*/#define SIMULATE_HARDWARE 1/' "$build/fw/config.h"
if [ "$PLANT" = early ]; then
  sed -i -e 's/^#define MOTOR_RAMP_MS .*/#define MOTOR_RAMP_MS 300/' -e 's/^#define DISC_SETTLE_MS .*/#define DISC_SETTLE_MS 0/' \
         -e 's/^#define DISC_RPM_BAND .*/#define DISC_RPM_BAND 0.60f/' "$build/fw/config.h"
elif [ "$PLANT" = windup ]; then
  sed -i -e 's/^#define DISC_TACH_INTERVALS .*/#define DISC_TACH_INTERVALS 4/' "$build/fw/config.h"
  sed -i -e 's/if (rpm > 0) {/if (true) {/' -e 's/if (!ramping) discInteg = /discInteg = /' "$build/fw/main.cpp"
  grep -q 'if (true) {' "$build/fw/main.cpp" && ! grep -q 'if (!ramping) discInteg' "$build/fw/main.cpp" || { echo "the planted fault no longer matches the firmware's text"; exit 1; }
elif [ -n "$PLANT" ]; then
  echo "unknown PLANT=$PLANT"; exit 1
fi
status=0
for h in feed disc; do
  g++ -std=c++17 -w -I"$here/stubs" -I"$here" -I"$aj/src" -I"$build/fw" \
      "$here/harness_$h.cpp" "$build/fw/hal_sim.cpp" "$build/fw/hal_real.cpp" -o "$build/harness_$h"
  if [ -n "$PLANT" ]; then
    [ "$h" = disc ] || continue
    if "$build/harness_$h" > "$build/planted.txt"; then
      echo "planted fault '$PLANT' was NOT caught: the disc harness is blind"; status=1
    else
      echo "planted fault '$PLANT' caught: $(grep -m1 FAIL "$build/planted.txt")"
    fi
  else
    "$build/harness_$h" || status=1
  fi
done
exit $status
