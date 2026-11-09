## What

-

## API contract

- [ ] No change to the JSON API (`/api/status`, `/api/dispense`, `/api/schedule`, `/api/tare`)
- [ ] Changed, and all three are updated together: `dashboard/index.html`, `sim/sim_server.py`, `afd_firmware.ino`, plus `tests/test_api_contract.py`

## Checklist

- [ ] `make test` passes
- [ ] `make embed` run if the dashboard changed (`dashboard_html.h` committed)
- [ ] CAD or docs regenerated from their scripts, not edited by hand
- [ ] Decision recorded in `docs/decisions.md` if one was made
