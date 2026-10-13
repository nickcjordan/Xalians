# Krystos review log

## What is drawn, and from which quote (planets.json, Krystos)

- **Frozen ocean** (about 60 percent of the world): "The oceans froze over and the plants died out, turning a planet of once vibrant blues and greens into a white winter wasteland" (p6); terrain "Snow Covered Permafrost, Frozen Tundra" (data). Pack ice: broad regions of snow-covered floes and of old blue ice swept bare, the boundary between them decided floe by floe (angular, as pack ice looks; soft blotches read as cloud), faint pressure-ridge seams along floe margins, each snow-covered floe a shade of its own.
- **Buried islands and ice crystal peaks**: "beautiful islands" (p1), "took to the icy peaks, tunneling into the mountains" (p9), "Ice Crystal Peaks" (data). A ridged multifractal (each octave weighted by the last) on the islands' spines: dark blue-grey rock on steep faces, snow in valleys, faintly cyan ice on crests; low tundra with its own small ridges. Islets under ~9000 map px and pools of sea inside islands are removed (they read as blobs with pits and blue blots).
- **Impact basin**: "a supermassive asteroid ... rammed into the planet" (p5), "The catastrophic impact event instantly shattered the once idyllic paradise" (p6). One basin of radius 0.42 rad: a broken, gapped ring of mountains (the ranges' own material), a refrozen floor tinted pale blue that fades out gradually over ice and rim alike (no drawn shore), grey-violet debris dusted round it, pack ice beyond shattered into small floes.
- **Algae under the ice**: "An explosion of oxygen-producing algae deep beneath the ice of Krystos' frozen oceans" (p7): a faint turquoise cast in the bare ice in some regions.
- **Cold sun and ice sheen**: "blotting out the sun and all warmth that accompanied it" (p6): pale cold light, shadows tinted blue rather than grey. A gloss map (bare ice, basin floor, crest facets) shows through a soft screen-space spot at the sun's mirror point, so smooth ice brightens as it turns through it.
- **Weather**: "winter storms" (p7), "an eternal meteoric winter" (p6): thin translucent veils and streamers of snow cloud stretched east-west, a few curving fronts with a gentle comma at the head (deliberately not Zolton's wound cyclones), faint blue shadows. Own spin, faster than the ground.
- **Blizzards (signature event)**: "callous blizzards, piercing ice storms" (p12). `blizzard.png` holds the same cloud thickened into a deck at four sites; a soft mask window opens at the west of each site, widens, runs east with the wind and thins (34 s), once per cloud turn, timed to be at its height while the site faces the viewer.
- **Night lights**: "several high-security prison complexes" (p8), APEX's "warehouses in remote regions of the tundra" (p10), "a massive cold storage facility" (p11): 16 faint diffuse clusters on low tundra, prisons warm amber, APEX sites cold blue-white, shown only in deep night and faded before the limb.

## Choices

- Palette: snow white-grey, cerulean bare ice, lavender-grey tundra, blue-grey rock, blue shadows. Distinct from Zolton's dark slate. The blue vs amber axis is the only hue contrast in the lights.
- Sun `(-.7, -.3, .65)`, eased soft terminator, night `#050a18`. Air rim pale cyan; no bright limb hairline (only the dark night-side stroke), as on Saiphus.
- Spins: ground 143.3 s, cloud 117.9 s. Blizzards at about 12.6, 49.8, 66.7 and 83.6 s.
- 37 animations; packaged 109 KB.

## Checked

`check.py krystos --tag r9` PASS (and r9b with a blizzard sequence 69 to 101 s). Looked at: the sheet, map sizes (48 to 150 px), wide and phone pages, full-size crops of the basin (t0, t119.4), the blizzard at its height (t12.6, t83.6) and across its life (69, 76, 83.6, 92, 101), and the night side brightened 2.5x (t23.9, t95.5, t131.4). Fixed along the way: a crisp arc from a hard step in the ejecta term, the basin reading as a blue pool, confetti floes, cotton-puff clouds, embossed islet blobs with pits, beads in the glints and the lights.

## Still weak

- Lowland island plateaus still have a slightly smooth, plaster-like quality next to the sea ice at 1000 px.
- The blizzards are calm and legible over the blue ice but quiet over white snow; they are streaky decks, not dramatic.
- The ice sheen is subtle; most viewers will not notice it as a separate effect.
- Night lights rarely show: the sun leaves only a thin deep-night crescent.
- The basin reads as a ring of ranges with a pale floor; at 48 px it is not identifiable as an impact scar.

## Round 2 (orchestrator fixes, tag r10)

1. **Island rims and glows.** Measured, not guessed: a 3 px blur "snow blanket" spread mountain height out over the sea ice, so every coast had a lit rim on one side and a shadow on the other; then a snow floor turned islands into plateaus ending in a cliff. Now land and ice are one continuous height field (T), mountains ramp in from zero at the shore, valleys are floored from the snow level up (soft max), so there is no step at any coast. Measured shading in an 8 px band off the coast: 0.96 to 1.03 (flat). Ragged shore from two-scale noise on T; snow drifts tongue out onto the shore ice only in patches. Islets and pools removed by labelled area.
2. **Plaster ranges.** Replaced with two anisotropic ridged-multifractal families (a turned frame squeezed on one axis, stretch 1.9 and 1.6) mixed region by region, plus a range-height variation: chains of sharp ridgelines, lit faces and blue far sides through the cold shading, valleys filled smoothly with snow, rock only on steep exposed faces.
3. **Night-side ring.** Removed my 3.6 wide stroke; textures re-run so `sun()` writes the new night image. Checked t30 at 4x: no ring.
4. **Low-poly floes.** Two Voronoi sets (260 great floes, 5000 broken floes, chosen by region and near the basin) with a two-scale warp scaled to floe size; tone set by region with a small per-floe shift; leads a consistent blue-grey on every margin. Reads as a network of irregular leads in the pack.
5. **Blizzard.** New material: billow noise (1 - |fbm|) heaped behind a lumpy leading edge bowed east, relief-lit hard and shaded cold, trails streaming west, outline dissolved by its own grain, shadow on the ice; window gradient firmer.
6. **Basin.** Rim nearly whole (gaps only lower it), floor a smooth pale steel-blue sheet whose tone climbs the rim's foot, broken grey-violet rays out to 2.4 radii. Reads as a ring at 150 and 64 px (checked t107.5 and t119.4 downscaled).
7. **Algae and lights.** Algae a greener turquoise at .55 strength over a wider area: visible as teal patches in bare ice at 1000 px and faintly on the sheet. Lights unchanged (rare by design).

Still weak after round 2: the basin floor is a plain pale disc that could carry more texture; a few coasts still end in a range with a shadowed face (by design, ranges reach the shore in places); blizzard tops are bright and a little uniform in grain; the sea ice is a paler blue-white overall than round 1.

## Round 3 (tag r11)

1. **Basin floor.** Slightly oval (cos 2-theta term) and its rim line warped at two scales. The floor is no longer a disc of its own colour: it runs the same pack-ice logic (great floes, leads), tinted 30 percent toward a bluer tone, with snowy pressure ridges in concentric arcs and a central rebound massif. Rubble and slumped terraces (two broken rings of low land at 0.84 and 0.91 radii) break the floor's edge. Algae damped inside the basin so it does not read teal. Rim made fuller (gaps only lower it) so the ring of ranges carries the read.
2. **Blizzard.** Relief 30 to 14, clipped 0.8 to 1.1; billows at three sizes; a dense core thinning to 35 to 85 percent translucent streaming edges; leading edge a soft wall (0.21 rad ramp); colour grey-blue white (#b4bfd0 to #e6eaf0), below the snow's brightness.
3. **Ink ranges.** Rock only on the steepest exposed faces (slope 0.7 to 1.3) gated by a crag noise; rock colours lifted to #5c667c..#7e889e at 0.7 strength. Relief raised 22 to 30 so the ranges read by blue shadowed faces instead.
4. **Kit changes.** Rebuilt. At 4x: night limb clean; the sun-side limb showed a grey hairline in the 1.5-unit gap between the clipped lensed layers and the air glow, filled with a disc of the ice's own tone masked to the sun side (unmasked it lit the night limb).

Still weak: the central massif is a soft lump rather than a peak ring; the blizzard is now quiet and easy to miss over white snow; the floor's inner edge is still fairly round in places.

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit. The softened land (lower relief, albedo-led), the drowned rim and the gentler blizzard from round 4 were already in the source when the limit stopped the builder; at 1000 px the ring reads as low broken ranges round a refrozen floor and nothing reads as foam or a bevel. Passed validation.

## Round 5 (my pass before Nick's review, 2026-10-12, under his rule that every feature must read plainly or go)

1. **Blizzards white on white.** The storm was a grey-blue white just under the snow's brightness, so over white ice it could barely be found. It is now storm grey-blue (#7e8ca6 to #ccd4e0), with stronger relief and a stronger shadow (.8, was .55): a grey storm mass streaming over the ice.
2. **Night lights removed.** On this narrow night side the prisons' and APEX's lights could not be seen in any frame across a turn.

Check r20: PASS, 95 KB packaged.
