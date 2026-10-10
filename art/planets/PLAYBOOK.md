# Living planets: the builder's playbook

You are building one animated SVG planet for the galaxy map on xalians.com's home page. Three are done and set the bar: Zolton (approved first), Magmuth and Saiphus. They were built with the owner, Nick, through several rounds of his feedback; this playbook is what those rounds taught. Read it all before you write code. The orchestrator validates your planet against the bar at the end and will send it back with named fixes until it passes.

## The one rule that matters most: build the feature out of the planet

Nick's verdict on an earlier Saiphus: "It looks like you just slapped some clip art on there ... like you found a picture of an existing planet and then put some clip art on it." Every feature had been drawn as its own picture (crisp edges, saturated color, its own lighting and detail scale) and laid over a soft painted world. Three rounds of reviewers had pushed those pictures toward being bolder and more legible, which made it worse. What fixed it, and what you must do from the start:

- **Every feature is made of the world's own material.** Draw it into or from the world's maps with the same noise family, in the flow's swirled coordinates (so it shears and curls with everything else), under the same relief light, the same softness, the same haze veil, in colors drawn from the world's palette. A floating island is muted land seen through the band's haze, not a green sprite with a rock cone. A storm's plume is the bands' own cloud welling up along the storm's streamline, not a cotton ball.
- **Animate by revealing material, never by scaling or fading a picture.** Put the event's material in a map (for example `plumes.png`, `eruptash.png`, `eruptfire.png`) and open a soft window onto it: a luminance `<mask>` holding an ellipse filled with a white-to-black radial gradient whose `rx`, `ry`, `cx` and `opacity` animate. The cloud spreads; a picture never swells. See `saiphus/build.py` (squalls, `-sqm`) and `magmuth/build.py` (`eruption()`, `-firew`, `-ashw`).
- **Scale is real.** Land "hundreds of miles across" on a giant is a fleck. Small things read as texture inside a larger feature, not as icons.
- **Belonging before legibility.** Ask "does this belong to the planet?" before "does it read as X?". A feature that reads instantly but looks pasted on fails.

What failed and must not come back: sprite clouds and domes, rock cones under islands, neon blob swarms, white-bead lightning, a starburst flash, a spray of ember dots, a grey disc for a plume, a hard outline around the disc. Also flagged by reviewers in the fan-out: small land as flat cream cut-outs on a halo ring; a glint as a crescent or bead (it must be a broad soft lobe broken by the water's surface); vortices as neat evenly wound spirals; storms whose arms are radial-blur strokes that also drag the sea; a world of two flat felt-like tones with no large-scale terrain; a sea with broad glossy plastic sheen; pale land cut out against dark sea; haze as flat smudges with no inner structure; a light that is one soft disc instead of scattered points. Judge every feature in full-size crops, never only on the sheet.

## What you are given

- `art/planets/planetlib.py`: noise on the sphere (`CX, CY, CZ`, `S(k)`, `fbm`, `ridged`, `rnoise` with per-octave rotated lattice), `swirl` (vortices that wind the flow), `wblur` (wrapped blur, rounds to 8 bits and clips to 0..1), `smooth`, `pct`, `relief`, `lerpc`, `hexc`, `save`, `lens()`, `sun()`. Maps are 2048 x 1024 equirectangular, `LON`, `LAT`, `K = W / 1024`.
- `art/planets/svgkit.py`: `Kit(here)` with `map_image`, `map_mask`, `base_defs`, `lensed`, `air_rim`, `haze`, `night`, `limb`, `uri`; `spin`, `tiles`, `facing_x`, `stars`, `surge_mask`, `flick`; constants `R=240, C=300, WT, HT, TILE_X, TILE_Y`; the `RESERVED` id set.
- Two references on the kit, read both files of each: `saiphus/` (a gas giant; features in the bands' map, a streamline tracer revealed by mask windows, night glow, cities) and `magmuth/` (a rocky world with emissive lava, smoke on its own spin, eruptions as mask windows onto fire and ash maps). `zolton/` predates the kit (its own builder) but is the approved look; study its surface and weather.
- `art/planets/tools/check.py`: the check you run before every report (below).
- The world's history: `node -e "const p=require('./packages/content/json/planets.json'); const m=p.find(x=>x.name==='<World>'); console.log(JSON.stringify(m.data,null,1)); m.history.forEach((h,i)=>console.log('\n['+(i+1)+'] '+h))"`.

## The contract

- Work only in `art/planets/<world>/`. Start by copying `art/planets/saiphus/` there (`textures.py`, `build.py`, `demo.py`; not `out/`, `review/`, `planet.svg`, `demo.html`, `__pycache__`, `review-log.md`), then rewrite everything world-specific. Do not edit `planetlib.py`, `svgkit.py`, `package.py`, `mapdemo.py`, `tools/`, or any other world. If you need a shared change, say so in your report with the exact change; the orchestrator makes it.
- Do not commit, do not touch git, do not open PRs. The orchestrator commits.
- Python with numpy, PIL and scipy only; no downloaded images, no new dependencies.
- Your machine is shared with four other builders: run one texture build at a time, do not start background servers, and close nothing you did not open.

## Process

1. **Read the history and write the piece list.** Every phenomenon you will draw, as a line in `build.py`'s docstring with a short verbatim quote and paragraph number from planets.json (`"..." (p3)`). Draw nothing without a quote. Use the planet's `data` too (terrain, type, size). No invented landmarks or names; no text, labels or game mechanics on the planet. Pick a small number of features (four to seven) and make each one good.
2. **Decide the world's character before code:** its palette (hues that belong to its element and history; note Nick is red-green colorblind, so do not rely on a red/green contrast to carry meaning), its surface kind (rocky / ocean / gas / ice / jungle ...), its light (the sun's color and direction), what moves and at what speed, and its one or two signature events.
3. **Textures** (`textures.py` writes `out/`): the base surface first, as a lit height field with relief; weather layers; emissive layers for the night side; event material maps; then `lens()` and `sun(...)`. Keep heavy work in float.
4. **Build** (`build.py` writes `planet.svg`; `demo.py` writes `demo.html`, the review page with layer toggles and a short "what is drawn" list quoting the history).
5. **Check and look** (below), fix, repeat. Then write `review-log.md` and report.

## Technical lessons (each cost a round)

- **Spiral storms: envelope in polar coordinates, texture unwarped.** Winding cloud noise through a swirl stretches its texture into streaks that read as a brush or blur filter (Poseidas, rounds 2 to 4). Build a storm's density as a function of `r` and `theta - a*log(r)` (eye, dense ring, tapering bands, asymmetry) and multiply it by the world's own cloud texture sampled in the original, unwarped coordinates. The same holds for vortices of haze or dust.

- **Land is carried by albedo pattern, not lumpy relief.** From orbit relief is a subtle modulation; what makes ground read as ground is its pattern of tones (wind-streaked fields, darker rock along ridges, drainage and fracture lines, broad regional variation). Relief of one lump size everywhere reads as crumpled paper, clay or plaster (flagged on Phantiri and Krystos). Keep small-scale relief low and reserve bold relief for a few long, sharp, directional features (scarps, ridgelines, cliff lines). Region edges (land and sea, biome and biome, swamp and ground) blend over a few pixels from one continuous height or albedo field; never draw a rim, outline, shore line or drop shadow along an edge (a blurred mask minus the mask, or a shifted mask subtracted, is the usual culprit). Every reviewer reads an edge rim as a die-cut sticker. Zolton's surface is the model: one continuous lit height field.

- **Sun and terminator.** `sun(direction=(-.72, -.28, .64), soft=(.16, .8), night_alpha=.93, eased=True)` lights most of the face with a curved terminator. A side-on sun (`z` near .36) cuts the disc in half with a straight edge. Pick per world (a red dwarf can be dimmer and warmer, as Magmuth's `sun` gradient shows), but keep the terminator curved. Anything derived from the sun (dawn tints, deep-night masks) must use the same direction.
- **Relief light comes from the upper left.** A slope is lit where height rises to the right and down: `1 + (gx * .55 + gy * .45) * k * K` (`relief`). Zolton had it backwards for three rounds.
- **Blur height fields in float.** `wblur` rounds to 8 bits and clips to 0..1; shading a rounded height field terraces it into pits and two-tone camouflage. For anything you will shade, use a float blur that wraps east to west: `scipy.ndimage.gaussian_filter(a, r, mode=('nearest', 'wrap'))`. Keep relief gentle (k about 8 to 20) on clouds; steep shading splits soft heaps into flat tones.
- **Never reuse a kit id** for a map symbol (`lens, disc, nightm, haze, air, sunside, airm, soft, band, surge`); Saiphus's haze vanished behind the kit's gradient. `map_image` asserts this.
- **Blend modes go on the element itself**, never inside a clipped group: a blend inside a clip is isolated and can turn the disc white.
- **Each `KIT.lensed` group is a full-disc displacement filter**, the most expensive thing on the page. Put everything that moves at the same speed in one lensed group; add a group only for a different spin, a different blend, or a mask that must apply in screen space (for example a limb fade, `<g mask=...>` outside the lensed group).
- **Masks in map units.** A mask referenced inside the spinning group (`<g mask="url(#p-x)">` inside `spin(...)`) uses that group's coordinates: give it `maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000"` and put its shapes at `x0 + x, TILE_Y + y` for each `x0` in `TILE_X`.
- **Event clocks.** Make an event's own clock start at its burst: `begin="-%.3fs" % (PERIOD - start)` with keyTimes measured from 0, and clamp nothing. Time each event to happen while its site faces the viewer: Saiphus fires each squall with period equal to the bands' spin, starting a few seconds before `t_face = ((1.25 - (x + .25 * R) / WT) % 1) * SPIN`; Magmuth uses `facing_x(at * ERUPT + 1.5, SPIN, ...)` to pick its vents. Give every repeating thing its own odd period and offset so clocks never line up. Nothing pops: everything fades in and out.
- **Keep things off the limb** where the lens draws them into slivers: fade small features from about 0.84 to 0.95 of the radius with a screen-space radial mask (Saiphus `-lf`, Magmuth `-limb`).
- **Night light** (lava, cities, glow, lightning) goes above the night overlay with `mix-blend-mode:screen`, masked to the night side (`-nightm` or a deeper mask from the sun). Keep it faint and diffuse; lightning lights cloud from inside as a dim glow, never a white bead.
- **The limb.** Draw no stroke round the disc, dark or bright: the kit's night overlay now covers the lensed layers to their edge and fades out across the last pixel, and `KIT.limb` draws only a thin rim of air on the sun side (skip it on a hazy world). A dark night-side stroke read as a drawn ring and beaded wherever a mask cut it; a night overlay pushed past the disc darkened the air glow into a dark line. If you see a line at the limb, find which layer draws it (drop layers one class at a time and re-render) instead of covering it. Draw `KIT.air_rim(p)` after `KIT.night(p)` (above the disc's layers: under them, their antialiased edges left a dark gap before the glow), and size any full-disc multiply or screen circle to `R - .5`, the disc clip (at `R` it darkens the glow into a line, at `R - 1.5` it leaves a bright band).
- **The lens is exact now.** `lens()` writes `lens.png` and `lensfine.png`; the kit applies a fine second displacement (in map space) that removes 8-bit tearing and the fold at the centre lines. Never rewrite either file and never change the filter's blur. Translucent (RGBA) maps are drawn seamlessly by `map_image` + `tiles()` (ramped ends, the second copy added in an isolated group), so do not clip, rotate or premultiply maps to hide a wrap line, and always draw a map's two copies with `tiles()`.
- **Size.** At most 150 KB per world packaged (markup gzipped plus its own pictures; the check measures it). Every map you add costs about 10 to 30 KB; mostly empty RGBA maps are cheap; prefer one map with two uses to two maps. Map-size planets use 512-wide maps automatically.
- **Animation count.** Every SMIL animation costs playback time on a map of fourteen planets. A few dozen to about 150 is fine; hundreds of flickering sprites is not.

## Check and look, every round

Run `python art/planets/tools/check.py <world> --tag r<n> --turn <your slowest spin in s> --times <event times>` from the repo root. It renders twelve frames across the turn plus your event times at 1000 px, the planet at 48 / 64 / 96 / 150 px, the demo page at 1366 and 390 px, validates every animation, and packages your world alone. It must print `CHECK <world> PASS`.

Then **open and look**, with the Read tool: the sheet, the map sizes, the page, and full-size frames of each event at several moments (crop and enlarge with PIL to judge detail). Look for: anything that reads as pasted on; hard edges or bright outlines; beads, dots, discs, starbursts; seams (a vertical line where the map wraps), stripes at the poles, slivers at the limb; features too small to see at 150 px or too loud at 48 px; flat, toy-like color; a terminator that is straight; night that is too bright or lights that vanish; an event that is never on screen. Fix everything you can name before reporting. Do not claim something looks right unless you opened the image.

## The bar the orchestrator validates against

1. It belongs: every feature is the planet's own material, with no element that reads as a sticker, icon or clip art.
2. It is the world of its history: each drawn feature traces to a quote, and a reader of the history would recognize it; its character is distinct from the three finished worlds and from the other new ones.
3. It is photographic-leaning painterly like Zolton: lit height, soft atmospheric depth, believable scale.
4. It reads at 48 to 150 px as a clean, attractive planet with a recognizable color and character; detail at 1000 px rewards a close look.
5. Its motion is alive and calm: spins at different speeds, at least one signature event visible while facing the viewer, nothing pops, nothing loops visibly.
6. No technical defects (seams, pits, terraces, grain, slivers, hard outlines, beads); `check.py` passes; at most 150 KB.

## Report

Write `art/planets/<world>/review-log.md`: what you drew and from which quote, the choices you made and why, what you checked, and what you know is still weak. Your final message to the orchestrator: the check's printed summary, the review images you looked at (paths), the event times, the packaged size, any shared change you need, and an honest list of what still looks wrong. A short honest report beats a confident one.
