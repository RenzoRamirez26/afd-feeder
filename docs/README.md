# Documents

## Reports

| Report | File |
|---|---|
| Physical Model and Signaling Concept Definition (Assignment 2, items A and B), October 2026 | [PDF](reports/AFD_Physical_Model_and_Signaling_Concept.pdf) |
| Mathematical and Physical Model, October 2026 | [PDF](reports/AFD_Mathematical_and_Physical_Model.pdf) |

Both describe the first layout, a 350 mm flinger disc over a 3 ft tank, before the design moved to the rod layout for
the DSU aquaponics tanks. They are kept as the record of how the design started.

## Generated here

- `architecture/`: `make_architecture.py` draws the system block diagram as SVG, PDF and an editable draw.io file (Rev. D is current).
- `contract.md`: every number the design hangs on and where it came from. `decisions.md`: what was decided and why. `print-fits.md`: resin fits and the fit-test print.
- `bom/`: `generate_bom.py` builds the bill of materials PDF (Rev. G is current).
- `model/`: `feed_model.py` (`make model`) follows the feed from the hopper to where it lands in the tank and writes `RESULTS.md` with three plots. It reads its geometry from `cad/layout/rod_feeder.py` and its timing from `config.h`.
- `drawings/`: `AFD_module_drawings.pdf`: top, front, right and isometric views and the sections of each of the four modules and the rod (12 A2 sheets, from `cad/scripts/module_drawings.py`). `AFD_exploded_view.svg` (also PDF and PNG): the whole feeder pulled apart, in the house style, as layered vector art (`cad/scripts/exploded_view.py`, then `exploded_sheet.py`); `AFD_exploded_view_v1` and `_v2` are the earlier versions, kept for comparison. `AFD_spreader_drive.gif` (also MP4, and a still as SVG and PNG): the spreader's drive turning, pinion, sleeve gear and disc, drawn the same way (`cad/scripts/spreader_drive_view.py`, then `spreader_drive_film.py`). Also the drawing of the first flinger disc (earlier layout). The rod layout's section sheets are in `cad/previews/`.
- `images/drawings/` and `images/pcb_routed.png`: PNG previews of four drawing sheets and of the routed board, made by `drawings/make_previews.py` for the README and slides.
- `model/power_budget.py` (`make power`) works out how long the battery lasts and writes `model/POWER.md`. `design/power.md` is the record: the finding (about 1.4 days as designed), the options rejected, the clock-run power switch and bigger pack that were chosen, and the breadboard test that comes first.
- `design/exploded_view.md`: the exploded view's house style, the options rejected, and its pass/fail checklist for v1, v2 and v3, and what the 44 reference drawings taught.
- `diagrams/tank_feeder_diagrams.html`: the early mechanical elevation sketch and the feeder-to-phone overview. Open in a browser.
- `charter/AFD_Charter_Gap_Analysis.xlsx`: what the charter template asks for versus what exists.

## Sketches

Notebook sketches from the brainstorming phase (first ideas, a dimensioned section, mechanism options) are in [`images/sketches/`](images/sketches/).

## References

Course handouts and the SRAC fish nutrition paper the feeding-rate model draws on.
Not our work and not covered by this project's licenses; kept here so the design decisions can be traced to them.

## Open design questions

The current list is under *Not checked yet* in [`contract.md`](contract.md); the main ones are also in the top-level README.
Decisions already made, with their reasons, are in [`decisions.md`](decisions.md). The earlier layout's questions (valve
motor, three-line suspension, port width, disc speed cap) were settled or dropped when the rod layout replaced it.
