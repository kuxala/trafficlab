"""Run-directory helpers. One run = one directory = one set of contract files."""
from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

SITE, OBSERVATIONS, MODEL, EXPERIMENT = "site.json", "observations.json", "model.json", "experiment.json"
TRACKS, ANIMATION, REPORT = "tracks.parquet", "animation.json", "report.html"


def load[T: BaseModel](run_dir: Path, name: str, model: type[T]) -> T:
    return model.model_validate_json((Path(run_dir) / name).read_text())


def save(run_dir: Path, name: str, obj: BaseModel) -> Path:
    path = Path(run_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj.model_dump_json(indent=1))
    return path
