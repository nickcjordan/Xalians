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

The historical sculpt-292 Hypnopet audit used `--dense --audit --smooth 120 --voxel .0025 --clean-margin .01` with its archived skeleton. The current `rig_sculpt.py` targets sculpt-654 with the same flags plus local root fields, surface diffusion, current mouth ownership, and the approved separate blink shells. The general smoothing default remains 60. The full closed-mouth expression needs a separate corrective shape; the historical mouth-closed test checks the bounded jaw and folded tongue.

Fresh refits can declare `rootWeightFields` for continuous root ownership and `surfaceWeightSmoothing` for diffusion over local surface edges. Both preserve the declared chain and parent weight partition. Surface regions use a box with a smooth border, fixed outside weights, optional sided fading, and an iteration count. These operations require a fresh weight solve and reject `--weights-from`, since applying a partial blend again would accumulate changes. `restIntersectionDetails` retains the first 16 raw bound-rest pairs and their bounds for diagnosis without changing the collision test.

`--clean-weight-cache <file.npz>` saves exact dense weights before authored mouth, tongue, root and head fields. Its key includes the build, proxy, bone geometry, cleanup code and settings. It rejects a different binding instead of accumulating fields on final weights. Bone roll does not change the heat solver's capsule geometry. A `rollDegrees` bone setting controls the rest frame without changing joint positions or world-axis pose semantics.

Separate objects with approved `lidRig` metadata receive native section-blink nodes, driven by the rig's `blink` property. The original basis and construction metadata remain exact. `blinkAmounts` selects control values per pose. The audit saves and reopens `binding.blend` before evaluating newly installed drivers, then synchronizes scripted control edits with a scene update. Optional `rigidHeadRegion` anchors orbital skin to the same head frame; `orbitalAuditBox` measures its error. Optional `jawWeightRegion` and `jawWeightConfig` use the current mouth ownership with a feathered boundary while preserving neck mass, without installing a corrective.

For a saved Hypnopet head rig, run `rig_details.py` through the Blender runner with `--build`, `--audit` and `--skeleton`. It compares complete lid triangles with the eyes, and skin contacts with all separate objects, against approved native rest at open, half and full blink. New-contact displacement and rigid-frame margins are 0.1 mm above rest; raw contact counts remain reported. It also renders tracked face, root and tail close-ups in matched clay and curvature looks. `rig_summary.py --audit <dir> --out <sheets>` assembles the review boards. `rig_verify.py` uses the same three path arguments through the runner to reopen the final rig and reproduce the raw body counts and source geometry.

For pose-only changes, `rig_repose.py --baseline <audit> --baseline-skeleton <json> --skeleton <json> --out <audit>` reopens the exact saved binding and rejects changes to any setting except poses. It measures all raw pose counts and renders side, three-quarter, front and back views. Binding metrics and tool hashes retain explicit baseline provenance. Run through the shared Blender runner. Add `--binding-baseline <audit> --baseline-skeleton <json>` to `rig_verify.py` to compare exact skin, topology, weights, bone rest frames, separate bases and lid metadata, plus evaluated skin for every unaffected pose.


## Hypnopet sculpt-654 motion rig with V39

From the repository root, run the builder against a fresh output folder outside Git.

```powershell
python art/studio/runner.py blender art/studio/readiness/hypnopet_action_build.py -- --out <folder>
```

Defaults use the exact mouth4 audit-14 rig, closedface5 V39 standalone face and rig4 skeleton under the Hypnopet art-data folder. Use `--rig`, `--target` and `--skeleton` to relocate those inputs. The builder checks both blend hashes and indexed topology. It transfers V39's displacement from evaluated rest to the pre-armature basis, preserves the native idle, then saves, reopens and checks 21 blend positions. The older `hypnopet_mouth_build.py` and two-expression candidate tools are historical experiments.

`hypnopet_actions.sample(action, normalized)` returns mouth, blink and breath. Run widens the smile to -0.25. Other non-idle tracks close over the 0.20 s lead and return over 0.40 s after settling. Pounce, bark and yawn retain their wide beats. `body_steps` illustrates each track with an existing pose envelope or sniff dips.

Use `hypnopet_face.apply(rig, bones, steps, **controls)` for direct posing. It detaches the native idle, resets the body, excludes legacy jaw and tongue steps, restores driven axes and synchronizes blink. Use zero breath for the resting linear blend. The shape key supplies all positive mouth displacement. The jaw opens for negative mouth and for breathing, with breath amplitude fading to zero at either endpoint. The tongue follows its jaw parent. A 0.001 mm center-roof split on 20 vertices clears open run, bark and recovery breath. Head, neck or breathing motion enables it. It vanishes at full closure.

Run `hypnopet_action_audit.py --rig <blend> --skeleton <json> --out <report.json>` through the same runner for the full-body raw quad BVH grid, body poses, eleven breath phases at each endpoint and every action key. Use `rig_details.py --measure-only` with the original build, audit directory and skeleton for the 13 native eye and lid cases. The motion preview tools are `hypnopet_action_render.py` and `python -m readiness.hypnopet_action_sheet` from `art/studio`.
