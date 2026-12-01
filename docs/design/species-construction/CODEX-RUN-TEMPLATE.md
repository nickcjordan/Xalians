# Codex run template

How the orchestrator hands work to a headless Codex run. Written 2026-12-01 from the Akinza retro: P8 and P9 ran this way for about a fortieth of the Claude tokens of P7. The four run-handling misses that cost time without losing work are now steps below.

## Before launch

1. **Fetch and check freshness.** `git fetch`; confirm the worktree matches its remote; list the unmerged branches that touch the subject and name in the brief which branch is newest for each area.
2. **Write the brief to a file** under the art store's `codex-runs/` (or the task's own durable folder), never in the session scratchpad: that is wiped between sessions.
3. **Check every path the brief names** with `ls` before launch: scripts, launchers, inputs, approved folders. A wrong launcher path once cost a blocked run.
4. **Use real paths, never the junction.** `--output-last-message` and Artifact publishing reject paths through `untracked/species-construction/<species>`; use `C:\dev\art-data\...`.

## Brief skeleton

- **Role and goal:** builder, critic, surveyor or fact collector. Critics and collectors judge or measure only; they never fix.
- **Read first:** the exact files, with branch names.
- **Decisions already made:** quoted from Nick with dates, or marked as mine (process) so the run does not reopen them.
- **Steps, with gates:** after the first real output (first rendered clip, first family, first table), write `GATE <name> <path> <numbers>`. Then poll the progress file every 60 seconds for `ORCHESTRATOR continue | fix <text> | stop`, with a 2-hour timeout that ends in `BLOCKED no orchestrator answer`.
- **Build counter:** each build of one item appends `BUILD <item> <n> <result>`. A third failed build writes `BLOCKED cause audit <item>` and stops (ACTIVE-RULES 7).
- **Where files go (strict):** outputs under one named folder; logs and proofs under `codex-runs/<run>/`; list the approved folders it must not touch. Superseded outputs are deleted at stage close, not archived on the same drive.
- **Progress file:** named milestone lines, `DONE`, or `BLOCKED <reason>`, written instead of improvising.
- **Rules:** GPU only through the slot launcher; never kill a process it did not start; wait loops of 30 seconds or more; commit tracked code with explicit paths and no AI trailers; American English, no em dashes; at most five rules from ACTIVE-RULES.md, chosen for the part.
- **Final message:** what it did per step, paths, proofs, commit, measured rates, and anything that looked wrong.

## Launch and watch

- Launch detached from Git Bash: `node "$APPDATA/npm/node_modules/@openai/codex/bin/codex.js" exec --sandbox danger-full-access --skip-git-repo-check -C <worktree> --output-last-message <real report path> "Read <brief path> and do exactly what it says." < /dev/null > <log> 2>&1 &`, and save the PID.
- Arm one Monitor on the progress file, the log's `ERROR` lines and the PID's exit. Re-arm it on expiry.
- Look at the first gate's output myself before answering `continue`.
- Never edit a file the run has frozen as an input while it runs; put orchestrator notes in a separate file.

## Changing a running brief

Append an Addendum section to the brief and stop the run (my own PID only). Then resume: `codex exec resume <session id> -c 'sandbox_mode="danger-full-access"' --skip-git-repo-check --output-last-message <real path> "Reread <brief>, especially the Addendum, and continue."` Within a minute, confirm that the log is growing and the PID is alive. One resume died silently with an empty report; if that happens, relaunch fresh and tell the run to reuse its saved partial work.

## After it finishes

Read the report and the key outputs myself. For anything that reaches Nick, run a separate Codex critic with no access to the builder's report (REVIEW-GATE 3 and 7). Record the run's `tokens used` and wall time in the plan log.
