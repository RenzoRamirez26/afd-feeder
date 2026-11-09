# AFD software

Firmware, dashboard and a simulated feeder for the Automated Food Dispenser.
Everything here runs with no hardware: the simulator stands in for the ESP32,
and the firmware itself can run on a bare ESP32 with simulated sensors and motors.

```
afd_software/
  dashboard/index.html          the web dashboard (one file, Alpine.js inlined, no build step)
  dashboard/variants/           alternative looks for the same API: vanilla, grafana, pico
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
  telemetry/                    Grafana + InfluxDB in Docker and bridge.py (history, off-board) -> telemetry/README.md
```

## 1. Run the demo on your computer (two minutes)

```
cd afd_software
python sim/sim_server.py
```

Open http://localhost:8080. From a phone on the same Wi-Fi, use your computer's
address instead of localhost (`ipconfig` on Windows, `ifconfig` on Mac).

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
4. Flash. The Serial Monitor (115200) prints the board's address; open it in a browser.

In this mode the Serial Monitor accepts single-letter commands:
`r` refill hopper, `e` empty hopper, `j` arm a jam for the next cycle, `b` set the battery low.

If the board cannot join your Wi-Fi it starts its own network, `TankFeeder-Setup`,
and serves the dashboard at http://192.168.4.1.

## 3. Move to real hardware, one part at a time

Set `SIMULATE_HARDWARE 0` and install **HX711** (Bogdan Necula) and **RTClib**
(Adafruit). `hal_real.cpp` has one small function per part, so each can be checked
alone with the bench tests in the project plan. Calibration values to replace:

- `SCALE_FACTOR` in `hal_real.cpp`: counts per gram from a known mass.
- `MOTOR_DUTY_MAX`, `MOTOR_RUN_MS` in `config.h`: from the throw test.
- `STEPS_PER_INDEX`: 512 assumes four pockets at 90 degrees.
- `BATTERY_DIVIDER` and the ADC calibration in `hal_batteryVolts()`.

## API contract

The dashboard, the simulator and the firmware all use this. Keep them in step.

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/status` | | `{sim, time, levelPct, hopperGrams, portionGrams, lastDispense, nextDispense, battery, batteryLow, rtcSynced, dispensing, phase, lastError, schedule}` |
| POST | `/api/dispense` | | `{ok}` or 409 `{ok:false, error}` |
| GET | `/api/schedule` | | `[{time:"HH:MM", on:true}, ...]` |
| POST | `/api/schedule` | the same list | `{ok}` or 400 |
| GET | `/api/history` | | `{intervalSec: 60, samples: [{t, g, v}, ...]}`: up to 24 h of one-minute samples plus one at the start and end of each dispense, oldest first (`t` ISO time, `g` hopper grams, `v` battery volts) |
| POST | `/api/tare` | | `{ok}` |
| POST | `/api/sim/refill`, `/api/sim/empty`, `/api/sim/jam` | | simulator only |

Times are ISO 8601 in the feeder's local time zone (`TZ_INFO` in `config.h`).

## Editing the dashboard

Edit `dashboard/index.html`, refresh the browser (the simulator serves the file
live). When you are happy, run `python tools/embed_dashboard.py` and reflash so
the ESP32 carries the new page.

## Dashboard variants

`dashboard/index.html` is the default: an Alpine.js page (Alpine 3.14.1 inlined, MIT)
whose state is bound declaratively. Its component, toast stack and theme store are
registered on `alpine:init`; the tare confirmation is an accessible modal. Three
alternative takes live in `dashboard/variants/`. Each is one self-contained file that
speaks the same API, so any of them can be embedded in the firmware instead. The
variants predate `GET /api/history` and do not show the history chart.

| File | Approach | Size | Notes |
|---|---|---|---|
| `variants/vanilla.html` | Plain JS, no library (the original default page) | ~18 KB | Hand-written render(); the smallest page; theme follows the system only |
| `variants/grafana.html` | Vanilla JS, Grafana-style panel grid | ~26 KB | Stat tiles with thresholds, a battery gauge, and a 5-minute hopper-mass time series sampled by the browser |
| `variants/pico.html` | Vanilla JS + Pico.css as the design layer | ~87 KB | Semantic HTML styled by the classless Pico v2.0.6 build (inlined, MIT); same JS as `index.html`; theme selector |

While the simulator runs, every variant is also served at
`http://localhost:8080/variants/<name>.html`, so they can be compared side by side.
To serve one at `/`, or to embed it in the firmware instead of `index.html`:

```
make sim DASH=variants/grafana.html
make embed DASH=variants/grafana.html      # then reflash
```

The default page and the Pico variant have a theme selector in the header: Auto
(follows the system), Light, Dark, and Aquarium (a deep-sea accent on the dark theme).
The choice is remembered per browser under the localStorage key `afd.theme`.

The vendored libraries are inlined verbatim between comment markers at the top of
`pico.html` and the bottom of `index.html`; to upgrade one, replace that block
with the newer release.

## Security notes

- The dashboard login is HTTP Basic over plain HTTP. Fine on a home network;
  not safe if the feeder is ever exposed to the internet.
- `secrets.h` is in `.gitignore`. Never commit it.
