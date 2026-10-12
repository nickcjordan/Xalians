# Phantiri living planet: review log

Built on the shared kit (`planetlib.py`, `svgkit.py`). Files: `textures.py` (maps into `out/`), `build.py` (planet.svg), `demo.py` (demo.html). Quotes are from planets.json, Phantiri, and its data block.

## What is drawn, and from which quote

- **A rocky giant**: "The fog-covered, rocky planet" (p13); terrain "Rocky Cliffs, Shallow Oceans, Thick Haze" and size "7.92 x Earth" (data). About 47 percent sea. The land is plateaus with a coastal rise that is a sheer cliff along some stretches and gentle elsewhere, a few broken escarpments, long ranges and sinuous valleys from warped fbm contours. Features stay small because it is a giant.
- **The Dreadscape**: "islands of corpses covered in macabre forests of splayed limbs" (p13). The land is under a pale bone-and-ash blanket (ivory going grey, browner where it is "old"), with a fine fibrous dark mesh and specks in patches (the forests, drawn as texture, never as objects). Dark rock shows on the steepest faces and crags, in broken stretches.
- **Tarry seas**: "deep, tarry oceans formed from the fluids that eek out ..." (p13), and "Shallow Oceans" (data). Near-black tar with slow swirled slicks, browner over narrow shelves, darker at the foot of the land. The oily sheen (`sheen.png`, cold grey-violet with a little bronze) shows only through a screen-space mask at the sun's specular point, so the glint slides over the seas and never the land as the planet turns. It is hidden under fog by a black copy of the fog's cover (`fogshade.png`).
- **The haze**: "fog-covered" (p13), "Thick Haze" (data). Banks of pale lilac fog in swirled coordinates, drawn out along the wind and curled by five slow eddies, turning faster than the ground (107.3 s against 143.9 s). There is a pale veil thickening toward the lit limb and no bright limb line.
- **Ghost light**: "ghost-like Xalians formed of spectral energy, with no corporeal bodies to speak of" (p14), "breathing life into the land of the dead" (p14). This is the night side only (a deep-night mask from the same sun). It is a faint, diffuse violet and cold-cyan glow in the fog's streaks, riding with the fog and revealed through a patch mask that drifts against the fog (one map width in 263 s), so it gathers and thins in different places.
- **The moon's light (signature event)**: "an unknown energy source erupted from its nearby ... moon" (p12); "all life that now entered the system would become its target" (p12); "the unknown weapon that is eradicating life on Phantiri" (p14); "its relentless assault" (p15). Every 63.7 s a band of cold light crosses the face from the east limb to the west in about 18 s. It is a second copy of the planet's own ground and fog, tinted cold by a multiply and screen-blended, seen through a soft window (a narrow core plus a wide faint fringe). The window lives in the lens's unspun coordinates, so it always crosses the visible face whatever the spin phase, and the lens curves it into a lune that follows the sphere. On the night side it shows the land beneath in pale light. Behind it a wider, slower window lets the ghost glow flare and settle ("harness this unknown energy", p14). There is no moon disc and no explanation. The first pass begins at t = 6 s.

## Choices

- Palette: warm bone-ivory land, near-black tar, cool lilac fog and air, faint violet and cyan ghost light (the site's ghost hue is #a886cf). It is pale and cold, distinct from Zolton's blue metal, Magmuth's red and black, and Saiphus's rose bands, and it does not rely on a red-green contrast.
- Sun at (-.78, -.32, .5), eased, soft (.06, .42): a curved terminator with a real night crescent. Relief is lit from the upper left.
- Height fields are float-blurred with wrap (no 8-bit terracing). Valleys and ranges come from fractal contours of warped fbm. The first build used single-octave ridged noise, which made closed rings (a "cottage cheese" look).
- Translucent maps (fog, ghost) use their own symbol (`veil_map`) clipped to exactly one map width. The kit's half-unit overlap drew the fog twice there and showed as a dotted bright meridian.
- The 600-px lens is regenerated in `textures.py` with zero displacement at 128 instead of 127.5 (see shared change below).
- The night limb stroke is masked by a smooth gradient along the sun axis. The night image's hard 512-px edge had cut the stroke into steps.

## What I checked

`check.py phantiri --tag r9 --turn 143.9 --times 10,12,14,16,19` passes: 15 animations, 31 ids, packaged 137 KB (markup 2 KB gz + pictures 135 KB). I looked at every round's sheet, the map sizes (48 to 150 px), the page at 1366 and 390, and full-size frames and crops of the sweep (t 10 to 19), the night side (brightened 2x), the north polar region, a land close-up, and the map wrap meridian.

Defects found and fixed along the way:
1. A lavender outline at coasts and escarpments.
2. Ring-shaped pits.
3. A dark double line inside the sweep: the core window's gradient ended in opaque black and overwrote the fringe in the mask, so it now ends in transparent white.
4. A fog wrap seam.
5. A stepped night limb.
6. A row fold at the lens equator.
7. A bright ghost blob at 48 px.
8. Fog polar stripes (the z-stretch was lowered).

## Still weak (honest list)

- The moon's light is clear on the night side but faint on the day side, where screening onto pale ground mostly washes out. At 48 px it is barely noticeable.
- The ghost trail behind the sweep reads as a soft lilac patch, slightly flare-like at 1000 px.
- At 1000 px the pale land and the pale fog are close in value, so a fog bank lying over land can blur the coast. At map sizes the land reads as land with dark seas.
- Two fog eddy eyes are bright, small swirls when they face the viewer. They are its own material but a little busy.
- The tar's sheen is subtle; most viewers will not notice it.

## Round 2 (orchestrator validation 1)

The shared fixes were picked up by re-running the textures: the kit's fine lens pass replaces my local lens rewrite, `map_image` clips translucent maps, and the night mask is no longer cut at the disc. I removed my local `veil_map`.

1. **Land and sea as one surface.**
   - Coasts are now broken (inlets and islets from fine noise) along some stretches and smooth and sweeping along others, from a blurred field.
   - The tar shallows lighten toward the shore through ash-silt tones over a shelf of varying width.
   - Cliffs are taller where the coast is cliffed, so their lee sides shade.
   - Low fog is drawn into the ground map: along coasts on both sides of the shore (only near large land, which removed a mist ring round islets), in the valleys and over the lowlands.
   - Relief now has plateaus, a second terrace level, escarpments, valleys and crags. The fibrous grain appears only in the forest patches.
   - The land's value is lowered to a darker bone and ash (about #8a8272 to #ada493).
2. **The sea's sheen.** It is a soft glint only near the sun's reflection point: a mask of radius 0.34 R at 0.55 opacity, low alpha, and none over the shallows.
3. **Thick haze.** The fog cover averages 0.27 (it was 0.09). The banks are larger and their edges thin into streaks. The shading is lighter (k 8) and the color a little darker lilac-grey, so the banks have body without chalkiness.
4. **The moon's light.**
   - It did render through the paused seek. It was simply too faint on the sheet and nearly absent on the day side.
   - Now the band adds a cold blue-white cast (a #6f86d8 fill at 0.45 inside the window) on top of the lit ground and fog copy. The core is 0.2 R wide and the fringe 0.5 R.
   - It moves at an even (linear) pace from the east limb to the west and holds full strength until it leaves the face.
   - It is faded at the limb with the screen-space limb mask, which removed a bright wedge where the band met the south pole.
   - At 150 px a band of colder light is visible crossing the face from t 10 to t 20.

Check `r10`: PASS, 15 animations, packaged 131 KB. I looked at `r10-sheet.png`, `r10-mapsizes.png`, `r10-moon150.png` (6 to 24 s at 150 px), the full frames r10-t14, t18 and t48, and crops of the land, an islet and the band's former pole wedge.

Still weak:
- The valley lines read a little like dark sinuous strokes at 1000 px.
- Two fog eddy centers are bright swirls when facing.
- The ghost glow near the night limb is a soft cyan-violet smear.
- When the band crosses the night side it lights the ground fairly strongly, which some may read as a shifted terminator for a moment.

## Round 3 (orchestrator round 3; independent reviewer scored round 2 at 5/10)

1. **Limb.** My dark night-side stroke and its gradient mask are removed. `textures.py` was re-run for the new `sun()` output. At 4x, the lit top limb and the night right limb (`k-toplimb.png`, `k-rightlimb.png`) show no beads and no inner ring; only the kit's thin air rim on the sun side remains.
2. **Ghost light.**
   - `spectral.png` is now built from the fog itself: it scales with the fog's cover (absent where the fog thins to show the ground) and is broken into wisps along the fog's fine streaks.
   - Its tone is dim, cold and desaturated (#94a6b4 to #a49cba, alpha up to 0.55), night side only, and faded at the limb. The flare behind the moon's light now uses the same map through a screen-space band.
3. **Coasts and relief.**
   - Coasts are ragged everywhere (two noise scales, more broken in places), with a narrow 0.0025 edge.
   - Cliffs are sharper and taller where gated. Relief k is 30 on a float field blurred only 0.35 px, so cliff faces light on the sun side and shadow opposite.
   - The coastal mist ring and the bright silt band are gone; the shallows are a narrow, faint brown depth inside the tar.
   - Inland, the rolling relief is lowered and sharp ridge crests and crags are added at 4 and 11 cycles.
4. **Islets.** Land components under about 3600 map px are sunk into open tar (deep enough to leave no shallows ghost). Lakes under about 1600 px are filled. The rest are ragged with no rim.
5. **The moon's light.**
   - It is now a band on the sphere: a plane n.p = d (n = (.8, -.28, -.48), tilted away from the viewer) swept from d = .93 to -.8 over 18 s.
   - It is drawn as a screen-space mask of nested ellipse strokes. Each is the projected circle, clipped to its arc on the visible hemisphere and placed at offsets of d, sharper ahead and softer behind, under one 6 px blur.
   - Its edges curve with the sphere everywhere.
   - What it lights is the planet's own ground and fog with a weaker cold cast (0.18), so land and fog brighten more than the dark tar.
6. **Dreadscape.** Two regions, centred automatically on the broadest stretches of land, are a paler ashen ground with a fine combed grain.
7. **Tar.** There are slow slicks at two scales, faint brown depth over narrow shelves, darker wet tar at the cliff foot, and the sheen only at the glint.

Check `r11`: PASS, 66 animations (the band's ellipses and clips), packaged 137 KB.

Looked at:
- `r11-sheet.png`, `r11-mapsizes.png`
- `r11-moon.png` (6 to 24 s)
- crops: `k-toplimb.png`, `k-rightlimb.png`, `k-land.png`, `k-ghost14.png`, `k-t3.png`, `map-dread.png`
- `q-band.png` (the band before and after the blur)

Still weak:
- The Dreadscape's grain reads more as a fine stipple than as ridges at 1000 px, and it is only a mild difference at 150 px.
- The band adds one blur filter and a second lensed group (the ghost flare), which costs playback time.
- Fog eddy eyes are still bright swirls when facing.

## Round 4 (orchestrator round 4; second reviewer scored round 3 at 5/10)

Changed the approach for the land: it is carried by albedo and pattern, not by lumpy relief.
- **Land tones:** a broad regional shift (greyer and darker here, paler and warmer there); mottled plains; pale ash and bone in wind streaks, in a swirled wind coordinate; darker rock on ridges, cliffs and scarp faces; soft drainage and fracture lines.
- **Relief:** small-lump relief cut to about a third. A few long, gated scarps (steps of a low-frequency field) and the coastal cliffs are the only bold relief.
- **Sea:** a dark grey-violet (#24212b to #3a3542) with depth, and slicks at two scales. The land's average value is lowered, so the two sit closer.
- **Coasts:** a few pixels of tar flats in a tone between sea and land, a cliff shadow cast down-sun onto the sea, and low fog lying across coasts in places, plus in valleys.
- **Dreadscape:** two large regions on the broadest land, with grey ash fields and bleached bone in long wind-drawn drifts. They can be found at 150 px as paler streaky ground.
- **Moon's light:** no colour of its own. The ground and fog are screened over themselves (a near-white multiply), so fog tops and land brighten strongly and tar barely. Edges are blurred 14 px and the trailing edge is the longest.
- **Limb:** I dropped layers one at a time. The bright arc came from the kit's air rim under its fixed diagonal sun-side mask, which leaves the lower-left and right limbs lit on this world, so the air, haze and veil now use my own mask along the sun's axis. Note that the old dark stroke was already gone.
- **Ghost light:** spread through all thick night fog along its wisps, at a lower peak (0.42) and with a gentler patch mask, so it is never one blob.

Check `r12`: PASS, packaged 134 KB.

Looked at:
- `r12-sheet.png`
- `k12-continent.png`
- `k12-band3.png` (t 12, 16, 20)
- `k12-band150.png`
- `k-nightlimb.png`
- `k-dread40.png`
- `k-ghost3.png`

Still weak:
- On the day side the moon's light is now subtle (pure brightening of already-lit pale fog); it reads clearly only from the terminator inward.
- The land still has a visible crisp torn coast where no fog lies over it.
- The fine texture near the lower-left limb was not given its own limb fade (item 6); the stretched cells came from the old crag relief, which is gone.

## Round 5 (orchestrator round 5; third reviewer scored r12 at 4/10)

1. **One surface.**
   - The relief now comes from one height field that is zero at sea level and runs continuously through the coast.
   - Sea and land blend over about 2.5 map px (the width is set from the field's own gradient at the shore). The sea's colour runs deep to shallow to flats to land.
   - Removed every edge-derived term: the cast cliff shadow (a shifted mask minus the mask), the coastal mist band (a blurred mask times its complement), the scarp-edge rock line, and the cliff term's rock tint at half strength.
   - Coastal cliffs are now rarer, lower and only lit by relief.
2. **Seas** are tar-dark grey-violet (#18161d to #2e2a34), clearly below the land.
3. **Rivers:** the fracture lines are gone. Valleys are now faint tonal channels (at most 14 percent, blurred 2.5 px). The worm lines were in fact the scarp steps' lee shading; the steps are now three times wider and lower, with the relief shade floor raised to 0.8.
4. **Double limb ring:** dropping layers one at a time showed it is the kit's `air_rim`. Its faint night-side remainder makes a lit ring just outside the night limb, so the disc edge reads as a dark inner arc. I now use the kit's `air_rim` and `haze` but wrap the rim in my own mask along the sun axis. The local `-sa` mask is otherwise gone.
5. **Square notch:** no longer present at t14 (crop `k13-notch.png`).
6. **Moon's light:** a sharper leading edge (4 px blur on the core, a dense front stroke), a cool multiply (#b8c4dc), and a screen at 0.6, which lifts the night by about a third. It is a modest cold brightening by day.
7. **Ghost light:** a faint glow inside the fog's filaments, normalized so no filament outshines the rest (alpha up to 0.3). The single bright speck at t0 is now a faint diffuse glow.

Check `r13`: PASS, packaged 130 KB.

Looked at:
- `r13-sheet.png`, `r13-mapsizes.png`
- `k13-coast1.png`, `k13-coast2.png`
- `k13-limb0.png` (3x brightness), `k13-t0.png`
- `k13-worm.png`, `k13-notch.png`
- `k13-band.png` (t 12, 16, 20)
- the drop test sheets in `C:\tmp\ph\`

Still weak:
- Coastlines are still clear-cut shapes in plan, just without a rim.
- The land interior is soft.
- On the day side the band is only a mild brightening.
- A very faint light hairline remains on the night limb at 3x brightness.

## Round 6 (my pass before Nick's review, 2026-10-12)

1. **Islands as cut-outs.** The pale Dreadscape against the dark tar had a crisp coast and a pale halo of coastal mist, so each island read as a paper cut-out. The shore blend is wider (about 7 map pixels, was 2.5), the land darkens toward the coast where it is tar-soaked, the tar flats are wider, the coastal mist is mostly gone (valley mist stays), everything that changes at the coast (tone, relief light, cliff rock) is softened over a band either side of it, and the land is 10% less bright. The land now grades into the sea.
2. **Moon's light as a stripe.** Its leading edge was crisp, so it read as a stripe across the planet. Its blur went from 4 to 11 (the trailing glow 14 to 18) and its strength from .6 to .45: a soft pass of cold light.

Check r22: PASS, 128 KB packaged. Seen but not changed: a faint hairline at the night limb (about 3 levels brighter than just inside), from the kit's night overlay fading over the disc's last half unit; it is a kit-wide fix that means re-running every world's textures, so it waits for the end of the review.

## Round 7 (Nick, 2026-10-12)

The ghost light on the night side "looks more like a defect in the dark side overlay". Removed, with its pictures (130 to 98 KB packaged); the docstring lists the ghosts under "not drawn". Check r23: PASS.

## Round 8 (Nick, 2026-10-12)

The moon's light: Nick asked what the sweeping glow was, and ruled that the planet is a demonstration, so the event must either read plainly or go (making it rare would mean no one sees it). With no source in the frame it read as a lighting effect, and the history keeps the weapon unexplained, so drawing an obvious weapon would invent canon. Removed, along with its demo cards. Phantiri is now the fog-covered Dreadscape over tar seas, turning. Check r24: PASS, 95 KB packaged, 4 animations.
