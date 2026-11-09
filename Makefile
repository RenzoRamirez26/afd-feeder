# Project verbs. Run `make` with no target to list them.
.PHONY: help sim sim-locked embed test lint cad drawing arch bom docs clean

PY ?= python3

help:
	@echo "  make sim        run the simulated feeder + dashboard at http://localhost:8080"
	@echo "  make sim-locked same, with a password (PASSWORD=...)"
	@echo "  make embed      regenerate firmware/dashboard_html.h from dashboard/index.html"
	@echo "  make test       API contract test against the simulator (pytest)"
	@echo "  make lint       ruff check on the Python"
	@echo "  make cad        regenerate STEP/STL for all mockup parts into cad/exports"
	@echo "  make drawing    regenerate the flinger disc drawing into docs/drawings"
	@echo "  make arch       regenerate the architecture diagram (SVG, PDF, draw.io)"
	@echo "  make bom        regenerate the bill of materials PDF"
	@echo "  make docs       arch + bom + drawing"
	@echo "  make clean      remove generated scratch output"

sim:
	$(PY) software/sim/sim_server.py

PASSWORD ?= fish
sim-locked:
	$(PY) software/sim/sim_server.py --password $(PASSWORD)

embed:
	$(PY) software/tools/embed_dashboard.py

test:
	$(PY) -m pytest -q tests

lint:
	ruff check software/sim software/tools cad/scripts docs tests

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
