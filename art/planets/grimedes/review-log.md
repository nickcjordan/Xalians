# Grimedes living planet: review log

Fifth world on the shared planetlib and svgkit, built from `art/planets/PLAYBOOK.md`. Quotes for every drawn feature are in `build.py`'s docstring and on the demo page.

## What is drawn, and from which quote

- **Light.** "a dying brown dwarf star that has cooled so significantly it emits almost no visible light other than the shortest bands of infrared radiation, which seasonally dyes Grimedes' sky a deep, bloody red" (p1); "a cloak of perpetual night" (p1). A dim red day from the upper left (`sun` direction (-.8, -.36, .48), wide eased terminator, night alpha .95) multiplied by `redlight.png` (blood red at the terminator, pale rose under the dwarf). A second red multiply (`season.png`) fades in and out on a 71.3 s clock, so the haze swings between dull mauve-rose and blood red. That is the season, and it is the only light I drew. The black hole is not drawn: the history places it "along the outer regions of the Grimedes system", not on or near the planet.
- **Ground.** "What was once nothing but cold, flat rock came to be covered in a layer of thick, stalky undergrowth" and "Each and every leaf was colored pitch black" (p5). A flat, gentle height field (relief k 16) with near-black wine-tinted growth in broad density fields, a fine stalk grain kept low (it fought the lens grain), bare cold grey rock where it thins, and violet-grey mist lying in the shallow hollows.
- **Haze.** Terrain "Ominous Haze" (data). One drifting map (`mist.png`, 103.7 s against the ground's 149.3 s): violet-grey veils drawn out east to west and wound by four slow eddies. Indigo where it is thin, lavender-grey where it is thick, so the red light turns it to rose. This is the world's main visible material and its read at map size.
- **Battlefield.** "the site of the final battle of the End Wars" and "The casualties of the Battle of Grimedes were so high" (p9). One wide region of the plain with the growth stripped in soft noise-shaped patches and fourteen wide, shallow craters (no rims), all in ashen grey a little lighter than the growth. It reads as an old wound in the land.
- **Lights.** "a single spaceport" (p3), "observatories and astrophysics laboratories" (p4), "the Grimedites stand at the edge of the galaxy ... to watch the endless black" (p10). Eleven small clusters of cold violet light, the spaceport the largest, none in the battlefield, shown in deep night only, faded before the limb, layer opacity .7.
- **Anomalies (signature event).** "reports of time falling inexplicably out of sync on the planet's surface" (p6), Xalians "bending space and time to create self-contained black holes" (p7). `eddy.png` is the same haze function evaluated in coordinates wound tightly about four sites, drawn opaque over the dark ground, with the haze drawn inward into fine arms and the eye emptied. The sites are picked where the haze is thickest, so a vortex is never a curl alone on black. Each copy of the map has its own soft window (mask), which grows over the site while the material inside turns 70 degrees, then fades. Each site fires every other haze turn (period 207.4 s), starting 9 s before its site faces the viewer. Two vortices per turn means one is on screen about half the time.

## Choices

- Palette: blood red light (history) on violet-indigo haze (the Dark element's `#7378c4` family) over near-black ground. It reads as a deep wine-red world at 48 px and stays distinct from Magmuth, which is bright orange cracks on black. The red-violet contrast does not depend on red-green.
- Limb: no bright hairline (a hazy world). There is a crimson air rim on the sun side, a multiplied limb darkening and Saiphus's 3.6-wide dark night stroke.
- No sprites. Every feature is a map in the world's noise family. The event is a window onto material.

## Rounds and fixes (all from my own looks at the frames)

1. The first vortex was a small curl icon with a black bead for an eye. I made it larger and loosened the winding to two scales, made the eye ragged and only dimmed, and drew in the surrounding haze. The vortex was also off-center from its eye, because I had swirled already-swirled coordinates. Now it winds about its true site first and the haze eddies carry it after that.
2. Some vortices sat on empty dark ground and read as stickers. Sites are now chosen by haze density.
3. The battle scars were a scatter of small round discs with bright rims (beads). Replaced with stripped patches and wide rimless craters.
4. The bare rock plains had blocky edges. I softened them with a float blur.
5. The lights were invisible, then tiny bright points. Now they are wider clusters with a soft halo, dimmed.
6. A ghost of the same vortex appeared doubled mid-event: both map copies were under one mask and turned about different centers. Each copy now has its own mask and turns only itself.
7. The demo page carried a stray "L" fragment and had lost its notes section. Both are fixed.

## Checked

`python art/planets/tools/check.py grimedes --tag r6 --turn 207.4 --times 4,10.1,18,64,67.8,72,125,147.3`: PASS, 37 animations, packaged 101 KB. Looked at: r6-sheet, r5/r6 mapsizes, r4/r5 page wide and phone, full-size event sequences 60 to 80 s (crops), night-side crops at six times, the battlefield at 125 s, the haze streak edge at 0 s.

## Still weak

- The lens's dithered grain shows as fine vertical serrations along the haze's brightest long east-west edges (for example the long streak in the middle of the 0 s frame) and faintly in the dark ground. I blurred the haze across those edges, but it persists. It is the same grain Saiphus's band edges carry. By a column-variation measure it is no worse than Saiphus, but on a dark world with bright veils it is more visible.
- The vortex is the most "designed" thing on the planet. Fully wound at 1000 px, it still reads a little like a spiral motif, though it is made of the haze and fades in and out. Faint concentric ringing can show on its outer arms at the moment the window is fully open.
- The battlefield is subtle: a grey ashen mottle under the haze. A reader would see damaged ground, not specifically a battle.
- The night side is nearly black apart from a few small violet glows. That is true to "perpetual night", but the lights are small at map size and do not register below 96 px.

## Round 2 (orchestrator validation, round 1 fixes)

1. **Vortex as icon.** I replaced the symmetric swirl with a lopsided twist (`lopsided()` in textures.py). Its angular falloff is stretched on one side and roughened by noise, it uses a softer inner strength (1.8) and a looser outer twist set off at another phase, and then the haze's own eddies carry it. The same filament haze function is evaluated at those coordinates, so its arms are the haze's streaks dragged round and they break back into the veils. It is translucent like the plain haze, and the plain haze is closed by an inverse window (`-holes`) wherever a vortex stands in for it. The eye is a soft 55% thinning, not a hole. The window's turn went from 70 to 45 degrees. In the r7 crop sequence (0, 2, 6, 10.1, 16, 22, 30 s) the existing veil is dragged into an irregular curl and then lets go.
2. **Flat haze.** The haze is now two layers. The lower layer (`mist.png`, 103.7 s) has filaments and finer streaks along the flow, thick cores and thin translucent edges, and relief on its tops lit from the upper left (k 24). The upper veil (`veil.png`, 89.9 s) is thin, streaky and soft, on eddies of its own. There is no constant base veil any more, so the ground shows between the veils.
3. **Invisible ground.** Undergrowth and rock are brighter. The stalk grain is stronger in both colour and relief, and the plain's relief went from k 16 to 30. Bare rock is a little wider and paler. On the battlefield the craters' floors are deeper, they have low raised lips (shape only, no colour), the scars are ashen and slightly darker, and fewer patches are stripped. It now reads as torn ground, not a dust glow.
4. **Season to grey-white.** The base red light no longer goes to pale rose: its top colour is now `#ff8c84`. The haze's thick colour is darker and warmer, and the season layer never goes below 35%, so the pulse runs from dull rose to blood red.
5. **Light beads.** The lights are now soft clusters only: blurred smudges at most 35% plus a wide 25% glow, capped at 45% alpha, at layer opacity .7. They are a hint at 1000 px and absent at map size.
6. **Kit changes.** I re-ran textures for the fine lens pass and the new night mask. The red light and the season maps are now 160 px, run past the disc edge, and are clipped to the disc on the image itself. This took the package from 148 KB down to 121 KB once the haze gained its structure. Map-size planets also use a softened ground (`surface-small.png`).

Check r7: PASS, 62 animations, 121 KB packaged.

Still weak: the world is strongly monochrome red, which is true to the history but leaves the violet only in the haze's shadows and the lights. The battlefield is still subtle at map size. The vortex is less neat but is still a recognizable curl at its peak; it no longer has regular arms.

## Round 3 (orchestrator round 3, after an independent reviewer scored round 2 at 4/10)

1. **Night light.** The single cold oval is gone. There are now 24 small groups of 3 to 7 warm points (`#ff9a5a` to `#ffd0a0`), placed only in low ground and outside the battlefield, each point about a pixel across, broken by a mist noise, capped at 50% alpha, at layer opacity .7. Several faint groups at 1000 px, none at 48 px.
2. **Battlefield.** It is now darker, in the rock's own texture and light: 14 crater pits and 5 gouges (wide and short, not hairlines), floors darkened by 55% and lowered, with broad low lips that the relief light catches on the sun side. The torn ground is darker burnt rock, and the ground mist lies in the pits. The pale ash overlay is gone.
3. **Ground.** The single-octave stalk grain (the brushed diagonal) is gone. The undergrowth is now a coarse clumpy mottle of domain-warped multi-octave noise with its own gentle relief (k 7) over the plain's relief (k 30). Rock shows through at two scales: the large bare plains, plus smaller gaps between the stands.
4. **Straight cuts.** The haze field has a few steep creases near the poles, where the map's columns crowd together. Every veil edge is now frayed by noise, the streaks run out at staggered points, the alpha is softened along the flow, and at high latitude it is softened much more (σ 9 px along the flow). The inverse window under the vortex is the same soft radial gradient as the window, so it has no straight boundary.
5. **Limb streaks.** The lower haze, the vortices and the upper veil now sit in their own lensed group under a screen-space mask that fades them from 100% at 0.85 R to about 30% at 0.95 R.
6. **Limb rings.** I removed my own night stroke and re-ran textures with the new kit. At 4x the night limb shows no dark ring and the lit limb no bright line.
7. **Dark-side arc.** It is a lower-haze strand from an eddy near the terminator, which I found by toggling layers. With the limb fade and the frayed edges it is now a faint curved strand of haze.
8. **Map size.** The thick haze is now `#dcbcc4` under a red light topping out at `#ff968c`, alpha up to .9, over darker ground. At 48 to 64 px it reads as bright blood-red veils on a near-black ball.

Check r8: PASS, 62 animations, 123 KB packaged.

## Round 4 (orchestrator round 4; second reviewer scored round 3 at 5/10)

1. **Vortex shards and hatching.** The twist angle field is now blurred (4 px at 2048) and has lost its fine jag noise. The twisted haze is evaluated without the finest octaves (`mist_rgba(fine=False)`), then float-blurred. The 67.8 s "shards" turned out to be the plain haze, not the vortex: I confirmed this by toggling layers. It was glassy faceting from steep relief on fine streaks, so the plain haze's top relief is softened (height blurred 2.2 px, k 16) and its finest streaks weigh less. Both crops are now soft dragged haze.
2. **Pink vortices.** The vortex uses the plain haze's colour function unchanged, and its density is scaled to .82 so it is never denser or paler than the haze round it. The pale rose at 194.1 s is the season's low point and applies to all the haze equally.
3. **Watcher lights.** Removed (the orchestrator allowed this). The docstring records why under "not drawn".
4. **Battlefield.** It now has larger structure: four big craters (dark scorched floors with low lit lips, paler ejecta broken into rays), three to five gouges radiating from each, ten smaller pits, the growth burnt darker, and mist in the scars. It reads at 1000 px. At sheet scale it is a faint cratered patch.
5. **Night.** The night is now a dull red dusk fill (`#0c0306` at .86), so the haze silhouettes and the ground's clumps are just visible, with a soft deeper red glow along the terminator (screen, 20%). At 48 px the night half is a dark red, not space.
6. **Limb.** A screen-space wash of the ground's own mean colour fades the ground's texture from 0.85 R to the edge. The thin line at the lit limb came from three unclipped circles in the 1.5 units between the disc's clip and the true radius: the kit's limb haze (bright), my ground wash and my limb darkening (dark). All three are now clipped to the disc. At 4x the lit and night limbs are clean, apart from a faint antialiasing seam.
7. **Undergrowth.** Larger dense clumps (scale 17, domain-warped, 3 octaves) with lit tops (relief k 10), very dark between, and rock in coherent patches at two scales.

Check r9: PASS, 61 animations, 119 KB packaged.

## Round 5 (Nick's review, 2026-10-11)

Nick could not tell what "Red season" did, and with only "Red light and night" shown he saw a red strip down the night side.

1. **Strip.** It was the separate dusk glow. It peaked past the terminator, so on this dim world it was brighter than the lit ground and read as a band. Its 30 alpha levels also drew contour lines. I removed it; the night overlay's dull red fill is the dusk.
2. **Season.** It swung between 35% and 90% of a weak multiply and could barely be seen. The base light is now a dusty, brownish rose, and the season multiplies a deep blood red over the lit side, from 30% to full and back over 71 s. The haze visibly goes from dusty rose to blood red. It is never gray-white: the 30% floor keeps it rose.
3. **Toggles.** The season was nested inside the red light group, so it could not be shown alone. The two are now siblings.

Check r10: PASS, 61 animations, 114 KB packaged.

## Round 6 (Nick, 2026-10-11)

The night hid too much of the world. I lowered the night overlay's strength from .86 to .66 (same dull red color). The haze and the clumps of growth now read across the night side while it stays clearly night. Check r11: PASS, 113 KB packaged.

## Round 7 (Nick, 2026-10-11: "still too dark")

The night was only part of it: the ground itself was near black, so even the lit side read dark. Growth is now #140b0e to #5a343c (was #070405 to #2e1a20), rock and burnt rock about a third brighter, the light's low end #7a3c44 (was #4c2228), and the night overlay .5 (was .66). The plain's clumps and rock patches now read across the whole disc, night included. Check r12: PASS, 114 KB packaged.

## Round 8 (my four follow-ups, Nick: "fix it all")

1. **Battlefield.** After the brightening it read as a gray smear. The field is now larger (radius .48 rad, craters 1.6x, gouges and pits larger), the burnt floors near black, the thrown-out rock paler and stronger, and the field mostly clear of ground mist. Facing the viewer (t 125) it reads as dark crater bowls with pale ejecta round them, under the haze as well as without it.
2. **Haze out of season.** It went pale and solid, like pink cotton. The thick haze color is now #c09aa4 (was #dcbcc4), the upper veil #9a8494, and the haze's alpha tops out at .8 (was .9), so out of season it is a muddy see-through mauve and the ground shows through.
3. **Season.** 293.1 s per cycle (was 71.3): about two of the ground's turns, so it reads as a slow reddening and fading, not a pulse.
4. **Limb.** The wash that fades the ground's texture at the edge was the old near-black ground color, now the new mean (#311d22), starting at .82 R.

Check r14: PASS.

## Round 9 (Nick, 2026-10-11: could not find the battlefield at 2:05)

Removed. Even enlarged, the field read only as a few dark spots under the haze at full size and not at all at map size; making it obvious enough to find would make it a decal. The code stays in textures.py behind `BATTLEFIELD = False`; the docstring lists it under "not drawn". Check r15: PASS, 112 KB.
