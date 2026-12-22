# Creature Studio: active work record

Read this first when resuming Creature Studio work. Design of record: [creature-studio.md](creature-studio.md).

## Intended outcome

A legitimate, repeatable system for taking each Xalians creature from concept to a finished, surfaced 3D model (Phase 1), with stages and gates, records of every hold, decision, build, review and cost, checks that enforce the process rules, a builder contract, and a local review screen where Nick reviews and approves. Phase 2 (rig, animate, sprite atlas) is reserved, not built.

## Authorized scope

Nick, 2026-10-12: "proceed" on design revision 3, after answering the backup (S3, only at sensible moments), review (desk only, approval by a button in the screen, no message logging) and rules (report, do not over-enforce) questions. Local cleanup of `C:\dev\art-data` is allowed only after the keep set is in S3, a restore drill passes, and Nick confirms the delete list.

## Completion criteria for milestone 1

Nick, 2026-10-12: "I dont want you to do anything with Akinza, that model is being worked on in another session." Akinza is out of scope for this work (no import, no builds). Milestone 1 is a new creature taken through the studio from intake: intake and references approved by Nick in the screen, then a blockout and a first part build reviewed in the screen, with holds, defects, verdict and cost recorded. The creature is Hypnopet (Nick, 2026-10-12). Every process decision is logged as an experiment in `creature-studio-experiments.md` with its result filled in as evidence arrives.

## Steps

| Step | State | Evidence |
|---|---|---|
| Design, audits, revision 3 | done | PR #804 |
| S0 bucket | done | PR #804; the first apply hit IAM propagation, a rerun created it |
| S0 keep-set upload | done | 578 objects, 2.73 GB, 12.4 min; manifest `manifests/akinza-initial-2026-10-12.json` |
| S1 studio core (`packages/studio`) | done | PR #805, 30 tests |
| S1 chain port | done for v5eye3 | PR #806; H50 replay matched head-3140 exactly |
| S1 packet renderer | done | PR #807; 14 cameras, 1.2 min cold, pixel-identical reruns |
| S1 `/studio` review screen and blob store | done | this PR; one-screen workspace, real Akinza packet in the fixture (`node apps/web/scripts/studio-fixture.mjs --force`, then `/studio/fixture/head`) |
| S1 token cost collector | done | PR #809 |
| S1 intake and reference stages, creature board | done | PR #810 |
| S1 Akinza import, skull | dropped | Nick, 2026-10-12 (above) |
| S1 blockout framework (mass, sweep, shell; part_id) | done | PR #811 |
| Reuse plan | tentatively signed off | `creature-studio-reuse.md`, audited by Codex and Fable |
| Vision board and model sheet stages, Codex image runs as builds | not started | design revision 4 |
| Hypnopet intake | done | X27 to X29 in `creature-studio-experiments.md` |
| Hypnopet vision board, model sheet | done | flesh-front, flesh-side, flesh-back sheet views; picks for face and horn |
| Hypnopet body tracks A and R | track R chosen for the sculpt stage, A shelved as the joint reference | X32, X33 |
| Studio aligned with the creature pipeline and the Akinza loop | done | `creature-studio-alignment.md` (X33) |
| Hypnopet sculpt stage (repair list on the reconstruction) | in progress (2026-12-03): default recipe is sculpt-400 (`...,picks,smoothears,eyesockets` at 1 mm). Awaiting Nick, each as its own add-on: ear roots (sculpt-420, `earroots`, https://claude.ai/artifact/B2Th4CTxE4eaBxbNZ7Srhh) and eyelids (sculpt-434, `eyelids`: separate lid shells concentric with each eyeball, rigid blink, https://claude.ai/artifact/KAAqKgHPVz5sEPAQAXbyXB). Next: the mouth, open and closed, on its own; rig re-test on the kept build before fur | `creature-studio-hypnopet-sculpt.md` |
| Hypnopet deformation audit (test rig) | in progress: audit-24, four deformation critic rounds; open items listed in the round log | `creature-studio-hypnopet-sculpt.md`, `art/studio/blockout/hypnopet/rig_sculpt.py` |
| Hypnopet sculpt, face and closed mouth | done: sculpt-654 approved as the bare clay, V39 approved as the closed face (2026-12-11) | X-entries through the closedface runs; lessons in `art/studio/lessons/` |
| Hypnopet rig, clips, coat, sprites | done to a first complete product: rig v39, clips v5 (15 clips, mouth closed except happy, yawn, cheer), coat v7, sprite run E | Release 9, review page https://claude.ai/artifact/DVcQUmDvNyXkcddgcsWtMm; X72 (cheeks), X73 (lean orchestration) |

## Next unfinished action

Handoff written 2026-12-22 at the close of sprite run E. Continue in a fresh session from this section; the previous orchestrating session grew too large to be worth keeping (see `creature-studio-orchestrator-cost.md` on branch `studio-orchestrator-lean`).

**State.** Release 9 of the Hypnopet sprite set is on the review page (15 clips, 2 facings, 988 views). It is release 8's settings on coat v7, whose only change is the cheeks, after Nick said release 8 "looks like it has mutton chops". Nick has not yet said whether the cheeks now read right. He ruled on 2026-12-12 that the Hypnopet is not ready to wire into Powerworks and that face and cheek fur should keep improving. Builders run as headless Claude on Opus 5.6 since 2026-12-22 (`launch-claude.sh`).

**Waiting on Nick.** One question, asked with release 9: are the mutton chops gone, and what does the Hypnopet still need before it is done. Do not start a coat round or a render until he answers; each full render is about three and a half hours on CPU.

**Known flaws on release 9, largest first** (the page lists all of them):
- A larger dark opening between the cheek and the near ear than in release 8 (three-quarter idle, widest near frame 35, about 1.5 times; big poses 3 to 25 percent larger). The shorter cheek no longer covers it. The fix is the ear's rest position in the rig or clips, not the fur. Builder's map: `codex-runs\sprites3\gaps` and `run-e\inspection-1.md`.
- Fur finer than Nick's fur pick; glow a deeper orange than his glow pick. Each needs a coat round and a full render.
- Small: tan at the jaw corner in the yawn (F20 to F40), a tan patch behind the cheek in heavy three-quarter (F8 to F14), a flat far hind foot, leftovers in the open mouths, one abrupt frame in the faint.

**Where things are.** Pointers (product, inputs of record, page build chain, live version id) are in the orchestrator's memory note `hypnopet-sprite-product-locations` and repeated here: product `<STUDIO_DATA>\blockout\hypnopet\sprites\v1\run-e\products\1`; release 8 kept at `run-d\products\4`; rig `rig\v39`, clips `clips\v5`, coat `look\v7`; run folders under `blockout\hypnopet\codex-runs\`; page chain in `<STUDIO_DATA>\hypnopet-look\page\` (`fill_r9.py`, `build_page.py`, `compare_live.py`).

**Process changes to carry on.** Wait on builders with `art/studio/orchestrate/wait_event.sh` and read state with `run_status.sh` (X73). The audit proposes X74 to X79 (fresh-agent judging, handoff at stage close, a preflight board to Nick before a full render, a GPU device option, `produce` for known recipes, a clay motion gate); adopt them as they come up and log each. The audit session measured a GPU render at 2.36 s a view against 12.48 s on CPU with 2.1 GB peak memory on 26 views; a full set on GPU is untested, and no product may mix devices.

**Branch waiting for review.** `studio-gpu-device` (head 66c87389, off 313f019e, from the audit session): a render device option that defaults to CPU, one device per product, with a guard (`art/studio/sprites/gpu_watch.py`) that stops a render above 6000 MiB of graphics memory or after about two minutes at the thermal limit, and logs temperature, load, power and thermal headroom every half minute to `gpu-memory.log`. The audit reports 101 sprite unit tests passing and a 26-view OptiX proof job at 2.46 s a view. Not exercised on GPU: Stable, export, pack, repair and adopt; heat and load over a full 968-view set are unmeasured; and two OptiX runs with one seed are not bit-identical, so hash checks on redrawn frames fail there. Read the diff, run `python -m unittest art.studio.sprites.test_sprites`, then merge.

**GPU for the next sprite set.** The audit session relays that Nick approved it on 2026-12-22, answering "May the next Hypnopet sprite set be rendered on the GPU?" with "yeah as long as it doesnt strain resources" (the orchestrating session did not see this exchange; the same record is in memory `gpu-sprite-rendering-approved` and in `art/studio/sprites/README.md` under "Render device" on the branch). Rules for whoever renders that set: a fresh run folder with `--device OPTIX`, never a mix of devices inside one product; report peak memory, the hottest reading and the least thermal headroom from the first full set to Nick; compare that set with run E's product at delivered size before it replaces anything (the trial measured GPU frames darker by about 0.4 of an 8-bit level); if the guard stops the render, restart once after the laptop cools and go back to CPU if it stops again; never raise the 6000 MiB limit. First full GPU set (audit session, 2026-12-22, run E inputs, masters only, as that session reports it): 968 views in 38 min against 209 min on CPU, 2.35 s a view, no redraws, peak graphics memory 2,069 MiB; median 70 C, hottest 85 C, thermal headroom down to 2 C once and 5 C or less in 14 of 73 readings, never 0, so the guard did not stop it, and that margin is the thing to watch when other heavy sessions run alongside. Against run E's CPU masters at delivered size: mean difference 2.78 levels (CPU seed-to-seed floor 4.2), GPU darker by 0.44 on average, lid state equal on all 968. The masters are in `C:\dev\art-data\studio-lean\runs\gpu2\run-e-gpu\cache`; Stable, export and pack on GPU masters are still unchecked, and no GPU product exists yet.

**Housekeeping still open.** Finished worktrees to remove with `npm run wt -- remove <slug> --yes` (studio-look5, look6, look7, sprites2, sprites3, clips2 and older); the clay recipe input list names 73 files and 29 were missing before the 2026-12-12 cleanup, unchecked whether the clay still rebuilds; about 160 MB of old warps in git history; inherited rig flaws (tail-root pinch, crouch bracket, ear4 bone 0.22 mm outside the ear); a creature retro is due when Nick closes the slice.

Lessons offered by the Luceras retro (2026-11-11, branch creature-pipeline, `docs/design/creature-pipeline-retro-luceras.md`), applied from the next build:
- Eye as geometry first: the opening wider than the iris so white shows at both corners, lid cover over the top of the iris, a catchlight at sprite size. Hypnopet's eye material runs the iris to the lid line (`packet_render.py`, irisDeg = opening - 5), the failure Luceras found ("a button"); check against the sheet, whose eyes show a pale ring round the iris.
- Settle head scale, carriage and eye shape before fur; build parts as anatomy with numbers; name a cause only after a measurement.
- Before surface work, a painted target sprite at game size in the shared studio light, side facing, approved by Nick; compare renders to it.
- A fresh builder agent per build; renders through the shared render queue; at most two working scenes per variant on disk (Hypnopet: 6.5 GB under art-data now).
