# Project instructions

The canonical agent guidance is `.ai/AGENTS.md`. Read it first, then load only the relevant `.ai/patterns/` and active `.ai/profiles/` files. Do not maintain a divergent copy here.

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

Project skills live in `.claude/skills/` (hackathon-strategist, experiment-engineer, technical-researcher, performance-engineer, debug, dev-deck, ...).
