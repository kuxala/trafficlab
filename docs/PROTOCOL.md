# Experiment protocol

Written before any real data exists (pre-registered, 2026-11-28). Changing it after seeing results must be
noted in the report as post-hoc.

## Claims and how each can fail
| # | Claim | Primary metric | Refuted when |
|---|---|---|---|
| C1 | The camera pipeline counts turning movements correctly | per-movement count vs manual count, 2 x 5 min | any main movement differs by more than 10%, or > 15% of tracks get no movement |
| C2 | The twin reproduces the intersection | queue RMSE and mean approach delay in the **held-out** window | calibrated model is not better than SUMO defaults on the held-out window |
| C3 | A different signal plan lowers delay in the twin | mean delay per demanded vehicle, paired by seed | 95% CI includes 0, or effect < A/A noise floor, or it reverses at x0.8 / x1.2 demand |

C3 is a statement about the simulation only. The report never converts it into a street prediction.

## Data split
- Footage: first 2/3 calibration, last 1/3 validation (`Observations.calibration / .validation`).
- Counts are an input to the simulator, so GEH on counts is a sanity check, not validation. Validation uses
  outputs the model was not given: queues and delays.
- Seeds: fitting `11-13`, search `1-5`, test `101-110`, A/A `201-210`. Never reuse a set for another purpose.

## Arms (all on the same test seeds, same demand)
| Arm | Purpose |
|---|---|
| baseline | observed plan, timed from the video |
| noop | same plan through the scenario pipeline; delta must be exactly 0 (pipeline determinism) |
| A/A | baseline on a disjoint seed set; its difference is the noise floor |
| webster | analytic floor: the cheapest thing that could work |
| searched | best of N candidates on search seeds, re-scored on test seeds |
| defaults (C2) | uncalibrated SUMO driver model, the floor for calibration |
| synthetic twin (C2) | calibration must recover the hidden parameters in `vision/synth.py::TRUE_DRIVER` |

## Rules
- Unfinished and never-inserted vehicles are counted with their delay so far.
- One change per arm. Combined interventions are separate arms.
- Constraint violations are printed, never auto-repaired.
- Number of candidates tried is reported with the winner.
- Null and negative results get the same table row as wins.
- Every number in the report traces to `runs/<id>/experiment.json`, produced by one command.

## Status of the scaffold (Verified 2026-11-28, `make demo`, synthetic fixture)
noop delta 0.0 at all three demand levels; A/A floor 5.3%; default driver parameters miss the synthetic truth
(calibration-window travel time 79 s simulated vs 91 s "observed"), which is the gap WS2 has to close.
The fixture's signal plan is mis-timed on purpose, so its "improvement" is a plumbing check, not a finding.
On it, Webster (−53%) and the search (−57%) are close: the search has not yet shown it beats the analytic plan.
