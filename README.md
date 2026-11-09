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
- [Repository layout](#repository-layout)
- [Documents](#documents)
- [Open design questions](#open-design-questions)
- [Toolchain](#toolchain)
- [Conventions](#conventions)
- [License](#license)

## What it does

The tank is 3 ft across and 4.5 ft tall, so a feeder that drops food in one spot starves the fish at the far wall. This one:

1. **Weighs the hopper** with a 10 kg bar load cell (HX711) so the phone always knows how much food is left.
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
| 🔧 | **Schematic and PCB** | `hardware/` is a KiCad placeholder. |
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

| Command | What it does | Needs |
|---|---|---|
| `make sim-locked` | Same, behind a password (`PASSWORD=fish` by default) | – |
| `make test` | API contract test against the simulator | `pip install pytest` |
| `make lint` | Ruff over the Python | `pip install ruff` |
| `make embed` | Bake `index.html` into `dashboard_html.h` for the firmware | – |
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
4. Board: **ESP32 Dev Module**. Upload, open Serial Monitor at 115200 for the IP address.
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

Core components, from AFD-001 Rev B. Fasteners, wiring, sealing, consumables and tools are in the
full BOM: [`docs/bom/output/AFD_Bill_of_Materials.pdf`](docs/bom/output/AFD_Bill_of_Materials.pdf)
(regenerate with `make bom`).

| Ref | Part | Specification | Qty |
|---|---|---|:-:|
| **Control** | | | |
| U1 | Microcontroller | ESP32 DevKit (WROOM-32): Wi-Fi, scheduler, web server, motor control | 1 |
| U2 | Real-time clock | DS3231 module, 3.3 V, with backup cell | 1 |
| PCB1 | Controller board | Perfboard or custom PCB carrying U1, U2, drivers and connectors | 1 |
| **Scatter disc drive** | | | |
| M1 | DC gear motor | 6 or 12 V to match battery, 100–300 RPM, D-shaft, torque > 0.2 N·m | 1 |
| D1 | Motor driver | Logic-level MOSFET (IRLZ44N) + flyback diode, or TB6612 board | 1 |
| BRG1 | Ball bearing | Sealed (2RS), sized to the support cylinder OD; carries the disc hub | 1–2 |
| TW1 | Thrust washer | Between disc hub and cylinder shoulder | 1 |
| **Rotary pocket valve** | | | |
| M2 | Stepper motor | NEMA 17 (0.2–0.4 N·m) per torque model; 28BYJ-48 only if the torque test allows | 1 |
| D2 | Stepper driver | A4988 or DRV8825 (NEMA 17); ULN2003 if 28BYJ-48 is kept | 1 |
| S1 | Home-position sensor | A3144 Hall switch + 6 mm neodymium magnet in the rotor rim | 1 + 2 |
| **Power** | | | |
| BAT1 | Battery | Two branded 18650 cells in series, 7.4 V nominal | 2 |
| U3 | Protection / charge | 2S BMS board + 2S charger | 1 |
| U4 | Voltage regulator | Buck converter, 6–8.4 V in, 5 V out; 3.3 V from the ESP32 board | 1 |
| SW1 | Power switch | Panel-mount sealed toggle | 1 |
| F1 | Fuse | Inline holder + fuse sized to motor stall current | 1 |
| **Sensing** | | | |
| LC1 | Load cell | Bar type, 10 kg, 4-wire (a full hopper is about 5 kg) | 1 |
| U5 | Load cell amplifier | HX711 module, 3.3 V supply | 1 |
| **Rigging** | | | |
| – | Suspension lines | Three braided nylon lines to separate anchors (resists counter-rotation) | 3 |
| – | Ceiling anchors | Eye bolts rated 5× assembled mass | 3 |
| – | Quick-release links | Carabiner or quick-link, one per line | 3 |
| **3D-printed parts (PETG)** | | | |
| – | Housing / hopper | Translucent, 3 mm wall, split for a 220 mm bed | 1 set |
| – | Scatter disc | Ø350 mm, 5 backward-curved vanes, split with alignment pins | 1 |
| – | Funnel | Four Ø30 mm outlets at 87.5 mm radius | 1 |
| – | Valve rotor plate | Ø340 mm, four ports about 22° wide | 1 |
| – | Valve lower plate | Fixed, four Ø30 mm drops offset 45° from the funnel outlets | 1 |
| – | Central support cylinder | Static member from suspension to disc bearing | 1 |
| – | Electronics enclosure | Sealed lid, drain hole, grommet ports | 1 |

## Repository layout

```
software/      firmware (ESP32), dashboard (HTML), simulated feeder,              -> software/README.md
               telemetry (Grafana + InfluxDB stack and bridge, off-board)       -> software/telemetry/README.md
cad/           parametric CAD scripts (CadQuery) and their STEP/STL exports     -> cad/README.md
hardware/      schematic and PCB (KiCad), when they exist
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
| — | Project Charter | draft | Claude Docs, linked from [docs/README.md](docs/README.md) |
| — | Physical Model & Signaling Concept | draft | Claude Docs |
| — | Mathematical & Physical Model | draft | Claude Docs |

## Open design questions

The model surfaced these; each is settled by a bench test, then recorded in [`docs/decisions.md`](docs/decisions.md).

- **Valve motor.** The 28BYJ-48 gives ~0.034 N·m; the rotor plate may need ~0.06. Pull test on a printed rotor decides between it and a NEMA 17.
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
| Shapr3D (mechanical) · KiCad (schematic) | ___ |

## Conventions

- Dimensions in millimetres. Document numbers `AFD-NNN`, revisions `A, B, C`.
- `secrets.h` is never committed; copy from `secrets.h.example`.
- Generated files (`dashboard_html.h`, STEP/STL, PDFs) are committed so they can be viewed on GitHub, but the scripts are the source: edit the script, re-run, commit both.
- Every settled design question gets a row in `docs/decisions.md`.
- CI lints the Python, runs the contract test, and compiles the firmware in both simulated and real-hardware modes with arduino-cli.

## License

Not yet chosen. MIT for the code and CERN-OHL-P for the hardware are the usual pair for a project like this.

<div align="center">
<sub>Built by <a href="https://github.com/RenzoRamirez26">Renzo Ramirez</a> · <a href="#-automated-food-dispenser">back to top ↑</a></sub>
</div>
