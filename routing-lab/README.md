# Tbilisi Routing Lab

Run locally (no build or API key):

```sh
cd routing-lab
python3 serve-local.py
```

Open http://localhost:8765. Internet is needed for MapLibre, CARTO tiles and optional fonts. The 6 MB network and simulation run locally; no traffic services are queried.

## Model

23,333 directed passenger-car road segments in the largest strongly connected component, exported from the SUMO network `tbilisi.net.xml` (built in `ai-traning-lab/tbilisi-traffic/data/net/`). Connections retain SUMO's imported turn restrictions and one-way roads. Synthetic seeded central-city trips have identical schedules and destinations in each arm. Total vehicle count is finite demand, not a target number simultaneously active. Intensity compresses departure times. Control changes reset paired runs, except playback speed.

Web Worker routing uses A* with an admissible straight-line time heuristic; current travel times depend on occupancy and estimated physical storage (length × lanes / 7.5 m). Coordination adds short-horizon reservations, positive occupancy trend extrapolation and a residential penalty. Replanning every 90 simulated seconds uses the same schedule and budget in both arms. Route computations have a per-step budget; uninserted demand retains scheduled departure time, so insertion delays count toward journey duration. Blocked edges stop vehicles already on them until reopened. The model has no calibrated signals, car following, lane changing or intersection discharge. It is an exploratory mesoscopic visualization, not SUMO output or evidence of real-world benefits.

Completed journey averages are arm-specific. Percentage improvement uses only IDs completed in both arms, avoiding a comparison of different completed-trip cohorts. Waiting is mean time below 1 m/s over all departed vehicles. Unfinished trips are displayed as on-road vehicles; pending trips can be inferred from total minus active minus completed. No uplift is preset.

## Checks

`node scripts/check-simulation.cjs` checks identical arms at zero adoption, trip completion, finite measured comparison, block/reopen, reset and conservation with 10,000 requested vehicles.

Regenerate network with `python scripts/export_network.py <path/to/tbilisi.net.xml>` (requires pyproj and scipy). Source data © OpenStreetMap contributors, ODbL. Basemap © CARTO.

## Presentation GIF

Click **Export GIF · 10s** after maps load. It records both maps at 960 × 600 with a target of 8 frames/sec, live counters, simulation clock, synthetic demand label and attribution. Encoding runs in a separate worker and captures only one frame at a time to bound memory. The clip loops; **Download GIF** remains available after recording. Recording resumes playback temporarily if paused and restores the previous playback state. No uploads or external encoding services. gifenc 1.0.3 is vendored with its MIT license.

This records the current browser simulation, not the separate 900,000-trip SUMO job. `node scripts/check-gif.mjs` exercises the actual encoder worker with generated test frames; it does not verify browser canvas capture.
