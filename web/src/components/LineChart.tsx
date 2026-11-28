import { useRef, useState, type MouseEvent } from "react";

export interface LineSeries {
  id: string;
  label: string;
  /** CSS colour, normally a var(--series-n) token. Assigned by entity, never by rank. */
  color: string;
  /** y per x step; x = index * stepX */
  values: number[];
}

export interface Band {
  x0: number;
  x1: number;
  label: string;
}

interface LineChartProps {
  series: LineSeries[];
  stepX: number;
  yLabel: string;
  formatX: (x: number) => string;
  playheadX?: number;
  band?: Band;
  /** viewBox width: match it to the rendered width so text keeps its size (720 half-width, 1100 full-width) */
  width?: number;
}

const H = 230;
const LABEL_GAP = 14;

function niceMax(value: number): number {
  if (value <= 5) return 5;
  const step = 10 ** Math.floor(Math.log10(value));
  return Math.ceil(value / step) * step;
}

/** Direct-label positions at the line ends, pushed apart so they never overlap. */
function labelPositions(ends: number[], top: number, bottom: number): number[] {
  const order = ends.map((y, index) => ({ y, index })).sort((a, b) => a.y - b.y);
  order.forEach((item, i) => {
    const previous = order[i - 1];
    item.y = Math.max(item.y, previous ? previous.y + LABEL_GAP : top);
  });
  const overflow = Math.max(0, (order[order.length - 1]?.y ?? 0) - bottom);
  const result: number[] = [];
  for (const item of order) result[item.index] = item.y - overflow;
  return result;
}

export function LineChart({ series, stepX, yLabel, formatX, playheadX, band, width = 720 }: LineChartProps) {
  const W = width;
  const direct = series.length <= 4;
  const M = { top: 16, right: direct ? 14 + 7 * Math.max(...series.map((s) => s.label.length)) : 14, bottom: 28, left: 40 };
  const svgRef = useRef<SVGSVGElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const length = Math.max(...series.map((s) => s.values.length), 2);
  const maxX = (length - 1) * stepX;
  const maxY = niceMax(Math.max(...series.flatMap((s) => s.values), 1));
  const px = (x: number) => M.left + (x / maxX) * (W - M.left - M.right);
  const py = (y: number) => H - M.bottom - (y / maxY) * (H - M.top - M.bottom);
  const yTicks = [0, maxY / 2, maxY];
  const xTicks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * maxX);
  const labelY = labelPositions(series.map((s) => py(s.values[s.values.length - 1] ?? 0)), M.top + 4, H - M.bottom);

  const onMove = (event: MouseEvent<SVGSVGElement>) => {
    const box = svgRef.current?.getBoundingClientRect();
    if (!box) return;
    const x = (((event.clientX - box.left) / box.width) * W - M.left) / (W - M.left - M.right);
    setHover(Math.min(length - 1, Math.max(0, Math.round((x * maxX) / stepX))));
  };

  return (
    <figure className="chart">
      {series.length > 1 && (
        <div className="legend">
          {series.map((s) => (
            <span key={s.id}>
              <i style={{ background: s.color }} />
              {s.label}
            </span>
          ))}
        </div>
      )}
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img">
        {band && (
          <g>
            <rect className="band" x={px(band.x0)} y={M.top} width={px(band.x1) - px(band.x0)} height={H - M.top - M.bottom} />
            <text className="axis" x={px(band.x0) + 6} y={M.top + 12}>
              {band.label}
            </text>
          </g>
        )}
        {yTicks.map((tick) => (
          <g key={tick}>
            <line className="grid" x1={M.left} x2={W - M.right} y1={py(tick)} y2={py(tick)} />
            <text className="axis" x={M.left - 6} y={py(tick) + 4} textAnchor="end">
              {tick}
            </text>
          </g>
        ))}
        {xTicks.map((tick) => (
          <text key={tick} className="axis" x={px(tick)} y={H - 8} textAnchor="middle">
            {formatX(tick)}
          </text>
        ))}
        <text className="axis" x={M.left} y={10}>
          {yLabel}
        </text>
        {series.map((s, index) => (
          <g key={s.id}>
            <polyline
              fill="none"
              stroke={s.color}
              strokeWidth={2}
              strokeLinejoin="round"
              points={s.values.map((v, i) => `${px(i * stepX).toFixed(1)},${py(v).toFixed(1)}`).join(" ")}
            />
            {direct && (
              <text className="direct" x={W - M.right + 6} y={(labelY[index] ?? 0) + 4}>
                {s.label}
              </text>
            )}
          </g>
        ))}
        {playheadX !== undefined && <line className="playhead" x1={px(playheadX)} x2={px(playheadX)} y1={M.top} y2={H - M.bottom} />}
        {hover !== null && (
          <g>
            <line className="crosshair" x1={px(hover * stepX)} x2={px(hover * stepX)} y1={M.top} y2={H - M.bottom} />
            {series.map((s) => (
              <circle key={s.id} cx={px(hover * stepX)} cy={py(s.values[hover] ?? 0)} r={4} fill={s.color} className="ring" />
            ))}
          </g>
        )}
      </svg>
      {hover !== null && (
        <div className="tooltip" style={{ left: `${(px(hover * stepX) / W) * 100}%` }}>
          <b>{formatX(hover * stepX)}</b>
          {series.map((s) => (
            <span key={s.id}>
              <i style={{ background: s.color }} />
              {s.label}: {s.values[hover] ?? "–"}
            </span>
          ))}
        </div>
      )}
    </figure>
  );
}
