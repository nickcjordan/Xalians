# render-every-second-frame-first

- Governs: sprite rendering
- Applies when: A clip set is rendered frame by frame and the whole render takes hours
- Status: current
- Creature: hypnopet
- Date: 2026-12-12
- Evidence: Hypnopet sprites, run C. Product 1 was every second frame: 576 frames at 12 fps, complete and published. Product 2 added the 412 missing frames later (390 rendered at 12.5 s each, 20 exact holds and 2 cached frames reused) for 988 frames with 13 clips at 24 fps. The largest and the median frame step fell on every 24 fps clip in both facings (steps-16.md in the product's review folder)

Render every second frame of every clip first and pack that as a complete product at half rate. Then render the in-between frames as a second pass into their own cache folder and pack again. The first pass gives a whole product to judge hours earlier, and a look change found there costs half a render, not a whole one. Keep the slow loops (idle, held) at the half rate: in-betweens add little there and they are the longest clips. Reuse one image wherever every bone, control and bound matches the neighboring frame. Check the join before accepting the second product: durations, events and loop points must be identical in both, and no in-between may step more than twice as far as its neighbors.
