# Automated Food Dispenser (AFD)

A Wi-Fi-controlled feeder for a large aquarium (3 ft diameter, 4.5 ft tall). It hangs
above the tank, meters a fixed portion of dry pellets with a rotary pocket valve, and
throws them across the water surface with a vaned spinning disc. An ESP32 runs the
schedule, weighs the hopper, and serves a phone dashboard.

Senior Design project, Fall 2026. **Status: design and software. No hardware built yet.**

![System architecture](docs/architecture/output/AFD_System_Architecture.svg)

## Repository layout

```
software/      firmware (ESP32), dashboard (HTML), simulated feeder (Python)   -> software/README.md
cad/           parametric CAD scripts (CadQuery) and their STEP/STL exports     -> cad/README.md
hardware/      schematic and PCB (KiCad), when they exist
tests/         API contract test, run by CI against the simulator
docs/
  decisions.md   decisions log: what was decided, why, and what is still open
  architecture/  system architecture diagram generator + SVG/PDF/draw.io
  bom/           bill of materials generator + PDF
  drawings/      dimensioned part drawings
  diagrams/      mechanical sketch and feeder-to-phone overview (HTML)
  charter/       project charter gap analysis
  references/    course handouts and papers this design draws on
```

Written documents (project charter, physical model and signaling report, mathematical
model, assignment gap analysis) live in Claude Docs; links are in `docs/README.md`.

## Quick start

```
make            # lists every project command
make sim        # dashboard + simulated feeder at http://localhost:8080
make test       # API contract test (pip install pytest)
make cad        # regenerate STEP/STL exports (pip install cadquery)
make docs       # regenerate architecture diagram, BOM and drawing (pip install reportlab matplotlib)
```

On Windows without `make`, run the Python scripts the Makefile lists directly.

## The one contract

The dashboard, the simulator and the firmware share one JSON API (`software/README.md`).
`tests/test_api_contract.py` checks it against the simulator on every push, and the PR template
asks whether a change touches it. Change all three together, in one commit.

## Document register

| Doc No. | Title | Rev | Where |
|---|---|---|---|
| AFD-001 | Bill of Materials | B | docs/bom |
| AFD-002 | System Architecture | A | docs/architecture |
| AFD-003 | ESP32 Firmware | B | software/firmware |
| AFD-004 | Flinger Disc Drawing | A | docs/drawings |
| — | Project Charter | draft | Claude Docs (see docs/README.md) |
| — | Physical Model & Signaling Concept | draft | Claude Docs |
| — | Mathematical & Physical Model | draft | Claude Docs |

## Toolchain

Record the versions you build with here so a later rebuild matches.

- Arduino IDE: ___ · ESP32 board package: ___ · ArduinoJson: ___ · HX711: ___ · RTClib: ___
- Python 3.11+, CadQuery ___, ReportLab ___
- Shapr3D for mechanical modelling; KiCad for the schematic

## Conventions

- Dimensions in millimetres. Document numbers `AFD-NNN`, revisions `A, B, C`.
- `secrets.h` (Wi-Fi and dashboard password) is never committed; copy from `secrets.h.example`.
- Generated files (`dashboard_html.h`, STEP/STL, PDFs) are committed so they can be viewed on GitHub,
  but the scripts are the source: edit the script, re-run, commit both.
- When a firmware build is flashed to the board, tag the commit: `git tag v0.1-flashed`.
- Every settled design question gets a row in `docs/decisions.md`.
- CI (`.github/workflows/ci.yml`) lints the Python, runs the contract test, and compiles the firmware
  in both simulated and real-hardware modes with arduino-cli.

## License

Not yet chosen. MIT for the code and CERN-OHL-P for the hardware are the usual pair for a project like this.
