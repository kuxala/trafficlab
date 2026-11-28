/** Mirrors src/trafficlab/contracts.py (only the fields the viewer reads). Schemas: docs/schemas/. */

export type Evidence = "measured" | "estimated" | "assumed" | "synthetic";
export type Source = "measured" | "synthetic";
export type Verdict =
  | "reference"
  | "violates constraints"
  | "no detectable difference"
  | "lower simulated delay"
  | "higher simulated delay";

export interface Phase {
  name: string;
  green: string[];
  green_s: number;
  yellow_s: number;
  all_red_s: number;
}

export interface SignalPlan {
  phases: Phase[];
  evidence: Evidence;
  note: string;
}

export interface Arm {
  id: string;
  name: string;
}

export interface Site {
  id: string;
  name: string;
  arms: Arm[];
  signal: SignalPlan;
}

export interface Provenance {
  source: Source;
  video: string | null;
  duration_s: number;
  generator: string;
  note: string;
}

export interface MovementCount {
  movement: string;
  t0_s: number;
  t1_s: number;
  counts: Record<string, number>;
}

export interface QueueSample {
  arm: string;
  t_s: number;
  queue_veh: number;
}

export interface Window {
  t0_s: number;
  t1_s: number;
}

export interface Observations {
  site_id: string;
  provenance: Provenance;
  counts: MovementCount[];
  queues: QueueSample[];
  calibration: Window;
  validation: Window;
}

export interface Delta {
  metric: string;
  mean: number;
  ci95_low: number;
  ci95_high: number;
  n: number;
  pct_of_baseline: number;
}

export interface Scenario {
  id: string;
  label: string;
  kind: string;
  signal: SignalPlan | null;
}

export interface ArmSummary {
  scenario: Scenario;
  demand_scale: number;
  n_seeds: number;
  mean: Record<string, number>;
  vs_baseline: Delta[];
  constraint_violations: string[];
  verdict: Verdict;
}

export interface ExperimentResult {
  site_id: string;
  observations_source: Source;
  test_seeds: number[];
  n_candidates_evaluated: number;
  noise_floor_pct: number;
  arms: ArmSummary[];
  limitations: string[];
}

export interface LaneShape {
  id: string;
  width: number;
  internal: boolean;
  shape: [number, number][];
}

/** [vehicle id, x m, y m, heading deg (0 = north, clockwise), vehicle class] */
export type VehicleFrame = [string, number, number, number, string];

export interface Animation {
  scenario: string;
  seed: number;
  dt_s: number;
  lanes: LaneShape[];
  signal_links: string[];
  signals: string[];
  frames: VehicleFrame[][];
}

export type Loaded<T> = { status: "loading" } | { status: "missing" } | { status: "ready"; data: T };
