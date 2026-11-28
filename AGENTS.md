# Project agent instructions

Read `.ai/AGENTS.md` first. Then read only the pattern and profile files relevant to the requested change. Repository code and current tests override stale plans or generic guidance.

## Read next
`.ai/PROJECT.md`, `docs/ARCHITECTURE.md`, `docs/PROTOCOL.md`, and your workstream plan: `docs/plans/ws1-vision-integration.md`, `ws2-modelling-calibration.md`, or `ws3-optimization-validation.md`.

## Commands
`make setup` | `make demo` (synthetic end-to-end, ~75 s) | `make lint` | `make test` (do not run tests unless the developer asks).

## Hard rules
- `src/trafficlab/contracts.py` is the only shared interface; changing it needs all three owners.
- Never present a simulated or synthetic number as a real-world measurement.
- Raw video and model weights never enter git.
- Do not commit or push unless asked.
- `main` must always pass `make demo`.
