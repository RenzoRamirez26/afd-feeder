# Project verbs. Run `make` with no target to list them.
.PHONY: help sim sim-locked embed demo-sync qr test firmware-test modules lint telemetry-up telemetry-down bridge cad drawing arch bom model power docs clean

PY ?= python3

help:
	@echo "  make sim        run the simulated feeder + dashboard at http://localhost:8080"
	@echo "  make sim-locked same, with a password (PASSWORD=...)"
	@echo "  make embed      regenerate firmware/dashboard_html.h from dashboard/index.html"
	@echo "  make demo-sync  re-copy dashboard/index.html into docs/demo/ for the GitHub Pages demo"
	@echo "  make qr         QR code for the dashboard URL, printed and saved to docs/images/demo_qr.* (URL=... OUT=...)"
	@echo "  make test       API contract test against the simulator (pytest)"
	@echo "  make firmware-test  the firmware built for a PC, run through whole feedings on simulated hardware (needs g++)"
	@echo "  make lint       ruff check on the Python"
	@echo "  make telemetry-up   InfluxDB + Grafana in Docker: http://localhost:3000 (admin/admin)"
	@echo "  make telemetry-down stop them (data stays in the Docker volumes)"
	@echo "  make bridge         feeder /api/status -> InfluxDB every 10 s (BRIDGE_ARGS=\"--feeder http://<ip>\")"
	@echo "  make cad        regenerate STEP/STL for all mockup parts into cad/exports"
	@echo "  make drawing    regenerate the flinger disc drawing into docs/drawings"
	@echo "  make modules    the four modules as models, their drawing set and the exploded view (needs text-to-cad's cad)"
	@echo "  make film       the spreader's drive, animated: docs/drawings/AFD_spreader_drive.gif and .mp4 (needs cad and ffmpeg)"
	@echo "  make arch       regenerate the architecture diagram (SVG, PDF, draw.io)"
	@echo "  make bom        regenerate the bill of materials PDF"
	@echo "  make model      run the feed delivery model: docs/model/RESULTS.md and its plots"
	@echo "  make power      run the power budget: docs/model/POWER.md"
	@echo "  make docs       arch + bom + drawing"
	@echo "  make clean      remove generated scratch output"

sim:
	$(PY) software/sim/sim_server.py

PASSWORD ?= fish
sim-locked:
	$(PY) software/sim/sim_server.py --password $(PASSWORD)

embed:
	$(PY) software/tools/embed_dashboard.py

demo-sync:
	mkdir -p docs/demo
	cp software/dashboard/index.html docs/demo/index.html

URL ?=
OUT ?=
qr:
	$(PY) software/tools/make_qr.py $(URL) $(if $(OUT),--out $(OUT))

test:
	$(PY) -m pytest -q tests

# ARDUINOJSON=<folder> uses a copy you already have; otherwise the pinned version is cloned from GitHub.
FW_BUILD ?= /tmp/afd-firmware-test
firmware-test:
	BUILD_DIR=$(FW_BUILD) tests/firmware/run.sh
	BUILD_DIR=$(FW_BUILD) PLANT=early tests/firmware/run.sh
	BUILD_DIR=$(FW_BUILD) PLANT=windup tests/firmware/run.sh
	BUILD_DIR=$(FW_BUILD) PLANT=pinch tests/firmware/run.sh
	BUILD_DIR=$(FW_BUILD) RING=0 tests/firmware/run.sh

modules:
	cad run cad/layout/modules.py
	cad run cad/scripts/module_drawings.py
	cad run cad/scripts/exploded_view.py
	$(PY) cad/scripts/exploded_sheet.py
	$(PY) docs/drawings/make_previews.py

film:
	cad run cad/scripts/spreader_drive_view.py
	$(PY) cad/scripts/spreader_drive_film.py

lint:
	ruff check software/sim software/tools software/telemetry cad/scripts docs tests hardware/pcb/check_board.py hardware/pcb/route_board.py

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

model:
	$(PY) docs/model/feed_model.py

power:
	$(PY) docs/model/power_budget.py

bom:
	$(PY) docs/bom/generate_bom.py
	@command -v qlmanage >/dev/null && qlmanage -t -s 1200 -o docs/images docs/bom/output/AFD_Bill_of_Materials.pdf >/dev/null 2>&1 && mv -f docs/images/AFD_Bill_of_Materials.pdf.png docs/images/bom_page1.png || true

docs: arch bom drawing

clean:
	rm -rf cad/scripts/output tests/__pycache__ .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
