# trafficlab

Fixed-camera footage of one intersection → measured traffic → calibrated SUMO twin → constrained signal
optimisation → a report that separates what was measured from what was simulated.

**Status (2026-11-28):** the pipeline runs end to end on a **synthetic** fixture. No real footage has been
processed. No result in this repository is a finding about a real intersection.

## Start
```bash
make setup          # Python 3.12 + SUMO 1.28 from pip (needs uv). WS2 and WS3 need only this
make demo           # synthetic end-to-end, ~75 s  → runs/demo/report.html
make setup-vision   # adds torch + ultralytics (WS1 only, ~2 GB)
make viewer         # web viewer → http://localhost:5173/?run=demo (any run dir: ?run=<id>)
```

## Stages
```bash
trafficlab synth    --run runs/demo                      # SYNTHETIC site.json + observations.json
trafficlab vision   --run runs/<id> --video clip.mp4     # needs runs/<id>/site.json with camera zones
trafficlab model    --run runs/<id>                      # → model.json
trafficlab optimize --run runs/<id> --trials 40          # → experiment.json
trafficlab animate  --run runs/<id>                      # → animation.baseline.json, animation.searched.json
trafficlab report   --run runs/<id>                      # → report.html
```
Each stage only reads and writes the contract files in the run directory, so any stage can be re-run alone:
`make optimize RUN=runs/<id>`.

## Layout
```
src/trafficlab/contracts.py   shared data contracts (the interface between workstreams)
src/trafficlab/vision/        WS1  detect.py (YOLO + ByteTrack), extract.py (zones → counts, queues, delays), synth.py (fixture)
src/trafficlab/model/         WS2  calibrate.py (observations → model), analytic.py (Webster, minimum greens)
src/trafficlab/sim/           WS2  network.py (site.json → SUMO), runner.py (libsumo, metrics)
src/trafficlab/optim/         WS3  experiment.py (controls, search, held-out evaluation, bootstrap)
src/trafficlab/report/        WS3  build.py (wording rules, report.html)
web/                          WS1  static viewer (Vite + React + TS): footage, measurements, twin animation, interventions
docs/                         PRD, ARCHITECTURE, PROTOCOL, PRIOR_RESEARCH, plans/ws1-3
data/sites/<id>/site.json     hand-authored intersection descriptions (committed)
results/<id>/                 contract files worth keeping as evidence (committed)
runs/                         scratch, git-ignored
```

## Rules
- `main` always passes `make demo`. Work on a branch per workstream, merge small.
- Contracts change only after telling the other two owners; then `make schemas`.
- Raw video and model weights never enter git.
- Numbers in the report come from `experiment.json`, never typed by hand. Synthetic inputs keep their banner.
- `make test` for fast tests, `make lint` for ruff. Slow SUMO tests carry `@pytest.mark.slow`.

## Licences to know
SUMO: EPL-2.0. Ultralytics YOLO: **AGPL-3.0** (replace with RF-DETR + `trackers`, both Apache-2.0, before any commercial use).
