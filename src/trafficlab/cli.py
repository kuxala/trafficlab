"""trafficlab <stage> --run runs/<id>

Stages read and write contract files in the run directory, so each one can be run, re-run and developed alone:
  synth     ->  site.json, observations.json            (SYNTHETIC fixture)
  vision    ->  tracks.parquet, observations.json       (needs --video and a site.json with camera zones)
  model     ->  model.json
  optimize  ->  experiment.json
  animate   ->  animation.<scenario>.json               (vehicle positions per second for the viewer)
  report    ->  report.html
  demo      =   synth + model + optimize + animate + report
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from trafficlab import contracts, io


def stage_model(run: Path) -> None:
    from trafficlab.model import calibrate
    site, obs = io.load(run, io.SITE, contracts.Site), io.load(run, io.OBSERVATIONS, contracts.Observations)
    io.save(run, io.MODEL, calibrate.build_model(site, obs, run / "work" / "model"))


def stage_optimize(run: Path, trials: int, workers: int) -> None:
    from trafficlab.optim import experiment
    site, model = io.load(run, io.SITE, contracts.Site), io.load(run, io.MODEL, contracts.CalibratedModel)
    io.save(run, io.EXPERIMENT, experiment.run_experiment(site, model, run / "work" / "optim", trials, workers))


def stage_animate(run: Path) -> None:
    from trafficlab.sim import runner
    site, model = io.load(run, io.SITE, contracts.Site), io.load(run, io.MODEL, contracts.CalibratedModel)
    exp = io.load(run, io.EXPERIMENT, contracts.ExperimentResult)
    seed = exp.test_seeds[0]
    for scenario_id in ("baseline", "searched"):
        scenario = next(a.scenario for a in exp.arms if a.scenario.id == scenario_id)
        runner.run(site, model, scenario, seed, run / "work" / "animate" / scenario_id, 1.0, run / f"animation.{scenario_id}.json")


def stage_schemas(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for model in (contracts.Site, contracts.Observations, contracts.CalibratedModel, contracts.ExperimentResult):
        (out / f"{model.__name__}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["synth", "vision", "model", "optimize", "animate", "report", "demo", "schemas"])
    parser.add_argument("--run", type=Path, default=Path("runs/demo"))
    parser.add_argument("--video", type=Path)
    parser.add_argument("--trials", type=int, default=40)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()

    if args.stage == "schemas":
        return stage_schemas(Path("docs/schemas"))
    if args.stage in ("synth", "demo"):
        from trafficlab.vision import synth
        synth.make(args.run)
    if args.stage == "vision":
        from trafficlab.vision import detect, extract
        if args.video is None:
            parser.error("vision needs --video")
        site = io.load(args.run, io.SITE, contracts.Site)
        detect.track_video(args.video, site, args.run / io.TRACKS)
        io.save(args.run, io.OBSERVATIONS, extract.observations(site, args.run / io.TRACKS, args.video))
    if args.stage in ("model", "demo"):
        stage_model(args.run)
    if args.stage in ("optimize", "demo"):
        stage_optimize(args.run, args.trials, args.workers)
    if args.stage in ("animate", "demo"):
        stage_animate(args.run)
    if args.stage in ("report", "demo"):
        from trafficlab.report import build
        print(build.build(args.run))


if __name__ == "__main__":
    main()
