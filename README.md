<div align="center">

# 🐟 Automated Food Dispenser

**A Wi-Fi feeder that hangs above a big aquarium, meters one portion of pellets, and throws it across the whole surface.**

[![CI](https://github.com/RenzoRamirez26/afd-feeder/actions/workflows/ci.yml/badge.svg)](https://github.com/RenzoRamirez26/afd-feeder/actions/workflows/ci.yml)
![Status](https://img.shields.io/badge/status-design%20%26%20software-orange)
![MCU](https://img.shields.io/badge/MCU-ESP32--WROOM--32-blue?logo=espressif&logoColor=white)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![CAD](https://img.shields.io/badge/CAD-CadQuery%20%2B%20Shapr3D-6f42c1)
![License](https://img.shields.io/badge/license-TBD-lightgrey)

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

The tank is 3 ft across and 4.5 ft tall, so a feeder that drops food in one spot starves the fish at the far wall. This one:

1. **Weighs twice.** A 10 kg bar load cell under the hopper tells the phone how much food is left; a 1 kg cell under the bowl at the funnel outlet weighs every portion before it is thrown (one HX711 each).
2. **Meters a fixed portion** with a rotary pocket valve: a stepper indexes a rotor plate over a fixed lower plate, and every index releases the same volume of pellets.
3. **Scatters the portion** with a vaned spinning disc driven by a DC gear motor, speed-capped so pellets land on the water, not on the floor.
4. **Runs the schedule** on an ESP32 with a DS3231 clock, battery-powered, and **serves a phone dashboard** over Wi-Fi.

## Preview

<table align="center">
  <tr>
    <td align="center"><img src="docs/images/dashboard_preview.png" width="230"><br><sub><b>Phone dashboard</b><br>level · schedule · dispense now</sub></td>
    <td align="center"><img src="cad/previews/AFD_flinger_disc_mockup_preview.png" width="260"><br><sub><b>Flinger disc</b><br>Ø350 · 5 vanes · D-bore hub</sub></td>
    <td align="center"><img src="cad/previews/AFD_valve_plate_mockup_preview.png" width="260"><br><sub><b>Rotary valve plate</b><br>Ø340 · 4 wedge ports</sub></td>
    <td align="center"><img src="cad/previews/AFD_funnel_mockup_preview.png" width="260"><br><sub><b>Funnel</b><br>Ø350 → four Ø30 outlets</sub></td>
  </tr>
</table>

More: the [mechanical elevation and feeder-to-phone sketch](docs/diagrams/tank_feeder_diagrams.html) (open in a browser) and the
[dimensioned disc drawing](docs/drawings/AFD_flinger_disc_drawing.pdf).

## Features

| Status | Feature | Notes |
|:-:|---|---|
| 🎉 | **Phone dashboard** | Alpine.js, single file, themes (Auto / Light / Dark / Aquarium), 24 h history. Food level gauge, status, schedule editor, Dispense now, accessible tare confirmation, toast notifications. Falls back to demo data when no feeder answers. |
| 🎉 | **Simulated feeder** | `software/sim/sim_server.py`, Python standard library only. Same JSON API as the ESP32; can inject a jam or refill the hopper. |
| 🎉 | **ESP32 firmware** | Non-blocking dispense state machine, jam detection, low-battery lockout, schedule stored in NVS, NTP + RTC, HTTP Basic Auth. |
| 🎉 | **Hardware abstraction layer** | One `#define` flips the firmware between simulated and real hardware. CI compiles both. |
| 🎉 | **API contract test** | `tests/test_api_contract.py` runs the simulator and checks every endpoint on each push. |
| 🎉 | **24 h hopper history on the dashboard, served by the feeder** | `GET /api/history`: 1440 one-minute samples kept on the ESP32 (~17 KB RAM) or the simulator, drawn as an SVG chart with 1 h / 6 h / 24 h ranges, a low-level band and a crosshair. Survives page reloads. |
| 🔧 | **Telemetry: Grafana + InfluxDB stack and bridge (laptop/Pi, not the ESP32)** | `software/telemetry/`: Docker stack plus `bridge.py`, which polls `/api/status` into InfluxDB for a provisioned Grafana dashboard. History and alerts only; control stays on the phone dashboard. |
| 🎉 | **Mathematical model** | Beverloo outlet flow, pocket-volume metering, throw-speed cap, disc inertia, counter-rotation, load-cell resolution. Drove BOM Rev B. |
| 🎉 | **Parametric CAD** | CadQuery scripts export STEP/STL for the disc, valve plate and funnel, plus an orthographic drawing. |
| 🔧 | **Remaining CAD** | Lower valve plate, support cylinder, housing, motor mounts: not modelled yet. |
| 🎉 | **Controller carrier PCB** | `hardware/pcb/`: KiCad 8 schematic + board, generated by `gen_kicad.py`. 100 × 80 mm, all through-hole; sockets for the ESP32 DevKit, TMC2208 StepStick, HX711, DS3231 and buck module. Placed and netted, not yet routed. |
| ❗ | **Hardware validation** | Nothing has been flashed, printed or wired. The model's numbers are estimates until the bench tests in [decisions.md](docs/decisions.md) are run. |

## Quick start

No hardware needed. Python 3.11+ and `make`.

```bash
git clone https://github.com/RenzoRamirez26/afd-feeder.git
cd afd-feeder
make            # lists every project command
make sim        # dashboard + simulated feeder at http://localhost:8080
```

Open <http://localhost:8080>, press **Dispense now**, and watch the hopper weight drop through a full cycle.

**On the real feeder.** Once flashed, the feeder answers at <http://afd.local> on the same Wi-Fi. Scan to open:

<p align="center"><img src="docs/images/dashboard_qr.svg" alt="QR code for http://afd.local" width="160"></p>

`make qr` makes one for your laptop's address instead, for a demo of the simulator from a phone.

| Command | What it does | Needs |
|---|---|---|
| `make sim-locked` | Same, behind a password (`PASSWORD=fish` by default) | – |
| `make test` | API contract test against the simulator | `pip install pytest` |
| `make lint` | Ruff over the Python | `pip install ruff` |
| `make embed` | Bake `index.html` into `dashboard_html.h` for the firmware | – |
| `make demo-sync` | Re-copy `software/dashboard/index.html` into `docs/demo/` so the [GitHub Pages demo](https://renzoramirez26.github.io/afd-feeder/demo/) matches the real dashboard | – |
| `make qr` | QR code for the dashboard URL, printed to the terminal and saved to `docs/images/demo_qr.*` (`URL=...`) | `pip install segno` |
| `make telemetry-up` / `make telemetry-down` | Start / stop InfluxDB + Grafana at <http://localhost:3000> (admin/admin) | Docker Desktop |
| `make bridge` | Poll the feeder into InfluxDB every 10 s (`BRIDGE_ARGS="--feeder http://<esp32-ip>"`) | `make telemetry-up` |
| `make cad` | Regenerate STEP/STL exports and previews | `pip install cadquery` |
| `make docs` | Regenerate architecture diagram, BOM and drawing | `pip install reportlab matplotlib` |

On Windows without `make`, run the Python scripts the Makefile lists directly.

<details>
<summary><b>Flashing the real board</b></summary>

1. Copy `software/firmware/afd_firmware/secrets.h.example` to `secrets.h` and fill in Wi-Fi and the dashboard password. `secrets.h` is git-ignored.
2. In `config.h`, set `SIMULATE_HARDWARE 0` and check the pin map against your wiring.
3. Install ESP32 board package 3.x plus the ArduinoJson, HX711 and RTClib libraries in the Arduino IDE.
4. Board: **ESP32 Dev Module**. Upload, then open <http://afd.local> (or Serial Monitor at 115200 for the IP address).
5. Tag the commit you flashed: `git tag v0.1-flashed`.

</details>

## How the pieces fit

```
   phone browser  ──HTTP/JSON──►  ESP32 (real)   or   sim_server.py (laptop)
   index.html                       │                        │
                                 hal_real.cpp            hal_sim.cpp
                                    │
                        HX711 · stepper · Hall · MOSFET/PWM · ADC
```

Three programs share **one JSON API** (`GET /api/status`, `POST /api/dispense`, `GET/POST /api/schedule`, `POST /api/tare`, `GET /api/history`),
documented in [`software/README.md`](software/README.md). The contract test guards it and the PR template asks whether a change
touches it. Change dashboard, simulator and firmware together, in one commit.

## Bill of materials

AFD-001 Rev C. Headline parts: ESP32 DevKit, DS3231 RTC, 10 kg + 1 kg bar load cells with two HX711s, NEMA 17 stepper
with a 5.18:1 planetary gearbox on a TMC2208 StepStick driver (A4988 needs ≥ 8 V; the 2S pack is 6.0–8.4 V) and A3144 home sensor, DC gear motor + MOSFET
driver, 2S 18650 pack with BMS and buck converter, three-line suspension, seven PETG printed parts.

<p align="center">
  <a href="docs/bom/output/AFD_Bill_of_Materials.pdf"><img src="docs/images/bom_page1.png" alt="Bill of materials, page 1" width="720"></a><br>
  <sub>Click for the full 4-page PDF. Regenerate with <code>make bom</code>.</sub>
</p>

## Controller PCB

One carrier board that every electrical part plugs into or screws onto — `hardware/pcb/`, a KiCad 8 project
generated by `hardware/pcb/gen_kicad.py` (change a pin or a position there, re-run, and the files regenerate
byte-for-byte).

<p align="center">
  <img src="hardware/pcb/afd_controller_placement.svg" alt="Controller carrier PCB, Rev A placement" width="720"><br>
  <sub>Rev A · 100 × 80 mm · 2 layers · 28 parts, 28 nets · placed and netted, <b>unrouted</b></sub>
</p>

| Block | Parts on the board |
|---|---|
| Power | J1 2S pack → F1 3 A fuse → Q2 P-MOSFET reverse protection → SW1 → VBAT; MP1584 buck → 5 V → DevKit VIN; 100k/33k divider → GPIO34 |
| Disc motor | IRLZ44N low-side switch on GPIO25, gate resistor + pull-down, 1N5822 flyback, screw terminal |
| Valve stepper | StepStick socket (TMC2208; A4988/DRV8825 fit but need VMOT ≥ 8 V), STEP/DIR/EN on GPIO 26/27/14, microstep jumpers, JST header |
| Sensing & time | two HX711 sockets: hopper (GPIO 32/33) and bowl (GPIO 16/17), DS3231 socket (I2C 21/22), Hall header with 10k pull-up (GPIO13), spare I2C header |

Pin map, wiring, driver and microstep settings, and the
steps to route it and plot Gerbers are in [`hardware/pcb/README.md`](hardware/pcb/README.md).

## Repository layout

```
software/      firmware (ESP32), dashboard (HTML), simulated feeder,              -> software/README.md
               telemetry (Grafana + InfluxDB stack and bridge, off-board)       -> software/telemetry/README.md
cad/           parametric CAD scripts (CadQuery) and their STEP/STL exports     -> cad/README.md
hardware/      controller carrier PCB (KiCad 8, generated by pcb/gen_kicad.py)  -> hardware/pcb/README.md
tests/         API contract test, run by CI against the simulator
docs/
  decisions.md   decisions log: what was decided, why, and what is still open
  architecture/  system architecture diagram generator + SVG/PDF/draw.io
  bom/           bill of materials generator + PDF
  drawings/      dimensioned part drawings
  diagrams/      mechanical sketch and feeder-to-phone overview (HTML)
  images/        screenshots used in this README
  charter/       project charter gap analysis
  references/    course handouts and papers this design draws on
```

## Documents

| Doc No. | Title | Rev | Where |
|---|---|:-:|---|
| AFD-001 | Bill of Materials | B | [docs/bom](docs/bom) |
| AFD-002 | System Architecture | A | [docs/architecture](docs/architecture) |
| AFD-003 | ESP32 Firmware | B | [software/firmware](software/firmware) |
| AFD-004 | Flinger Disc Drawing | A | [docs/drawings](docs/drawings) |
| AFD-005 | Controller Carrier PCB | A | [hardware/pcb](hardware/pcb) |
| — | Project Charter | draft | Claude Docs, linked from [docs/README.md](docs/README.md) |
| — | Physical Model & Signaling Concept | draft | Claude Docs |
| — | Mathematical & Physical Model | draft | Claude Docs |

## Open design questions

The model surfaced these; each is settled by a bench test, then recorded in [`docs/decisions.md`](docs/decisions.md).

- **Valve motor (decided 2026-12-01).** A geared NEMA 17 (5.18:1). The rescaled rotor drags 0.24–0.34 N·m of feed, and a caught 7 mm pellet would take 2–5 N·m to crush, so the valve has an anti-pinch flap, a UHMW-taped lower plate, and firmware that backs off and retries.
- **Suspension.** A single rope and swivel lets the body counter-rotate (~75 RPM). Three lines should stop it.
- **Port width.** Rotor ports of about 22° for a 12 g index, not the 40° first sketched.
- **Disc speed.** Capped at 96–165 RPM at 0.10 m above the water; calibrate with a throw test.
- **Battery.** Two cells plus a buck converter, or one cell plus a boost converter.

## Toolchain

Record the versions you build with here so a later rebuild matches.

| Tool | Version |
|---|---|
| Arduino IDE | ___ |
| ESP32 board package | 3.x (CI); also builds on 2.x |
| ArduinoJson · HX711 · RTClib | ___ · ___ · ___ |
| Python | 3.11+ |
| CadQuery · ReportLab · matplotlib | ___ · ___ · ___ |
| Shapr3D (mechanical) · KiCad (PCB) | ___ · 8.x (files are KiCad 8 format) |

## Conventions

- Dimensions in millimetres. Document numbers `AFD-NNN`, revisions `A, B, C`.
- `secrets.h` is never committed; copy from `secrets.h.example`.
- Generated files (`dashboard_html.h`, STEP/STL, PDFs) are committed so they can be viewed on GitHub, but the scripts are the source: edit the script, re-run, commit both.
- Every settled design question gets a row in `docs/decisions.md`.
- CI lints the Python, runs the contract test, and compiles the firmware in both simulated and real-hardware modes with arduino-cli.

## License

Not yet chosen. MIT for the code and CERN-OHL-P for the hardware are the usual pair for a project like this.

<div align="center">
<sub>Built by Lorenzo Ramirez (<a href="https://github.com/RenzoRamirez26">RenzoRamirez26</a>) and Ramon Reyes · Delaware State University senior design, Fall 2026 · <a href="#-automated-food-dispenser">back to top ↑</a></sub>
</div>
