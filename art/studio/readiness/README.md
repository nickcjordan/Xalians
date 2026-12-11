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


## Hypnopet sculpt-654 mouth and acting preview

`hypnopet_mouth_build.py` installs regenerating closed targets on the exact saved rig4 binding, preserving its weights, separate eyes and approved blink nodes. Use `blockout/hypnopet/mouth654_recipe.json`, the approved sculpt-654 build, rig4 skeleton, and packet cameras. It saves and reopens before measuring. Heavy outputs belong outside the repository.

`hypnopet_action_build.py --rig <closed rig> --skeleton <rig4 skeleton> --out <audit>` adds native breath phase drivers and a playable idle cycle. The current default includes a 0.05 mm internal oral-roof motion clearance that is zero at approved neutral rest. This is required by full posed BVH checks. No new bones or topology are added. The earlier audit-13 setup without clearance can be reproduced with `--roof-clearance 0`; it fails posed roof checks and is not the delivered rig.

`hypnopet_actions.sample(action, normalized)` returns mouth, mouthTension, blink and breath. Normalized time includes a 0.20-second mouth lead and 0.40-second reopen after settling. `body_steps` pairs these tracks with existing body poses and a small nose-down sniff. These are facial acting examples, not complete locomotion or attack-body animations. The run alternative remains an owner option.

Use `hypnopet_face.apply` for direct posing. It detaches this tool's native idle demonstration, resets the body, restores driven axis-angle axes, and synchronizes blink evaluation. The serialized idle remains playable when the saved blend is opened normally. Tongue bones retain their original weights and jaw parenting.

Run `hypnopet_face_audit.py` for the 126-state mouth/tension/blink grid and exact binding/rest comparison. Its static halo includes the original jaw's throat weights. `hypnopet_action_audit.py` uses the unchanged full-body raw quad BVH test at every authored action key and eleven breath phases in open and closed states. `rig_details.py --measure-only` retains the 13 native eye/lid cases. No contact exemption or relaxed BVH tolerance is used.

`hypnopet_action_render.py` renders the actual saved rig. Run `python -m readiness.hypnopet_action_sheet` from `art/studio` to compose the required GIFs and sheets. `hypnopet_closed_proof.py` and `hypnopet_mouth_sheet` make the final measured close-up comparison from the delivered motion rig.

The mouth4 run retains closed-10 under the orchestrator's explicit finishing boundary. Its jaw line, corner darkness, and upper-muzzle shelf remain disclosed appearance flaws. Quantitative gates and unit tests do not turn that bounded handoff into owner approval.
