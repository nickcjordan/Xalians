# Arena polish 1 work record

## Outcome and authorization

Fulfill `C:/dev/art-data/xalians-platform/powerworks/blend-arena-polish1-brief.md`: all five presentation changes, measured browser behavior, full-size captures and phone video, a fresh independent reviewer, and a ready PR. Do not merge or enable auto-merge.

Worktree `C:/dev/src/xalians-powerworks-arena-polish1`, branch `powerworks-arena-polish1`, created from fresh `origin/main` at `579a44e7` using the prescribed worktree command. The reference checkout was not edited. Scope stays in the arena presentation, its fixtures/tests and design record; no rule, economy, save or art changes.

## Final implementation

1. Every legal choice sets move and target with one tap and opens aiming with enabled Confirm. Shared outcomes show one result plus face/ID target chips. Area aims remain separate even for identical outcomes. Self, single enemy and squadmate help follow the same rule; arena retargeting and explicit Confirm remain.
2. A single 390 x 560 stage defines each figure once. Uniform fit retains the same formation across all requested sizes and a 600 x 900 window. Original encounter slots stay fixed, including the empty defeated slot. Labels have a 12 px displayed floor; interactive regions retain a 44 px floor.
3. At 1280 px and wider, a stationary 360 px details panel shows actor/default or hovered/tapped creature focus, element, HP, all conditions with meanings and duration, companion moves, full focused move rules and the latest five observed acts. It sits outside the camera transform. Phones use accessible move and creature sheets, including plate inspection during aiming without changing the selected target.
4. Variable-length benefit notes and help choices measure their wrapped bounds and attach to the affected plate with a visible connector. Placement avoids other figures, plates and labels and requires its own plate to be nearest. Identical self-cost notes group once while retaining full move names.
5. Enemy wind-ups live in their own plates; the back rank is separated. Lucide Info has an accessible name and a 44 px target. The header fits on one line, with phone Guide/Record still available in Menu. The desktop console is capped at 680 px, with larger type and shared outcomes beside chips. Defeated figure and zero plate disappear after the defeat beat. Landscape plates use available floor beside their own figure to retain recognizable words; long condition lists can scroll, with complete details in the sheet.

The dated contract in `powerworks-blend-arena.md` includes the complete feedback quote and new rulings. Hidden enemy plans, named current wind-ups only, camera/Fixed behavior, reduced motion, grayscale-safe hatching, audio, camp, ending and existing gameplay remain covered.

## Measurements and verification

| Check | Final result |
| --- | --- |
| Viewports | 390 x 844, 430 x 932, 768 x 1024, 1280 x 800, 1440 x 900, 1920 x 1080, 844 x 390, plus 600 x 900 |
| Formation | 40 choosing states; maximum normalized deviation 0.00001374 percentage points, below 1% |
| Targets and type | Minimum target 44 px; minimum measured text 11.999966 px from browser subpixel quantization of the 12 px floor |
| Attachments | Own plate nearer in every measured case; minimum center-distance advantage 6.457 px |
| One-tap choices | 63 individual result choices across one/two/three/four enemies, ally and self fixtures; separate tag/retarget checks |
| Web suite | 166 files, 2,289 tests passed; 28 opt-in browser tests skipped here and run separately |
| Arena regression | 24 tests passed, including squadmate move-sheet heading |
| Rules suite | 49 files, 942 passed, 10 existing TODO |
| Real browser suite | All 28 passed, including geometry/collisions/HP, one tap, panel, defeat, hidden plans, camera, Fixed, reduced motion and sheet contrast/focus |
| Typechecks | Web and rules passed |
| Build/loading boundaries | Production build and all 8 loading-boundary tests passed |
| Bundle | Blend remains lazy: 107.42 kB, 36.10 kB gzip. Entry 492.91 kB, 157.70 kB gzip |

## Actual visual inspection and repairs

Primary agent inspected all 59 final PNGs at native resolution, the relevant original before pairs for all five known polish items, both supplied references, and all 16 full-size half-second samples of the 7.72-second phone video. The video contains choosing, one-tap aiming, Confirm, camera push, own hit/defeat, grid return, the named enemy rush and the next companion turn. Its first second includes navigation. Samples establish composition and observed phases; automated motion tests separately cover timing, Fixed and reduced motion.

During implementation, direct inspection repaired detached benefit labels, narrow-header overlap, small scaled text and hit regions, status/console collisions, sheet title contrast outside the immersive portal, health baseline clipping, and a capture harness that initially stopped before the enemy act. Final evidence replaces those intermediate results.

A full disk interrupted one source write. The source was recovered from its complete recorded diff and subsequent edits; the full web suite, browser suite, typechecks and build were rerun. Only task-owned obsolete duplicate PNGs were removed to free space. The recaptured gallery was hash-compared and every changed PNG reinspected; no failed or blank intermediate capture is in the final after set.

The independent reviewer passed 130 input checks and a separate 64-state geometry sweep at eight sizes, with no collisions, clipped HP, undersized controls, attachment ownership failures or page errors. Its maximum normalized deviation was 0.00001374%. Both substantive findings are resolved. Fresh independent review used no implementation history and compared the brief with all final captures, all before captures, both references, code and independent browser probes. It found:

- AR-1: landscape names, status words and the named wind-up wrapped too heavily. Wider plates and outward placement on empty floor fix recognition. Dense-state regression caught small H/B plate collisions and HP clipping during the correction; final measured widths and gaps remove them without changing figure coordinates.
- AR-2: selecting a squadmate's move in the phone sheet showed the actor's move name in its heading. The heading now uses the inspected move's owner, matching its rules. A new test reproduced the failure before the fix, then passed; independent browser retest and an added capture verify the correction.

Balanced Hippo/champ wrapping remains readable at the smallest constrained stage. A long condition list may scroll inside a plate as allowed by the contract; the complete sheet is always available. Companion artwork consistency is optional future art polish outside this UI pass.

## Evidence and delivery

Final evidence: `C:/dev/art-data/xalians-platform/powerworks/blend/arena-polish1/`. `after/` contains 59 PNGs, `video-camera.webm` the full turn, and `final-capture-manifest.json` binds the final images. `visual-inspection-final.json`, `measurements-final.json`, `verification-final.json` and `independent-review.md/json` describe inspection and checks. Two before/live-choosing images already contain polished UI and are not used as clean baselines; the specific known-item before pairs are original.

Raw final evidence is also copied under ignored `untracked/arena-polish1-evidence/` for the repository-relative SHA-256 completion audit. Browser capture and verification harnesses are committed; large media stays outside tracked source.

Dev server PID 39444 was verified as this worktree's Vite process and stopped. Port 5183 has no listener. Reviewer browsers are closed. Ready PR [#842](https://github.com/nickcjordan/Xalians/pull/842) is open against main, with the requested final attribution line, no auto-merge, and no merge performed. Implementation and final audit records were committed with explicit paths and pushed to the authorized branch. Required local verification is complete; hosted PR checks are separate.
