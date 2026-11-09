# Project verbs. Run `make` with no target to list them.
.PHONY: help sim sim-locked embed test lint telemetry-up telemetry-down bridge cad drawing arch bom docs clean

PY ?= python3
# DASH=variants/grafana.html (relative to software/dashboard) picks a dashboard variant for sim/embed
DASH ?=
DASH_ARG = $(if $(strip $(DASH)),software/dashboard/$(strip $(DASH)))

help:
	@echo "  make sim        run the simulated feeder + dashboard at http://localhost:8080"
	@echo "  make sim-locked same, with a password (PASSWORD=...)"
	@echo "                  add DASH=variants/grafana.html to serve a dashboard variant at /"
	@echo "  make embed      regenerate firmware/dashboard_html.h from dashboard/index.html (or DASH=...)"
	@echo "  make test       API contract test against the simulator (pytest)"
	@echo "  make lint       ruff check on the Python"
	@echo "  make telemetry-up   InfluxDB + Grafana in Docker: http://localhost:3000 (admin/admin)"
	@echo "  make telemetry-down stop them (data stays in the Docker volumes)"
	@echo "  make bridge         feeder /api/status -> InfluxDB every 10 s (BRIDGE_ARGS=\"--feeder http://<ip>\")"
	@echo "  make cad        regenerate STEP/STL for all mockup parts into cad/exports"
	@echo "  make drawing    regenerate the flinger disc drawing into docs/drawings"
	@echo "  make arch       regenerate the architecture diagram (SVG, PDF, draw.io)"
	@echo "  make bom        regenerate the bill of materials PDF"
	@echo "  make docs       arch + bom + drawing"
	@echo "  make clean      remove generated scratch output"

sim:
	$(PY) software/sim/sim_server.py $(if $(DASH_ARG),--dashboard $(DASH_ARG))

PASSWORD ?= fish
sim-locked:
	$(PY) software/sim/sim_server.py --password $(PASSWORD) $(if $(DASH_ARG),--dashboard $(DASH_ARG))

embed:
	$(PY) software/tools/embed_dashboard.py $(DASH_ARG)

test:
	$(PY) -m pytest -q tests

lint:
	ruff check software/sim software/tools software/telemetry cad/scripts docs tests

COMPOSE = docker compose -f software/telemetry/docker-compose.yml
telemetry-up:
	$(COMPOSE) up -d

telemetry-down:
	$(COMPOSE) down

BRIDGE_ARGS ?=
bridge:
	$(PY) software/telemetry/bridge.py $(BRIDGE_ARGS)

cad:
	cd cad/scripts && $(PY) flinger_disc_mockup.py && $(PY) valve_plate_mockup.py && $(PY) funnel_mockup.py
	cp cad/scripts/output/*.step cad/scripts/output/*.stl cad/exports/

drawing:
	cd cad/scripts && $(PY) flinger_disc_drawing.py
	cp cad/scripts/output/AFD_flinger_disc_drawing.pdf docs/drawings/

arch:
	$(PY) docs/architecture/make_architecture.py

bom:
	$(PY) docs/bom/generate_bom.py

docs: arch bom drawing

clean:
	rm -rf cad/scripts/output tests/__pycache__ .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
