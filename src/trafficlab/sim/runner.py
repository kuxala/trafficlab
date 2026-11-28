"""Run one scenario x seed in microscopic SUMO (libsumo) and reduce it to SimMetrics.

Delay = timeLoss + departDelay for EVERY demanded vehicle. Vehicles still inside the network or never
inserted at the horizon are included, so an oversaturated approach cannot hide its queue outside the model.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from trafficlab.contracts import CalibratedModel, Scenario, SimMetrics, SimResult, Site
from trafficlab.sim import network

STEP_S = 1.0


@dataclass
class RawRun:
    trips: pd.DataFrame  # id, movement, arm, depart_s, arrival_s (-1 = unfinished), time_loss_s, depart_delay_s, waiting_s
    queue_ts: dict[str, np.ndarray]  # arm -> halting vehicles per second
    pending: dict[str, int]  # arm -> vehicles never inserted
    pending_delay_s: float
    horizon_s: float


def horizon(model: CalibratedModel) -> float:
    return max(r.t1_s for r in model.demand)


def simulate(site: Site, model: CalibratedModel, scenario: Scenario, seed: int, work_dir: Path,
             demand_scale: float = 1.0, animation_path: Path | None = None) -> RawRun:
    import libsumo as ls  # imported here: one libsumo simulation per process

    work_dir.mkdir(parents=True, exist_ok=True)
    net_path, tls_path = network.build_network(site, scenario, work_dir / "net")
    routes = network.write_routes(site, model, demand_scale, work_dir / "demand.rou.xml")
    end = horizon(model)
    tripinfo, stats = work_dir / "tripinfo.xml", work_dir / "stats.xml"
    ls.start(["sumo", "-n", str(net_path), "-r", str(routes), "-a", str(tls_path), "--seed", str(seed),
              "--step-length", str(STEP_S), "--end", str(end), "--time-to-teleport", "-1",
              "--tripinfo-output", str(tripinfo), "--tripinfo-output.write-unfinished", "true",
              "--statistic-output", str(stats), "--no-step-log", "true", "--no-warnings", "true"])
    arms = [a.id for a in site.arms if network.effective(site, scenario)[0][a.id]]  # arms that have an approach
    queue_ts = {a: [] for a in arms}
    frames, signals = [], []
    while ls.simulation.getTime() < end:
        ls.simulationStep()
        for a in arms:
            queue_ts[a].append(ls.edge.getLastStepHaltingNumber(f"{a}_in"))
        if animation_path is not None:
            frame = []
            for vid in ls.vehicle.getIDList():
                x, y = ls.vehicle.getPosition(vid)
                frame.append([vid, round(x, 1), round(y, 1), round(ls.vehicle.getAngle(vid)), ls.vehicle.getTypeID(vid)])
            frames.append(frame)
            signals.append(ls.trafficlight.getRedYellowGreenState(network.TLS_ID))
    pending: dict[str, int] = {a: 0 for a in arms}
    for vid in ls.simulation.getPendingVehicles():
        pending[site.movement(vid.split("__")[0]).from_arm] += 1
    ls.close()

    if animation_path is not None:
        links = network._link_movements(net_path)
        animation_path.write_text(json.dumps({
            "scenario": scenario.id, "seed": seed, "dt_s": STEP_S, "lanes": network.lane_geometry(net_path),
            "signal_links": [links.get(i, "") for i in range(max(links) + 1)], "signals": signals, "frames": frames,
        }))
    rows = []
    for t in ET.parse(tripinfo).getroot().iter("tripinfo"):
        movement = t.get("id").split("__")[0]
        rows.append((t.get("id"), movement, site.movement(movement).from_arm, float(t.get("depart")),
                     float(t.get("arrival")), float(t.get("timeLoss")), float(t.get("departDelay")), float(t.get("waitingTime"))))
    trips = pd.DataFrame(rows, columns=["id", "movement", "arm", "depart_s", "arrival_s", "time_loss_s", "depart_delay_s", "waiting_s"])
    trip_stats = ET.parse(stats).getroot().find("vehicleTripStatistics")
    pending_delay = float(trip_stats.get("departDelayWaiting", 0)) if trip_stats is not None else 0.0
    return RawRun(trips, {a: np.array(q) for a, q in queue_ts.items()}, pending, max(pending_delay, 0.0), end)


def metrics(site: Site, raw: RawRun) -> SimMetrics:
    delay = (raw.trips.time_loss_s + raw.trips.depart_delay_s).to_numpy()
    arm_of = raw.trips.arm.to_numpy()
    for arm, n in raw.pending.items():
        delay = np.concatenate([delay, np.full(n, raw.pending_delay_s)])
        arm_of = np.concatenate([arm_of, np.full(n, arm)])
    if len(delay) == 0:
        raise RuntimeError("simulation produced no vehicles")
    by_arm = {a.id: float(delay[arm_of == a.id].mean()) if (arm_of == a.id).any() else 0.0 for a in site.arms}
    mean = float(delay.mean())
    arrived = int((raw.trips.arrival_s >= 0).sum())
    return SimMetrics(
        demand_veh=len(delay), arrived_veh=arrived, unfinished_veh=len(delay) - arrived,
        mean_delay_s=mean, p95_delay_s=float(np.percentile(delay, 95)), veh_hours_lost=float(delay.sum() / 3600),
        max_queue_veh={a: int(q.max()) if len(q) else 0 for a, q in raw.queue_ts.items()},
        mean_delay_by_arm_s=by_arm, fairness_max_over_mean=max(by_arm.values()) / mean if mean > 0 else 1.0,
    )


def run(site: Site, model: CalibratedModel, scenario: Scenario, seed: int, work_dir: Path,
        demand_scale: float = 1.0, animation_path: Path | None = None) -> SimResult:
    raw = simulate(site, model, scenario, seed, work_dir, demand_scale, animation_path)
    return SimResult(scenario_id=scenario.id, seed=seed, demand_scale=demand_scale, metrics=metrics(site, raw),
                     fcd_path=str(animation_path) if animation_path else None)


def _job(args: tuple) -> SimResult:
    return run(*args)


def run_many(site: Site, model: CalibratedModel, jobs: list[tuple[Scenario, int, float]], work_root: Path,
             workers: int = 6) -> list[SimResult]:
    """jobs = [(scenario, seed, demand_scale)]. Each job gets its own process and work dir."""
    args = [(site, model, sc, seed, work_root / sc.id / f"x{scale:g}_s{seed}", scale) for sc, seed, scale in jobs]
    if workers <= 1 or len(args) == 1:
        return [_job(a) for a in args]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_job, args))
