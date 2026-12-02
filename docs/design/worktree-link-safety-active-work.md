# Worktree link safety work record

## Intended outcome and scope

Follow `C:/dev/art-data/xalians-platform/worktree-safety-brief.md`: install dependencies on worktree creation, provide safe registered-worktree removal, protect other checkouts during removal and residue pruning, add regression tests, update agent guidance, and commit, push, and open the requested PR without merging. Work only in this checkout. Removal tests use throwaway repositories under its ignored `untracked/` scratch.

## Completion criteria

- `new` runs `npm ci` unless `--no-install`, reports success or failure, and retains a worktree after install failure.
- `remove` validates registration and reference protection, requires confirmation, guards tracked changes, reports untracked files and links, strips links before Git deletion, handles leftovers, and only deletes merged branches.
- Both removal paths protect reference and other registered checkouts, never descend through links, and detect newly deleted reference tracked files.
- Real CLI regression tests preserve all reference files for registered removal and residue pruning, including Windows junctions.
- Root guidance documents installation, safe removal, no cross-checkout links, and no agents in the reference checkout.
- Independent adversarial review and the completion-audit gate pass; the explicit-path commit is pushed and a PR with the requested title and final attribution line is open.

## Completed evidence

- Initial checkout was clean on `worktree-link-safety`.
- `npm.cmd ci` passed (887 packages installed). PowerShell execution policy blocks the `npm.ps1` shim.
- Read the brief, root guidance, current script, and completion-audit requirements.
- Implemented `new` installation and explicit opt-out, canonical registered removal with tracked-change and confirmation guards, shared link inspection/unlinking, safe fallback, branch ancestry checks, and reference deletion checks.
- Removed `new`'s old fast-forward of the invoking checkout. New worktrees use the reference's sibling naming convention even when created from a linked checkout; creation does not rewrite another checkout.
- Updated both root instruction files and added a Windows/Linux CI workflow plus `npm run test:worktrees`.
- Final local Windows run: all 19 CLI regression tests passed with Node 24.18.0. Saved output: `untracked/worktree-safety-evidence/tests.txt`. All throwaway repositories and npm caches stayed under this checkout's ignored scratch.
- Independent review reproduced the ancestor-junction defect, confirmed its repair and the root-link repair, and independently passed the test suite. Its fixtures were cleaned up.
- `node --check scripts/worktrees.js` and `git diff --check` passed. Changes are limited to worktree tooling, its tests/CI, agent guidance, and this task's audit records.

## Findings

- F001 resolved: Creation did not install dependencies. Real CLI tests now verify default `npm ci`, explicit skipping, and retained registration after installation failure.
- F002 resolved: No safe registered removal existed. Removal now validates canonical overlap and Git identity, reports changes and links, requires `--yes` and explicit `--force` for tracked changes, strips links before Git, and safely removes leftovers. Tests verify reference and other-checkout preservation, branch handling, and loud final deletion detection in both removal paths.
- F003 resolved: Incident regression coverage and root guidance were missing. Tests model the junction into a reference install containing a workspace link back into tracked files. The docs cover all four requested rules, and CI exercises Windows and Linux.
- F004 resolved: Independent review found ancestor junctions could redirect stale registrations into reference files before the final guard detected damage. Removal now rejects canonical overlap in both directions and verifies top-level/common Git identity before any deletion. Regression tests preserve the reference victim and stale replacement directories.
- F005 resolved: A legacy `my-app` root junction was safely unlinked, then pruning failed on the absent root. Pruning now skips absent roots after link stripping. Tests also preserve clones and nested registered worktrees.
- F006 resolved: Implementation commit `5a477077` was pushed, and [PR #840](https://github.com/nickcjordan/Xalians/pull/840) is open against `main` without merging. Its exact title and final attribution line were verified through GitHub. The Worktree safety workflow passed both Node 22 jobs on Windows and Ubuntu: [run 46909209010](https://github.com/nickcjordan/Xalians/actions/runs/46909209010). Final independent review passed all 19 tests with no remaining actionable issue.

## Next unfinished action

None. The requested implementation, documentation, local verification, independent review and PR publication are complete. The task-specific completion gate is bound to current files and saved PR/CI evidence. The PR is open and unmerged; no other real checkout was removed or changed.

## Final verification

- All 19 local Windows regressions passed; independent review also passed all 19.
- The new Node 22 Windows and Ubuntu CI jobs both passed.
- PR title, footer, head/base branches, open state and null merge time were inspected.
- Progress milestones were appended to the specified external progress log.
- Completion gate and explicit-path publication of the audit record finish the task; no follow-up implementation remains.
