---
name: preflight-check
description: Run a proportionate final quality gate before commit, push, PR, or handoff. Use when asked to check readiness, run all tests, verify a change, or prepare delivery.
---

# Preflight Check

1. Inspect staged, unstaged, and untracked files; confirm scope.
2. Derive commands from package scripts and CI rather than guessing.
3. Run formatting/lint, typecheck, affected tests, broad tests, build, and migrations as applicable.
4. Verify UI changes responsively in a real browser when available.
5. Rerun generators and ensure the tree is stable.
6. Scan for credentials, temporary files, debug code, skipped tests, and accidental snapshots.
7. Report each gate with exact command and outcome. Call unrun checks “not run.”

Do not commit, push, or deploy without authority.
