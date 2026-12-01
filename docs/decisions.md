# Decisions log

One line per decision, newest first. Record what was decided, why, and what evidence settled it.

| Date | Decision | Why / evidence |
|---|---|---|
| 2026-11-30 | Controller carrier PCB Rev A (hardware/pcb), TMC2208 StepStick instead of A4988 because A4988/DRV8825 need VMOT >= 8 V and the 2S pack is 6.0-8.4 V | hardware/pcb/README.md |
| 2026-11-09 | Feeder advertises itself as `afd.local` via mDNS so the dashboard URL is stable and printable | A printed QR code and the README can point at one address; the IP the router assigns can change between boots. `make qr` generates the code (`software/tools/make_qr.py`) |
| 2026-11-09 | Dashboard variants removed from the tree; the Alpine page is the only dashboard. Alternatives remain in git history | One page to embed, test and document; the comparison had served its purpose |
| 2026-12-01 | Two scales: LC1 10 kg + U5 HX711 under the hopper (food left), LC2 1 kg + U7 HX711 under the bowl (each portion). The funnel hangs from the frame with a 3 mm gap to the bowl. Cycle: drop a portion into the still bowl, weigh it, then spin the disc; fault if less than half a portion arrived, warn if feed stays in the bowl | The bowl cell weighs about 12 g on a light load, so portion readings are far finer and less tilt-sensitive than a 5 kg hopper difference; the hopper cell still gives the level, the refill alert and a fallback portion |
| 2026-11-09 | Dashboard: the Alpine.js page is production (reactive, single file, ~70 KB plus the chart). Vanilla, Pico and Grafana-style pages are kept as variants. History is served from the feeder (`GET /api/history`, 1440 one-minute samples, ~17 KB RAM) rather than kept in the browser, so the chart survives reloads. Grafana/InfluxDB remains the off-board option for weeks of history and alerts | Reactive bindings removed the hand-written render(); a feeder-side ring buffer costs little RAM and makes the chart the same on every phone that opens the page |
| 2026-11-09 | Telemetry via Grafana/InfluxDB off-board; control stays on the ESP32 dashboard | History and alerting need storage and a query engine the ESP32 cannot host. `software/telemetry/bridge.py` polls the existing `/api/status` from a laptop or Pi, so the firmware and the API contract are unchanged |
| 2026-11-09 | Firmware targets ESP32 Arduino core 3.x (what CI installs) and also builds on 2.x via `ESP_ARDUINO_VERSION_MAJOR` guards | Core 3.x dropped the channel-based LEDC API (`ledcSetup` / `ledcAttachPin`); the real-hardware CI build failed to compile |
| 2026-11-09 | Firmware talks to hardware only through `hal.h`, with a simulated and a real implementation | Lets all software be built and tested before any part arrives |
| 2026-11-09 | One JSON API shared by dashboard, simulator and firmware; guarded by `tests/test_api_contract.py` | The three are developed separately and must not drift |
| 2026-11-09 | BOM Rev. B: 10 kg load cell, NEMA 17 option, fixed lower valve plate, three-line suspension, two-cell pack | Findings of the mathematical model report |
| 2026-10-05 | Meter feed by pocket volume, not by timed opening | Beverloo estimate: 126 g/s per 30 mm outlet; smallest timed portion about 250 g |
| 2026-10-05 | Disc speed capped near 96 to 165 RPM at 0.10 m above water | Throw model; to be calibrated by the dry test |
| 2026-09-28 | No motorized rotation of the housing; only the disc and the valve turn | Simplicity; one motor per moving part |
| 2026-09-28 | ESP32 as the controller (not Arduino Uno or Raspberry Pi) | Built-in Wi-Fi, enough memory to serve the dashboard, low power, fast boot |

## Open

| Opened | Question | Will be settled by |
|---|---|---|
| 2026-10-05 | Valve motor: 28BYJ-48 or NEMA 17 | Pull test on a printed rotor loaded with feed. The carrier PCB (hardware/pcb) has a StepStick socket, so a 28BYJ-48 can still be used if converted to bipolar (cut the red-wire trace on its board); no ULN2003 footprint is provided. |
| 2026-10-05 | Suspension: three lines vs one rope with anti-rotation | Spin test of the hanging mockup |
| 2026-10-05 | Rotor port width (about 22°) and pocket fill fraction | Weighing 20 portions from a printed valve stack |
| 2026-10-05 | Disc height above water and resulting speed cap | Dry throw test over a gridded sheet |
| 2026-11-09 | Tare safety on real hardware: firmware should refuse to tare (or require a second confirmation) when the reading is well above zero, since taring a loaded hopper hides that food | Decide once the load cell is wired and the HX711 reading is trusted |
