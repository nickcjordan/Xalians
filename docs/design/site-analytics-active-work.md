# Site analytics work record

## Outcome and scope

Implement the December 1 analytics brief at `C:/dev/art-data/xalians-platform/analytics/analytics-brief.md`: anonymous, optional PostHog counting, privacy controls, game and feature events, tests, paint inspection, and a pushed review PR. Work is confined to this worktree and that analytics artifact directory. No deployment, merge, game rule changes, account identifiers, typed text, creature identifiers, or seeds. The orchestrator's gate response superseded the initial empty-key instruction and explicitly authorized its supplied public ingestion key.

## Completion criteria

- Lazy SDK, fixed privacy settings, fail-closed environment and visitor preference gates.
- Strict event schemas and safe route templates; all requested lifecycle events.
- Accessible chrome privacy page and footer link with immediate local opt-out.
- Full web tests, typecheck, build, bundle check, and inspected light/dark screenshots at 390 and 1280 pixels.
- Independent adversarial review, completion audit, explicit-path commit, push and PR.

## Evidence and current state

- Fresh `site-analytics` worktree at `427f8d14`, equal to `origin/main` after fetch.
- Read repository guidance, design records, build-ui skill, and platform direction from `origin/platform-direction` (not yet on main).
- Brief drift: main uses React Router's current API rather than v5; `bundleBoundaries.test.js` explicitly prohibits a bundle-budget file and fixed asset thresholds. Preserved that rule and added a structural analytics loading-boundary check with baseline measurements.
- Baseline production build passed; measurements saved in the analytics artifact directory, `baseline-build.log` and `baseline-sizes.json`.
- Added `posthog-js` 1.456.4 with npm at repository root. Package contains JavaScript, no native binaries or install scripts; no Linux pin needed.

## Findings and next action

- F001 resolved: the brief's budget reference was stale. Existing policy and tests remain intact. The structural check proves SDK and era data isolation; final initial growth is 6,224 raw / 2,460 gzip bytes, lazy SDK 174,072 raw / 56,226 gzip bytes.
- F002 resolved: SDK retries could outlive consent. A consent-bound fetch signal, fetch-only transport, and no beacon fallback prevent this. Replacing a signal aborts its predecessor. Real-SDK and repeat-opt-in tests pass.
- F003 resolved: SDK localStorage fallback could create cookies. Fail-closed write/read/remove probing prevents SDK initialization without writable storage; real-SDK cookie spy passes.
- F004 resolved: failed opt-out writes previously left analytics running. In-memory opt-out now applies immediately and the privacy page announces storage failure.
- F005 resolved: a turn encounter can end during advance from camp. Both encounter index and cleared-room total handle that engine transition; regression passes.
- F006 resolved: stock Switch thumb disappeared against the fixed dark palette under light browser preference. Shared semantic thumb colors remain visible; both widths inspected along with `/styleguide`.
- Orchestrator module gate passed with explicit public-key, common coarse-property, and derived-era instructions. Applied those changes and wrote the requested GATE-SKIPPED note.
- All ten event names, privacy page and footer link implemented. Full web suite: 2,120 tests in 156 files passed. Typecheck, build, structural bundle check and paint checks passed.
- Primary and independent reviewer inspected final privacy/footer/switch screenshots. No remaining substantive in-scope issue found. Browser light and dark preferences both use the site's existing dark palette; no separate light palette was invented.
- Dev server on port 4187 stopped after screenshots. Generated lore build artifacts restored to their original tracked content.
- Delivered review PR: https://github.com/nickcjordan/Xalians/pull/823 on `site-analytics`, base `main`. Explicit-path implementation commit pushed. No merge or deployment performed.
- Final comparison: module settings and gate overrides, all requested lifecycle hooks, privacy flow, browser checks, source/bundle boundaries and independent findings match the requested outcome. Logs and screenshot evidence are retained in the analytics artifact directory and mirrored locally under ignored `untracked/analytics-evidence/` for the audit's hashes.
- No unfinished implementation or verification action remains. Record the final audit and handoff in Git, push the records, then report the PR and event contract. The orchestrator owns review, merge and subsequent service operation.
