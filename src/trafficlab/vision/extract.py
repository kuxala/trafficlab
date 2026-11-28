"""tracks.parquet + camera zones -> Observations (WS1).

A vehicle's movement = (first entry zone it is seen in) -> (last exit zone it is seen in). Zones are hand-drawn
polygons in site.json (draw them on a frame at https://polygonzone.roboflow.com). Tracks that do not produce a
valid movement are counted and reported, never silently dropped: that share is the pipeline's error bar.

Implemented: movement counts, queue samples, per-vehicle approach delay.
TODO(WS1): signal phase log (signal_head zone colour or discharge inference), discharge headways, lane assignment.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from trafficlab.contracts import DelaySample, MovementCount, Observations, Provenance, QueueSample, Site, Window

QUEUE_SAMPLE_S = 5.0
STOPPED_M_S = 1.0
STOPPED_PX_S_PER_WIDTH = 0.005  # fallback without homography: 0.5% of the image width per second


def inside(x: np.ndarray, y: np.ndarray, polygon: list[tuple[float, float]]) -> np.ndarray:
    """Vectorised ray casting."""
    px, py = np.array(polygon).T
    hit = np.zeros(len(x), bool)
    j = len(px) - 1
    for i in range(len(px)):
        crosses = ((py[i] > y) != (py[j] > y)) & (x < (px[j] - px[i]) * (y - py[i]) / (py[j] - py[i] + 1e-12) + px[i])
        hit ^= crosses
        j = i
    return hit


def label_zones(site: Site, df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["track_id", "t_s"]).copy()
    df["entry"], df["exit"] = None, None
    for zone in site.camera.zones:
        if zone.kind in ("entry", "exit"):
            df.loc[inside(df.x_px.to_numpy(), df.y_px.to_numpy(), zone.polygon_px), zone.kind] = zone.arm
    world = df.x_m.notna().all()
    xs, ys = (df.x_m, df.y_m) if world else (df.x_px, df.y_px)
    dt = df.groupby("track_id").t_s.diff()
    speed = np.hypot(xs.groupby(df.track_id).diff(), ys.groupby(df.track_id).diff()) / dt
    limit = STOPPED_M_S if world else STOPPED_PX_S_PER_WIDTH * site.camera.width_px
    df["dt"] = dt.fillna(0)
    df["stopped"] = (speed < limit).fillna(False)
    return df


def observations(site: Site, tracks_path: Path, video: Path, interval_s: float = 300) -> Observations:
    if site.camera is None or not site.camera.zones:
        raise ValueError("site.json has no camera zones")
    df = label_zones(site, pd.read_parquet(tracks_path))
    duration = float(df.t_s.max())
    valid = {m.id for m in site.movements}
    counts: dict[tuple[str, float], dict[str, int]] = {}
    delays, unmatched, n_tracks = [], 0, 0
    for _, track in df.groupby("track_id"):
        n_tracks += 1
        entered, exited = track[track.entry.notna()], track[track.exit.notna()]
        if entered.empty or exited.empty or exited.t_s.iloc[-1] <= entered.t_s.iloc[0]:
            unmatched += 1
            continue
        movement = f"{entered.entry.iloc[0]}_{exited.exit.iloc[-1]}"
        if movement not in valid:
            unmatched += 1
            continue
        approach = entered[entered.entry == entered.entry.iloc[0]]
        t_enter = float(approach.t_s.iloc[0])
        vclass = track.cls.mode().iloc[0]
        bucket = counts.setdefault((movement, t_enter // interval_s * interval_s), {})
        bucket[vclass] = bucket.get(vclass, 0) + 1
        delays.append(DelaySample(movement=movement, t_enter_s=t_enter, t_exit_s=float(approach.t_s.iloc[-1]),
                                  stopped_s=float(approach.dt[approach.stopped].sum())))
    queues = []
    queued = df[df.stopped & df.entry.notna()]
    grid = (queued.t_s // QUEUE_SAMPLE_S * QUEUE_SAMPLE_S)
    per_sample = queued.groupby([queued.entry, grid]).track_id.nunique()
    for arm in {z.arm for z in site.camera.zones if z.kind == "entry"}:
        for t in np.arange(0, duration, QUEUE_SAMPLE_S):
            queues.append(QueueSample(arm=arm, t_s=float(t), queue_veh=int(per_sample.get((arm, t), 0))))
    split = round(duration * 2 / 3 / interval_s) * interval_s or duration * 2 / 3
    return Observations(
        site_id=site.id, interval_s=interval_s, queues=queues, delays=delays,
        counts=[MovementCount(movement=m, t0_s=t0, t1_s=t0 + interval_s, counts=c) for (m, t0), c in sorted(counts.items())],
        provenance=Provenance(
            source="measured", video=video.name, video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(), duration_s=duration,
            generator="trafficlab.vision (YOLO + ByteTrack)",
            note=f"{n_tracks} tracks, {unmatched} ({unmatched / max(n_tracks, 1):.0%}) without a valid entry->exit movement. "
                 "CV counts are unverified until compared with a manual count.",
        ),
        calibration=Window(t0_s=0, t1_s=split), validation=Window(t0_s=split, t1_s=duration),
    )
