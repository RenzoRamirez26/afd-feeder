<div align="center">

# 🐟 Automated Food Dispenser

**A Wi-Fi feeder that hangs over a fish tank, weighs out each round of feed, and throws it in a ring midway to the wall.**

**[▶ Try the phone dashboard demo](https://renzoramirez26.github.io/afd-feeder/demo/)** · runs in your browser, no feeder needed

[![CI](https://github.com/RenzoRamirez26/afd-feeder/actions/workflows/ci.yml/badge.svg)](https://github.com/RenzoRamirez26/afd-feeder/actions/workflows/ci.yml)
![Status](https://img.shields.io/badge/status-design%20%26%20software-orange)
![MCU](https://img.shields.io/badge/MCU-ESP32--WROOM--32-blue?logo=espressif&logoColor=white)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![CAD](https://img.shields.io/badge/CAD-build123d%20(text--to--cad)-6f42c1)
[![License](https://img.shields.io/badge/license-MIT%20%C2%B7%20CERN--OHL--P%20%C2%B7%20CC%20BY%204.0-blue)](LICENSES/README.md)

Senior Design · Electrical Engineering · Fall 2026

<img src="docs/architecture/output/AFD_System_Architecture.svg" alt="System architecture" width="820">

</div>

> **Where this stands:** the design, the math model, the dashboard, the simulator and the firmware exist and are tested in CI.
> **No hardware has been built yet.** Everything below runs on your laptop with a simulated feeder.

---

## Contents

- [What it does](#what-it-does)
- [Preview](#preview)
- [Features](#features)
- [Quick start](#quick-start)
- [How the pieces fit](#how-the-pieces-fit)
- [Bill of materials](#bill-of-materials)
- [Controller PCB](#controller-pcb)
- [Repository layout](#repository-layout)
- [Documents](#documents)
- [Open design questions](#open-design-questions)
- [Toolchain](#toolchain)
- [Conventions](#conventions)
- [License](#license)

## What it does

The DSU aquaponics tanks hold 2,500 gal each and are about 8 ft across, with about 200 fish per tank. A feeder that drops food in one spot feeds only the fish under it. This one hangs over the middle of the tank on one rod and:

1. **Weighs every round.** A feed wheel with eight pockets turns 45° at a time, about 12 g, into a weigh tray on a 1 kg load cell, and stops when the tray holds 123 g. Half a bucket is three rounds.
2. **Counts the hopper down.** The hopper is not weighed. Its level starts at 3.1 kg when someone refills it to the mark and presses Refilled, and drops by every gram the tray weighs.
3. **Scatters the round.** A small servo turns a shutter under the tray; the feed falls through four holes onto a spinning disc with a cone and six curved vanes. One disc speed lands it in a ring about midway between the feeder and the tank wall.
4. **Runs the schedule** on an ESP32 with a DS3231 clock, battery-powered, and **serves a phone dashboard** over Wi-Fi.

Feed: Purina AquaMax, sized for anything from 0.5 mm crumble to a 3 mm pellet. The design's numbers and where each came from are in [`docs/contract.md`](docs/contract.md).

## Preview

<table align="center">
  <tr>
    <td align="center"><img src="docs/images/dashboard_preview.png" width="230"><br><sub><b>Phone dashboard</b><br>level · schedule · dispense now</sub></td>
    <td align="center"><img src="cad/previews/rod_feeder_sections.png" width="560"><br><sub><b>The feeder in section</b><br>hopper · metering · spreader · base, on one fixed hollow rod</sub></td>
  </tr>
</table>

<p align="center">
  <a href="docs/drawings/AFD_exploded_view.svg"><img src="docs/drawings/AFD_exploded_view.png" alt="Exploded view: the path the feed takes" width="820"></a><br>
  <sub><b>Exploded view</b> · the amber band is the path a portion of feed takes, from the fill cap to the spreader's vanes</sub>
</p>

<p align="center">
  <a href="docs/drawings/AFD_spreader_drive.mp4"><img src="docs/drawings/AFD_spreader_drive.gif" alt="The spreader's drive turning: the pinion turns the sleeve gear, and the disc with it" width="560"></a><br>
  <sub><b>Spreader drive</b> · the disc motor's pinion turns the sleeve gear, and the disc with it, three turns to one · the cover and the disc are lifted to show the gears · about 20 times slower than the 165 RPM the firmware is set to hold</sub>
</p>

### Drawings

The drawing set is [`docs/drawings/AFD_module_drawings.pdf`](docs/drawings/AFD_module_drawings.pdf): 12 A2 sheets with top, front,
right and isometric views and the sections of each module. Four of them:

<table align="center">
  <tr>
    <td align="center"><a href="docs/drawings/AFD_module_drawings.pdf"><img src="docs/images/drawings/sheet_01_hopper_outside.png" width="400"></a><br><sub><b>Hopper</b> · outside views</sub></td>
    <td align="center"><a href="docs/drawings/AFD_module_drawings.pdf"><img src="docs/images/drawings/sheet_04_metering_section_a.png" width="400"></a><br><sub><b>Metering module</b> · section A-A</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/drawings/AFD_module_drawings.pdf"><img src="docs/images/drawings/sheet_08_spreader_outside.png" width="400"></a><br><sub><b>Spreader</b> · outside views</sub></td>
    <td align="center"><a href="docs/drawings/AFD_module_drawings.pdf"><img src="docs/images/drawings/sheet_11_base_section_a.png" width="400"></a><br><sub><b>Base</b> · section A-A</sub></td>
  </tr>
</table>

The same exploded view with other subjects ([how they were designed](docs/design/exploded_view.md)):

<table align="center">
  <tr>
    <td align="center"><a href="docs/drawings/AFD_exploded_view_names.svg"><img src="docs/drawings/AFD_exploded_view_names.png" width="270"></a><br><sub><b>The six main parts</b></sub></td>
    <td align="center"><a href="docs/drawings/AFD_exploded_view_electronics.svg"><img src="docs/drawings/AFD_exploded_view_electronics.png" width="270"></a><br><sub><b>Electronics, sensors, motors</b></sub></td>
    <td align="center"><a href="docs/drawings/AFD_exploded_view_parts.svg"><img src="docs/drawings/AFD_exploded_view_parts.png" width="270"></a><br><sub><b>Every level, numbered</b></sub></td>
  </tr>
</table>

The drawings give no tolerances and nothing has been built from them. More drawings (plans, power, the gaps feed can reach, the
fit-test print) are in [`cad/README.md`](cad/README.md), and where the feed lands is in
[`docs/model/RESULTS.md`](docs/model/RESULTS.md). The first mock-ups (a 350 mm flinger disc, a valve plate, a funnel) and their
[disc drawing](docs/drawings/AFD_flinger_disc_drawing.pdf) are kept in `cad/` as history; the rod layout replaces them.

## Features

🎉 working (in the simulator or on paper) · 🔧 designed, still to be tested on hardware · ❗ not started

| Status | Feature | Notes |
|:-:|---|---|
| 🎉 | **Phone dashboard** | Alpine.js, single file, themes (Auto / Light / Dark / Aquarium), 24 h history. Food level gauge, status, schedule editor, Dispense now, accessible tare confirmation, toast notifications. Falls back to demo data when no feeder answers. |
| 🎉 | **Simulated feeder** | `software/sim/sim_server.py`, Python standard library only. Same JSON API as the ESP32, dosing by weight like the firmware; can inject a jam, empty or refill the hopper. |
| 🎉 | **ESP32 firmware** | Non-blocking dispense state machine that doses each round by weight, counted hopper level, jam and empty-hopper detection, low-battery lockout, schedule stored in NVS, NTP + RTC, HTTP Basic Auth. |
| 🎉 | **Hardware abstraction layer** | One `#define` flips the firmware between simulated and real hardware. CI compiles both. |
| 🎉 | **Tests** | `tests/`: the API contract against the simulator on each push; the carrier board against the firmware's pin map; and the feed delivery model against closed-form answers. |
| 🎉 | **24 h hopper history on the dashboard, served by the feeder** | `GET /api/history`: 1440 one-minute samples kept on the ESP32 (~17 KB RAM) or the simulator, drawn as an SVG chart with 1 h / 6 h / 24 h ranges, a low-level band and a crosshair. Survives page reloads. |
| 🔧 | **Telemetry: Grafana + InfluxDB stack and bridge (laptop/Pi, not the ESP32)** | `software/telemetry/`: Docker stack plus `bridge.py`, which polls `/api/status` into InfluxDB for a provisioned Grafana dashboard. History and alerts only; control stays on the phone dashboard. |
| 🎉 | **First mathematical model (earlier layout)** | Beverloo outlet flow, pocket-volume metering, throw-speed cap, disc inertia, counter-rotation, load-cell resolution. Drove BOM Rev B. |
| 🔧 | **Feed delivery model for the rod layout** | [`docs/model/`](docs/model/RESULTS.md): feed budget, slot flow, pellets on the vaned disc, where they land by disc speed, height and feed size, how the feeder hangs, and the disc's motor against one round (the reason the firmware holds the disc's speed). On assumed pellet properties until the bench tests are done. |
| 🎉 | **First CAD mock-ups (earlier layout)** | CadQuery scripts export STEP/STL for a disc, valve plate and funnel, plus an orthographic drawing. Superseded by the rod layout. |
| 🔧 | **Rod layout (current design)** | [`cad/layout/rod_feeder.py`](cad/README.md): four closed modules on one fixed hollow rod, dosing by weight; 120 parts with screws, gears and cable routes, drawn round the bought parts by name. The build stops on a clash, on a weighed part too near a fixed one, on a gap wide enough for the smallest feed, or if the disc's Hall switch sits too far from its magnets. |
| 🔧 | **Module models, drawings and exploded view** | [`cad/layout/modules.py`](cad/README.md): the hopper, metering module, spreader, base and rod as 3D models of their own, sorted from the same build as the full feeder. [`docs/drawings/AFD_module_drawings.pdf`](docs/drawings/AFD_module_drawings.pdf): 12 sheets of views and sections. [`docs/drawings/AFD_exploded_view.svg`](docs/drawings/AFD_exploded_view.svg): the feeder pulled apart in 27 levels, in layered vector art ([design record](docs/design/exploded_view.md)). No tolerances yet; nothing built. |
| 🔧 | **Fit-test print** | [`cad/layout/fit_test.py`](docs/print-fits.md): six slices of the real parts, 145 cm³ of resin, to check the 0.3 mm gaps before the full print, and an optional 24 mm liner for the funnel mouths. STL files in `cad/exports/fit_test/`. |
| 🔧 | **Controller carrier PCB, Rev E** | `hardware/pcb/`: KiCad 8 schematic + board, generated by `gen_kicad.py`. 100 × 80 mm, all through-hole; sockets for the ESP32 DevKit, TMC2208 StepStick, DRV8874 disc driver (Pololu's pin order), Pololu 5 V regulator, one HX711 and DS3231, a servo header and a header for the disc's Hall switch. Routed: power drawn by hand on the front, signals on the back, ground poured on both sides; KiCad DRC reports no errors and nothing unconnected. Check the regulator's pin names against its silkscreen before soldering. |
| ❗ | **Hardware validation** | Nothing has been flashed, printed or wired. The model's numbers are estimates until the bench tests listed in [`docs/contract.md`](docs/contract.md) are run. |

## Quick start

No hardware needed. Python 3.11+ and `make`.

```bash
git clone https://github.com/RenzoRamirez26/afd-feeder.git
cd afd-feeder
make            # lists every project command
make sim        # dashboard + simulated feeder at http://localhost:8080
```

Open <http://localhost:8080>, press **Dispense now**, and watch a round being weighed into the tray, thrown, and taken off the hopper count.

**On the real feeder.** Once flashed, the feeder answers at <http://afd.local> on the same Wi-Fi. Scan to open:

<p align="center"><img src="docs/images/dashboard_qr.svg" alt="QR code for http://afd.local" width="160"></p>

`make qr` makes one for your laptop's address instead, for a demo of the simulator from a phone.

| Command | What it does | Needs |
|---|---|---|
| `make sim-locked` | Same, behind a password (`PASSWORD=fish` by default) | – |
| `make test` | All tests: API contract against the simulator, board against firmware pins, the routed board, feed model | `pip install pytest` (the model tests also need `numpy matplotlib`) |
| `make firmware-test` | The firmware built for a PC and run through whole feedings on simulated hardware, with three planted faults it must catch, and once more without the flywheel ring | `g++`; fetches ArduinoJson from GitHub |
| `make lint` | Ruff over the Python | `pip install ruff` |
| `make embed` | Bake `index.html` into `dashboard_html.h` for the firmware | – |
| `make demo-sync` | Re-copy `software/dashboard/index.html` into `docs/demo/` so the [GitHub Pages demo](https://renzoramirez26.github.io/afd-feeder/demo/) matches the real dashboard | – |
| `make qr` | QR code for the dashboard URL, printed to the terminal and saved to `docs/images/demo_qr.*` (`URL=...`) | `pip install segno` |
| `make telemetry-up` / `make telemetry-down` | Start / stop InfluxDB + Grafana at <http://localhost:3000> (admin/admin) | Docker Desktop |
| `make bridge` | Poll the feeder into InfluxDB every 10 s (`BRIDGE_ARGS="--feeder http://<esp32-ip>"`) | `make telemetry-up` |
| `make model` | Run the feed delivery model: `docs/model/RESULTS.md` and its plots | `pip install numpy matplotlib` |
| `make power` | Run the battery model: `docs/model/POWER.md` | – |
| `make bom` | Regenerate the bill of materials PDF | `pip install reportlab` |
| `make cad` | Regenerate the first mock-ups' STEP/STL exports (the rod layout builds with `cad run`, see `cad/README.md`) | `pip install cadquery` |
| `make docs` | Regenerate architecture diagram, BOM and drawing | `pip install reportlab matplotlib` |

On Windows without `make`, run the Python scripts the Makefile lists directly.

<details>
<summary><b>Flashing the real board</b></summary>

1. Copy `software/firmware/afd_firmware/secrets.h.example` to `secrets.h` and fill in Wi-Fi and the dashboard password. `secrets.h` is git-ignored.
2. In `config.h`, set `SIMULATE_HARDWARE 0` and check the pin map against your wiring.
3. Install ESP32 board package 3.x plus the ArduinoJson, HX711 and RTClib libraries in the Arduino IDE.
4. Board: **ESP32 Dev Module**. Upload, then open <http://afd.local> (or Serial Monitor at 115200 for the IP address).

</details>

## How the pieces fit

```
   phone browser  ──HTTP/JSON──►  ESP32 (real)   or   sim_server.py (laptop)
   index.html                       │                        │
                                 hal_real.cpp            hal_sim.cpp
                                    │
                   HX711 · stepper · Hall · servo · disc driver + speed · ADC
```

Three programs share **one JSON API** (`GET /api/status`, `POST /api/dispense`, `GET/POST /api/schedule`, `POST /api/tare`, `POST /api/refilled`, `GET /api/history`),
documented in [`software/README.md`](software/README.md). A contract test checks that the simulator answers as the API
says. If you change the API, change the dashboard, the simulator and the firmware together.

## Bill of materials

AFD-001 Rev G. Headline parts: ESP32 DevKit, DS3231 RTC, one 1 kg bar load cell with an HX711, NEMA 17 stepper
with a 5.18:1 planetary gearbox on a TMC2208 StepStick driver (A4988 needs ≥ 8 V; the 2S pack is 6.0–8.4 V), A3144 Hall switch,
FEETECH FS90MG shutter servo, Pololu 37D gear motor on a DRV8874 driver with a second Hall switch for the disc's speed,
a 2S 18650 pack with its own protection (a 7,800 mAh pack is chosen for the next revision; see *Battery life* below), an inline 3 A fuse, a sealed toggle switch, a charging jack and a Pololu
5 V regulator, and 25 resin printed parts (Form 3L).

<p align="center">
  <a href="docs/bom/output/AFD_Bill_of_Materials.pdf"><img src="docs/images/bom_page1.png" alt="Bill of materials, page 1" width="720"></a><br>
  <sub>Click for the full 4-page PDF. Regenerate with <code>make bom</code>.</sub>
</p>

## Controller PCB

One carrier board that every electrical part plugs into or screws onto: `hardware/pcb/`, a KiCad 8 project
generated by `hardware/pcb/gen_kicad.py` (change a pin or a position there, re-run, and the files regenerate
byte-for-byte).

<p align="center">
  <img src="hardware/pcb/afd_controller_placement.svg" alt="Controller carrier PCB, Rev E, routed" width="720"><br>
  <sub>Rev E · 100 × 80 mm · 2 layers · 33 parts, 33 nets · <b>routed</b>: front red, back blue, ground pours not drawn</sub>
</p>

How it is routed: the power tracks are drawn by hand on the front, 1.5 mm wide where the full battery current flows
(3.2 A at a 10 °C rise; the fuse is 3 A) and 1.0 mm for the disc motor and the 5 V rail; the signal tracks are placed by
the router and kept in `routes.json`; both sides have a ground pour. KiCad's design-rule check with the pours filled
reports 0 errors and 0 unconnected items. Not built or ordered yet.

| Block | Parts on the board |
|---|---|
| Power | 2S pack → inline 3 A fuse → panel switch → J1 → Q2 P-MOSFET reverse protection → SW1 (a jumper on Rev E, where the clock-run power switch goes in Rev F) → VBAT; Pololu D24V22F5 → 5 V → DevKit VIN; 100k/33k divider → GPIO34 |
| Disc motor | DRV8874 carrier socket: speed on GPIO 25, direction on GPIO 17, wake on GPIO 4; current limit about 1.5 A; current sense to GPIO 35; screw terminal. Hall header for the disc's speed on GPIO 16 |
| Valve stepper | StepStick socket (TMC2208; A4988/DRV8825 fit but need VMOT ≥ 8 V), STEP/DIR/EN on GPIO 26/27/14, microstep jumpers, JST header |
| Shutter servo | 3-pin header (GND, 5 V, signal), 220 Ω in the signal line from GPIO 18, 470 µF on 5 V beside it |
| Sensing & time | one HX711 socket for the weigh tray's scale (GPIO 32/33), DS3231 socket (I2C 21/22), Hall header with 10k pull-up (GPIO13), spare I2C header |

Pin map, wiring, driver and microstep settings, and the
steps to route it and plot Gerbers are in [`hardware/pcb/README.md`](hardware/pcb/README.md).

## Repository layout

```
software/      firmware (ESP32), dashboard (HTML), simulated feeder,              -> software/README.md
               telemetry (Grafana + InfluxDB stack and bridge, off-board)       -> software/telemetry/README.md
cad/           the rod layout (layout/rod_feeder.py), its drawings and the fit test    -> cad/README.md
hardware/      controller carrier PCB (KiCad 8, generated by pcb/gen_kicad.py)  -> hardware/pcb/README.md
tests/         API contract, board-against-firmware pins, feed delivery model
docs/
  contract.md    every number the design hangs on, and where it came from
  decisions.md   decisions log: what was decided, why, and what is still open
  print-fits.md  resin fits, and what to try on the fit-test print
  model/         feed delivery model: where the feed lands (RESULTS.md)
  architecture/  system architecture diagram generator + SVG/PDF/draw.io
  bom/           bill of materials generator + PDF
  drawings/      dimensioned part drawings
  diagrams/      mechanical sketch and feeder-to-phone overview (HTML)
  images/        screenshots used in this README
  reports/       written reports (PDF)
  charter/       project charter gap analysis
  references/    course handouts and papers this design draws on (not ours; see LICENSES)
LICENSES/        the three licenses and which files each covers
```

## Documents

| Doc No. | Title | Rev | Where |
|---|---|:-:|---|
| AFD-001 | Bill of Materials | G | [docs/bom](docs/bom) |
| AFD-002 | System Architecture | D | [docs/architecture](docs/architecture) |
| AFD-003 | ESP32 Firmware | F | [software/firmware](software/firmware) |
| AFD-004 | Flinger Disc Drawing (earlier layout) | A | [docs/drawings](docs/drawings) |
| AFD-005 | Controller Carrier PCB | E | [hardware/pcb](hardware/pcb) |
| — | Module drawings, 12 sheets | A | [docs/drawings](docs/drawings/AFD_module_drawings.pdf) |
| — | Exploded view (feed path) and five variants | v3 | [docs/drawings](docs/drawings), [design record](docs/design/exploded_view.md) |
| — | Spreader drive, animated (GIF, MP4, SVG still) | v1 | [docs/drawings](docs/drawings/AFD_spreader_drive.gif), [design record](docs/design/exploded_view.md#the-spreaders-drive-animated) |
| — | Physical Model and Signaling Concept (Assignment 2) | Oct 2026 | [PDF](docs/reports/AFD_Physical_Model_and_Signaling_Concept.pdf) |
| — | Mathematical and Physical Model | Oct 2026 | [PDF](docs/reports/AFD_Mathematical_and_Physical_Model.pdf) |

## Open design questions

Each is settled by a bench test, then recorded in [`docs/decisions.md`](docs/decisions.md). The full list is under *Not checked yet* in [`docs/contract.md`](docs/contract.md).

- **The 0.3 mm gaps.** Feed lies against three gaps that must stay under 0.35 mm for a 0.5 mm crumb. Print the fit test first; the fallback is a wider gap with a felt or brush wiper.
- **The ring.** The model says the leading vanes land feed in a full ring midway to the wall at about 165 RPM. Check where it lands, and for broken pellets, with the first printed spreader.
- **The feed.** Which AquaMax bag the facility uses (one sinks, one half floats), and whether fine crumble flows through the 14 mm slots.
- **The rod.** Whether a resin rod carries the hanging load; the final build uses a metal tube.
- **Hanging.** Hung from one line, the feeder turns against the disc (about 41 RPM empty and 24 RPM full, by the model). Two lines to the eye, or a hook that cannot turn, hold it still.
- **Battery life.** By the model the feeder as drawn lasts about 1.4 days on a charge, not the week required: the firmware never sleeps. The answer chosen is a power switch run by the clock and a 7,800 mAh pack ([`docs/design/power.md`](docs/design/power.md)); neither is built in yet and no current has been measured.
- **Power.** Whether the 5 V rail holds when the shutter servo starts; it shares the regulator with the ESP32.

## Toolchain

| Tool | Version |
|---|---|
| ESP32 Arduino core | 3.x (CI); also builds on 2.x |
| ArduinoJson · HX711 · RTClib | current releases from the Arduino Library Manager |
| Python | 3.11 or newer (CI runs 3.12) |
| text-to-cad `cad` (build123d) | 0.11.22 |
| KiCad | 8 (the board files are KiCad 8 format) |

## Conventions

- Dimensions in millimetres. Document numbers `AFD-NNN`, revisions `A, B, C`.
- `secrets.h` is never committed; copy from `secrets.h.example`.
- Generated files (`dashboard_html.h`, STEP/STL, PDFs) are committed so they can be viewed on GitHub, but the scripts are the source: edit the script, re-run, commit both.
- Each design decision, with its reason, is recorded in `docs/decisions.md`.
- CI lints the Python, runs the contract test, and compiles the firmware in both simulated and real-hardware modes with arduino-cli.

## License

Copyright (c) 2026 Lorenzo Ramirez and Ramon Reyes.

| What | License |
|---|---|
| Software: firmware, dashboard, simulator, models, tools and tests | [MIT](LICENSE) |
| Hardware: the CAD model and exports, the controller board, drawings and bill of materials | [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt) |
| Documentation and images | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |

Which folders fall under which license is in [`LICENSES/README.md`](LICENSES/README.md). The course handouts and the SRAC
paper in `docs/references/` belong to their authors, and Alpine.js keeps its own MIT notice
([`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).

<div align="center">
<sub>Built by Lorenzo Ramirez (<a href="https://github.com/RenzoRamirez26">RenzoRamirez26</a>) and Ramon Reyes · Delaware State University senior design, Fall 2026 · <a href="#-automated-food-dispenser">back to top ↑</a></sub>
</div>
