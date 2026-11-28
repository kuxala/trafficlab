"""Observations -> CalibratedModel (WS2 owns this file).

Scaffold behaviour: demand is taken directly from the measured entry counts (at one intersection the
origin-destination matrix IS the turning-movement count, so nothing is estimated); driver parameters are
SUMO defaults labelled "assumed". WS2 replaces `fit_driver` with a real calibration.

Validation rule: counts are an INPUT to the simulation, so matching them (GEH) only proves the model can
serve the demand. The model is validated on OUTPUTS it was not given: queues and delays in the held-out window.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from trafficlab.contracts import CalibratedModel, DemandRow, FitMetrics, Observations, Param, Scenario, Site, Window
from trafficlab.sim import runner

DEFAULT_DRIVER = {"accel": 2.6, "decel": 4.5, "tau": 1.0, "minGap": 2.5, "sigma": 0.5, "speedDev": 0.1}
FIT_SEEDS = [11, 12, 13]
BASELINE = Scenario(id="baseline", label="Observed layout and signal plan", kind="baseline")


def demand_from_counts(obs: Observations) -> list[DemandRow]:
    return [DemandRow(movement=c.movement, vclass=vclass, t0_s=c.t0_s, t1_s=c.t1_s, veh_per_h=n * 3600 / (c.t1_s - c.t0_s))
            for c in obs.counts for vclass, n in c.counts.items() if n > 0]


def fit_driver(site: Site, obs: Observations) -> dict[str, Param]:
    """TODO(WS2): fit tau / minGap / accel on the calibration window (discharge headways, queues, delays)."""
    return {k: Param(value=v, unit="", evidence="assumed", note="SUMO Krauss default, not calibrated") for k, v in DEFAULT_DRIVER.items()}


def geh(sim_per_h: float, obs_per_h: float) -> float:
    return float(np.sqrt(2 * (sim_per_h - obs_per_h) ** 2 / max(sim_per_h + obs_per_h, 1e-9)))


def fit_metrics(site: Site, obs: Observations, model: CalibratedModel, window: Window, label: str, work: Path) -> FitMetrics:
    hours = (window.t1_s - window.t0_s) / 3600
    observed = {}
    for c in obs.counts:
        if window.t0_s <= c.t0_s < window.t1_s:
            observed[c.movement] = observed.get(c.movement, 0) + sum(c.counts.values())
    obs_queue = {(q.arm, int(q.t_s)): q.queue_veh for q in obs.queues if window.t0_s <= q.t_s < window.t1_s}
    obs_delay = [d.t_exit_s - d.t_enter_s for d in obs.delays if window.t0_s <= d.t_enter_s < window.t1_s]
    sim_counts, queue_err, sim_delay = {m: [] for m in observed}, [], []
    for seed in FIT_SEEDS:
        raw = runner.simulate(site, model, BASELINE, seed, work / f"fit_{label}_s{seed}")
        entered = raw.trips.depart_s - raw.trips.depart_delay_s
        inside = raw.trips[(entered >= window.t0_s) & (entered < window.t1_s)]
        by_move = inside.groupby("movement").size()
        for m in observed:
            sim_counts[m].append(int(by_move.get(m, 0)))
        queue_err += [raw.queue_ts[arm][t] - q for (arm, t), q in obs_queue.items() if t < len(raw.queue_ts[arm])]
        finished = inside[inside.arrival_s >= 0]
        sim_delay += list(finished.arrival_s - finished.depart_s)
    by_movement = {m: geh(np.mean(sim_counts[m]) / hours, n / hours) for m, n in observed.items()}
    return FitMetrics(
        window=label, geh_by_movement=by_movement, n_seeds=len(FIT_SEEDS),
        geh_pass_share=float(np.mean([g < 5 for g in by_movement.values()])) if by_movement else 0.0,
        queue_rmse_veh=float(np.sqrt(np.mean(np.square(queue_err)))) if queue_err else None,
        delay_obs_s=float(np.mean(obs_delay)) if obs_delay else None,
        delay_sim_s=float(np.mean(sim_delay)) if sim_delay else None,
    )


def build_model(site: Site, obs: Observations, work: Path) -> CalibratedModel:
    synthetic = obs.provenance.source == "synthetic"
    model = CalibratedModel(
        site_id=site.id, observations_source=obs.provenance.source, demand=demand_from_counts(obs),
        demand_evidence="synthetic" if synthetic else "measured", driver=fit_driver(site, obs),
        limitations=[
            "Driver parameters are uncalibrated SUMO defaults." ,
            "Demand is the count of vehicles entering the camera view; if a queue extended beyond the view, demand is under-counted.",
            "Pedestrians are not simulated; they enter only as minimum-green constraints.",
        ],
    )
    model.fit = [fit_metrics(site, obs, model, obs.calibration, "calibration", work),
                 fit_metrics(site, obs, model, obs.validation, "validation", work)]
    return model
