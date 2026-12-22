# Lean orchestration

Tools and rules that keep the orchestrating session small. They exist because of one measurement (2026-12-22, `docs/design/creature-studio-orchestrator-cost.md`): across the Hypnopet fur, clip and sprite night of 2026-12-11 to 12-13, the orchestrator took 1,790 turns at a median context of 271k tokens, 473M tokens of context read in all, while the twenty builder runs of that night used 15.3M tokens between them. Every wake-up, log read and image the orchestrator opens is paid for again on every later turn.

## Tools

| Tool | Use |
|---|---|
| `wait_event.sh <run-dir>` | Start it as one background command. It exits, and so wakes the orchestrator, only on `WAITING`, `BLOCKED`, `DONE`, a builder exit, a usage or rate limit in the builder log, or a stall. Its last line is `NEXT --after <n>`; pass that to the next wait. It reads only and keeps no offset file. |
| `run_status.sh <run-dir>` | The state of a run in at most seven lines. Use it instead of `tail` on `progress.txt` or a log. `--tail N` adds the last N progress lines when an event needs them. |
| `session_usage.cjs <session.jsonl or project folder> [--from ISO] [--to ISO]` | What a session spent and on what: turns, context per turn, context read by cause, images opened, tool calls. Works on a builder's transcript too. |
| `judge-prompt.md` | The prompt for a fresh agent that judges one round and writes the verdict into the run folder. |
| `test_wait_event.sh <scratch-dir>` | Self-test of the waiter and the status tool, about 15 seconds. |

Run folders follow the existing protocol (`progress.txt`, `codex.log`, `pid`, `orchestrator-note.md`), so the tools work with `launch.sh` (Codex) and `launch-claude.sh` (Claude) unchanged.

## Rules

1. **One wake-up per decision.** Wait with `wait_event.sh` in the background, not with a streaming monitor. Informational progress lines stay in the file until a decision needs them. Measured 2026-12-22: a background wait ran 35 minutes on a live run and returned by itself, past the 30 minute limit of a monitor, while four informational lines arrived without waking anyone. Longer waits are not yet measured; if the harness ends one early, pass `--max-min` and re-arm on `REARM`.
2. **Look at state, not logs.** `run_status.sh` first. Open a log only when the status shows a fault.
3. **Judge in a fresh context.** Each `WAITING` goes to a fresh agent with `judge-prompt.md`. The orchestrator opens images itself only for the build it is about to accept or show to Nick. Its own `ACCEPT` still ends the round (X34).
4. **Hand off before the context is large.** At each check-in run `session_usage.cjs` on the session. A fresh session in this repo starts at about 85k to 95k before any work (measured 2026-12-22), so that is the floor. When the median context passes 200k, write the handoff (`creature-studio-active-work.md` plus the run folders) and continue in a fresh session. A stage close is always a handoff point.
5. **No builder for a known recipe.** A run that repeats an accepted recipe with one input changed (the same sprite set on a new coat) is a command, not a brief. A builder is for work that needs judgment between steps.
6. **Report the meter.** Each check-in to Nick carries the orchestrator's turns and median context beside the builders' tokens.

## GPU render trial

`trials/` holds the guarded GPU trial of 2026-12-22: `run_gpu_trial.sh <run-folder> prepare|S1|S2|S3|N1|N2|compare`. Each Blender step runs under `gpu_guard.sh`, refuses to run twice, and refuses to start unless the step before it stayed under its limit. `S1` to `S3` step from one quarter-size view to all 26 preflight views; `N1` and `N2` draw one view with the second seed on each device for the noise floor; `compare.py` and `noise_floor.py` measure the frames. Result and limits: `docs/design/creature-studio-orchestrator-cost.md`, GPU trial result.
