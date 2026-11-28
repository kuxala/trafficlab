import { useState } from "react";
import type { ArmSummary, Delta, ExperimentResult, Site, Verdict } from "../types";

interface InterventionsProps {
  site: Site;
  experiment: ExperimentResult;
}

interface ForestProps {
  arms: ArmSummary[];
  noiseFloorS: number;
}

const VERDICT_ICON: Record<Verdict, string> = {
  reference: "",
  "violates constraints": "✕",
  "no detectable difference": "–",
  "lower simulated delay": "▼",
  "higher simulated delay": "▲",
};
const W = 1100;
const ROW = 34;
const M = { top: 24, right: 20, bottom: 30, left: 250 };

function delayDelta(arm: ArmSummary): Delta | undefined {
  return arm.vs_baseline.find((delta) => delta.metric === "mean_delay_s");
}

/** Change in mean delay vs the observed plan: point = mean of paired seeds, whisker = 95% CI, band = A/A noise. */
function Forest({ arms, noiseFloorS }: ForestProps) {
  const rows = arms.flatMap((arm) => {
    const delta = delayDelta(arm);
    return delta ? [{ arm, delta }] : [];
  });
  const extent = Math.max(noiseFloorS, ...rows.flatMap(({ delta }) => [Math.abs(delta.ci95_low), Math.abs(delta.ci95_high)]), 1) * 1.1;
  const px = (seconds: number) => M.left + ((seconds + extent) / (2 * extent)) * (W - M.left - M.right);
  const height = M.top + rows.length * ROW + M.bottom;
  const ticks = [-extent / 1.1, -extent / 2.2, 0, extent / 2.2, extent / 1.1];
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${height}`} role="img">
        <rect className="band" x={px(-noiseFloorS)} y={M.top} width={px(noiseFloorS) - px(-noiseFloorS)} height={rows.length * ROW} />
        <text className="axis" x={px(0)} y={14} textAnchor="middle">
          grey band = run-to-run noise (±{noiseFloorS.toFixed(1)} s)
        </text>
        <line className="zero" x1={px(0)} x2={px(0)} y1={M.top} y2={M.top + rows.length * ROW} />
        {rows.map(({ arm, delta }, index) => {
          const y = M.top + index * ROW + ROW / 2;
          return (
            <g key={arm.scenario.id}>
              <title>{`${arm.scenario.label}: ${delta.mean.toFixed(1)} s (95% CI ${delta.ci95_low.toFixed(1)} to ${delta.ci95_high.toFixed(1)}), n=${delta.n} seeds`}</title>
              <text className="direct" x={M.left - 12} y={y + 4} textAnchor="end">
                {arm.scenario.label}
              </text>
              <line className="whisker" x1={px(delta.ci95_low)} x2={px(delta.ci95_high)} y1={y} y2={y} />
              <circle className="ring" cx={px(delta.mean)} cy={y} r={5} fill="var(--series-1)" />
            </g>
          );
        })}
        {ticks.map((tick) => (
          <text key={tick} className="axis" x={px(tick)} y={height - 10} textAnchor="middle">
            {tick > 0 ? "+" : ""}
            {tick.toFixed(0)} s
          </text>
        ))}
      </svg>
    </figure>
  );
}

export function Interventions({ site, experiment }: InterventionsProps) {
  const scales = [...new Set(experiment.arms.map((arm) => arm.demand_scale))].sort((a, b) => a - b);
  const [scale, setScale] = useState(scales.includes(1) ? 1 : (scales[0] ?? 1));
  const arms = experiment.arms.filter((arm) => arm.demand_scale === scale);
  const baseline = arms.find((arm) => arm.scenario.kind === "baseline");
  const noiseFloorS = ((baseline?.mean.mean_delay_s ?? 0) * experiment.noise_floor_pct) / 100;

  return (
    <div>
      <div className="controls">
        <span className="muted">Demand</span>
        <span className="segmented" role="group" aria-label="Demand level">
          {scales.map((option) => (
            <button type="button" key={option} aria-pressed={scale === option} onClick={() => setScale(option)}>
              {Math.round(option * 100)}%
            </button>
          ))}
        </span>
        <span className="muted">
          {experiment.test_seeds.length} held-out seeds per plan, paired · {experiment.n_candidates_evaluated} candidate plans searched
        </span>
      </div>
      <h3>Change in mean delay per vehicle vs the observed plan (simulated)</h3>
      <Forest arms={arms} noiseFloorS={noiseFloorS} />
      <table>
        <thead>
          <tr>
            <th>Plan</th>
            <th>Greens (s)</th>
            <th>Mean delay</th>
            <th>Change (95% CI)</th>
            <th>p95 delay</th>
            <th>Max queue</th>
            <th>Worst approach ÷ mean</th>
            <th>Finding</th>
          </tr>
        </thead>
        <tbody>
          {arms.map((arm) => {
            const delta = delayDelta(arm);
            const plan = arm.scenario.signal ?? site.signal;
            return (
              <tr key={arm.scenario.id}>
                <td>{arm.scenario.label}</td>
                <td>{plan.phases.map((phase) => `${phase.name} ${phase.green_s}`).join(" · ")}</td>
                <td>{arm.mean.mean_delay_s?.toFixed(1)} s</td>
                <td>{delta ? `${delta.pct_of_baseline.toFixed(0)}% (${delta.ci95_low.toFixed(1)} to ${delta.ci95_high.toFixed(1)} s)` : "–"}</td>
                <td>{arm.mean.p95_delay_s?.toFixed(0)} s</td>
                <td>{arm.mean.max_queue_veh?.toFixed(0)} veh</td>
                <td>{arm.mean.fairness_max_over_mean?.toFixed(2)}</td>
                <td>
                  {VERDICT_ICON[arm.verdict]} {arm.verdict}
                  {arm.constraint_violations.length > 0 && <div className="muted">{arm.constraint_violations.join("; ")}</div>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
