import { useEffect, useMemo, useRef } from "react";
import type { Animation, VehicleFrame } from "../types";

interface TwinCanvasProps {
  animation: Animation;
  frame: number;
  /** metres from the centre to the edge of the view */
  halfExtent: number;
}

const VEHICLE_LENGTH_M: Record<string, number> = { car: 4.5, bus: 12, truck: 9, motorcycle: 2.2 };
const VEHICLE_WIDTH_M = 1.9;
const STOPPED_M_S = 0.5;

/** Vehicles that moved less than STOPPED_M_S since the previous frame. */
export function stoppedIds(animation: Animation, frame: number): Set<string> {
  const now = animation.frames[frame] ?? [];
  const before = new Map((animation.frames[frame - 1] ?? []).map((v): [string, VehicleFrame] => [v[0], v]));
  const stopped = new Set<string>();
  for (const vehicle of now) {
    const previous = before.get(vehicle[0]);
    if (previous && Math.hypot(vehicle[1] - previous[1], vehicle[2] - previous[2]) / animation.dt_s < STOPPED_M_S) {
      stopped.add(vehicle[0]);
    }
  }
  return stopped;
}

function armSignal(animation: Animation, frame: number, arm: string): "go" | "caution" | "stop" {
  const state = animation.signals[frame] ?? "";
  let result: "go" | "caution" | "stop" = "stop";
  animation.signal_links.forEach((movement, index) => {
    if (!movement.startsWith(`${arm}_`)) return;
    const lamp = state[index];
    if (lamp === "G" || lamp === "g") result = "go";
    else if (lamp === "y" && result !== "go") result = "caution";
  });
  return result;
}

export function TwinCanvas({ animation, frame, halfExtent }: TwinCanvasProps) {
  const ref = useRef<HTMLCanvasElement>(null);
  // SUMO shifts network coordinates, so the junction is not at (0, 0): centre the view on the lane bounding box
  const [centreX, centreY] = useMemo(() => {
    const xs = animation.lanes.flatMap((lane) => lane.shape.map(([x]) => x));
    const ys = animation.lanes.flatMap((lane) => lane.shape.map(([, y]) => y));
    return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
  }, [animation]);

  useEffect(() => {
    const canvas = ref.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;
    const css = getComputedStyle(canvas);
    const token = (name: string) => css.getPropertyValue(name).trim();
    const size = canvas.clientWidth;
    const ratio = window.devicePixelRatio || 1;
    if (canvas.width !== size * ratio) {
      canvas.width = size * ratio;
      canvas.height = size * ratio;
    }
    const scale = (size * ratio) / (2 * halfExtent);
    const half = (size * ratio) / 2;
    context.setTransform(scale, 0, 0, -scale, half - centreX * scale, half + centreY * scale); // metres, y up
    context.clearRect(centreX - halfExtent, centreY - halfExtent, 2 * halfExtent, 2 * halfExtent);
    context.lineCap = "butt";
    context.lineJoin = "round";

    for (const lane of animation.lanes) {
      context.strokeStyle = token("--road");
      context.lineWidth = lane.width;
      context.beginPath();
      lane.shape.forEach(([x, y], i) => (i === 0 ? context.moveTo(x, y) : context.lineTo(x, y)));
      context.stroke();
    }
    for (const lane of animation.lanes) {
      const match = /^(.+)_in_\d+$/.exec(lane.id);
      const end = lane.shape[lane.shape.length - 1];
      const before = lane.shape[lane.shape.length - 2];
      if (lane.internal || !match?.[1] || !end || !before) continue;
      const length = Math.hypot(end[0] - before[0], end[1] - before[1]) || 1;
      const nx = (-(end[1] - before[1]) / length) * (lane.width / 2);
      const ny = ((end[0] - before[0]) / length) * (lane.width / 2);
      context.strokeStyle = token(`--signal-${armSignal(animation, frame, match[1])}`);
      context.lineWidth = 1.6;
      context.beginPath();
      context.moveTo(end[0] - nx, end[1] - ny);
      context.lineTo(end[0] + nx, end[1] + ny);
      context.stroke();
    }

    const stopped = stoppedIds(animation, frame);
    for (const [id, x, y, heading, vclass] of animation.frames[frame] ?? []) {
      const length = VEHICLE_LENGTH_M[vclass] ?? 4.5;
      const angle = (heading * Math.PI) / 180;
      context.save();
      context.translate(x, y); // SUMO position = front bumper
      context.rotate(Math.atan2(Math.cos(angle), Math.sin(angle)));
      context.fillStyle = token(stopped.has(id) ? "--series-2" : "--series-1");
      context.fillRect(-length, -VEHICLE_WIDTH_M / 2, length, VEHICLE_WIDTH_M);
      context.restore();
    }
  }, [animation, frame, halfExtent, centreX, centreY]);

  return <canvas ref={ref} className="twin-canvas" />;
}
