# Stonera living planet: review log

Built on the shared kit (`planetlib.py`, `svgkit.py`) from a copy of Saiphus's demo page; textures and build written fresh.

## What is drawn, and from which quote (planets.json, Stonera)

- The stone: "A dark, desolate and rocky planet with an incredibly thin atmosphere" (p1). Warm grey-brown rock drawn as one height field (old highlands and dark low plains, ridged mountains split into spires) lit from the upper left, with cast shadows marched toward the light and a cavity term.
- Craters and canyons: "deep fissures, rocky craters, and rugged, inhospitable mountains that have been cleaved into various spires and canyons" (p2); terrain "Deep Canyons, Rocky Craters". 1136 craters in four size classes carved into the height field (bowl, rim, ejecta, big ones flat-floored and erasing what was under them, old ones worn); young ones keep faint pale rays. Five gorge systems traced as wandering great-circle walks with side canyons, ragged walls; fine fissures broken into fragments.
- Minerals: "carpeted in valuable minerals and rare earth metals" (p3): faint rust and ochre stains.
- Lakes: "toxic, murky lakes dyed brown or grey by heavy mineral sediment" (p6): level dark water in a few crater floors.
- The Chasm: "a gaping hole now descends into a deep ocean of liquified metal" and "A planetary strip-mine now dominates the Chasm, spiraling deep into the hollow earth" (p10). A blasted basin (rim radius 0.62 rad) with a lobed, torn rim, a rubbly scoured floor, a pit of eight spiraling benches (a bench-and-riser modulation periodic in the spiral phase, so no seam) darkening with depth, and at the bottom a dark steel mirror. The metal's glint is a lensed layer masked to the sun's reflection point on the disc, so it brightens as the Chasm turns through it.
- The rubble overhead: "frozen in orbit like a great gusher of earth that hovers around the planet, shielding the Chasm from the meteor bombardment" (p10): a thin grainy veil over the basin with a faint offset shadow; no craters are placed inside the basin.
- Dust: "enormous swathes of dirt into the air, dying the sky a dusty grey" (p2): pale swirled swathes on their own faster spin (103.1 s vs the ground's 143.7 s); grey-dun air rim, haze at 0.6.
- Static: "colossal static discharges that crackle pervasively in the lower atmosphere" (p2): a faint cold glow lying inside the thick dust, revealed by nine flickering mask windows on the deep-night side only.
- The bombardment (signature event): "the world crosses through the Jorian Belt, subjecting itself to a planetwide bombardment of asteroids and meteors" (p2). Twelve sites away from the Chasm carry impact material in two maps (heat: a hot core, glow and molten splash blotches; dust: pale billowed ground-colored dust with radial streaks). Six strikes on a 287.4 s clock (two turns), each timed so its site faces the viewer about 3 s after the burst; the heat window flashes and cools over ~9 s, the dust window grows from 6 to 98 map units and fades over ~24 s.

## Choices

- Palette warm grey-brown (not Zolton's blue-violet grey); the metal is the one cool note (blue-grey/amber axis, no red/green).
- Sun (-0.78, -0.30, 0.55), eased, softer than a side-on cut: a real night crescent with a curved terminator, so the static has somewhere to show.
- Limb: dark night stroke plus a faint pale edge at 0.18; the kit's crisp bright hairline read as a sticker edge.
- Chasm moved to latitude -0.1 so its metal passes the glint point.

## Rounds and what was fixed

- r1: the Chasm read as a bullseye with a cloudy blue "sky" disc in it; the rubble veil lightened the whole basin into a flat pale disc. Shrunk the basin (0.74 to 0.62), darkened the pit toward the bottom, metal to dark steel, glint at 0.6, veil alpha to 0.2.
- Earlier map passes: crater rims read as stamped rings (bright fresh ring and cavity term): removed the ring, deeper bowls, cast shadows; noise zero-line canyons made worm loops: replaced by traced gorge systems; mountain shadows were huge flat blots: shadows only from the high-passed height, shorter sun.
- r3 to r7: the strike read as a starburst (angular rays in the heat map) and its dust was invisible (relief on the cloud's own profile darkened half of it): heat now blotches, not rays; dust broader, paler, lit by its own billows.
- r8 to r9: more night, a lighter shade inside the Chasm so its rim no longer throws a hard dark crescent, slightly brighter rock.

## Checked

`python art/planets/tools/check.py stonera --tag r9 --turn 143.7 --times 8.5,13,20,120`: PASS, 62 animations, packaged 99 KB of 150. Looked at r9-sheet, r9-mapsizes, r9-t120 (Chasm facing), strike strips at 8.5/10/13/20/26 s (r7), a render with the static windows forced open, crops of the north-west limb and the lower-left limb, the phone page.

## Still weak

- The strip-mine's benches read as concentric contour rings at 1000 px; believable as a terraced pit but more diagrammatic than the rest of the rock.
- The first second of a strike is a round orange glow about 25 px across at 1000 px; soft, not a starburst, but it is the closest thing on the planet to a dot.
- The static is very faint and brief; most viewers will not notice it.
- Steep spires near the limb show slight pixel blockiness from the lens.
- Overall the world is low in contrast and dim; it reads as a cratered stone moon, close in mood to Zolton at 48 px apart from its warmer color.

## Round 2 (orchestrator's notes on r9)

1. The Chasm was a bullseye. Rebuilt as a torn wound in the same height field: an elongated warped ellipse (half-axes 0.86 by 0.48 rad, turned 0.5 rad) whose outline is torn into lobes and spurs by noise along the angle; walls stepped along lines that are contours of noise (`q = depth * 5 + noise * 2`), so terraces wander, break and merge at uneven heights; rubble fans spilling in at a few angles; ridged rubble and blocks; strata shown only where a wall is steep; deeper is darker. The liquid metal is a level that fills the low rubble floor (45th percentile of the inner floor), giving an irregular shore and rubble islands, dark steel with the sun-reflection glint. Outside: a broken raised lip, rust-stained spoil close in ("A planetary strip-mine now dominates the Chasm", p10), pale ejecta streaks, and fractures radiating out (zero lines of a noise fast in angle, slow in distance). The rubble veil follows the wound's shape.
2. The strike no longer starts as a dot: a new map (`impactflash.png`) holds the flash's light on the ground, brightest on slopes facing the strike (gradient against the direction from the site), opened for about 3 s through its own window; the ember map lost its hot core (blotches only, dimmer). Flash and embers share one lensed group.
3. Grey skies: high grey dust-cloud decks (`clouds.png`, own swirl, 89.3 s a turn) over about a quarter of the world, softly lit; a pale-grey haze gradient over the sunlit disc (0.07 at the center to 0.5 at the limb); greyer, brighter air rim.
4. Value: day light up (x1.15), broad regions of dark basalt lowlands and pale ash-grey uplands from the continental field, which carries at 48 to 96 px.
5. Kit: re-ran textures for the new `sun()` and lens; no stroke; `KIT.limb` with a muted rim (`#8a847a`): the default bright rim showed as a hairline outline separated by a dark gap at 4x.

Checked: `check.py stonera --tag r10 --turn 143.7 --times 7.8,8.2,9,13,20,120` PASS, 75 animations, 131 KB packaged. Looked at r10-sheet, r10-mapsizes, r10-t120 and a 1.5x crop of the Chasm (`_chc.png`), a strike strip at 7.8/8.2/9/13/20 s (`_strike.png`), the limb at 4x (`_limb.png`), and the surface map crop of the wound (`_chasm.png`).

Still weak after round 2:
- The strike's flash is a screen blend over pale, hazy ground, so it reads as a modest warm brightening rather than a strong flash; its dust at 13 s is visible but low in contrast under the new cloud decks and paler uplands.
- The metal's shore is a little blob-edged at 1000 px, and the metal reads blue-grey more than steel.
- Terraces at the wound's upper rim still show a couple of long parallel steps on one side.
- Packaged size rose to 131 KB of 150 (cloud and flash maps).

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit (the builder had added the long canyon systems). The liquid metal is now found on a smoothed floor, so it is one coherent dark-steel body with a few islands instead of a speckle of blue-grey pools, with its own slow swell, and the mirror reflection is fainter and darker. The strike dust lost its strong rays (they drew a star) and its steep relief. Passed validation.

## Round 5 (my pass before Nick's review, 2026-10-13)

The Chasm's liquid metal had a narrow shore and a crisp glint mask, so a pale rim ran round the pool like a cut-out's edge. The shore is wider (METAL_L +.022/-.018, was +.012/-.01) and the glint's mask softer (blur 1.6, was .6): the dark metal now grades into the rubble. Impacts left as they are (a flash, a cooling glow, dust thrown out). Playback: the impact layer is the main cost (slowest tenth 20.7 ms, 12.5 ms without it), in the same range as Floria after its fix. Check r21: PASS, 98 KB. Floria approved by Nick the same day.

## Round 6 (Nick, 2026-10-13: faint grid lines in the shell)

1. **Creases (all worlds).** The browser's displacement snaps each lookup to a whole source pixel, so the ground jumps a pixel wherever the lens's displacement crosses one: faint creases along its contours, a grid that densifies toward the limb, worst on Stonera's crisp relief. Measured on a noise map through the same lens: crease energy along rows 5.0 with the fine pass, 1.7 with half a unit of blur after the lens, against 1.2 for the same texture with no lens. The kit now adds that blur (stripped at map size with the fine pass), and the fine lens map now corrects for the coarse map as the browser interpolates it, not for the bare rounding. On this frame: row crease energy 2.2 to 0.9; playback unchanged.
2. **Lakes as holes.** The murky lakes were near black and read as holes; a fixed lighter tone then read as a pale coin where the ground round a lake lay in shadow. Each lake is now the ground round it, darker (.72) and tinted murky brown or grey.

Check r25: PASS, 98 KB.

Approved by Nick, 2026-10-13 ("looks good").
