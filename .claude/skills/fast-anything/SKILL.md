---
name: fast-anything
description: Speed up a slow Python, Node.js/TypeScript, Ruby, Java, Go, PHP, C, C++ or C# app by porting its hottest pure functions to Rust and proving each port gives the same results on real recorded calls. Use when the user wants their code faster, asks about hot paths or profiling, or says "rewrite the slow part in Rust".
---

# fast-anything

Vendored from the MIT-licensed [EL4CTEO/fast-anything](https://github.com/EL4CTEO/fast-anything) (v0.8.8, commit `bca1c15`); see `LICENSE` beside this file. The loop below is upstream's; the prerequisites and safety notes are this kit's.

## Prerequisites

The third-party `fast-anything` CLI and a Rust toolchain must already be on PATH (`fast-anything doctor` checks both). If either is missing, give the user the install command (`npm i -g @el4cteo/fast-anything` or `cargo install fast-anything`) and stop — do not install global tools unasked.

The `fast-anything` CLI measures, records, builds, checks and swaps. You write the Rust.
(The same steps are MCP tools when its server is registered: `fast_scan`, `fast_port`, `fast_verify`, `fast_enable`, `fast_bench`, `fast_report`.)

## Loop

1. **Scan**: `fast-anything scan -- python app.py`, using the command the user runs their app with
   (a representative workload, not the test suite). Pick the top function marked "port it".
   Skip anything under 2% of the run: porting it can't make a visible difference.
2. **Port**: `fast-anything port <id>`. It re-runs the app, records up to 500 real calls, and creates
   `.fast/ports/<id>/` with a stub `src/lib.rs` and a `TASK.md`. Read TASK.md fully.
3. **Write the Rust** in `src/lib.rs` (Ruby, Java, Go, PHP, C, C++, C#: `src/port.rs`; `src/lib.rs` there is generated glue):
   - Same semantics: Unicode code points (`.chars()`; JavaScript compares UTF-16 units), integer ranges, float operation order, error cases.
   - Fast: borrow, no needless allocation, ASCII fast paths, `with_capacity`.
   - Keep the function and module names. Run `cargo check` in the crate.
4. **Verify**: `fast-anything verify <id>` builds in release mode and replays every recorded call.
   On mismatch, read the failing call, fix, verify again. Never edit the recordings.
5. **Enable**: `fast-anything enable <id>`, then `fast-anything bench` and `fast-anything report`.
6. Tell the user the end-to-end speedup, the per-call speedup, and how to undo
   (`fast-anything disable <id>`, or `FAST_ANYTHING_DISABLE=1` for a single run).

## Don't

- Don't edit the original function: the block appended to its module does the swap.
- Don't enable a port that hasn't passed verify.
- If a function shows ✗ (I/O, randomness, globals, lives in the entry script), say why it can't be ported yet.
  Suggest moving pure logic into its own module when that's the blocker.

## Safety

- `scan` and `port` execute the app and record real call arguments under `.fast/`. Run them against a local or test workload, never production data, and keep `.fast/` out of commits.
- `enable` edits source modules. Review the diff, and treat shipping an enabled port as a normal code change that needs the project's review and CI.
