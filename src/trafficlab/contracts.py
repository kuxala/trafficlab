"""Shared data contracts. This file IS the interface between the three workstreams.

Every stage reads and writes these models as JSON files inside one run directory (see io.py):

    site.json          Site             hand-authored geometry + observed signal plan       (WS1 + WS2)
    tracks.parquet     TRACK_COLUMNS    raw per-frame detections with track ids             (WS1)
    observations.json  Observations     everything measured from video                      (WS1 -> WS2)
    model.json         CalibratedModel  demand + calibrated driver parameters + fit quality (WS2 -> WS3)
    experiment.json    ExperimentResult baseline / controls / candidates, per seed          (WS3 -> report)

Change a contract only with a message to the other two owners; `make schemas` regenerates docs/schemas/.
Every number that reaches the report carries an Evidence label. "synthetic" must never be shown as "measured".
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Evidence = Literal["measured", "estimated", "assumed", "synthetic"]
VehicleClass = Literal["car", "bus", "truck", "motorcycle"]
Turn = Literal["left", "through", "right", "uturn"]
Verdict = Literal["reference", "violates constraints", "no detectable difference", "lower simulated delay", "higher simulated delay"]

TRACK_COLUMNS = ["frame", "t_s", "track_id", "cls", "conf", "x_px", "y_px", "w_px", "h_px", "x_m", "y_m"]
"""tracks.parquet: one row per detection. (x_px, y_px) = bottom-centre of the box (ground contact point).
(x_m, y_m) = world metres after homography, NaN when the site has no homography."""


class Contract(BaseModel):
    model_config = {"extra": "forbid"}


# ---------------------------------------------------------------- site (geometry + signals + camera)
class Lane(Contract):
    index: int = Field(description="0 = kerbside (rightmost) lane, SUMO convention")
    movements: list[str] = Field(description="movement ids allowed from this lane, e.g. ['N_S', 'N_W']")


class Arm(Contract):
    id: str = Field(description="short id used everywhere, e.g. 'N'")
    name: str = ""
    bearing_deg: float = Field(description="direction from the intersection centre outwards, 0 = north, clockwise")
    lanes_in: list[Lane]
    lanes_out: int
    speed_limit_kmh: float = 50
    length_m: float = Field(300, description="modelled approach length; must exceed the longest observed queue")
    crosswalk_width_m: float | None = Field(None, description="kerb-to-kerb distance pedestrians cross on this arm")
    evidence: Evidence = "assumed"


class Movement(Contract):
    id: str = Field(description="'<from_arm>_<to_arm>'")
    from_arm: str
    to_arm: str
    turn: Turn


class Phase(Contract):
    name: str
    green: list[str] = Field(description="movement ids that have green in this phase")
    green_s: float
    yellow_s: float = 3
    all_red_s: float = 1
    min_green_s: float = 7
    ped_crossings: list[str] = Field(default_factory=list, description="arm ids whose crosswalk runs with this phase")


class SignalPlan(Contract):
    phases: list[Phase]
    evidence: Evidence = "assumed"
    note: str = ""

    @property
    def cycle_s(self) -> float:
        return sum(p.green_s + p.yellow_s + p.all_red_s for p in self.phases)


class Zone(Contract):
    arm: str
    kind: Literal["entry", "exit", "stopline", "signal_head"]
    polygon_px: list[tuple[float, float]]


class Camera(Contract):
    fps: float
    width_px: int
    height_px: int
    zones: list[Zone] = Field(default_factory=list)
    image_points_px: list[tuple[float, float]] = Field(default_factory=list, description=">=4 ground points in the image")
    world_points_m: list[tuple[float, float]] = Field(default_factory=list, description="same points in metres (x east, y north, origin = centre)")


class Site(Contract):
    id: str
    name: str
    lat: float | None = None
    lon: float | None = None
    arms: list[Arm]
    movements: list[Movement]
    signal: SignalPlan
    camera: Camera | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Site:
        arm_ids = {a.id for a in self.arms}
        move_ids = {m.id for m in self.movements}
        for m in self.movements:
            if m.from_arm not in arm_ids or m.to_arm not in arm_ids:
                raise ValueError(f"movement {m.id} references an unknown arm")
        for a in self.arms:
            for lane in a.lanes_in:
                if unknown := set(lane.movements) - move_ids:
                    raise ValueError(f"arm {a.id} lane {lane.index}: unknown movements {unknown}")
        for p in self.signal.phases:
            if unknown := set(p.green) - move_ids:
                raise ValueError(f"phase {p.name}: unknown movements {unknown}")
        return self

    def arm(self, arm_id: str) -> Arm:
        return next(a for a in self.arms if a.id == arm_id)

    def movement(self, movement_id: str) -> Movement:
        return next(m for m in self.movements if m.id == movement_id)


# ---------------------------------------------------------------- observations (WS1 output)
class Provenance(Contract):
    source: Literal["measured", "synthetic"]
    video: str | None = None
    video_sha256: str | None = None
    recorded_at: str | None = Field(None, description="ISO local start time of the footage")
    duration_s: float
    generator: str = Field(description="tool + version that produced this file")
    note: str = ""


class MovementCount(Contract):
    movement: str
    t0_s: float
    t1_s: float
    counts: dict[VehicleClass, int]


class QueueSample(Contract):
    arm: str
    t_s: float
    queue_veh: int = Field(description="vehicles stopped (speed < 1 m/s or < 2 px/frame) on the approach at t_s")
    queue_m: float | None = None


class PhaseObservation(Contract):
    green: list[str] = Field(description="movement ids observed with green")
    t_start_s: float
    t_end_s: float
    method: Literal["signal_head_colour", "discharge_inference", "manual"]


class HeadwaySample(Contract):
    arm: str
    lane: int
    t_green_start_s: float
    headways_s: list[float] = Field(description="stop-line headways in queue order; first value = time from green to vehicle 1")


class DelaySample(Contract):
    movement: str
    t_enter_s: float = Field(description="vehicle enters the entry zone")
    t_exit_s: float = Field(description="vehicle crosses the stop line")
    stopped_s: float


class Window(Contract):
    t0_s: float
    t1_s: float


class Observations(Contract):
    site_id: str
    provenance: Provenance
    interval_s: float = 300
    counts: list[MovementCount]
    queues: list[QueueSample] = Field(default_factory=list)
    phases: list[PhaseObservation] = Field(default_factory=list)
    headways: list[HeadwaySample] = Field(default_factory=list)
    delays: list[DelaySample] = Field(default_factory=list)
    calibration: Window = Field(description="time window used to fit the model")
    validation: Window = Field(description="held-out window; never used for fitting or for choosing interventions")


# ---------------------------------------------------------------- calibrated model (WS2 output)
class Param(Contract):
    value: float
    unit: str
    evidence: Evidence
    note: str = ""


class DemandRow(Contract):
    movement: str
    vclass: VehicleClass
    t0_s: float
    t1_s: float
    veh_per_h: float


class FitMetrics(Contract):
    window: Literal["calibration", "validation"]
    geh_by_movement: dict[str, float] = Field(description="GEH of simulated vs observed hourly flow; < 5 is acceptable")
    geh_pass_share: float
    queue_rmse_veh: float | None = None
    delay_obs_s: float | None = None
    delay_sim_s: float | None = None
    n_seeds: int


class CalibratedModel(Contract):
    site_id: str
    observations_source: Literal["measured", "synthetic"]
    demand: list[DemandRow]
    demand_evidence: Evidence
    driver: dict[str, Param] = Field(description="SUMO vType parameters: accel, decel, tau, minGap, sigma, speedDev")
    saturation_flow: dict[str, Param] = Field(default_factory=dict, description="per arm, veh/h/lane")
    fit: list[FitMetrics] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------- scenarios + results (WS3)
class Scenario(Contract):
    id: str
    label: str
    kind: Literal["baseline", "noop", "analytic", "signal", "lanes", "turn_ban", "combined"]
    signal: SignalPlan | None = Field(None, description="replaces site.signal")
    lanes_in: dict[str, list[Lane]] = Field(default_factory=dict, description="arm id -> replacement lane layout")
    banned_movements: list[str] = Field(default_factory=list)
    note: str = ""


class SimMetrics(Contract):
    demand_veh: int = Field(description="vehicles that wanted to depart")
    arrived_veh: int = Field(description="throughput: vehicles that left the network before the horizon")
    unfinished_veh: int = Field(description="still inside or never inserted at the horizon; their delay is included")
    mean_delay_s: float = Field(description="(timeLoss + departDelay) per demanded vehicle, unfinished included")
    p95_delay_s: float
    veh_hours_lost: float
    max_queue_veh: dict[str, int]
    mean_delay_by_arm_s: dict[str, float]
    fairness_max_over_mean: float = Field(description="worst arm mean delay / overall mean delay")


class SimResult(Contract):
    scenario_id: str
    seed: int
    demand_scale: float
    metrics: SimMetrics
    fcd_path: str | None = None


class Delta(Contract):
    metric: str
    mean: float
    ci95_low: float
    ci95_high: float
    n: int
    pct_of_baseline: float


class ArmSummary(Contract):
    scenario: Scenario
    demand_scale: float
    n_seeds: int
    mean: dict[str, float]
    vs_baseline: list[Delta] = Field(default_factory=list, description="paired by seed, bootstrap 95% CI")
    constraint_violations: list[str] = Field(default_factory=list)
    verdict: Verdict = Field("reference", description="wording rule applied to mean_delay_s; the only text a UI may show")


class ExperimentResult(Contract):
    site_id: str
    observations_source: Literal["measured", "synthetic"]
    primary_metric: str = "mean_delay_s"
    search_seeds: list[int]
    test_seeds: list[int] = Field(description="disjoint from search_seeds; all reported numbers use these")
    n_candidates_evaluated: int
    noise_floor_pct: float = Field(description="|A/A| difference between two disjoint baseline seed sets, % of baseline")
    arms: list[ArmSummary]
    results: list[SimResult]
    limitations: list[str]
