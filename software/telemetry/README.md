# Telemetry: Grafana + InfluxDB

History and alerts for the feeder, running **off-board** on a laptop or a
Raspberry Pi. The phone dashboard stays the place you control the feeder from;
this stack only records what it reports, so you can look back over days or weeks
(hopper weight trend, feedings per day, battery curve, faults) and set alerts in
Grafana if you want them.

This is the real [Grafana](https://grafana.com), not the Grafana-styled HTML
variant in `../dashboard/variants/grafana.html`.

## Data path

```
ESP32 (real)  or  sim_server.py  ──/api/status every 10 s──►  bridge.py  ──line protocol──►  InfluxDB 2  ◄──Flux──  Grafana
```

`bridge.py` polls the same JSON API the dashboard uses and writes one `feeder`
point per poll (hopper grams, level %, battery, lockout, dispensing, phase, last
error). When `lastDispense` changes it also writes one `dispense` point with the
portion size, which is what "Feedings in last 24 h" counts. Nothing on the ESP32
changes; the bridge can run on any machine on the same Wi-Fi, pointed at the
board's address. Posting straight from the firmware is future work.

## Prerequisites

- Docker Desktop (macOS or Windows) or Docker Engine with the compose plugin (Linux).
- Python 3.11+ for the bridge (standard library only).

## Run it

Three terminals from the repo root:

```
make sim              # terminal 1: simulated feeder at http://localhost:8080
make telemetry-up     # terminal 2: InfluxDB + Grafana (first start pulls the images)
make bridge           # terminal 3: feeder -> InfluxDB every 10 s
```

Then open <http://localhost:3000>, sign in with **admin / admin**, and open the
**AFD Feeder** dashboard (it is provisioned, so it is already there). Points
appear within the first refresh.

Tip: run the simulator with a fast clock so a day of feedings fits in a few minutes:

```
python3 software/sim/sim_server.py --speed 300
```

For a real board: `make bridge BRIDGE_ARGS="--feeder http://192.168.1.42 --user admin --password fish"`
(the user and password are the dashboard's Basic Auth; any username works).
`INFLUX_TOKEN` in the environment overrides the default token.

Stop the containers with `make telemetry-down`. Data lives in two named Docker
volumes and survives a restart; `docker compose -f software/telemetry/docker-compose.yml down -v`
wipes it.

## What is where

```
docker-compose.yml                             InfluxDB 2 (8086) + Grafana OSS (3000)
grafana/provisioning/datasources/influx.yml    the InfluxDB data source (Flux, org afd, bucket feeder)
grafana/provisioning/dashboards/dashboards.yml file provider for the dashboards folder
grafana/dashboards/feeder.json                 the "AFD Feeder" dashboard (uid afd-feeder)
bridge.py                                      /api/status -> InfluxDB line protocol
```

Measurements in the `feeder` bucket:

| Measurement | Tags | Fields |
|---|---|---|
| `feeder` | `source` = `sim` or `esp32` | `hopperGrams`, `levelPct`, `battery` (floats); `batteryLow`, `dispensing` (0/1 integers); `phase`, `lastError` (strings) |
| `dispense` | `source` | `portionGrams` (float), timestamped at the dispense |

## Credentials

Everything here uses fixed development credentials (`admin/admin`, `afd/afdpassword`,
token `afd-dev-token`) so the stack works out of the box. Do not expose ports
3000 or 8086 beyond your own network without changing them in both
`docker-compose.yml` and `grafana/provisioning/datasources/influx.yml`.
