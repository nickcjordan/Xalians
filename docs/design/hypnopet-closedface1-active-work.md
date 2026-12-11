# Hypnopet closedface1 active work

## Intended outcome and scope

Follow the closedface1 brief at `C:/dev/art-data/studio/blockout/hypnopet/codex-runs/closedface1/brief.md`. Build three standalone closed animal faces C1 light, C2 medium, C3 cat-like. Show overlap, a longer side mouth line, a small retained chin and soft hanging pads. Deliver labeled individual sheets and a combined sheet, physical measurements, independent image review and a candid report. Nick judges the look. No rig cutover is authorized.

Work only in this worktree and the brief's external candidate/research directories. Do not commit, push, change branches, edit sculpt.py/build_sculpt.sh, change sculpt-654 or touch other creatures. Preserve nose, eyes, lids, cheeks outside the mouth and outer front silhouette. New code belongs in recon/ or parts/ with tests.

## Completion criteria

- Inspect earlier mouth reports/sheets, design lessons, anatomy notes and additional real short-muzzle references before construction. Record photo provenance and licenses.
- Three distinct standalone faces on the 654 topology, with compact support and no added front width.
- Each 480 px or larger three-view comparison includes rest, mouth5 R2 and candidate; 192 px whole-creature sprite, actual midline section/setback, side mouth-line overlay and relied-on photos.
- Combined five-face three-view sheet. Independent reviewer receives only images and the four traits.
- Measure maximum/median displacement, outer width, intersections and face folds. State failures plainly; no artistic approval inferred from tests.
- Report construction, reference observations, verdicts, flaws and future wiring requirements. All started Blender processes exit. Audit JSON passes the appropriate supported stopping condition.

## Evidence and next action

2026-12-11: Read brief, root AGENTS/CLAUDE, completion-audit instructions, mouth1 through mouth5 reports, current relevant authoring code, mouth5 R2 sheet and mouth-rest reference sheet. Previous methods flatten pads and retain the lower plate. Orchestrator note absent on initial read. Next: finish research and construct the first independent closed surface from the approved rest, preserving full pad shape rather than compressing two rims together.

## Findings

- F001 resolved: The three standalone faces, four final sheets, physical measurements, final image-only independent review and report now exist. Saved scenes reopen exactly and canonical targets reproduce bit for bit. Evidence is listed below.
- F002 outside this bounded run: The unrestricted four-trait appearance target is not passed. The final independent reviewer sees upper overhang in all options, but short triangular corners, shelf-like cheek transitions, a large lower facial cushion and insufficient distinction among options. The orchestrator's final Time box note explicitly ends additional sculpting after two interior tries and requests delivery for Nick's visual judgment. Do not describe these weaknesses as repaired or approved.
- F003 outside this bounded run: C1/C2/C3 retain 53/47/55 raw mouth-region intersection pairs and 28/33/36 new opposed-normal quads. No clean-mesh or rig-readiness pass is claimed. The same final note explicitly assigns interior clearance to the rig-wiring run. That run must preserve the chosen visible face while repairing these surfaces and running actual rig controls.
- F004 resolved: Individual-sheet sections initially crossed panel labels. The diagrams now render inside clipped individual panels. The final independent reviewer reopened all three recomposed sheets, confirmed clear separation and recorded current image hashes.

## Reference observations

Inspected before first construction: additional-references.jpg (six actual animal photos) and the existing mouth-rest-sheet.jpg. Sources and licenses are archived in research/hypnopet/closedface1/sources.json and SOURCES.md. Also inspected Fred Sorenson's public-domain basking seal photo during the smoothing iteration.

- Pug portrait: two heavy upper lobes drape beyond the lower lip. The seam continues toward lateral corners. The chin remains below the muzzle, with neither lip projected as an equal frontal roll. Natural forehead wrinkles are not a target for the mouth tissue. Source attribution recovered as existentist, with color correction by Elpoye.
- French Bulldog female puppy: side profile carries the upper lip down over the lower margin and back toward the cheek. The chin remains short under it. Small scale and dark fur limit seam visibility.
- French Bulldog Puppy (Unsplash): upper lobes visibly overlap the lower jaw; central split and long curved lateral edges; chin is compact and present. Breed wrinkles are not transferred to Hypnopet.
- Cat03: short central split divides the whisker pads, with the lower lip nearly hidden. Side seam is fine and soft. The small chin remains beneath the pads. Fur prevents a precise depth measurement.
- Rabbit in Montana: profile shows the snout leading the small chin and a fine mouth margin returning toward the cheek. Fur hides exact upper/lower contact; it is qualitative shape evidence.
- Harbor seal swimming: the broad soft muzzle has a long fine mouth line with no frontal pucker. Water hides much of the chin, so this photo does not establish chin size or relaxation.
- Harbor seal basking: shut eyes and resting pose accompany a loose upper pad over a small lower margin. Side mouth line extends back, chin is retained, and tissue has soft weight. Whiskers and lighting partly obscure contact. No muscle tension is measured from a still.

## Iterations

1. Rejected initial monotone closure: retained pads but hollow jaw transition, excessive chin setback (up to 32.39 mm) and intersections. Original smooth interpolation compressed the upper pad's lower tangent.
2. Preserved margin slope and authored an inward rounded jaw envelope. Setbacks 21.34 to 23.18 mm. Retained concept, but lower-face ridges require correction. Orchestrator's new note explicitly says concept is right and directs lower-face smoothing with pads and line pinned.
3. Full lower-face fairing removed visible concentric ridges but shrank chin depth and introduced internal contact pairs. These are executable defects, not completion. Next: restore retained chin projection through a smooth broad constraint, repair internal contact and verify actual rendered targets.

4. Continued through chin guides, narrow seals, normal-fill, source cavity measurements, residual seals and a lower-only lining. Rejected variants with visible ridges, pad-root bulges or collision growth. The retained smooth pad/chin construction comes from the full-face fairing family, with a compact chin guide. A lower-only lining attempt made the visible small seam that prompted the final time box, but had 1,099 pairs for C2.
5. Read the new final note before further construction. It says: "Make at most two more tries at the interior" and "Then apply the best visible result to C1 and C3, rebuild the sheets, run the independent review, and write the report." It also says: "The rig-wiring run will own the interior clearance." This is the brief's orchestrator steering mechanism, not a new artistic approval from Nick.
6. Used both permitted interior tries. First, a proven R2 lining raised 8 mm had zero pairs but visible pad-root bulges. Second, pinning the roots retained the better external appearance with 47 C2 pairs. Applied this exact canonical construction to all three faces. No further sculpt change was made after that second try.

## Final evidence and disposition

Authoritative handoff: `C:/dev/art-data/studio/blockout/hypnopet/codex-runs/closedface1/report.md`. Final sheets: `closed-faces.jpg`, `closed-C1.jpg`, `closed-C2.jpg`, `closed-C3.jpg` in that run folder. Models: `C:/dev/art-data/studio/blockout/hypnopet/closedface1/C1/face.blend`, `C2/face.blend`, `C3/face.blend`.

The 480 px close-ups, 192 px sprites, actual center-plane sections, same-vertex side overlays and credited reference photos were directly inspected. The independent final review received only the four images and the four traits, then rechecked the corrected layout. No face passes all four visual traits. The intended treatment labels do not establish a convincingly broad visual range.

| Face | Maximum movement mm | Changed median mm | Chin setback mm | Raw pairs | New opposed quads | Signed-volume change mL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C1 | 25.001 | 5.325 | 21.927 | 53 | 28 | -14.343 |
| C2 | 24.881 | 5.686 | 22.732 | 47 | 33 | -18.841 |
| C3 | 24.819 | 6.061 | 23.267 | 55 | 36 | -23.087 |

All-vertex medians and maximum silhouette gains are 0 mm. The established 17-plane silhouette test and a 55-plane extended check both pass. The exact algebraic signed-volume polynomial for a direct linear vertex blend has no increase over rest; it does not prove a pointwise envelope or a future bone-driven deformation. About 50,000 of 1,455,040 vertices move, inside the compact mouth collar. No nose, above-nose tissue, outer-cheek collar or separate visible eye/lid mesh changes are observed.

378 studio tests pass. Canonical code reproduces all saved float32 target vertices exactly. Saved scenes were reopened and checked against prepared/measured geometry, topology and held visible meshes. All ten approved 654 input hashes are unchanged. No protected source edit, other-creature change, commit, push, branch switch or rig cutover occurred. Started Blender processes exited. Detailed evidence: `final-measurements.json`, `saved-scene-verification.json`, `scope-verification.json`, `unit-tests.json`, `independent-final-image-review.md` and the artifact manifest in the run folder. Repository audit evidence is mirrored under ignored `.codex/audit-state/closedface1/` without files over 5 MB.

The independent technical handoff audit passes the bounded delivery and finds no new actionable defect. It independently checked displacement values, current image/model/code hashes, protected inputs, held nose, reopened-target provenance, invariant tests, process exit and repository size limits. The final artifact verification rehashes every manifest entry, including references, and binds the current image-only review to the delivered sheets.

Next action: deliver this bounded still-image handoff after the task-specific audit check and seal succeed. All authorized sculpt and packaging steps are finished. Further appearance iteration and rig clearance are excluded by the explicit final note. The next user decision is visual selection or redirection; no look has been approved and no rig integration is authorized by this record.

Final scope refresh: HEAD advanced externally to 234304d8, parent 94fc96ed, during finalization. Its three committed files exactly match the already verified module, test and work-record hashes. The builder issued no commit/push/branch command. The work-record addition here only documents that concurrent state; source code, tests, geometry and image hashes remain unchanged. Scope/manifest/audit were refreshed.
