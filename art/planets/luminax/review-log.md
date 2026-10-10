# Luminax living planet: review log

The Light world. Built on the shared planetlib and svgkit. The facts and quotes are in build.py's docstring.

## Round 1 (2026-10-09, builder)

**The idea.** Luminax is tidally locked: "only one face of the world ever faces its suns ... half of the world is rendered in eternal daylight, the other in perpetual night" (p1). So its ground does not turn. The day face, the terminator and the night face are fixed places on the map. Both suns' Lambert light and their glints on glassy material are baked into the ground map. Only the weather and the light move. This is the world's signature, and it sets Luminax apart from the three turning worlds. The ground group carries a quarter-turn shift (`SHIFT`), so the map's wrap lies on the far side.

**What is drawn, and from which quote:**
- **Twin suns** ("its twin suns", p1). One sun is white-gold and the other blue-white, about 12 degrees apart. Each has its own soft terminator, so dusk falls in two colored steps (`twin.png`, a multiply tint): blue at the top of the terminator and amber at the bottom. The two specular lobes are baked into the glassy flora, the panels and the fused glass. They are on the amber/blue axis, never red/green.
- **The day face** ("a dry, sweltering landscape", p1; "patchy grasslands and short, scattered vegetation", p2). Ochre and tan plains, a little bleached under the glare, sage and straw grass patches, and a few small dry salt flats in the lowest basins.
- **Oases** ("translucent and alabaster white flora ... pearly and glassy hues", "crystalline leaves", p6). Pearl patches that grow out of the grassland, in clumps, with fine facet glints.
- **Prismatic shimmer** ("prismatic canopies ... Luminax's entire sky was lit up in a perpetual rainbow", p6). Pastel spectral color lies only on the canopies (`prism.png`). A drifting noise window reveals it (`-gm`, 147 s turn), so the color comes and goes. A faint iridescent rim of air (`rim.png`, turning once in 264 s, sun side only) carries the sky's rainbow at the limb.
- **Solar farms** ("great shining silver grids from space", p8). Silver fields laid on the world's own longitude and latitude grid, snapped to whole fields, with faint roads between blocks. They are kept off the poles.
- **Wind and the dark side** ("hot air to rapidly surge from one end of the world to the other", "freakish weather patterns on the 'dark side'", "eons of torrential storms", p1). Thin hot streaks (62 s turn) and a storm deck (89 s turn) both move from the day face toward the night. A screen-space window (`deckwin.png`) lets the deck thicken only as it crosses into the dusk, so the storms build at the terminator. Lightning flashes sit at fixed places over the night. They are masked by the deck's own turning map (`-dm`), so a flash shows only where thick cloud passes.
- **The night face** ("eroded ... into a featureless, smooth surface dotted with lifeless oceans", p1). A smooth grey plain scoured along the wind, with still slate seas in the basins. It is barely seen under a 0.9 night.
- **Blast zones and ION-9 misfires** ("ION-9 has begun to haphazardly shift the panels ... misfirings toward Luminax's surface", "Entire land masses have been decimated", p12; "sun-scorched blast zones", p13).
  - The ground: four seared, streaky zones elongated along a sweep, each with a fused dark heart, plus one older zone.
  - The event: on its own clock (periods 43.7, 57.1, 68.3 and 79.9 s), light gathers on a zone, flares wide, then drags along a wandering track. It burns gold-white (`ion.png`, revealed by a moving window), and the track behind it cools to amber (`ember.png`, revealed by six windows in sequence). The ground is fixed, so every misfire is always on screen.
  - It is all light: no machine and no beam column (from orbit, a beam through a thin atmosphere would be a few pixels long).

**Not drawn:**
- The Stellaris Superstructure itself (it is far off, around one sun).
- Martial law.
- Rebel lights: p15 says only "rumors that forces are gathering on the dark side", so the night carries only lightning.

**Fixed while building:**
- **Salt flats and oases took over the day face.** Both were thresholds in noise tails. They now use percentiles. The oases had also been killed under full sun by a stray factor.
- **Hard pearl blotches.** Oasis edges are now soft and clumped.
- **The misfire, five passes:**
  - A tiny white bead.
  - Then a white-on-white glow, invisible on bright ground.
  - Then an orange-outlined capsule: a sticker, from normal blending and a saturated halo ring.
  - Then dark rings, because the window gradient went to black where the trail ellipses overlap. It now goes to transparent white.
  - Now: a soft, screen-blended gold-white glow that moves along a wandering track over a dark heart, with a soft amber ember behind it.
- **The farm grid around the glint.** It read as pixel art, so the farm gloss was lowered and the edges softened.
- **Lightning never showed.** It had 14 sites spinning round the whole map at 6% duty, behind a sparse mask. It now has 22 fixed sites over the night under a turning, wider deck mask.
- **The rim's rainbow was too saturated.** It is now 30% spectrum and 0.5 opacity.
- **Size.** The smooth screen overlays (twin, deckwin, deepnight) are stored at 160 px. This took it from 155 KB to 145 KB.

**What I checked:** every check.py round (r1 to r18; r18 passes); full-size frames; crops of each misfire across its life (3.6 to 12 s); the night side across 1 to 3.9 s for lightning; the terminator; the map sizes; the phone and wide pages; debug masks of the oases, salt flats, farms, scorch and grass (written only with `LUMINAX_DEBUG=1`).

**Still weak (honest):**
- Up close the day face is soft and somewhat blotchy, more mottled than Zolton's crisp relief. The blast zones read as brown smudges at 48 px.
- The silver farm swathe is one main flat grey patch. Up close it reads as a grid, but at a glance it could be taken for haze.
- The amber step of the twin dusk is faint. The blue step reads better.
- The misfire is visible but modest at 150 px: a bright fleck that moves.
- At 145 KB the world is close to the 150 KB budget.

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit, then: the fused glass of the blast tracks softened and lightened (dark streaks read as scribbles), the oases and their prismatic shimmer made part of the ground (at their old strength they read as white smudges), a little more mottle and relief so the day face is not out of focus, and the limb darkening circle drawn inside the disc (at the full radius it darkened the air glow into a line; the same fix went into Floria, Krystos, Saiphus and Veridium). Passed validation.
