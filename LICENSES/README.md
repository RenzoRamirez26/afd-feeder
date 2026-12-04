# Licenses

Copyright (c) 2026 Lorenzo Ramirez and Ramon Reyes.

This project is released under three licenses, one for each kind of work in it.

| What | Where | License |
|---|---|---|
| Software: firmware, phone dashboard, simulator, telemetry bridge, models, tools, tests, build files | `software/`, `tests/`, `docs/model/`, the scripts in `docs/` (`*.py`), `Makefile`, `.github/` | [MIT](MIT.txt) |
| Hardware design: the 3D model and its scripts, STEP and STL exports, the controller board (KiCad files, generator, routes, BOM), drawings and the bill of materials | `cad/`, `hardware/`, `docs/drawings/`, `docs/bom/output/` | [CERN-OHL-P-2.0](CERN-OHL-P-2.0.txt) |
| Documentation and images: READMEs, design records, reports, diagrams, renders, notebook sketches | `*.md`, `docs/` (other than the above), `docs/images/` | [CC-BY-4.0](CC-BY-4.0.txt) |

The CAD model is written as Python, but it is the source of the hardware, so the files in `cad/` are covered by
CERN-OHL-P-2.0 rather than MIT.

## Not covered

These are other people's work and keep their own terms:

- `docs/references/`: course handouts from Delaware State University and SRAC Publication No. 5003. Included only so
  the design can be traced to its sources; ask their owners before reusing them.
- Alpine.js v3.14.1, copied into the phone dashboard. See [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Credit

When you reuse the hardware or the documentation, credit "Lorenzo Ramirez and Ramon Reyes, AFD (Automated Food
Dispenser), Delaware State University" and link to https://github.com/RenzoRamirez26/afd-feeder.
