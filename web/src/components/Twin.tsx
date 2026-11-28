import { useEffect, useMemo, useRef, useState } from "react";
import { formatClock } from "../data";
import type { Animation } from "../types";
import { LineChart } from "./LineChart";
import { stoppedIds, TwinCanvas } from "./TwinCanvas";

interface TwinProps {
  baseline: Animation;
  proposed: Animation;
}

interface PaneProps {
  title: string;
  animation: Animation;
  frame: number;
  halfExtent: number;
}

const SPEEDS = [1, 8, 30];
const EXTENTS_M = [60, 120, 300];
const CHART_STEP = 10; // frames per chart point

function stoppedSeries(animation: Animation): number[] {
  const values: number[] = [];
  for (let frame = 0; frame < animation.frames.length; frame += CHART_STEP) values.push(stoppedIds(animation, frame).size);
  return values;
}

function Pane({ title, animation, frame, halfExtent }: PaneProps) {
  const vehicles = animation.frames[frame]?.length ?? 0;
  return (
    <div className="pane">
      <h3>{title}</h3>
      <TwinCanvas animation={animation} frame={frame} halfExtent={halfExtent} />
      <p className="muted">
        {vehicles} vehicles in the model · <b>{stoppedIds(animation, frame).size}</b> stopped
      </p>
    </div>
  );
}

export function Twin({ baseline, proposed }: TwinProps) {
  const frames = Math.min(baseline.frames.length, proposed.frames.length);
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(8);
  const [halfExtent, setHalfExtent] = useState(120);
  const clock = useRef(0);

  useEffect(() => {
    if (!playing) return;
    let handle = 0;
    let last = performance.now();
    const tick = (now: number) => {
      clock.current = (clock.current + ((now - last) / 1000) * speed) % (frames * baseline.dt_s);
      last = now;
      setFrame(Math.floor(clock.current / baseline.dt_s));
      handle = requestAnimationFrame(tick);
    };
    handle = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(handle);
  }, [playing, speed, frames, baseline.dt_s]);

  const series = useMemo(
    () => [
      { id: "baseline", label: "Observed plan", color: "var(--series-1)", values: stoppedSeries(baseline) },
      { id: "proposed", label: "Proposed plan", color: "var(--series-3)", values: stoppedSeries(proposed) },
    ],
    [baseline, proposed],
  );

  const seek = (value: number) => {
    clock.current = value * baseline.dt_s;
    setFrame(value);
  };

  return (
    <div>
      <div className="controls">
        <button type="button" onClick={() => setPlaying(!playing)}>
          {playing ? "Pause" : "Play"}
        </button>
        <input type="range" min={0} max={frames - 1} value={frame} onChange={(event) => seek(Number(event.target.value))} aria-label="Simulation time" />
        <span className="clock">{formatClock(frame * baseline.dt_s)}</span>
        <span className="segmented" role="group" aria-label="Playback speed">
          {SPEEDS.map((option) => (
            <button type="button" key={option} aria-pressed={speed === option} onClick={() => setSpeed(option)}>
              {option}×
            </button>
          ))}
        </span>
        <span className="segmented" role="group" aria-label="View radius">
          {EXTENTS_M.map((option) => (
            <button type="button" key={option} aria-pressed={halfExtent === option} onClick={() => setHalfExtent(option)}>
              {option} m
            </button>
          ))}
        </span>
      </div>
      <div className="panes">
        <Pane title="Observed signal plan" animation={baseline} frame={frame} halfExtent={halfExtent} />
        <Pane title="Proposed signal plan" animation={proposed} frame={frame} halfExtent={halfExtent} />
      </div>
      <p className="muted swatches">
        <i style={{ background: "var(--series-1)" }} /> moving <i style={{ background: "var(--series-2)" }} /> stopped · same demand and
        random seed ({baseline.seed}) in both panes · simulation, not footage
      </p>
      <h3>Stopped vehicles over the simulated hour</h3>
      <LineChart series={series} stepX={CHART_STEP * baseline.dt_s} yLabel="vehicles stopped" formatX={formatClock} playheadX={frame * baseline.dt_s} width={1100} />
    </div>
  );
}
