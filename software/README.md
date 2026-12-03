# AFD software

Firmware, dashboard and a simulated feeder for the Automated Food Dispenser.
Everything here runs with no hardware: the simulator stands in for the ESP32,
and the firmware itself can run on a bare ESP32 with simulated sensors and motors.

```
afd_software/
  dashboard/index.html          the web dashboard (one file, Alpine.js inlined, no build step)
  sim/sim_server.py             simulated feeder: serves the dashboard + the API
  firmware/afd_firmware/        ESP32 sketch
     afd_firmware.ino           Wi-Fi, web server, scheduler, dispense state machine
     config.h                   pins, constants, SIMULATE_HARDWARE switch
     hal.h                      the hardware interface the sketch talks to
     hal_sim.cpp                simulated sensors/motors (SIMULATE_HARDWARE 1)
     hal_real.cpp               real drivers, untested on hardware (SIMULATE_HARDWARE 0)
     secrets.h.example          copy to secrets.h; holds Wi-Fi and dashboard password
     dashboard_html.h           generated from dashboard/index.html
  tools/embed_dashboard.py      regenerates dashboard_html.h
  tools/make_qr.py              QR code for the dashboard URL (make qr); default output is git-ignored
  telemetry/                    Grafana + InfluxDB in Docker and bridge.py (history, off-board) -> telemetry/README.md
```

## 1. Run the demo on your computer (two minutes)

```
cd afd_software
python sim/sim_server.py
```

Open http://localhost:8080. From a phone on the same Wi-Fi, use your computer's
address instead of localhost (`ipconfig` on Windows, `ifconfig` on Mac), or run
`make qr` and scan the code it prints: it finds the laptop's LAN address itself.

Useful options:

```
python sim/sim_server.py --password fish     # browser asks for a password (any username)
python sim/sim_server.py --speed 60          # feeder clock runs 60x: a day of feedings in 24 min
```

The simulator models the hopper mass, battery drain, load-cell noise, the
dispense cycle phases and a jam fault. The "Refill (sim)", "Empty (sim)" and
"Inject jam (sim)" buttons appear on the dashboard only when it is talking to
a simulator.

The simulated scale behaves like the real HX711: "Tare empty hopper" zeroes
the reading on whatever is on the load cell at that moment, so taring with
food in the hopper hides that food (a later refill then appears not to
register). That is why the dashboard asks for confirmation before taring.
"Empty (sim)" simulates pouring the food out, so you can tare correctly and
then refill.

If you open `dashboard/index.html` directly from disk with no server running,
the page switches to a built-in demo mode so it still shows something.

## 2. Run the firmware on a bare ESP32 (no wiring)

1. Arduino IDE: install the ESP32 board package and the **ArduinoJson** library.
2. Copy `secrets.h.example` to `secrets.h`; enter your Wi-Fi name and password,
   and the dashboard password (leave `DASH_PASSWORD ""` to disable the login).
3. Leave `SIMULATE_HARDWARE 1` in `config.h`.
4. Flash. Open http://afd.local in a browser: the board advertises itself over mDNS
   as `afd` (`MDNS_HOSTNAME` in `config.h`), so the address stays the same whatever IP
   the router hands out. The Serial Monitor (115200) prints the IP as well, for networks
   that block mDNS (some campus and guest Wi-Fi). `docs/images/dashboard_qr.svg` is a QR
   code for http://afd.local; print it and stick it on the feeder.

In this mode the Serial Monitor accepts single-letter commands:
`r` refill hopper, `e` empty hopper, `j` arm a jam for the next cycle, `b` set the battery low,
`d` jam the disc, `t` unplug or replug the disc's Hall switch, `h` make one funnel bridge (31 g hangs in the tray)
or clear it.

If the board cannot join your Wi-Fi it starts its own network, `TankFeeder-Setup`,
and serves the dashboard at http://192.168.4.1.

## 3. Move to real hardware, one part at a time

Set `SIMULATE_HARDWARE 0` and install **HX711** (Bogdan Necula) and **RTClib**
(Adafruit). `hal_real.cpp` has one small function per part, so each can be checked
alone with the bench tests in the project plan. Calibration values to replace:

- `SCALE_FACTOR` in `hal_real.cpp`: counts per gram from a known mass.
- `DISC_RPM` and `MOTOR_RUN_MS` in `config.h`: from the throw test. The firmware measures the disc with a Hall
  switch (`tach.h`) and holds `DISC_RPM`; it opens the shutter only once the reading has stayed within 5 % of it for
  0.3 s (`DISC_RPM_BAND`, `DISC_SETTLE_MS`).
- `DISC_VOLTS_PER_RPM`, `DISC_VOLTS_OFFSET`, `DISC_BOOST_VOLTS`, `DISC_BOOST_MS`: the model's figures for the motor,
  the bearings and the feed (`docs/model/RESULTS.md`, section 6). Replace the first two with a bench run: hold two
  fixed duties and note the speed each gives. `DISC_KP`, `DISC_KI`: set at 7.4 V; the loop scales them with the
  battery. The loop does not trim until the Hall switch reads and does not integrate while the speed ramps: an
  earlier version did both and overshot by 40 RPM.
- `MOTOR_RAMP_MS` (2.5 s) and `DISC_SPINUP_TIMEOUT_MS` (9 s) are set for the disc with its steel flywheel ring. They
  work with the ring left off too; 1.5 s and 5 s are then enough.
- `RELEASE_ON_WEIGHT`: 1 closes the shutter once the tray reads empty, which the status reports as `releaseMs`.
  `TRAY_GONE_GRAMS` (12 g) and `TRAY_GONE_READS` (3) say what "empty" is while the disc shakes the scale: watch the
  first rounds and raise the threshold if `releaseMs` comes back empty and nothing is left in the tray. The reading
  is taken without waiting for the scale (`hal_trayGramsNow()`), so the speed loop is not held up. `RELEASE_MS` is the
  longest the shutter stays open. Set `RELEASE_ON_WEIGHT` to 0 to go back to a fixed time.
- `DISC_TACH_INTERVALS`: 1 reads the speed from the newest gap between pulses. Use 2 if the reading ripples.
- `MOTOR_JAM_AMPS`, `MOTOR_JAM_MS`: a jam is the motor at its current limit with no pulse from the Hall switch for
  that long. Check it against a stalled disc.
- `make firmware-test` runs all of this on a PC with simulated hardware (`tests/firmware/`).
- `DISC_FORWARD`: 1 runs the vanes leading. Set it to 0 to compare trailing vanes.
- `STEPS_PER_INDEX`: 512 assumes four pockets at 90 degrees.
- `BATTERY_DIVIDER` and the ADC calibration in `hal_batteryVolts()`.

## API contract

The dashboard, the simulator and the firmware all use this. Keep them in step.

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/status` | | `{sim, time, levelPct, hopperGrams, portionGrams, lastDispense, nextDispense, battery, batteryLow, rtcSynced, dispensing, phase, lastError, schedule, discRpm, discTargetRpm, releaseMs}` |
| POST | `/api/dispense` | | `{ok}` or 409 `{ok:false, error}` |
| GET | `/api/schedule` | | `[{time:"HH:MM", on:true}, ...]` |
| POST | `/api/schedule` | the same list | `{ok}` or 400 |
| GET | `/api/history` | | `{intervalSec: 60, samples: [{t, g, v}, ...]}`: up to 24 h of one-minute samples plus one at the start and end of each dispense, oldest first (`t` ISO time, `g` hopper grams, `v` battery volts) |
| POST | `/api/tare` | | `{ok}` |
| POST | `/api/sim/refill`, `/api/sim/empty`, `/api/sim/jam` | | simulator only |

Times are ISO 8601 in the feeder's local time zone (`TZ_INFO` in `config.h`).

## QR code for the dashboard

```
make qr                        # http://<this laptop's LAN IP>:8080 -> docs/images/demo_qr.* (git-ignored)
make qr URL=http://afd.local OUT=docs/images/dashboard_qr.svg   # regenerate the committed feeder code
python3 tools/make_qr.py URL --out path/to/file.svg --scale 8
```

`tools/make_qr.py` prints the code to the terminal (scan it straight off the screen) and
writes an SVG with the URL as a caption, a plain PNG beside it, and a `.txt` with the URL.
The default output `docs/images/demo_qr.*` is git-ignored, so a demo code never replaces
the committed `dashboard_qr.*` for http://afd.local; pass `OUT=` to overwrite that on purpose.
It needs `segno` (pure Python, `pip install segno`). The laptop address comes from the
socket the OS would use to reach the internet; nothing is sent.

## Editing the dashboard

Edit `dashboard/index.html`, refresh the browser (the simulator serves the file
live). When you are happy, run `python tools/embed_dashboard.py` and reflash so
the ESP32 carries the new page.

The page is an Alpine.js single file with a theme selector and the 24 h history
chart. Earlier alternatives (plain JS, Pico.css, Grafana-style) were compared and
dropped; see `docs/decisions.md` and the git history at `15a5972` and earlier if
you need them.

## Security notes

- The dashboard login is HTTP Basic over plain HTTP. Fine on a home network;
  not safe if the feeder is ever exposed to the internet.
- `secrets.h` is in `.gitignore`. Never commit it.
