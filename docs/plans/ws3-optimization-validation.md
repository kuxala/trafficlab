# WS3 — Optimisation, intervention experiments, statistical validation

Owner: mathematician B. Owns `src/trafficlab/optim/` and the content of `report/`. Reads `model.json`, writes
`experiment.json`. Not blocked: `make demo` produces a synthetic `model.json`; swap in the real one when WS2 delivers.
Read `docs/PROTOCOL.md` first. It is short and it is the rulebook.

## The problem
minimise  E_seed[ mean delay(plan, demand) ]  over signal plans
subject to  green_i ≥ max(vehicle minimum, 7 s + crosswalk width / 1.2 m/s),  yellow ≥ 3 s,  cycle ≤ 150 s,
and report whether the minimum is distinguishable from the baseline and from the analytic plan.

## Must (in order)
| # | Task | Done when |
|---|---|---|
| 1 | Review `optim/experiment.py`: seed sets, paired bootstrap, noise floor, verdict rule in `report/build.py` | you would sign the statistics |
| 2 | Add `searched` vs `webster` paired comparison (today each is compared only with the baseline) | a row in the report; if the search does not beat Webster, the report says so |
| 3 | Objective landscape: mean delay over the green-split grid for a 2-phase plan (≈ 30 x 30 points x 5 seeds) | heat-map data in `experiment.json` for the viewer: shows the optimum, the baseline and how flat the basin is |
| 4 | Robust objective: optimise the mean over demand x{0.8, 1.0, 1.2} or the worst case, compare with the nominal optimum | one extra arm |
| 5 | Saturation sweep: baseline vs best plan at demand x0.5 … x1.5 in steps of 0.1 | curve of delay saving vs demand level: shows at which load re-timing helps and where it stops helping (too many cars for any plan) |
| 6 | Run on the real `model.json` | `results/<id>/experiment.json` + `report.html` |

## Should
- Phase structure as a discrete choice (protected left phase vs permissive) on top of the split search.
- Lane re-allocation inside the existing width via `Scenario.lanes_in` (e.g. shared through/left → dedicated left). Already supported by the network builder.
- Fairness as a constraint (worst approach ≤ k x mean) instead of only a reported number.
- Sensitivity: does the recommended plan change when WS2's parameters move within their uncertainty?
- Port `MaxPressure` from the previous study (`../ai-traning-lab/tbilisi-traffic/eval/signal_ctrl.py:31`) as an adaptive arm, with pedestrian minimums. It was inconclusive city-wide in meso; one micro intersection is a fair retest.

## Not allowed
- Turn bans or geometry changes without a rule for where the affected demand goes (`network.effective` raises on purpose).
- Reporting the search-seed score. Reporting a winner without the number of candidates tried.
- Any sentence that turns a simulated delta into a prediction for the street.

## Scaffold numbers (Verified, synthetic fixture with a deliberately bad plan, `make demo`)
A/A floor 5.3%. noop 0.0%. Webster −53.1% (CI −28.8 to −17.5 s), searched −57.4% (−30.9 to −19.0 s) at x1.0, 10
held-out seeds. Baseline mean delay 43.1 s; at x1.2 it is 121.9 s with about 200 unfinished vehicles. These are plumbing checks.
