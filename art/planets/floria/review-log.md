# Floria review log

## Round r11 (orchestrator round 3 fixes)

- **Valleys.** They are no longer narrow, drawn lines. Each valley's center line is kept only if it is long enough, encloses no loop, does not turn back on itself (a line much longer than the span it covers is a hairpin and is dropped) and does not cross the map's wrap. The line is then blurred wide (9 map px for main valleys, 5 for tributaries) into a broad, shallow depression in the height field. Its own relief light shades it, one bank lit and the other in shade, and it tapers out where its gate fades. The canopy darkens only slightly at the floor (0.14), and the marsh channels that continue the valleys are soft and faint. There are fewer of them, and the hairpin is gone.
- **Cloud wedges.** The east-west stretch of the cloud noise eases back to even toward the poles (`even` = smoothstep over 0.55 to 1.15 rad of latitude), as Poseidas does. The swirls are gentler, because tight swirls sheared the cloud into straight filaments. Full-size crops of the southern systems show no straight edges.
- **Large systems.** They are shaded from a softened heap field (relief k 14), so the heaped tops are lit and the flanks shaded. The edges thin smoothly, with the forest showing through. The cloud shadow now falls down-sun of the cloud, offset 3 to 5 map px, and only where the cloud is not, so it no longer blotches the cloud's interior.
- **Seam hairline found and avoided.** The kit's new exact clip of translucent maps leaves a faint hairline where the two copies meet, and it showed through thick cloud. The map itself is continuous: the difference between its first and last columns is the same as between neighbouring columns. Since the weather has no fixed place on the ground, `textures.py` turns the cloud and shadow maps so that the wrap meridian falls where the sky is clearest. What remains is a little cloud south of about -68 degrees, where the line is very short. **This is a kit issue other translucent maps may show.**
- Checked: r11 sheet, map sizes, and full-size crops of clouds (t23.9, t47.9, t131.7, t0) and valleys (t83.8, t95.7). check.py r11 PASS, 19 animations, 113 KB.


## Round r10 (orchestrator round 1 fixes)

- **Infestation no longer a sticker.** The fungus maps are now the canopy's own color (`FOREST_COL`) with its luminance kept and only the hue shifted: a dull olive-ochre to olive-brown at the front, a muted grey-mauve in the oldest part, mixed at about 0.7 so the crowns and relief show through unchanged. No rim: the front-brightening term is gone, both maps are soft-edged, and the threshold sweep is softer (`SHARP` 2.4). At 150 px it reads as a brown-mauve stain in the forest (checked on a map-size render at 121.7 s).
- **Large-scale land.** History check first: p2 calls the old continents "featureless continents of smooth rock", washed "smooth" by the deluge, so I drew no ridged mountain ranges. The land is broad upland swells, plus lines of the tallest groves along them, cut by a branching valley network. Main valleys run long, tributaries reach out only near them, valleys end rather than close, and their floors are wetter and open into marsh near the basins. All of it is shaded through the canopy as a float-blurred height field, k 19. The basins have their own lit swells and hollows, broad moss flats on the rises, reed belts round their edges and darker deep middles, so they read as lowland, not sea. Forest value follows the land: dark in valleys, lighter on swells. The lime tops are toned down so value carries more than hue.
- **Climate by latitude.** The hot middle is darker and wetter (basins reach a little higher there). The cooler latitudes are duller and bluer. The polar swells are paled toward a frosted grey-green, justified by the data's "Temperature Low" of -4 C.
- **Clouds.** Higher coverage over the wet basins (humid heaped systems), stronger heaping relief (k 16) and a little more opacity; they show at 150 px.
- **Kit.** Re-ran `textures.py`, so `lens()` writes `lensfine.png` and `sun()` the new night mask; the limb steps are gone.
- Checked: r10 sheet, map sizes at 0 s and at an event time (121.7 s), one infestation's sequence at 84, 88, 95.7, 104, 112, 121.7, 124 s, full frames at 65.6 and 121.7 s, and crops of the stain. check.py r10 PASS, 19 animations, 118 KB packaged.
- Still weak: the main valleys read as narrow dark winding trenches at 1000 px (one forms a hairpin loop); the site at 95.7 s is partly under cloud for much of its run; the marsh grain is finer and softer than the forest's.

## Round r9 (first report)

## What is drawn, and from which quote (planets.json, Floria)

- **The canopy.** "a world of verdant green, so thick no body of rock nor water could be identified from orbit" (p7); the World Trees "covering what seemed like the entire world in a sphere of massive interwoven branches" whose "canopies covered the breadth of cities" (p8). The whole world is forest: groves rising and falling over hundreds of miles, shaded as a float-blurred height field lit from the upper left, with two scales of Voronoi crowns on the sphere as a fine lit pile. A city-sized crown is below a pixel on a planet this size, so the crowns are texture and never icons. Whole regions lean blue jade or moss gold (different kinds of World Tree).
- **The wetlands.** "marshy wetlands and abundant forests" (p8), on a world once "shallow oceans dotted with featureless continents of smooth rock" (p2) until the trees' "deep roots drained the world of its water" (p8). The old sea basins are the wetlands now: lower, darker sedge with brighter moss flats and olive-bronze reed beds, faint dark channels hidden under the growth, forest hummocks standing in them, a thin mist. No open water anywhere, per p7.
- **The weather.** The planet's "meteorological patterns" (p1), and the oceans held in the trees "to be moderated and disbursed amongst the grand forests" (p8): heaped humid cloud and veils, gently swirled, on a faster spin (109.3 s) than the forest (143.7 s), with a soft shadow map on the same spin.
- **The star.** "the immense heat of Floria's star" (p8): a warm-white multiply light, the eased curved terminator from the playbook's default direction, a wide soft dusk.
- **The infestations (signature event).** Settlement "was met with herds of crazed, stampeding, plant-like Xalians, freakish overgrowths of forest and jungle, and massive infestations of toxic fungi. It was almost as if the planet of Floria had come alive" (p9). Four sites in the high forest, each once a turn while it faces the viewer: a sulfur-ochre blight takes the canopy crown by crown along its own runners and through the shaded hollows between groves, a bruised violet rot follows it in about 9 s later, holds, then fades as the forest closes over it.
- **The night.** "lack of infrastructure or civilization" (p10), "the dark underforests" (p9): a dark night side with no lights.

## Choices and why

- **Not Earth.** No ocean, no blue: the world is green from pole to pole, the contrast is bright lime and jade forest against deep sedge basins, the air rim is a pale green-gold. For Nick's colorblindness the forest/marsh split is carried by luminance and texture, and the fungus by luminance (pale ochre) and the blue axis (violet), not by red against green.
- **The event is material, not a window.** The first round revealed the fungus through growing ellipses and read as a grey disc. Now `textures.py` writes each site's growth field (`grow<i>.png`, 1 at the heart, 0 past its farthest runner, cropped around the site) and the build sweeps a threshold through it with an animated `feColorMatrix` inside the mask, so the blight spreads along its own fingers and nothing round ever grows. The fungus maps (`fungus.png`, `rot.png`) are the canopy's own color and crowns, discolored and lit by the same relief, at partial strength so the crowns show through.
- **No coastline.** The forest's height ramps over a wide blurred margin, the marsh is a mosaic with forest hummocks, and the margin tint is faint, so the basins read as lowland, not sea.
- **Limb.** A humid world: no bright hairline, only the dark night-side stroke (as Saiphus).
- **Cost.** 19 animations; 104 KB packaged (markup 2 KB gz + pictures 102 KB).

## What I checked (check.py r9 PASS; images opened)

- Sheet of twelve frames across the 143.7 s turn plus the event times 10.5, 65.6, 95.7, 121.7 s: an infestation is spreading or standing on the facing side in most frames, each fades before it reaches the terminator.
- A sequence at 84, 88, 95.7, 104, 112, 121.7 s: faint ochre fingers appear, spread, violet follows, it fades; the next site starts on the left.
- Enlarged crops of the infestation (crown-by-crown blight, lit, no hard outline), the marsh (textured, no contour lines, no cracks), both polar caps (no stripes), the wrap (no seam seen).
- Map sizes 48 to 150 px: a green world with lime and dark jade regions and clouds; the infestation reads as a small pale stain at 150 px.
- Demo page at 1366 and 390 px: no console errors, no sideways scroll.

## Known weak points

- The night-side limb stroke shows small stair-steps at 1000 px near the top of the disc. Saiphus shows the identical steps: it comes from the kit's 512 px `nightmask.png` masking the stroke, so it is a shared issue, not Floria's.
- An infestation can sit under a cloud for part of its run (the weather is on its own clock); I left this, as it is the weather passing over.
- The marsh is the least detailed surface at 1000 px (soft mottling and a fine grain); it reads as dark lowland growth, but a closer look rewards less than the forest.
- At 48 px the infestation is a speck at most; the planet reads on color and pattern alone there.

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit, then: crown relief and gaps much gentler (they read as moss or bubble wrap), muted lime tops, marsh relief and mist lowered (a grey mist read as holes in the planet), firmer cloud edges (a wide thin veil read as grey fog over the basins), clouds off paper white, and the marsh sheen made faint (a broad bright sheen greyed every basin). At sheet scale it now reads as a forested world with dark wetlands, weather and sick stands. Passed validation.

## Round 5 (my pass before Nick's review, 2026-10-13)

1. **Glass rim.** The kit's limb haze in Floria's pale green on the dark canopy read as a glass rim round the lit edge. It is now a mid green (#8fb88a), so the haze softens the edge without drawing a band.
2. **Sandpaper canopy.** The crowns are about a map pixel across, so at full size they shimmered as a fine sandpaper grain. The per-crown tint and the gaps between crowns are at half strength, the marsh grain likewise, and the finest scale of the finished canopy is softened by 60% (groves, clumps and gaps kept).

The infestations read as sickly grey-mauve stands spreading through the forest; left as they are. Check r20: PASS, 118 KB. Krystos approved by Nick the same day.

## Round 6 (Nick, 2026-10-13: "the animation feels a little jumpy")

Measured against the other worlds in Chrome (stepping the clock and timing each frame): Floria's slow frames were about twice Krystos's, and removing only the infestation layers brought it back in line. The fungus and rot were two whole map layers, each under an animated mask, drawn over the entire planet every frame though they only ever show at four sites. Now:
1. **Patches, not map layers.** The fungus and rot maps are cut down to the four sites' boxes and drawn only there.
2. **Stages, not a filter.** The spreading front was an animated color-matrix threshold on each site's growth field (eight filters re-run every frame). It is now five pre-thresholded stages per site fading in one after another, which looks the same.
3. **Off between events.** The fungus group is switched off (display none) whenever no infestation is running.

Frame times (slowest tenth): 16.7 ms before, 12.5 ms after; the look is unchanged at the event frames. Check r21: PASS.
