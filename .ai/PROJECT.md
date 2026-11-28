# Project context

- Purpose: trafficlab. Fixed-camera video of one intersection -> CV tracks -> observations -> calibrated SUMO micro-simulation -> constrained signal-timing optimisation -> evidence-labelled report (`report.html`). Hackathon project. Status 2026-11-28: runs end to end on a SYNTHETIC fixture only; no real footage processed, no result is a finding about a real intersection.
- Users and critical workflows: three workstream owners (hackathon team) and judges. Critical path: `make demo` (synthetic end to end, ~75 s) must stay green on `main`; each stage re-runnable alone via `trafficlab <stage> --run runs/<id>`.
- Active profiles: content-research
- Runtime and package manager: Python 3.12 (`>=3.12,<3.13`), `uv`, hatchling build. SUMO 1.28.0 from pip (`eclipse-sumo`, `libsumo`, `sumolib`, `traci`), `pyarrow>=25,<26` (libsumo links libarrow 25). Optional `vision` extra: ultralytics (AGPL-3.0), torch, opencv, supervision.
- Applications/packages: one package `src/trafficlab/` (CLI `trafficlab = trafficlab.cli:main`): `contracts.py`, `io.py`, `cli.py`, `vision/` (WS1), `model/` + `sim/` (WS2), `optim/` + `report/` (WS3). Static web viewer over run files (WS1). Data: `data/sites/<id>/site.json` (committed), `results/<id>/` (committed evidence), `runs/` (git-ignored scratch).
- Database and migration tool: none. State is JSON/parquet contract files in a run directory.
- Authentication and authorization model: none. No services, no users.
- External integrations: none at runtime. Ultralytics YOLO11 + ByteTrack for detection (WS1, needs weights, not in git).
- Local development commands: `make setup`; `make setup-vision` (WS1 only, ~2 GB); `make demo`; `make model|optimize|animate|report RUN=runs/<id>`; `make schemas` (regenerates `docs/schemas/`). Stages: `trafficlab synth|vision|model|optimize|animate|report --run runs/<id>`.
- Validation commands: `make lint` (`ruff check src tests`); `make test` (pytest, `-m "not slow"`); `make test-all`. Agents must not run tests unless the owner asks. `make demo` is the integration check.
- Deployment path: none. Local only; the demo reads committed files in `results/`. No CI configuration verified.
- High-risk or regulated data: raw traffic video (never published; blur persons in any published video; never in git), model weights (never in git). Legal requirements for filming a public road in Georgia: not checked.
- Known constraints: Ultralytics is AGPL-3.0, swap to RF-DETR + `trackers` before commercial use. Hackathon deadline Sun 15:00. Protocol is pre-registered; changes after seeing results are labelled post-hoc. Isolated intersection assumed. `Scenario.banned_movements` raises until a demand-reassignment rule exists. Judging criteria: unknown.

## Which kit files apply
Apply:
- `.ai/patterns/engineering.md` (read `any` as Python `Any`)
- `.ai/patterns/testing.md`
- `.ai/patterns/ai-systems.md` (CV model output is untrusted input; validate against contracts)
- `.ai/patterns/architecture.md` (principle only: separate responsibilities; the UI-to-storage chain does not apply)
- `.ai/patterns/content.md` (evidence labels, provenance, dated claims, deterministic regeneration)
- `.ai/patterns/python-pipeline.md` (this repo's conventions)
- `.ai/profiles/content-research.md`

Do NOT apply: `database.md`, `frontend.md`, `security.md` (tenancy/auth), `ci-delivery.md` (no CI), profiles `fullstack-saas`, `minimal-web`, `monorepo`, `supabase`.
`.ai/architecture/` is the fullstack-saas guide. Must not be followed here; this repo has no layers, repositories, controllers or tenancy.

## Project rules that override generic guidance
- `docs/PROTOCOL.md`: experiment rules (claims C1-C3, data split, seeds, arms, null results reported).
- `docs/ARCHITECTURE.md`: stages, contract files, stack decisions, fallbacks.
- `src/trafficlab/contracts.py`: the only shared interface. Change needs agreement of all three owners, then `make schemas`.
- Evidence labels on every number: measured / estimated / assumed / synthetic. Never show synthetic as measured.
- Never state a simulated effect as a real-world one (C3 is about the simulation only).
- Raw video and model weights never enter git.
- Synthetic inputs keep their banner. Report numbers come from `experiment.json`, never typed by hand.

## Workstreams
- WS1 vision, extraction, integration, viewer, demo path: `src/trafficlab/vision/`, web viewer. Plan: `docs/plans/ws1-vision-integration.md`.
- WS2 modelling and calibration: `src/trafficlab/model/`, `src/trafficlab/sim/`. Plan: `docs/plans/ws2-modelling-calibration.md`.
- WS3 optimisation and validation, report content: `src/trafficlab/optim/`, `src/trafficlab/report/`. Plan: `docs/plans/ws3-optimization-validation.md`.
