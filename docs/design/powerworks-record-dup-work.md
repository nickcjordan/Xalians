# Powerworks Record duplication

Outcome: determine whether the duplicated final lines in the overlay screenshot come from real play or the screenshot harness. If real, fix the cause with a failing test first, verify real UI play and required checks, then push an unmerged PR. If harness-only, change no game code.

Scope: turn-mode Record completion only. No rules, balance, classic mode, other routes, economy, or main-checkout changes. Fresh worktree powerworks-record-dup from origin/main 1a693da9. The earlier overlay PR is still separate. All browser profiles, temporary files, and evidence live under C:/dev/art-data/xalians-platform/powerworks/overlays/record-dup/.

Completed evidence: a fresh browser profile played seed 1 from Begin through defeat using visible controls, without injecting any saved state. baseline-reduced-final.json contains 328 Record lines, including the exact two duplicated final lines in the brief. baseline-reduced-steps.json retains each UI command and saved result. Source inspection found that reduced-motion Playback calls onDone synchronously from its effect. The app uses React StrictMode, which replays mount effects in development. finishPlayback guards only the state application; its Record append is unconditional. The engine emits each action event once and recordEntries maps beats one-to-one.

## Cause and repair

This is a real frontend bug under reduced motion in the development app's StrictMode. The screenshot harness requested reduced motion, a supported accessibility preference; it did not manufacture or inject the ending Record. StrictMode replays Playback's immediate completion effect. The second finishPlayback callback appended the same beats again after the first callback had already consumed nextRun.current. Game state advanced once, but Record lines, derived since-deltas, and knockout counts doubled. This evidence does not establish ordinary production duplication.

The fix consumes the pending command synchronously before scheduling either state or Record updates. Later callbacks with no pending command return. No text or event deduplication is performed, and existing saved histories are left intact.

The failing-first regression reproduced the doubled batch in reduced motion while Skip and natural playback passed. Final regressions use the actual page in StrictMode, Begin and five Pass actions in each of three playback modes, and compare every persisted state and accumulated Record against engine results. The test explicitly retains equal words from legitimate later actions.

## Verification

All five browser runs started in fresh empty profiles, used Begin and real move, target, Continue, and Skip controls, and reached defeat. No saved state was injected or engine command executed inside the browser. Each run used 75 action commands and three sector advances.

| Run | Expected lines | Saved lines | Result |
|---|---:|---:|---|
| Original development, reduced motion | 164 | 328 | All 75 action batches appended twice |
| Original development, normal motion | 164 | 164 | First playback completed naturally, then ordinary Skip |
| Fixed development, reduced motion | 164 | 164 | Every command matches engine events and resulting state |
| Fixed development, touch phone at 844 x 390 | 164 | 164 | Every command matches engine events and resulting state |
| Fixed production preview, reduced motion | 164 | 164 | Every command matches engine events and resulting state |

Desktop runs use 1280 x 800. Final game states and the expected final two lines match across runs. engine-comparison.json retains the independent offline event/state replay check. It reads the browser evidence after play and never drives or injects browser state. The final Avilily hit and fall occur once after the fix.

Final web checks: 156 test files, 2,123 tests passed; typecheck and production build passed; git diff --check passed. All ten Record/ending screenshots were directly inspected, and page dimensions match the requested viewports without page scrolling. Existing desktop move-row overlap remains the separate B01 defect addressed by PR #824, which is absent from this fresh origin/main base. It is not introduced or changed here.

An independent adversarial review checked the cause, source, failing test, saved histories, exact state/Record equality, and final regressions. No substantive issue remains. Logs, five full command histories, initial/final saves, browser driver, comparison script/report, ten screenshots, and independent-review.md are under C:/dev/art-data/xalians-platform/powerworks/overlays/record-dup/. The task audit binds local ignored evidence copies under untracked/powerworks-record-dup with SHA-256 hashes.

Both the development server on 4321 and production-preview server on 4322 were stopped and their listeners verified absent. Browser contexts closed. Generated content noise was restored; only the turn page, regression test, and required work/audit records are changed. No rules, balance, classic mode, other routes, or main-checkout source changed.

## Delivery

Implementation committed as 5292078f with explicit task paths and no AI or coauthor trailers, then pushed to powerworks-record-dup. PR: https://github.com/nickcjordan/Xalians/pull/825. Verified open and unmerged against main with the required final description line. The orchestrator controls merging.

All requested cause, repair, verification, independent review, and PR delivery criteria are met. No in-scope repair remains executable. Final administrative follow-through: commit this delivery evidence, push, run the completion gate, preserve evidence externally, and remove the finished worktree.
