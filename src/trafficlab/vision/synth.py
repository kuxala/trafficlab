"""SYNTHETIC fixture: a known-truth intersection so WS2 and WS3 can work before any footage exists.

It runs SUMO once with hidden "true" driver parameters and records what a perfect camera pipeline would
have extracted (entry counts, queues, delays). Two uses:
  1. unblock modelling / optimisation / report work today;
  2. parameter-recovery test: calibration must find TRUE_DRIVER again (a calibration that cannot recover
     known parameters cannot be trusted on real footage).
Everything it writes is labelled provenance.source = "synthetic" and the report shows a banner for it.
"""
from __future__ import annotations

from pathlib import Path

from trafficlab import io
from trafficlab.contracts import (
    Arm,
    CalibratedModel,
    DelaySample,
    DemandRow,
    Lane,
    Movement,
    MovementCount,
    Observations,
    Param,
    Phase,
    Provenance,
    QueueSample,
    Scenario,
    SignalPlan,
    Site,
    Window,
)
from trafficlab.sim import runner

TRUE_DRIVER = {"accel": 2.2, "decel": 4.5, "tau": 1.35, "minGap": 2.0, "sigma": 0.5, "speedDev": 0.1}
TRUE_SEED = 999
DURATION_S, INTERVAL_S = 3600, 300
# veh/h per movement: north-south is the heavy road, the (assumed) signal plan below under-serves it on purpose
RATES = {"N_S": 620, "S_N": 540, "E_W": 260, "W_E": 240, "N_E": 70, "N_W": 60, "S_W": 80, "S_E": 60,
         "E_N": 50, "E_S": 60, "W_S": 50, "W_N": 60}
BEARING = {"N": 0, "E": 90, "S": 180, "W": 270}


def turn_of(from_arm: str, to_arm: str) -> str:
    diff = (BEARING[to_arm] - (BEARING[from_arm] + 180)) % 360
    return {0: "through", 90: "right", 270: "left"}[diff]


def synthetic_site() -> Site:
    movements = [Movement(id=f"{a}_{b}", from_arm=a, to_arm=b, turn=turn_of(a, b)) for a in BEARING for b in BEARING if a != b]
    arms = []
    for a, bearing in BEARING.items():
        by_turn = {m.turn: m.id for m in movements if m.from_arm == a}
        arms.append(Arm(id=a, name=f"Synthetic {a} approach", bearing_deg=bearing, lanes_out=2, crosswalk_width_m=14,
                        lanes_in=[Lane(index=0, movements=[by_turn["through"], by_turn["right"]]),
                                  Lane(index=1, movements=[by_turn["through"], by_turn["left"]])]))
    ns = [m.id for m in movements if m.from_arm in "NS"]
    ew = [m.id for m in movements if m.from_arm in "EW"]
    plan = SignalPlan(evidence="synthetic", note="deliberately mis-timed two-phase plan", phases=[
        Phase(name="NS", green=ns, green_s=27, ped_crossings=["E", "W"]),
        Phase(name="EW", green=ew, green_s=35, ped_crossings=["N", "S"]),
    ])
    return Site(id="synthetic-4arm", name="Synthetic four-arm intersection (NOT a real place)", arms=arms,
                movements=movements, signal=plan)


def _truth_model(site: Site) -> CalibratedModel:
    demand = [DemandRow(movement=m, vclass="car", t0_s=t, t1_s=t + INTERVAL_S, veh_per_h=rate)
              for m, rate in RATES.items() for t in range(0, DURATION_S, INTERVAL_S)]
    driver = {k: Param(value=v, unit="", evidence="synthetic") for k, v in TRUE_DRIVER.items()}
    return CalibratedModel(site_id=site.id, observations_source="synthetic", demand=demand, demand_evidence="synthetic", driver=driver)


def make(run_dir: Path) -> None:
    site = synthetic_site()
    raw = runner.simulate(site, _truth_model(site), Scenario(id="truth", label="hidden truth", kind="baseline"),
                          TRUE_SEED, Path(run_dir) / "work" / "truth")
    trips = raw.trips
    counts = []
    for t0 in range(0, DURATION_S, INTERVAL_S):
        window = trips[(trips.depart_s - trips.depart_delay_s >= t0) & (trips.depart_s - trips.depart_delay_s < t0 + INTERVAL_S)]
        for movement, n in window.groupby("movement").size().items():
            counts.append(MovementCount(movement=movement, t0_s=t0, t1_s=t0 + INTERVAL_S, counts={"car": int(n)}))
    queues = [QueueSample(arm=arm, t_s=float(t), queue_veh=int(series[t])) for arm, series in raw.queue_ts.items()
              for t in range(0, len(series), 10)]
    done = trips[trips.arrival_s >= 0]
    delays = [DelaySample(movement=r.movement, t_enter_s=r.depart_s, t_exit_s=r.arrival_s, stopped_s=r.waiting_s)
              for r in done.itertuples()]
    obs = Observations(
        site_id=site.id, interval_s=INTERVAL_S, counts=counts, queues=queues, delays=delays,
        provenance=Provenance(source="synthetic", duration_s=DURATION_S, generator="trafficlab.vision.synth",
                              note=f"SUMO twin with hidden driver parameters, seed {TRUE_SEED}. Not a measurement."),
        calibration=Window(t0_s=0, t1_s=2400), validation=Window(t0_s=2400, t1_s=3600),
    )
    io.save(run_dir, io.SITE, site)
    io.save(run_dir, io.OBSERVATIONS, obs)
