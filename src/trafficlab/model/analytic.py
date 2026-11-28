"""Closed-form traffic engineering (WS2 owns this file). No simulation here.

Used twice: as an independent cross-check of the simulator, and as the analytic baseline (Webster) that any
search-based optimiser has to beat before it earns a place in the report.
"""
from __future__ import annotations

from trafficlab.contracts import CalibratedModel, Phase, SignalPlan, Site

DEFAULT_SATURATION_VEH_H_LANE = 1800.0  # assumed until measured from discharge headways (3600 / mean headway)
MIN_CYCLE_S, MAX_CYCLE_S = 40.0, 150.0
PED_WALK_S, PED_SPEED_M_S = 7.0, 1.2


def min_green(site: Site, phase: Phase) -> float:
    """Vehicle minimum green, raised to the pedestrian crossing time of every crosswalk served by the phase."""
    ped = [PED_WALK_S + site.arm(a).crosswalk_width_m / PED_SPEED_M_S for a in phase.ped_crossings if site.arm(a).crosswalk_width_m]
    return max([phase.min_green_s, *ped])


def hourly_demand(model: CalibratedModel) -> dict[str, float]:
    total = {}
    hours = (max(r.t1_s for r in model.demand) - min(r.t0_s for r in model.demand)) / 3600
    for r in model.demand:
        total[r.movement] = total.get(r.movement, 0.0) + r.veh_per_h * (r.t1_s - r.t0_s) / 3600
    return {m: v / hours for m, v in total.items()}


def flow_ratios(site: Site, model: CalibratedModel, plan: SignalPlan) -> list[float]:
    """Critical flow ratio y = max over arms of (arm demand in the phase / arm saturation flow)."""
    demand = hourly_demand(model)
    ratios = []
    for phase in plan.phases:
        worst = 0.0
        for arm in site.arms:
            served = [m for m in phase.green if site.movement(m).from_arm == arm.id]
            lanes = sum(1 for lane in arm.lanes_in if set(lane.movements) & set(served))
            sat = model.saturation_flow[arm.id].value if arm.id in model.saturation_flow else DEFAULT_SATURATION_VEH_H_LANE
            if lanes:
                worst = max(worst, sum(demand.get(m, 0.0) for m in served) / (lanes * sat))
        ratios.append(worst)
    return ratios


def webster_plan(site: Site, model: CalibratedModel) -> SignalPlan:
    """Webster (1958) optimum cycle C = (1.5 L + 5) / (1 - Y), greens proportional to y, pedestrian minimums kept."""
    base = site.signal
    y = flow_ratios(site, model, base)
    lost = sum(p.yellow_s + p.all_red_s for p in base.phases)
    total_y = min(sum(y), 0.95)
    cycle = min(max((1.5 * lost + 5) / (1 - total_y), MIN_CYCLE_S), MAX_CYCLE_S)
    phases = []
    for phase, ratio in zip(base.phases, y):
        green = max((cycle - lost) * ratio / max(sum(y), 1e-9), min_green(site, phase))
        phases.append(phase.model_copy(update={"green_s": float(round(green))}))
    return SignalPlan(phases=phases, evidence="estimated", note=f"Webster, Y={sum(y):.2f}, assumed saturation flow unless measured")
