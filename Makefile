RUN ?= runs/demo
PY := .venv/bin/python

.PHONY: setup setup-vision demo model optimize animate report viewer schemas test test-all lint

setup:            ## core env: SUMO, optimiser, report (WS2 + WS3 need only this)
	uv venv --python 3.12
	uv pip install -e ".[dev]"

setup-vision:     ## adds torch + ultralytics (WS1)
	uv pip install -e ".[dev,vision]"

demo:             ## SYNTHETIC end-to-end: fixture -> model -> experiment -> animation -> report (~75 s)
	.venv/bin/trafficlab demo --run $(RUN)

model optimize animate report:  ## re-run one stage on an existing run dir: make optimize RUN=runs/<id>
	.venv/bin/trafficlab $@ --run $(RUN)

viewer:           ## web viewer, http://localhost:5173/?run=demo (Node 20+; reads results/<run> then runs/<run>)
	cd web && npm install --no-audit --no-fund && npm run dev

schemas:          ## JSON Schemas of the contracts -> docs/schemas/
	.venv/bin/trafficlab schemas

test:             ## fast tests, no long SUMO runs
	$(PY) -m pytest -q -m "not slow"

test-all:
	$(PY) -m pytest -q

lint:
	.venv/bin/ruff check src tests
