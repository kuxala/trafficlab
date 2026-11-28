# WS2 — Traffic modelling and simulation calibration

Owner: mathematician A. Owns `src/trafficlab/model/` and `sim/`. Reads `observations.json`, writes `model.json`.
Not blocked by video: `make demo` gives a synthetic `observations.json` whose true parameters are known.

## The problem
Find driver parameters θ = (tau, minGap, accel, …) so the simulated intersection reproduces what was observed,
then prove it on data that was not used for fitting. Every parameter ends up labelled measured, estimated or assumed.

## Must (in order)
| # | Task | Done when |
|---|---|---|
| 1 | Loss on the calibration window: L(θ) = normalised queue RMSE + normalised delay error, averaged over fitting seeds 11-13 | a function of θ returning one number, in `model/calibrate.py` |
| 2 | `fit_driver`: minimise L over tau ∈ [0.8, 2.0], minGap ∈ [1.5, 3.5], accel ∈ [1.5, 3.5] (Optuna or Nelder-Mead; each evaluation ≈ 3 s) | replaces the stub that returns SUMO defaults |
| 3 | **Parameter recovery** on the synthetic twin: truth is `vision/synth.py::TRUE_DRIVER` (tau 1.35, minGap 2.0, accel 2.2) | recovered values and the held-out error reported; if tau and minGap are not separately identifiable, say so and fix one |
| 4 | Held-out validation (PROTOCOL C2): calibrated vs default parameters on the validation window | `FitMetrics` for both in `model.json`; calibrated must win or the claim is dropped |
| 5 | Run 1-4 on the real `observations.json` from WS1 | `model.json` in `results/<id>/`, handed to WS3 |

## Should
- **Saturation flow** per approach from discharge headways (s = 3600 / mean headway of queued vehicles 4+), into
  `CalibratedModel.saturation_flow` as `measured`. Until then 1800 veh/h/lane is `assumed` (`model/analytic.py`).
- **Analytic cross-check**: degree of saturation x = v / (s·g/C) per lane group, Webster or HCM delay,
  queue from deterministic + random terms. Put it beside the simulated delay. Agreement is evidence; disagreement is a finding.
- **Arrival process**: test Poisson against the observed inter-arrival times (upstream signals create platoons).
  If rejected, record it as a limitation; the simulator currently draws exponential gaps per 5-minute interval.
- **Censored demand**: if an approach's queue reaches the edge of the camera view, entry counts under-state
  demand. Detect it (queue samples at the zone limit) and flag the approach.

## Definitions to agree with WS1 today
`DelaySample`: `t_enter_s` = vehicle enters the entry polygon, `t_exit_s` = leaves it (stop line). The simulated
equivalent must be measured over the same distance; the scaffold compares whole-trip travel time, which is only
valid for the synthetic fixture.

## Cut
City-wide network, route choice, pedestrians as agents, emissions, car-following models other than Krauss.

## Scaffold numbers to beat (Verified, synthetic, `make demo`)
Default parameters: calibration-window travel time 79.0 s simulated vs 90.8 s observed; queue RMSE 3.5 veh
(calibration), 5.7 veh (validation).
