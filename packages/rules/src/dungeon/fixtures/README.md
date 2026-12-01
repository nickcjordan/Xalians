# Classic differential baseline

`classic-baseline.json` was recorded and committed in `2a6fe719` before any resolver
change, using `origin/main` at `81a51c06`. `classic-runs.ts` is its reproducible driver.

The 18 runs use seeds 1, 2, 7, 19, 42, and 2718, each with the starter squad,
`randomDraft`, and `greedyDraft`. An independent deterministic policy selects legal
move/target pairs. The runs finish normally, advancing and reviving at camp. Each
of 513 steps records SHA-256 digests of the complete state, ordered frames, serialized
save, and classic joint-order projection. Every intermediate save is replayed and
compared with the state. State and frame hashes include logs, RNG, conditions,
cooldowns, rows, charge, signatures, orders, and encounter bookkeeping. Infinity is
encoded as `$Infinity` before hashing; object and array order remain significant.

The event coverage table is also pinned: 151 charge starts, 120 binds, 121 reactions,
100 area hits, 21 displacement interruptions, 12 lost opportunities, and 336 ticks.
Five fitted discrepancy scenarios additionally hash three complete round results
each: expiry, sustain, passive signatures, refresh metadata, and dependent harm.
The fixtures preserve classic's actual behavior, including its discrepancies.

`act-transition.test.ts` separately tests the new `resolveAct` seam with default-off
options `expiryAtClose` (C01), `liveSourceSustain` (C03), `passiveSignatures` (C07), and
`canceledRelease` (T08). C04 metadata merge remains unchanged. The absent-source
fallback contributes one new finite opportunity while preserving longer existing
duration under C01/C04 and keeping Infinity permanent.

Later-pass portions of the named fixtures remain intentionally unimplemented:

- C01: application during nonzero preparation and consumed-new-denial bookkeeping
  require pass 3's interleaving scheduler. This seam executes an admitted act in one call.
- C03: full preview/execution parity requires pass 4's projection. The shared cleanup
  is tested on a copied state now.
- T08: interruption around a paused prompt requires pass 3; duplicate playback callback
  idempotence requires pass 5. Repeated pure calls test input isolation and identical
  results, without claiming callback deduplication.
- C01 sedation: the final own-act condition stays visible through the reply transaction.
  The actor cannot reply to its own move and replies do not nest, so that observation
  does not establish nested reply suppression.

All four named fixture groups are present. There is no scheduler, intent system, blend
preview, admission redesign, save format, or UI in this pass.
