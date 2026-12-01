# Powerworks overlay repairs

Outcome: repair B01 and B03 from the December 1 overlay brief. Guide, Record, and Restart must cover the stage and block background interaction. Closing restores the prior play state. Every ending must open the existing run Record and return to the ending.

Scope: turn-mode overlay presentation and interaction only. No rules, balance, classic mode, other routes, or economy changes. Work only in the powerworks-overlays worktree. Deliver tests, typecheck, production build, ten inspected screenshots at 1280 x 800 and 844 x 390, a commit and an unmerged PR. Browser profiles and temporary files stay under C:/dev/art-data/xalians-platform/powerworks/overlays/. Stop the dev server.

Base: origin/main 1a693da9. Read the brief, CLAUDE.md, design system, build-ui skill, and completion audit instructions before implementation.

## Implemented and verified

- B01: overlays use layer 10, above stage moves and phone tools. Background surfaces become inert and reject captured clicks. Move selection survives opening and closing a panel. Panel focus stays contained, Escape closes it, and focus returns to the trigger.
- B03: the existing system secondary Button opens the existing RecordPanel from every ending. The ending stays mounted and inert beneath it. Closing returns to that ending with the same saved run and record.
- Seven failing regressions were run before the fix. They failed on background interaction and the missing ending Record action. All now pass. Three additional touch regressions preserve selection through the phone Menu and each panel.
- Final web suite: 156 files, 2,130 tests passed. Typecheck and production build passed. git diff --check passed. No rules, balance, classic, or other-route source changed. Generated content build noise was restored.
- A headless Chromium playthrough reached actual defeat in sector 4 using existing controls. The populated Record opened above the ending and closed back to it. The same checks also ran in an isMobile/hasTouch context. Browser checks verified covered move coordinates, unchanged saved state and selection, focus containment, Escape, return focus, visible panel actions, and exact viewport-sized page bounds.
- Directly inspected all ten final PNGs. No stage control covers a panel or its actions, and neither viewport has page scrolling. Existing internal Guide and Record scrolling remains available.
- Independent review found F001: touch Menu cleared selection before opening a panel. Excluding the top tools from the document touch deselection handler fixed it. The reviewer inspected the replacement phone captures and found no remaining substantive B01/B03 defect. Report: C:/dev/art-data/xalians-platform/powerworks/overlays/independent-review.md.
- Dev server on port 4319 was stopped, and its listener was verified absent. Both paint browser contexts were closed.

## Evidence

Original logs, browser driver, profiles, reports, and screenshots: C:/dev/art-data/xalians-platform/powerworks/overlays/. A local ignored evidence copy under untracked/powerworks-overlays is bound by the task audit's SHA-256 hashes.

Screenshots, each with both 1280x800 and 844x390 prefixes: guide.png, record.png, restart.png, ending.png, ending-record.png. Phone captures use touch emulation. paint-report.json and paint-report-touch.json record bounds and hit testing; tests-red.txt, tests-focused.txt, tests-full.txt, typecheck.txt, and build.txt retain check output.

## Delivery

Implementation committed as 6c0f1524 with explicit task paths and no AI or coauthor trailers, then pushed to powerworks-overlays. PR: https://github.com/nickcjordan/Xalians/pull/824. It targets main, is open and unmerged, and includes the brief's required description line.

All requested implementation, verification, paint inspection, independent review, and PR delivery criteria are met. No executable in-scope repair remains. Final administrative actions are to commit this delivery evidence, push it, run the completion gate, preserve its result in the external evidence directory, and remove the finished worktree. The orchestrator controls merging.
