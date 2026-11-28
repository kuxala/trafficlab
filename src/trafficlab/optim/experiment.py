"""Intervention experiment (WS3 owns this package).

Protocol (docs/PROTOCOL.md):
  * baseline = the observed layout and signal plan;
  * no-op control = the same plan pushed through the whole scenario pipeline, must give a delta of exactly 0;
  * noise floor = baseline on two disjoint seed sets (A/A);
  * the analytic Webster plan is the floor any search has to beat;
  * the search only ever sees SEARCH_SEEDS at demand x1.0; every reported number comes from TEST_SEEDS;
  * every arm is paired with the baseline by seed and re-evaluated at three demand levels;
  * constraint violations are reported, never silently repaired.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import optuna

from trafficlab.contracts import (
    ArmSummary,
    CalibratedModel,
    Delta,
    ExperimentResult,
    Scenario,
    SignalPlan,
    SimResult,
    Site,
    Verdict,
)
from trafficlab.model import analytic
from trafficlab.sim import runner

SEARCH_SEEDS = [1, 2, 3, 4, 5]
TEST_SEEDS = list(range(101, 111))
AA_SEEDS = list(range(201, 211))
DEMAND_SCALES = [0.8, 1.0, 1.2]
MAX_GREEN_S = 90
METRICS = ["mean_delay_s", "p95_delay_s", "veh_hours_lost", "arrived_veh", "unfinished_veh", "fairness_max_over_mean"]


def violations(site: Site, plan: SignalPlan) -> list[str]:
    out = []
    for p in plan.phases:
        need = analytic.min_green(site, p)
        if p.green_s < need:
            out.append(f"phase {p.name}: green {p.green_s:g}s < minimum {need:.1f}s (vehicle / pedestrian crossing)")
        if p.yellow_s < 3:
            out.append(f"phase {p.name}: yellow {p.yellow_s:g}s < 3s")
    if plan.cycle_s > analytic.MAX_CYCLE_S:
        out.append(f"cycle {plan.cycle_s:g}s > {analytic.MAX_CYCLE_S:g}s")
    return out


def bootstrap_delta(candidate: np.ndarray, baseline: np.ndarray, metric: str, n_boot: int = 5000) -> Delta:
    """Paired by seed. Percentile bootstrap of the mean difference."""
    diff = candidate - baseline
    rng = np.random.default_rng(0)
    means = rng.choice(diff, size=(n_boot, len(diff)), replace=True).mean(axis=1)
    base = float(baseline.mean())
    return Delta(metric=metric, mean=float(diff.mean()), ci95_low=float(np.percentile(means, 2.5)),
                 ci95_high=float(np.percentile(means, 97.5)), n=len(diff), pct_of_baseline=100 * float(diff.mean()) / base if base else 0.0)


def verdict(deltas: list[Delta], constraint_violations: list[str], noise_floor_pct: float) -> Verdict:
    """An effect counts only if its 95% CI excludes zero AND it exceeds the A/A noise floor."""
    delta = next((d for d in deltas if d.metric == "mean_delay_s"), None)
    if delta is None:
        return "reference"
    if constraint_violations:
        return "violates constraints"
    if not ((delta.ci95_high < 0 or delta.ci95_low > 0) and abs(delta.pct_of_baseline) > noise_floor_pct):
        return "no detectable difference"
    return "lower simulated delay" if delta.mean < 0 else "higher simulated delay"


def _values(results: list[SimResult], scenario_id: str, scale: float, seeds: list[int], metric: str) -> np.ndarray:
    by_seed = {r.seed: getattr(r.metrics, metric) for r in results if r.scenario_id == scenario_id and r.demand_scale == scale}
    return np.array([by_seed[s] for s in seeds], dtype=float)


def search_signal(site: Site, model: CalibratedModel, work: Path, n_trials: int, workers: int) -> tuple[SignalPlan, int]:
    """TPE over integer green times inside the constraint box. Objective: mean delay over SEARCH_SEEDS."""
    base = site.signal

    def objective(trial: optuna.Trial) -> float:
        phases = [p.model_copy(update={"green_s": float(trial.suggest_int(f"green_{p.name}", int(np.ceil(analytic.min_green(site, p))), MAX_GREEN_S))})
                  for p in base.phases]
        plan = SignalPlan(phases=phases, evidence="estimated")
        if violations(site, plan):
            return 1e6
        scenario = Scenario(id=f"trial{trial.number}", label="search trial", kind="signal", signal=plan)
        results = runner.run_many(site, model, [(scenario, s, 1.0) for s in SEARCH_SEEDS], work / "search", workers)
        return float(np.mean([r.metrics.mean_delay_s for r in results]))

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=0))
    study.enqueue_trial({f"green_{p.name}": int(p.green_s) for p in base.phases})  # the baseline is always a candidate
    study.optimize(objective, n_trials=n_trials)
    best = [p.model_copy(update={"green_s": float(study.best_params[f"green_{p.name}"])}) for p in base.phases]
    return SignalPlan(phases=best, evidence="estimated", note=f"TPE search, {n_trials} trials on seeds {SEARCH_SEEDS}"), n_trials


def run_experiment(site: Site, model: CalibratedModel, work: Path, n_trials: int = 40, workers: int = 6) -> ExperimentResult:
    baseline = Scenario(id="baseline", label="Observed signal plan", kind="baseline")
    noop = Scenario(id="noop", label="No-op control (same plan, rebuilt)", kind="noop", signal=site.signal.model_copy(deep=True))
    webster = Scenario(id="webster", label="Webster analytic plan", kind="analytic", signal=analytic.webster_plan(site, model))
    best_plan, n_evaluated = search_signal(site, model, work, n_trials, workers)
    searched = Scenario(id="searched", label="Simulation-optimised signal plan", kind="signal", signal=best_plan)
    scenarios = [baseline, noop, webster, searched]

    jobs = [(sc, seed, scale) for sc in scenarios for scale in DEMAND_SCALES for seed in TEST_SEEDS]
    jobs += [(Scenario(id="baseline_aa", label="A/A", kind="baseline"), seed, 1.0) for seed in AA_SEEDS]
    results = runner.run_many(site, model, jobs, work / "test", workers)

    base_mean = _values(results, "baseline", 1.0, TEST_SEEDS, "mean_delay_s").mean()
    aa_mean = _values(results, "baseline_aa", 1.0, AA_SEEDS, "mean_delay_s").mean()
    noise_floor_pct = 100 * abs(aa_mean - base_mean) / base_mean
    arms = []
    for sc in scenarios:
        for scale in DEMAND_SCALES:
            mean = {m: float(_values(results, sc.id, scale, TEST_SEEDS, m).mean()) for m in METRICS}
            mean["max_queue_veh"] = float(np.mean([max(r.metrics.max_queue_veh.values()) for r in results
                                                   if r.scenario_id == sc.id and r.demand_scale == scale]))
            deltas = [] if sc.id == "baseline" else [
                bootstrap_delta(_values(results, sc.id, scale, TEST_SEEDS, m), _values(results, "baseline", scale, TEST_SEEDS, m), m)
                for m in METRICS]
            broken = violations(site, sc.signal or site.signal)
            arms.append(ArmSummary(scenario=sc, demand_scale=scale, n_seeds=len(TEST_SEEDS), mean=mean, vs_baseline=deltas,
                                   constraint_violations=broken, verdict=verdict(deltas, broken, noise_floor_pct)))
    return ExperimentResult(
        site_id=site.id, observations_source=model.observations_source, search_seeds=SEARCH_SEEDS, test_seeds=TEST_SEEDS,
        n_candidates_evaluated=n_evaluated, noise_floor_pct=noise_floor_pct,
        arms=arms, results=[r for r in results if r.scenario_id != "baseline_aa"],
        limitations=[
            "All intervention effects are SIMULATED. Nothing here has been measured on the street.",
            f"The optimised plan is the best of {n_evaluated} candidates; it was re-scored on seeds the search never saw.",
            "Only green splits and cycle length were searched. Phase order, lane allocation and turn bans are not yet evaluated.",
            "Demand is held fixed: drivers do not re-route or change departure time in response to the intervention.",
            *model.limitations,
        ],
    )
