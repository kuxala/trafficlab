# Architecture

One Python package, five stages, files in between. No services, no database, no auth.

```
video.mp4 ─┐
site.json ─┼─ vision ─► tracks.parquet ─► observations.json ─► model ─► model.json ─► optimize ─► experiment.json ─► report.html
           │   (WS1)                          (WS1 → WS2)      (WS2)    (WS2 → WS3)     (WS3)        animation.*.json ─► web viewer (WS1)
           └─ synth (fixture) ───────────────► observations.json   [SYNTHETIC, lets WS2 + WS3 start now]
```

Each stage is `trafficlab <stage> --run runs/<id>`: it reads contract files from the run directory and writes
the next one. A stage can be developed, re-run and replaced without touching the others. The web viewer is
static and only reads files from a run directory, so the demo has no live dependency.

## Contracts
`src/trafficlab/contracts.py` is the only shared interface (pydantic, `extra="forbid"`). JSON Schemas:
`make schemas` → `docs/schemas/`.

| File | Model | Writer → reader | Carries |
|---|---|---|---|
| `site.json` | `Site` | human → all | arms, lanes, movements, signal phases, crosswalk widths, camera zones, homography points |
| `tracks.parquet` | `TRACK_COLUMNS` | WS1 → WS1 | one row per detection: time, track id, class, ground point (px and metres) |
| `observations.json` | `Observations` | WS1 → WS2 | counts per movement/class/interval, queue samples, per-vehicle approach delay, phase log, headways, calibration/validation windows, provenance |
| `model.json` | `CalibratedModel` | WS2 → WS3 | demand rows, driver parameters, saturation flows, fit metrics; every parameter has an evidence label |
| `experiment.json` | `ExperimentResult` | WS3 → report/viewer | per-seed results, paired deltas with CI, noise floor, constraint violations, limitations |
| `animation.<scenario>.json` | plain JSON | sim → viewer | lane polylines, per-second vehicle positions, signal states |

Evidence labels: `measured` (from video), `estimated` (computed from measured data), `assumed` (no site data),
`synthetic` (generated). A contract change needs a message to the other two owners.

## Stack decisions
| Area | Choice | Why | Rejected |
|---|---|---|---|
| Detection + tracking | Ultralytics YOLO11s + ByteTrack, MPS | 47 fps at 960 px on this M3 (Verified, random 1080p frame, predict only) → 1 h of video at 10 fps ≈ 13 min; one call does detect + track | RF-DETR + `trackers` (Apache-2.0, better licence, speed on MPS not measured here): the swap target after the hackathon, since Ultralytics is **AGPL-3.0** (Verified, PyPI 8.4.220). Multimodal LLM per frame: slow, costly, no persistent ids |
| Movements | hand-drawn entry/exit polygons per arm | robust to oblique phone footage; 10 minutes of setup | automatic lane detection: unreliable from one oblique camera |
| Signal timing | stopwatch from the video (ground truth), then discharge inference | the baseline plan must be measured | lamp-colour detection: heads are small or out of frame; stretch |
| Simulator | SUMO 1.28 **microscopic** via libsumo, network generated from `site.json` | previous study: meso cannot represent signal dynamics; generated network makes interventions parameter changes; 1 h simulates in ~1 s | hand-edited netedit network (not reproducible); CityFlow / own queue model (no validation history) |
| Demand | measured entry counts per movement, Poisson arrivals per 5 min | at one intersection the OD matrix is the turning count; nothing to estimate | `routeSampler`, gravity models: for networks, not one node |
| Optimiser | Webster closed form + Optuna TPE over integer greens | 2-4 decision variables; the hard part is noise, not search | GA / RL: more code, no benefit at this dimension |
| Statistics | paired bootstrap on held-out seeds | no normality assumption at n=10 | t-interval on 2-3 seeds (previous study's weakness) |
| UI | static web viewer over run files (WS1) + generated `report.html` | no backend to fail during the demo | Streamlit (second UI), live inference on stage |
| Env | `uv`, Python 3.12, SUMO from pip | one command setup, no Homebrew SUMO; `pyarrow` pinned `<26` because libsumo 1.28 links libarrow 25 | conda, Docker |

## Assumptions in the brief that were changed
1. **"Several hours of footage."** 26 hours remain and it is dark by about 17:30. Target: 60-90 minutes recorded today.
2. **"Origin-destination estimation."** Not an estimation problem at one intersection. The real problem is censored demand: counts at the stop line measure what was served, not what arrived, and a queue longer than the camera view hides demand. Count at the entry to the view and flag any approach whose queue leaves the frame.
3. **"Calibrate and validate with counts."** Counts are fed into the simulator, so matching them proves little. Validate on held-out queues and delays.
4. **"Lane configuration, turn restrictions, geometry changes."** A turn ban or new lane changes where drivers go outside the camera view, which we cannot observe. Scope: signal timing (must), lane re-allocation inside the existing width (should), everything else → roadmap slide. `Scenario.banned_movements` raises until a demand-reassignment rule exists.
5. **"Genetic / Bayesian optimisation as a major component."** On the fixture, Webster and the search land within a few points of each other. The mathematical weight belongs in calibration, constraints, robustness and uncertainty; the search must beat Webster on held-out seeds to earn its slide.
6. **"Speed, lane assignment, signal-phase detection, plate/face anonymisation."** All depend on camera height and angle. They are stretch items; at typical overhead distance plates and faces are not legible, so the privacy measure is "never publish raw footage, blur persons in published video". Legal requirements for filming a public road in Georgia: not checked.
7. **Isolated intersection.** If an exit is blocked by a downstream queue, signal timing is not the bottleneck and the twin will be wrong. Pick a site whose exits run free, and say so if they do not.

## Risks and fallbacks
| Risk | Trigger | Fallback |
|---|---|---|
| No usable own footage | nothing recorded by Sat 17:30, or camera view misses an approach | public fixed-camera intersection footage, labelled as not Tbilisi and not ours; same pipeline. Decide Sat 18:00 |
| CV counts wrong | C1 fails Sat 22:00 (>10% off on a main movement) | manual counts from the video drive the model, labelled "manually counted"; CV shown as the overlay only |
| Calibration does not beat defaults | C2 fails Sun 03:00 | ship defaults labelled assumed and show the validation error; cut calibration claims |
| No detectable improvement | C3 null on real data | report it: "the existing plan is within noise of the optimum". Show robustness at x1.2. Do not keep tuning until something wins |
| Demo breaks live | any | viewer reads committed files in `results/`; a screen recording is made Sun 11:00 |

Synthetic end-to-end run already works (`make demo`, 72 s), so there is always something honest to show.

## Clock (deadline Sun 15:00)
| When | Must be true |
|---|---|
| Sat 13:30-16:30 | footage recorded in daylight, signal cycle timed, two manual 5-min counts |
| Sat 16:30 | tracker runs on a 2-min piece of the real footage |
| Sat 23:00 | ugly end-to-end on real data: real `observations.json` → `report.html` |
| Sun 07:00 | feature freeze |
| Sun 11:00 | demo video recorded, pitch drafted, README final |
| Sun 13:30 | submitted; 90 min buffer |

Judging criteria were not found; equal weight on impact, working demo, technical execution, originality and
presentation is assumed.
