# WS1 — Computer vision, data extraction, integration, viewer

Owner: full-stack / AI developer. Also the demo-path owner: `make demo` stays green on `main`.
Writes `tracks.parquet`, `observations.json`, the web viewer. Reads `experiment.json`, `animation.*.json`.

## 0. Record today (before anything else, daylight ends about 17:30)
- Signalised intersection, exits not blocked by a downstream queue, an elevated spot (balcony, 4th floor or higher, footbridge).
- Phone on a fixed mount, landscape, 1080p 30 fps, on a charger, do not touch it. 60-90 minutes continuous.
- In frame: all stop lines, 30+ m of every approach, the place where each arm leaves the junction. A signal head if possible.
- While it records, write down: lanes per approach and what each lane allows, crosswalk widths (pace them), and
  5 full signal cycles with a stopwatch (green / yellow / red per phase). This is the measured baseline plan.
- Afterwards: someone counts two 5-minute intervals by hand, per movement (PROTOCOL C1).
- Send a 2-minute piece first so the tracker can be tried while the rest uploads.

## 1. Must (in order)
| # | Task | Done when |
|---|---|---|
| 1 | `data/sites/<id>/site.json`: arms, lanes, movements, measured signal plan, entry + exit polygon per arm (draw on a frame at polygonzone.roboflow.com) | `Site` validates; polygons overlay correctly on a frame |
| 2 | `trafficlab vision --run runs/<id> --video …` on the 2-min piece | `observations.json` exists; unmatched-track share printed |
| 3 | C1 check: CV counts vs the manual counts | table per movement; pass or the fallback in ARCHITECTURE is taken |
| 4 | Full footage → `observations.json`, hand over to WS2 | file in `results/<id>/`, WS2 confirms it loads |
| 5 | Annotated video: boxes, track ids, zone polygons, running counts (`supervision` annotators), downscaled, persons blurred | mp4 plays in the viewer |
| 6 | Web viewer (`web/`, Vite + React + TS, static): footage panel, measurement charts, twin canvas animating `animation.baseline.json` and `animation.searched.json` side by side, comparison table from `experiment.json`, synthetic banner from `provenance.source` | opens from `results/<id>/` with no backend |

Task 6 is scaffolded (`make viewer`): all four panels render from `runs/demo/`. Remaining: the footage panel needs
`annotated.mp4` in the run directory (task 5), and the manual-count comparison (task 3) has no panel yet.

## 2. Should
- Homography (4+ ground points → metres) so queues are in metres and speeds exist.
- Signal phase log into `Observations.phases` (colour of a `signal_head` zone, else discharge inference).
- Discharge headways into `Observations.headways`: WS2 turns them into measured saturation flow.

## 3. Cut
Lane-level assignment, plate/face detector, live inference on stage, multi-camera, any backend.

## Known state of the scaffold
`vision/detect.py` and `vision/extract.py` ran only on a 4-second plumbing clip (a photo of a bus sliding across
a grey frame). Nothing is verified on traffic footage yet. Tune first: `imgsz`, `stride`, `yolo11m.pt` if small
vehicles are missed (17 fps), ByteTrack `track_buffer` if ids break during occlusion.
