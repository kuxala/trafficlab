# Prior Tbilisi research: what it found, what we reuse, what we must not repeat

Sources (read-only, untouched): `../ai-traning-lab/tbilisi-traffic-research/` (clean, publishable copy, 13 MB) and
`../ai-traning-lab/tbilisi-traffic/` (original working dir, 6.1 GB, `eval/` + `runs/`). Pitch deck: `../tbilisi-traffic-deck/`.
Dated 2026-11-27. Everything below is quoted from its own reports; nothing was re-run here.

## What it was
City-wide SUMO **mesoscopic** model of Tbilisi from OSM (23.8k edges, 288 signals), **synthetic** gravity demand,
**assumed** `netconvert` signal plans. Only real data: a 40-route Google Routes probe and OSM tag statistics.

## Findings that matter to this project
| Finding | Status | Consequence for us |
|---|---|---|
| No signal strategy beat actuated control: max-pressure +2% ± 44% delay (n=5). An earlier "−37%" came from 2 seeds | Inconclusive | Never report an effect from <10 seeds or without a CI |
| Rebuilding the network with **no change** moved delay −58% / −39% | Critical | Always run a no-op control and an A/A noise floor |
| 20 junction redesigns all looked like −58…−70% until compared with the no-op | Artifact | Compare against the control, not the original |
| Model under-reproduced congestion (peak/free 1.07 vs Google 1.45, Spearman 0.19) | Calibration failure | Demand must be measured, model must be validated on held-out data |
| Meso cannot run delay-based control and cannot represent green waves or blocking | Tool limit | Microscopic SUMO only |
| Webster plans tuned on typical flows were +43% worse than actuated at 30k | Negative | An analytic optimum is not automatically better than what exists |
| Top simulated bottlenecks were unsignalised residential junctions with untagged OSM geometry | Unverified | Do not pick our site from that list; geometry must be observed |
| Its own "future research" #1-#3, #8: micro model of one corridor, turning counts, real signal timings by video, YOLO+ByteTrack | Plan | That is this project |

Routing coordination, departure shifting, carpool matching and the LightGBM predictor are city-wide demand-side
results. Not relevant to a single-intersection study; not reused.

## Reused
| From | What | Where it lives now |
|---|---|---|
| `requirements.txt` | SUMO 1.28.0 pip stack (`eclipse-sumo`, `libsumo`, `sumolib`), Python 3.12 | `pyproject.toml` |
| `eval/signal_ctrl.py` | libsumo stepping loop; `MaxPressure` class (lines 31-91) as an optional adaptive arm | pattern in `sim/runner.py`; class not ported yet (WS3 stretch, needs pedestrian phases) |
| `eval/metrics.py` | unfinished trips counted with their elapsed time (no survivorship bias) | `sim/runner.py::metrics` |
| `limitations.md` | no-op control, seed discipline, evidence labels (REAL / SIM / ASSUMPTION) | `optim/experiment.py`, `contracts.Evidence` |
| `eval/sig_analyze.py` | paired-by-seed comparison | `optim/experiment.py::bootstrap_delta` (bootstrap instead of t on n=2) |
| `tbilisi-traffic/web/dist/sim.js`, `gifenc.js` | canvas vehicle animation + GIF export | reference for the WS1 viewer |
| `data/osm-extract/` | lane tags on arterials (91-98% tagged) | cross-check of hand-entered `site.json` geometry |
| `../tbilisi-traffic-deck/` | dev-deck slide app | starting point for the pitch |

## Not reused
City-wide network, gravity demand (`gen_demand.py`), equilibrium assignment (`msa_assign.py`), routing arms
(`sim_arm.py`), `interventions.py` (departure shift / pooling), predictor, Google probe (terms forbid storing results).

## Do not repeat
1. Synthetic demand presented next to real claims. Here: measured counts or a red "synthetic" banner.
2. Assumed signal plans as the baseline. Here: the baseline plan is timed from the video.
3. Conclusions from 2-3 seeds. Here: 10 held-out seeds, paired, bootstrap CI.
4. Operating at saturation without a noise estimate. Here: A/A floor reported next to every effect.
5. Choosing the winner on the same runs that are reported. Here: search seeds and test seeds are disjoint.
6. Idealised interventions (uniform trip removal, max-pressure without pedestrians). Here: constraints are checked and violations printed.
7. Merging results from different baselines. Here: one baseline per experiment file.
