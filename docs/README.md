# Documents

## Written reports (Claude Docs)

These are living documents, edited and commented on in Claude. Export to PDF or Word
from the doc's menu when a snapshot needs to go in this folder.

| Document | Link |
|---|---|
| Senior Design Project Charter | https://claude.ai/code/artifact/5c0ddd8b-d66f-40a6-99f0-1a69cd24d67c |
| Physical Model and Signaling Concept Definition (Assignment 2, items A and B) | https://claude.ai/code/artifact/8edbecd5-dbc7-4716-bb64-1199afc0c75b |
| Mathematical and Physical Model | https://claude.ai/code/artifact/b4f064fc-2746-458b-9f59-5bd20d0d0258 |
| Assignment Overlap and Gaps | https://claude.ai/code/artifact/3b151c6b-1a62-4b88-beaf-03698cc59959 |

## Generated here

- `architecture/` — `make_architecture.py` draws the system block diagram as SVG, PDF and an editable draw.io file (Rev. B is the rod layout).
- `contract.md` — every number the design hangs on and where it came from. `decisions.md` — what was decided and why. `print-fits.md` — resin fits and the fit-test print.
- `bom/` — `generate_bom.py` builds the bill of materials PDF (Rev. D is the rod layout).
- `model/` — `feed_model.py` (`make model`) follows the feed from the hopper to where it lands in the tank and writes `RESULTS.md` with three plots. It reads its geometry from `cad/layout/rod_feeder.py` and its timing from `config.h`.
- `drawings/` — the dimensioned drawing of the first flinger disc (earlier layout). The rod layout's drawings are in `cad/previews/`.
- `diagrams/tank_feeder_diagrams.html` — the early mechanical elevation sketch and the feeder-to-phone overview. Open in a browser.
- `charter/AFD_Charter_Gap_Analysis.xlsx` — what the charter template asks for versus what exists.

## Sketches

Notebook sketches from the brainstorming phase (first ideas, a dimensioned section, mechanism options) are in [`images/sketches/`](images/sketches/).

## References

Course handouts and the SRAC fish nutrition paper the feeding-rate model draws on.
Not our work; kept here so the design decisions can be traced to them.

## Open design questions

The current list is under *Not checked yet* in [`contract.md`](contract.md); the main ones are also in the top-level README.
Decisions already made, with their reasons, are in [`decisions.md`](decisions.md). The earlier layout's questions (valve
motor, three-line suspension, port width, disc speed cap) were settled or dropped when the rod layout replaced it.
