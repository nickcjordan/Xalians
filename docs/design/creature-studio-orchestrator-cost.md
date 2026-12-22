# Creature Studio: where iteration time and tokens go (audit, 2026-12-22)

Status: audit and first tools, 2026-12-22, on branch `studio-orchestrator-lean`. Written by a separate session from the Hypnopet orchestrator, at Nick's request: "focus on any aspects of the pipeline that you feel could be enhanced for getting the quality of animations I want with shorter iterations, less tokens spent". The Hypnopet session owns `creature-studio-work` and the live run; nothing here changes that run. The proposed experiment entries at the end are for that session to add to `creature-studio-experiments.md`.

## Context

The pipeline from an approved rig to a finished sprite set (clips, coat, render, pack, review page) ran end to end for the first time on Hypnopet from 2026-12-11 17:19 to release 8 on 2026-12-12, and again today for coat v7 (run E). That gives one measured pass. This audit asks where its wall-clock time and its tokens went, and which changes would cut them without lowering what Nick sees.

## Assumptions & Decisions

| # | Assumption / Decision | Confidence | Supporting Evidence |
|---|---|---|---|
| 1 | The window 2026-12-11 20:00 to 2026-12-13 06:00 UTC of session `7fa482e3` is the orchestrator's share of the Hypnopet fur, clip and sprite work; other work in that session in the window is small | 85%: the session is the studio's, and the log entries X37 to X72 fall inside the window | `creature-studio-experiments.md` X37 to X72 |
| 2 | Builder tokens are the "tokens used" totals the Codex CLI prints at the end of each run log, summed over the twenty runs dated Dec 11 and 12 | 80%: resumed sessions print one total each and are summed; a run killed before its total printed is missing | run folders under `C:\dev\art-data\studio\blockout\hypnopet\codex-runs\` |
| 3 | Cache reads are counted at a tenth of an input token and output at five times when a price-weighted comparison is made | 75%: list-price ratios; a subscription's limits may weigh them differently | none checked today |
| 4 | Changing how the orchestrator waits, reads and judges is a process decision, so it is made here and reported, not put to Nick | 90% | memory "Nick decides product, I decide process" |
| 5 | Showing Nick the preflight board before a full render is worth his two minutes | 70%: one case so far (the cheek note after release 8) | X72; run `sprites3` brief |

## The numbers

| Measure | Value | Source |
|---|---|---|
| Orchestrator turns in the window | 1,790 | `session_usage.cjs` |
| Orchestrator context per turn | median 271k tokens (p10 171k, p90 346k, max 371k) | same |
| Orchestrator context read in all | 473M (465M cache reads, 7.8M cache writes), plus 1.93M output | same |
| Turns caused by a tool result | 1,409 turns, 370M | same |
| Turns caused by a background event | 253 turns, 72M | same |
| Images the orchestrator opened | 508 | same |
| Orchestrator tool calls | Bash 1,060 (about 590 of them reading a progress file or log and about 240 running a script, by a pattern match on the command), Read 502, Monitor 97, browser calls for the review page about 130, page publishes 16 | transcript tally |
| Compactions | 21 | same |
| Builder tokens, twenty runs | 15.3M (sprites1 3.06M, look1 2.32M, sprites2 2.27M, look5 1.31M, clips1 0.98M, the rest under 0.8M each) | run logs |
| Price-weighted, orchestrator against all builders | about 4 to 1 | assumption 3 |
| Progress lines a watcher forwards | 81 `WAITING`, 70 `DONE` against 384 `PREVIEW`, 129 `FOUND`, 22 `COST` over 76 runs | `progress.txt` files |
| Full renders of the set | five in eleven days (runs A, B, C with in-betweens, D, E), about 11 hours of render before run E and about 3.3 more for it | X39, X41, X51, X63, X71; run E at 12.4 s a view over 968 masters |
| Render device | CPU only, 22 threads; the RTX 5070 Laptop GPU (8 GB) is idle | `art/studio/sprites/README.md` line 5; `nvidia-smi` |
| Opus 5.6 builder, resuming run E today | 22 turns at about 112k each, 2.5M context read, to restart a render queue | `session_usage.cjs` on the `xalians-studio-sprites3` project |
| Starting context of a fresh session in this repo | about 95k tokens interactive (this audit's session), about 84k headless (the run E builder), before any work | first turn of each transcript |

## Findings

**1. The orchestrator is the token cost, not the builders.** The choice of builder model moves a 15M line. The orchestrator's session shape moves a 473M line. It sat at a quarter of a million tokens of context and took a turn for every progress read, every notification and every image. The Akinza retro found the same root cause for builders living in the orchestrator's session (its cost 5); moving builders out fixed that and left the orchestrator itself as the large context.

**2. A known recipe still goes through a builder.** Run E's brief says "Nothing else changes: same rig, same 15 clips, same two facings, same scales, frame rates, mouth rule and export finish as release 8". It was still given to a builder with fifteen minutes of reading, and each interruption of the render needs a new builder session to resume a queue that is deterministic. The two sprite runs were among the three most expensive builder runs of the night.

**3. The set was rendered five times because the coat kept changing after frames existed.** Each coat change that touches the face re-renders everything, about 3.3 hours. The gates added on the night (X49, X59, X60) stop the orchestrator's own misses. They do not cover a note from Nick, which so far has arrived after a release (the cheeks, after release 8).

**4. The render uses no GPU.** It was never measured for this scene. Peak process memory is about 5.2 GB, and the GPU has 8 GB with a 6.5 GB working ceiling from the September crashes, so it may not fit; that is what a trial is for. The trial ran on 2026-12-22: it fits, see GPU trial result below.

**5. Motion was not signed off before fur.** X37 ran clips, coat and sprites in parallel for a same-day set. Clips went from v1 to v5 with renders in between. The clay preview path exists (`animate/review.py`, seconds per clip) and costs nothing next to a fur render at 12 seconds a view.

**6. Clips are one creature's code.** `animate/hypnopet_clips.py` is 834 lines for fifteen clips. A timing or pose change is a code edit, and nothing carries to a second quadruped.

**7. The review page is built by hand each release.** Its fill scripts live outside the repo with one flag per statement, and publishing and checking it took the orchestrator about 150 tool calls.

**8. Every session starts large.** A fresh session here reads about 85k to 95k tokens before it does anything, and pays that on every turn. A fresh judge or builder is therefore cheaper than the orchestrator at 271k, by about three to one, not ten to one. What makes up the starting context has not been measured.

## Enhancements, ranked by what the numbers say

| # | Change | Cuts | State |
|---|---|---|---|
| 1 | One wake-up per decision: `wait_event.sh` as a single background wait in place of a streaming monitor, `run_status.sh` in place of log tails | Turns | Built and tested (`art/studio/orchestrate/`) |
| 2 | Judge each round in a fresh agent (`judge-prompt.md`); the orchestrator opens images only for the build it accepts | Context per turn; the 508 images | Template written; first use is the next `WAITING` |
| 3 | Hand off to a fresh session at every stage close and whenever the meter's median passes 200k | Context per turn | Meter built (`session_usage.cjs`); rule in the README |
| 4 | Nick sees the preflight board (26 views, about 6 minutes of render) before any full render of the set | Full renders | Proposed; needs nothing built |
| 5 | A clip enters the fur queue only after its clay preview at game size passed a fresh judge's "what is happening to this creature?" and Nick has seen it move | Fur renders of motion that changes | Proposed; tools exist |
| 6 | GPU trial on the 13 preflight poses: seconds per view, peak GPU memory against the 6.5 GB ceiling, difference from the CPU frame at 2x after the Stable denoise. One device per product, never mixed | Render hours | Done 2026-12-22, see GPU trial result below. The comparison after the Stable denoise was not run |
| 7 | `produce`: one resumable command for a known sprite recipe (preflight, queue, Stable check, pack, figures), stopping at gates with a file, no builder | Builder tokens; resume sessions | Proposed; a builder-sized job on the sprite code, after run E |
| 8 | Review page generated from the product card and the flaw list | Orchestrator turns | Proposed |
| 9 | Clips as data over a body-plan rig, promoted at the Hypnopet retro (X09) | Cost of creature two's clips | Deferred to the retro |
| 10 | Measure what makes up the 85k to 95k every session starts with (standing instructions, memory index, tool and skill lists) and give builders and judges a slimmer start | Every turn of every session, builders and judges included | Proposed; not measured yet |

What success looks like for 1 to 3 together: the next comparable night shows a median context under 150k and under a quarter of the turns, with no more defects reaching Nick than before. The meter gives both numbers; Nick's requests per check give the third.

## GPU trial result (2026-12-22)

Nick approved the trial. It ran after run E wrote `PRODUCT-READY`, on a copy of run E's scene with run E's own drawing code (`render.py` imported read only), 9 samples, seed 654, 4x masters. Only the device changed: OptiX on the RTX 5070 Laptop GPU. Every Blender step ran under `gpu_guard.sh`. Scripts are in `art/studio/orchestrate/trials/`; the run folder is `C:\dev\art-data\studio-lean\runs\gpu1`.

| Measure | CPU (run E) | GPU (trial) | Source |
|---|---|---|---|
| Seconds per view, mean of the 26 preflight views | 12.48 | 2.36 (range 1.98 to 2.70) | `views-all.json`, `S3/frames/times.jsonl` |
| Path tracing inside that | about 10.9 to 11.3 | 0.82 | Cycles log; CPU figure from `N2` and the builder's parse of run E's log |
| The rest of each view (pose update, scene sync, emission passes, PNG write) | about 1.2 | about 1.5 | seconds minus path tracing |
| Peak GPU memory, whole machine | 452 MiB idle | 2,067 MiB of 8,151 (limit 6,000) | `S3/gpu-memory.log`, 106 readings |
| Peak process memory | 4,627 MiB | 4,641 MiB | `times.jsonl` |
| 26 views, wall clock including scene open | about 5.4 min | 65 s | step timing |

Scaled to a 968-view set, 2.36 s a view is about 38 minutes against about 3.3 hours. That is arithmetic on 26 views, not a measured full run: memory drift and heat over 968 views are untested. Path tracing is now a third of each view, so a faster device would gain little more; what is left is per-view overhead.

**Are the pictures the same?** They are the same within noise, with one small device offset. One view (idle F1, side) was drawn four ways: both devices, run E's first and second seed (`N1`, `N2`). Mean absolute difference over covered pixels, premultiplied 8-bit levels, R / G / B:

| Pair | Master pixels | Delivered size (4x box) | Signed mean, RGB |
|---|---|---|---|
| CPU seed 1 against CPU seed 2 (noise floor) | 16.0 / 21.6 / 18.0 | 4.0 / 4.7 / 3.9 | about -0.07 |
| GPU seed 1 against GPU seed 2 (noise floor) | 16.3 / 21.8 / 18.1 | 4.1 / 4.8 / 3.9 | about -0.07 |
| CPU against GPU, same seed (both seeds agree) | 8.8 / 11.6 / 9.6 | 2.9 / 3.3 / 2.7 | about -0.62 |

A CPU and a GPU frame with the same seed differ by about half as much as two frames from the same device with different seeds. The GPU frame is darker by about 0.6 of one 8-bit level on this view, and by 0.4 averaged over the 26 views, with alpha lower by 0.2. That offset is far below what an eye sees and repeats on both seeds, so it is a device difference and not noise. The eye mask count matched exactly on 22 of 26 views and within 3 pixels on the other four; lid state matched on all 26. All 26 delivered-size pairs were looked at side by side and none shows a visible difference.

What this does not cover: the Stable denoise and export finish were not run on GPU frames, so any gate with an exact threshold (halo, glow, sparkle clamp) is unchecked. A full 968-view GPU run has not been done. Because of the 0.4 level offset, the rule in row 6 stands: one device per product, never mixed.

Adoption: the Hypnopet session asked for the device option on a branch, and it is on `studio-gpu-device` (off `creature-studio-work`), not merged. `job.py start --device OPTIX` declares a run folder for the GPU before its first frame; the default stays CPU and CPU cache signatures are unchanged. The declaration is part of `cache/settings.json`, so a cache never mixes devices. GPU jobs run under `art/studio/sprites/gpu_watch.py`, a Python version of the guard with the same 6,000 MiB limit. A 26-view proof job on a copy of run E's inputs ran through the real launcher at 2.46 s a view, peak 2,067 MiB, and the cache then refused a CPU job. Two GPU runs with the same seed are not bit-identical: up to 0.002% of covered pixels differ by one level. Whether a product uses the GPU is Nick's decision, because the 0.4 level offset is a look change. Nick approved it on 2026-12-22 for the next sprite set ("yeah as long as it doesnt strain resources"). The guard therefore also logs temperature, load and power every half minute and stops a render that sits at the driver's thermal limit for about two minutes. What is measured about strain so far: graphics memory peaks at a quarter of the card and process memory equals the CPU render's. Heat and load over a full 40-minute set are unmeasured; the first full set reports them.

### First full GPU set (2026-12-22, 15:38 to 16:15)

Nick asked whether it had been done, so the full set was rendered the same afternoon: run E's inputs, stages A and B, 9 samples, `--device OPTIX`, through `job.py` on branch `studio-gpu-device`, in `C:\dev\art-data\studio-lean\runs\gpu2\run-e-gpu`. Masters only; Stable, export and pack were not run.

| Measure | Value | Source |
|---|---|---|
| Render time, 968 views | 38 min (942 views in 36.9 min, plus 26 from the proof job) against 209 min for the same views on CPU | `cache/times.jsonl` of both runs |
| Seconds per view | mean 2.35, p95 2.52, max 3.22; by quarter of the run 2.36, 2.33, 2.36, 2.36 | `cache/times.jsonl` |
| Peak graphics memory | 2,069 MiB | `gpu-memory.log` |
| Card temperature | median 70 C, hottest 85 C | 73 readings, one every 30 s |
| Driver's thermal headroom | least 2 C; 14 readings at 5 C or less; none at 0 | same |
| Redraws | 0 on both devices | receipts |
| Delivered-size difference from the CPU frame, all 968 views | mean 2.78 levels, worst view 3.06 (CPU seed-to-seed floor on one view: 4.2) | `noise_floor.py` method on every view |
| Device offset | GPU darker by 0.44 levels on average (0.16 to 0.67 across views), alpha lower by 0.19 | same |
| Eye mask | lid state equal on 968 of 968; pixel count equal on 766, largest gap 4 px | receipts |

The run did not slow down and memory did not grow. The card ran warm: it came within 2 C of the driver's thermal limit once and never reached it, so the guard did not stop it. That margin is the number to watch when other heavy sessions are running. CPU temperature during CPU renders was never recorded, so the two devices cannot be compared on heat. The six most different views were looked at side by side and show no visible difference; the other pairs beyond the 26 trial views rest on the measurements.

## Proposed experiment entries

For the Hypnopet session to add to `creature-studio-experiments.md` when it adopts each one:

- **X73** One background wait per decision (`wait_event.sh`), status in seven lines (`run_status.sh`). Measured by turns caused by background events and by progress reads, against 253 and about 590.
- **X74** Rounds judged in a fresh agent from `judge-prompt.md`. Measured by images opened in the orchestrator's session (508), and by defects Nick finds on an accepted build.
- **X75** Session handoff at stage close and at a 200k median (the floor is about 90k). Measured by `session_usage.cjs` at each check-in.
- **X76** Preflight board to Nick before a full render. Measured by full renders replaced within a week of a release.
- **X77** GPU trial as in row 6. Result: 5.3 times faster per view (12.48 s to 2.36 s), peak GPU memory 2,067 MiB, frames equal within noise with a 0.4 level device offset. Kept as a trial; adoption needs a device option in the sprite renderer and one full-set comparison.
- **X78** `produce` for known recipes as in row 7. Measured by builder tokens per repeat run, against 2.3M to 3.1M.
- **X79** Clay motion gate as in row 5. Measured by clips re-rendered in fur because the motion changed.
