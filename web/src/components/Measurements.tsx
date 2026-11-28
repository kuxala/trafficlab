import { formatClock } from "../data";
import type { Observations, Site } from "../types";
import { LineChart } from "./LineChart";

interface MeasurementsProps {
  site: Site;
  observations: Observations;
}

interface MovementTotal {
  movement: string;
  total: number;
  byClass: Record<string, number>;
}

const QUEUE_BUCKET_S = 30;

function movementTotals(observations: Observations): MovementTotal[] {
  const totals = new Map<string, MovementTotal>();
  for (const row of observations.counts) {
    const entry = totals.get(row.movement) ?? { movement: row.movement, total: 0, byClass: {} };
    for (const [vclass, n] of Object.entries(row.counts)) {
      entry.total += n;
      entry.byClass[vclass] = (entry.byClass[vclass] ?? 0) + n;
    }
    totals.set(row.movement, entry);
  }
  return [...totals.values()].sort((a, b) => b.total - a.total);
}

/** Max queue per arm in QUEUE_BUCKET_S buckets: the peak matters, the mean hides it. */
function queueSeries(observations: Observations, arm: string): number[] {
  const buckets: number[] = [];
  for (const sample of observations.queues) {
    if (sample.arm !== arm) continue;
    const index = Math.floor(sample.t_s / QUEUE_BUCKET_S);
    buckets[index] = Math.max(buckets[index] ?? 0, sample.queue_veh);
  }
  return Array.from(buckets, (value) => value ?? 0);
}

export function Measurements({ site, observations }: MeasurementsProps) {
  const totals = movementTotals(observations);
  const largest = Math.max(...totals.map((t) => t.total), 1);
  const minutes = Math.round(observations.provenance.duration_s / 60);
  // colour follows the arm (fixed slot per arm in site order), never the rank of its queue
  const arms = site.arms.map((arm, index) => ({ arm, color: `var(--series-${(index % 4) + 1})` }));
  const series = arms
    .map(({ arm, color }) => ({ id: arm.id, label: arm.id, color, values: queueSeries(observations, arm.id) }))
    .filter((s) => s.values.length > 0);

  return (
    <div className="two-col">
      <div>
        <h3>Vehicles per movement, {minutes} min</h3>
        <div className="bars" role="table" aria-label="Vehicles per movement">
          {totals.map((row) => (
            <div className="bar-row" role="row" key={row.movement} title={Object.entries(row.byClass).map(([c, n]) => `${c}: ${n}`).join(", ")}>
              <span className="bar-label" role="cell">
                {row.movement.replace("_", " → ")}
              </span>
              <span className="bar-track" role="cell">
                <span className="bar" style={{ width: `${(row.total / largest) * 100}%` }} />
              </span>
              <span className="bar-value" role="cell">
                {row.total}
              </span>
            </div>
          ))}
        </div>
      </div>
      <div>
        <h3>Queue per approach (max per {QUEUE_BUCKET_S} s)</h3>
        {series.length > 0 ? (
          <LineChart
            series={series}
            stepX={QUEUE_BUCKET_S}
            yLabel="vehicles stopped"
            formatX={formatClock}
            band={{ x0: observations.validation.t0_s, x1: observations.validation.t1_s, label: "held out for validation" }}
          />
        ) : (
          <p className="muted">No queue samples in this run.</p>
        )}
      </div>
    </div>
  );
}
