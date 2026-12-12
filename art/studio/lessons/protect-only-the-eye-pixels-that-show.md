# protect-only-the-eye-pixels-that-show

- Governs: sprite export
- Applies when: An export step recolors or relights the body and must leave the eyes alone
- Status: current
- Creature: hypnopet
- Date: 2026-12-12
- Evidence: Hypnopet sprite release 6 and run D rehearsal (run sprites2), boards eyes-fix-R.jpg and snout-samples-R.jpg. The shade step in art/studio/sprites/rest.py shielded the full projected disk of both eyes on every frame, and the same disks were passed as protected regions to the sparkle clamp, the depth mask, the spill and the composite. With the eyes shut, the lids and the fur in front of the far eye skipped the finish: a gray disk showed through the forelock in faint F32 and closed lids stayed cooler than the mask. Rendering a scalar eye matte beside the horn mask in the same Cycles pass and protecting only those pixels removed the disks. Open eyes stayed identical over 37,426, 9,700 and 2,595 visible eye pixels at 4x, 2x and 1x. Cost: no extra render, about 2.6 kB per cached view, and 1.36 s of export on views with open eyes

Protect a feature with a matte rendered from the scene in the same pass as the color, never with a shape projected from the rig. A projected disk is right only while the eye is open and nothing is in front of it. On a blink it protects the lid, in a turned head it protects the fur over the far eye, and every protected pixel misses the finish the rest of the coat gets, so the error shows as a clean-edged patch of the unfinished color. More render samples do not remove it, which is the quick test that tells it from noise. Check any protection on the frames where the feature is hidden: closed lids, the far eye behind a forelock, a head tipped down.
