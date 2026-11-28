# Python pipeline conventions (trafficlab)

Verified in code 2026-11-28.

- Stages communicate only through contract files in a run directory (`runs/<id>/`) (per `docs/ARCHITECTURE.md`). Contracts live in `src/trafficlab/contracts.py`.
- Contracts are pydantic models inheriting `Contract` with `model_config = {"extra": "forbid"}`. Unknown fields fail.
- Every parameter and arm carries an `Evidence` label (`measured`, `estimated`, `assumed`, `synthetic`); default is `assumed`, never silently `measured`.
- Seed sets are disjoint by purpose (`optim/experiment.py`): `SEARCH_SEEDS` 1-5, `TEST_SEEDS` 101-110, `AA_SEEDS` 201-210 (fitting 11-13 per `docs/PROTOCOL.md`). Search on search seeds, report on test seeds, never reuse a set.
- Unfinished and never-inserted vehicles are counted with their delay so far (`SimMetrics.unfinished_veh`, tripinfo written with `write-unfinished`).
- Constraint violations are returned by `violations()` and printed in the report; never auto-repaired.
- `libsumo` is imported inside the function that runs the simulation: one simulation per process (`sim/runner.py`); parallelism is via `ProcessPoolExecutor`.
- Ruff line length 120, target py312. `from __future__ import annotations`. Full type hints, no `Any`.
- Tests: plain pytest in `tests/`. Simulations longer than a few seconds get `@pytest.mark.slow` (marker registered in `pyproject.toml`; `make test` deselects them). No test currently carries the decorator, so apply it to the first long one.
- Do not run tests unless the owner asks.
