# Poseidas living planet: review log

The water world, built on the shared planetlib and svgkit from a copy of Saiphus's three files. The quotes and paragraph numbers are in build.py's docstring.

## Round 1 (2026-10-09)

What is drawn, and the quote behind each:
- **The drowned world** (p1, "submerging most of its land and leaving only a small dotting of secluded islands"; p9, "a global ocean that slowly covered nearly all of its landmass"; data, "Mostly Ocean, Scarce Sandy Islands"). One height field gives the deep navy abyss, the old "temperate continents" as paler blue shelves, their ranges as broad shallows (blurred swells, not lines), and the highest knolls (the top 0.14 percent) as small sand islands with turquoise lagoons. The floor's relief shows faintly through the shallow water.
- **The blue-white jewel** (p2). The palette is only blue water and white cloud. The sun's glint on the sea is a soft, broad, screen-blended sheen on the sun side, drawn under the cloud.
- **The planktonic soup** (p4, "a vast planktonic soup that stretched hundreds of kilometers across"). It is a blue-green tint in the water, in patches and filaments drawn in the currents' swirled coordinates (4 gyres and about 80 eddies). The same coordinates carry the water's tone, so the soup curls with the sea.
- **Storms** (p9, "intense storms and hurricanes ... ravaging cyclones, ferocious squalls"; p4, "a vicious storm season in Poseidas's distant polar regions"). There are three hurricanes, each with two logarithmic spiral bands mixed into the cloud's own noise and a small, half-clear eye. Ten lows crowd the storm tracks toward the poles, and the subtropics are clearer. The cloud casts a shadow on the sea and turns faster than the sea (93.7 s against 127.9 s).
- **Algae blooms** (the signature event; p4, "When the current from Poseidas's poles met with the planktonic soup ... a supermassive toxic algae bloom"; p11, "seen from space"; p5, "occasional smaller blooms"). bloom.png is the soup's own material, much denser and milkier, made of ridged filaments that wrap the same eddies. There are four mid-latitude sites. Each one fires once per sea turn: a soft luminance-mask window opens from where the water wells up, spreads east with the current for about 34 s, holds, then dies back by 60 s. Each is timed so its site faces the viewer at the peak.
- **The deep cities at night** (p12, "its underwater cities now serve as centers of commerce and science"; p11, "deeper and deeper beneath the ocean"). Fourteen clusters over the drowned shelves give a heavily blurred, faint blue-green glow, shown in deep night only, dimmed under passing cloud by a dark copy of the cloud map, and faded before the limb.

Choices: the sun is far and pale, from the upper left (-.74, -.36, .52), with a curved, fairly soft terminator. The air rim and haze are blue. The kit's bright hairline was dropped (at 3x it read as a cut-out edge) for Saiphus's dark night-side stroke only. That stroke is masked by its own `limbnight.png`, which extends past the disc. The kit's night mask stops at the edge in hard pixels and stepped the stroke into a dotted line. The night image is clipped to the disc for the same reason.

Fixed along the way: thin ridge chains drawn as bright neon lines (now broad blurred swells); closed-loop "rifts" that read as drawn rings (removed, with their quote); hurricanes that looked like small white pinwheel icons (now larger, ragged bands that merge into the cloud); a black bead in a hurricane's eye; blooms as flat pale boxes (now made mostly of filaments with a frayed edge); a glint that looked like a white ball (now soft and dim); islands too large and too yellow (now fewer, smaller and muted, with a soft shore); city lights that looked like beads (blurred wider and dimmer); and blooms hidden under the polar storm cloud (moved toward the clearer mid-latitudes).

Checked: check.py r6 passes, with 36 animations and 134 KB packaged. I looked at the sheet across a turn, the frames at the bloom times (8 to 56 s as a strip, 54 s full and cropped), night-side crops of all twelve frames, 3x crops of the limb and of a hurricane, the map sizes, and both page widths.

## Still weak

- The lens's fine displacement grain tears the fine streaks of a hurricane's arms into one- to two-pixel vertical steps. This shows at 3x and faintly at 1:1 on the 1000 px render. It does not change with softer cloud, so it comes from the shared lens, as noted for Saiphus's band edges.
- The glint is a soft grey-silver smudge. It reads as glint to me, but some may take it for haze.
- The mid-latitude lows have a brushy, painted swirl. One frame (t ~64 s) happens to arrange two hurricanes and a cloud mass into a face-like layout.
- A lit sliver of the disc's haze shows just inside the dark stroke where the terminator meets the limb (upper right). It is subtle.

## Round 2 (2026-10-09, orchestrator validation round 1)

- **Lens tearing.** I re-ran the textures to pick up the kit's new `lensfine.png`. The hurricane arms no longer step.
- **Cloud wedge at the top of t54.** The cause was the east-west stretch: the noise scales the sphere's z by up to 5 (clouds) or 3 to 28 (water, soup, blooms, slicks). Near a pole z hardly changes with latitude, so the stretch draws features into spokes pointing at the pole. A new helper, `zs()`, eases every stretch back to isotropic from latitude 0.75 to 1.2 rad. I checked the top edge at 10.7, 21.3, 54 and 117.2 s; no straight-sided wedge is left.
- **Angular shelves.** The value-noise contours had straight runs. The continents now get a second, finer domain warp. The shelf is graded from a float-blurred depth (4K) plus a small noise waver, and the shallows from a blurred depth with their own waver. In the flat map and at t54 the shelf edges are rounded and organic.
- **Glint.** It now has a tight warm-white core (n·h to the 900th and 260th powers) inside a soft cooler halo, at the Blinn half-vector of the sun I use. The image is masked by a luminance mask bent onto the sphere with the sea (`glintsea.png`): open water broken into slicks and wind lanes along the currents, dimmer over reefs, nothing on islands. A dark copy of the blooms (`bloomdark.png`) dims it further under the same window while a bloom is open, and cloud covers it.
- **Blooms.** The peak opacity is down from .8 to .62 and the filaments are softer (power 3, float blur 1.3K). They now read as colour in the water.
- **Size.** The extra maps pushed the package to 153 KB. Cloud shadow is now 512 wide, the city glow is 256 wide in one colour (its shape is all in its alpha), and the glint mask is 384 wide. Total: 142 KB.

Checked: check.py r7 passes. I looked at the sheet; crops of the top edge at four times; the glint at 0, 21.3, 53.3 and 85.3 s (broken by slicks, hidden by the hurricane at 53.3); the bloom at 54 s; the shelves at t54 and in the flat map; the night side at 42.6 and 106.6 s; and the map sizes.

Still weak:
- Thin cloud streaks lie along the limb near the poles. This is the lens's own compression of high-latitude cloud, not a stripe in the map.
- At 48 to 96 px the glint is a small warm spot. It reads as sunlight to me, but it is a bright point in a dark sea.

## Round 3 (2026-10-09, orchestrator round 3; reviewer 5.5/10)

- **Islands.** They were flat cream cut-outs on cyan halos. Now there are fewer and smaller (top 0.05 percent of the height field). The sand is a dull tan-grey with low scrub inland, lit by gentle unclipped relief. The clipped relief had split each island into a lit facet and a dark facet along a straight line. The coastline gets blurred fbm noise near the waterline, and the height field is float-blurred (1.4K) so no value-noise contour runs straight. The shallows fade from the shelf blue to a turquoise at the beach through a broken reef band, with no ring.
- **Glint.** The tight core is gone. It is now a broad lobe (n·h to the 28th, 8th and 110th powers, all gentle). The sea-only mask breaks it by current slicks and long wind lanes (contrast .12 to 1). Cloud and open blooms dim it. It has no shape left.
- **Hurricanes.** The sea was never warped by them. The dark arcs under them were the cloud shadow: thin streaky cloud cast thin dark streaks. The shadow is now 3.5K-blurred and weaker. Each storm now has a dense central overcast with a ragged edge, a small eye only partly clear, and two thin feeder bands wound nearly twice round (a log spiral), broken up by cloud cells. The noise is wound less hard, and the cloud blur is .5K. On the way there, four-armed bands read as a pinwheel and once as a swastika-like shape. Two tightly wound arms fixed it.
- **City glow.** It is now 64 settlements of faint scattered points along the drowned shelves' edges, joined by faint threads along the shelf break. The sea's texture breaks the light, and a light wash spreads it. The cloud shadow map now does the dimming under cloud (cloudshade.png removed).
- **Limb.** I draw my own air rim, masked by `limbday.png`, a sun-lit mask that extends 1.1 radii past the disc. The air glow now fades with the light. The dark night stroke is gone, and the night image stays clipped to the disc. The edge on the night side shows no line and no sliver.
- **Blooms.** The colour is now a sickly algal green-teal to dull olive (blue and olive differ in luminance, not red against green). Each of the four has its own length, width, tilt and noise slice, drawn out along the current. The streaks are crisper inside a softer whole.

Checked: check.py r8 passes at 142 KB. I looked at the sheet, the map sizes, and crops of islands (t0, t11.6, t94.7), hurricanes (t0, t54, t94.7), glint (t21.3, t74.6, t106.6), city glow (t32.7, t0, t94.7), the night limb (t0, t53.3, t94.7) and blooms (t54, t94.7).

Still weak:
- At 96 and 150 px the largest island can still show as a small warm fleck against the blue.
- The hurricanes are bold, clean spirals. They read instantly, but they are more graphic than the rest of the cloud.

## Round 4 (2026-10-09, orchestrator round 4)

- **Hurricanes.** They were stamped two-armed pinwheels, brighter than all other cloud. Each storm now has its own stage, set in its CYC entry:
  - a mature storm (size .26, a small partly clear eye, wound tight);
  - a forming storm (size .32, no eye, loose, mostly one long band);
  - a young storm (.2).
  
  Each is a comma: one main band spiralling in, heavier on one side and trailing off into the surrounding cloud through a wider swirl (r × 1.7), a weaker second band, and a broad, soft, lopsided overcast. The bands are broken by the same cloud cells. Cloud colour now comes from density capped at its 97th percentile, so storms are no whiter than other thick cloud.
- **City lights.** They are now 12 settlements of 6 to 14 lights each, in tight clusters on the shelf edges below latitude 1.0 rad. They are warm white (#e6e2cc) instead of teal, at alpha .34 or less with a lighter wash. At 1000 px a few sparse clusters show; at 150 px they are almost gone.
- **Kit changes.** I rebuilt everything. At 4x the night limb has no line; the day limb shows only the kit haze's soft brightening at the edge.

Checked: check.py r9 passes at 132 KB. I looked at the sheet, full-size crops of the mature storm (t32) and the forming storm (t64), the night side at 42.6, 106.6 and 0 s, and 4x crops of the limb at four points.

Still weak: the mature storm's bands still show a brushed, streaky texture at 1000 px. That comes from the swirl winding the noise; it now reads as wind-drawn cloud rather than a blur filter.

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit. The hurricane lumps were value noise thresholded raw, which read as faceted low-poly cells at 1000 px; they are now blurred in float before the threshold, so the polar-envelope storms read as billowy cloud. Blooms are now carried by their filaments (a solid core read as a flat leaf shape), lower in opacity, with a soft haze of colour round the streaks. Passed validation.

## Round 5 (my pass before Nick's review, 2026-10-12, under his rule that every feature must read plainly or go)

1. **Hurricanes as cotton balls.** The storm cover was the spiral envelope times strong, sharp cumulus lumps, so the hurricanes looked like heaps of cotton balls with dark holes between them. The lumps are now blurred twice as much, lower in contrast, and modulate the cover far less: a smooth wound spiral round a clear eye.
2. **Islands as diamonds.** Islands a few map pixels across took the map grid's diamond shape, half lit and half dark, and read as tan stickers. The land mask is blurred more, drawn at half strength in a paler sand, and barely shaded: a pale fleck in its turquoise lagoon.
3. **Blooms nobody could find.** At half strength in a dark teal the blooms were invisible. Their material is now built mostly from its filaments at full strength, in a milky turquoise to chalky pale green that is lighter than the sea (it reads by brightness, not hue alone), at up to .9 alpha: bright swirls in the water, like a plankton bloom seen from orbit.
4. **Deep cities removed.** A faint glow under the night side's water would read as a defect in the night, the same failure as Phantiri's ghosts.

Check r33: PASS, 102 KB packaged.

## Round 6 (2026-10-12)

The hurricane eye was fully clear with the cloud's shadow in it and read as a black pinhole, worst at map size. It is now a little wider and thinly clouded (clearing .55, was .8): a soft blue-gray dimple. Check r34: PASS, 103 KB. Nick approved Poseidas.
