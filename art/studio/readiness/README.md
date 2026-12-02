# Readiness tools

## Rig test (experiment X31)

```
python art/studio/blockout/hypnopet/skeleton.py --out <skeleton.json> [--fit recon4]
python art/studio/runner.py blender --log rig-test art/studio/readiness/rig_test.py -- \
    --build <blockout build dir> --skeleton <skeleton.json> --out <dir> [--retopo <cache.npz>] [--weights-from <other out dir>]
python art/studio/readiness/rig_sheet.py --arms <out dir> [<out dir> ...] --kind clay|distort|bones|bleed --view side|threequarter|front --out <sheet.jpg>
```

- Skeleton file: `bones` (name, head, tail, parent, chain, mirror, snap, connect; left side at +x, `mirror` adds the right copy with `_L`/`_R` names), `separate` (separate object name to the bone it rides on), `poses` (name to a list of `[bone, axis, degrees]` about world axes at the bone's posed head, or `[bone, 'move', [dx, dy, dz]]`). A joint with `snap: {"tail": r}` moves to the centroid of the skin's cross-section there.
- The skeleton must fit the body it rigs. X31 found that joints and weights copied from an earlier blockout do not fit a reconstructed body; place the joints on the final body and check them on the `bones` sheet.
- Retopology: Quadriflow first, voxel remesh (`--voxel`, default 4 mm) when Blender refuses the skin; `metrics.json` records which.
- `metrics.json`: per pose crushed and stretched share of the surface, new self-intersecting face pairs (pose collisions count too), where they sit by limb; joint snap distances and depth; weight bleed between limbs.
- `--dense --audit` tests the unchanged build skin after proxy weight transfer and cleanup. A bone's `weightPart` assigns its short chain from exact `blockout.npz` labels after cleanup, with a 6 mm surface-distance fade at the attachment. These bones are excluded from heat weighting so they cannot claim neighboring anatomy.
- Every pose, including rest, has clay, distortion and bleed renders. `--views side threequarter front` limits the audit cameras; omit it for all eight. Bleed is a static weight property rendered on each posed skin, not a new per-pose weight solve.
- `sourceIntersectingPairs` measures the input skin and `restIntersectingPairs` measures the bound rest skin. Per-pose `newIntersectingPairs` subtracts the bound rest pairs, so zero new pairs does not prove a collision-free input mesh.
- `plantedContactMaxErrorMeters` measures 3D error against each stance contact's intended offset (`stanceOffsets` in the skeleton). The sampled contact patch has chain weight above 0.8 and sits within 1 mm of that foot's lowest rest point. Sample counts, vertical drift and intended offsets are recorded separately. This does not measure the whole sole.

The skeleton opts into contact checks with `stanceContacts` (pose to chain names) and `stanceOffsets` (pose to chain to expected translation). Optional `weightAuditRegions` and `weightAuditFamilies` define ownership measurements without assuming a species or quadruped anatomy. Empty regions report zero samples and null extrema.

For authored part chains, `authored-base.npz` retains the small set of pre-authoring weight rows. `--weights-from` requires that file and the same labeled dense skin and bone names; restoring those rows prevents repeated authoring from accumulating weight changes.

The historical sculpt-292 Hypnopet audit used `--dense --audit --smooth 120 --voxel .0025 --clean-margin .01` with its archived skeleton. The current `rig_sculpt.py` targets sculpt-315 with the same flags plus local root fields and surface diffusion. The general smoothing default remains 60. The full closed-mouth expression needs a separate corrective shape; the historical mouth-closed test checks the bounded jaw and folded tongue.

Fresh refits can declare `rootWeightFields` for continuous root ownership and `surfaceWeightSmoothing` for diffusion over local surface edges. Both preserve the declared chain and parent weight partition. Surface regions use a box with a smooth border, fixed outside weights, optional sided fading, and an iteration count. These operations require a fresh weight solve and reject `--weights-from`, since applying a partial blend again would accumulate changes. `restIntersectionDetails` retains the first 16 raw bound-rest pairs and their bounds for diagnosis without changing the collision test.
