# Firmware on a PC

`make firmware-test` builds the feeder's firmware with g++ against stub Arduino headers and runs it through whole
feedings on the simulated hardware (`hal_sim.cpp`). Time is simulated, so it takes about a second.

| File | What it checks |
|---|---|
| `harness_feed.cpp` | one round, three rounds and six rounds land within 8 g of their target; the hopper count; a snag that clears; a jam; an empty hopper; the count surviving a reboot |
| `harness_disc.cpp` | the disc's speed loop: no overshoot while spinning up, the shutter opens only with the disc settled, the speed holds while a round leaves; a dead speed sensor; a jammed disc |
| `run.sh` | builds and runs both. `PLANT=early` and `PLANT=windup` each plant a fault and pass only if the disc harness catches it |
| `stubs/` | just enough of the Arduino, WiFi, WebServer, Preferences, HX711 and RTClib headers to compile |

The simulated Hall switch gives pulses, and the firmware reads them through the same `tach.h` as on the feeder. The
first version of this harness read the disc's true speed instead, and so missed a loop that overshot by 40 RPM.

What it does not prove: anything about real pins, interrupts, the ADC, the motor or timing on the ESP32. The
simulated disc is a first-order model at mid bearing drag (`docs/model/disc_drive.py` is the fuller one).

Needs g++ and [ArduinoJson](https://github.com/bblanchon/ArduinoJson) (MIT licence). `run.sh` clones version 7.4.2
into its build folder; `ARDUINOJSON=<folder>` uses a copy you already have. It never reads `secrets.h`.
