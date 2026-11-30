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

- `architecture/` — `make_architecture.py` draws the system block diagram as SVG, PDF and an editable draw.io file.
- `bom/` — `generate_bom.py` builds the bill of materials PDF (Rev. B reflects the model findings).
- `drawings/` — dimensioned part drawings, produced by the scripts in `cad/scripts`.
- `diagrams/tank_feeder_diagrams.html` — the early mechanical elevation sketch and the feeder-to-phone overview. Open in a browser.
- `charter/AFD_Charter_Gap_Analysis.xlsx` — what the charter template asks for versus what exists.

## Sketches

Notebook sketches from the brainstorming phase (first ideas, a dimensioned section, mechanism options) are in [`images/sketches/`](images/sketches/).

## References

Course handouts and the SRAC fish nutrition paper the feeding-rate model draws on.
Not our work; kept here so the design decisions can be traced to them.

## Open design decisions (from the model)

1. Valve motor: 28BYJ-48 (as first specified) or NEMA 17 (as the torque estimate suggests). Decide after a pull test on a printed rotor.
2. Suspension: three lines instead of one rope and swivel, to stop counter-rotation.
3. Metering: pocket volume with a fixed lower plate; rotor ports about 22°, not 40°.
4. Battery: two cells with a buck converter (one cell would need a boost converter instead).
5. Disc speed cap: 96 to 165 RPM at 0.10 m above the water, to be calibrated by a throw test.
