# repair-only-the-frames-a-fix-touches

- Governs: sprite rendering
- Applies when: A look fix changes one region in some poses, after the set is rendered
- Status: current
- Creature: hypnopet
- Date: 2026-12-12
- Evidence: Hypnopet sprites, run C product 2. The inner-lip paint (look v4b) matters only where the mouth control is below 0.62: 26 poses of the happy emote and the win cheer in two facings, 52 views at 13.3 s each against 576 for the set. All 104 replaced cells at both scales kept their alpha exactly, and nothing changed outside the mouth box in the four checked comparisons (preflight-lips.jpg and preflight-lips.json in the run's review folder)

When a fix touches one region, and only in some poses, find those poses from the rig's own control values, render only them on the fixed look into a separate cache, and route them into the pack frame by frame. Before the pass, prove on two of the worst frames that the swap changes pixels inside the region and none outside it, with the same export steps applied to both looks. After packing, compare every replaced cell with the earlier product: the alpha must be identical and the color changed. Write which look each frame came from into the atlas profile, so the mixed source is visible to whoever repacks the set.
