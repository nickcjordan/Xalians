# Saiphus living planet: review log

Third world, built by me on the shared planetlib and svgkit (Nick, 2026-10-09: "you can just build them yourself"; the Haiku trial build is kept in saiphus-haiku/). Facts and quotes in build.py's docstring.

## Round 1 (2026-10-09)

Drawn: a banded gas giant in pale peach zones and dusty rose belts (palette moved off Jupiter's browns), plum deep belts, lavender poles; six storm ovals, one great dark superstorm with lightning; sulfur haze blowing faster than the bands; a life band of small green-plained islands with pale cliff edges under drifting fog, casting faint shadows, turning at its own speed; dawn as a warm tint on the day side of the terminator; teal and violet algae glowing in deep night only; Benthane squalls bursting out of three storms in turn, each when its storm faces the viewer, spreading as a flat anvil north and east with a smaller puff after.

Found and fixed while building: a seam line where clipped map tiles abut (clip widened by a hair, in svgkit and Zolton); a dawn band drawn bright over the night read as a second terminator (now a multiplied tint on the day side, applied to the image, not its group, so the blend is not isolated); the haze never rendered because its symbol id collided with the kit's limb gradient (renamed, and svgkit now refuses reserved ids).

Fresh reviewer: 6. Fixed: dawn too faint, terminator ending in a hard corner (smoothstep ramp, now an option in planetlib.sun), islands like soot (lighter plains, pale edges, fog wisps, fainter shadows), squall like a glowing eye (now rises past the storm's rim as an anvil), frayed band edges (finest octave removed), haze too faint, flashes like dots (now large soft blue glows), the air rim outlining the night limb (fades to almost nothing there, for every world).

## Round 2 (2026-10-09, after Nick: "the floating islands, glowing algae, benthane squalls all look bad and dont really look like anything in particular")

Three fresh Opus reviews (islands 6, 4, 5; algae 3, 3, 4; squalls 3, 3, 3; scores plateaued as fresh critics do). What changed:
- Life band: a band of heaped cloud (billow noise, gently shaded: steep shading split it into a two-tone camouflage); the sulfur haze and the storms kept off it; four large islands and a dozen islets, each with a rock cone hanging beneath, a soft cast shadow in the cloud's own shade touching its foot, fog banked round it; the islands sit in their own lens and fade before the limb, where the lens drew them into slivers.
- Night: thin glowing filaments read as lightning, then soft blobs as stickers; now each colony is a swarm of tiny lights in one hue with a few of a second, with a close glow and a wide bloom, two maps cross-fading without the sum dropping; warm city lights on the large islands and two smaller ones ("glimmering cities suspended in an infinite sky", p2); the night side darker (night alpha .93) so the lights read; lightning flashes smaller.
- Squalls: a cotton ball and a sticker-like shadow, twice; now a flash and a hot core, then a cluster of boiling cloud heads, cold sea-green against the warm deck, with an attached shadow, and a long tail drawn downwind that fans out and takes the deck's color as it thins. Four storms each fire once a turn, while facing the viewer.
- Limb: the bright hairline dropped for Saiphus (it read as a sticker edge) and a wider dark night stroke; the kit's limb haze is now masked to the sun side, which removed a dotted line round the night limb on every world.
- 8-bit blurs of height fields terraced the shading into pits; height fields now blur in float.

Still open: the squall reads as an eruption of cloud from above, not a column seen rising (the reviewers want height, which a top-down view cannot show except at the limb); the band edges keep the lens's dithered grain, shared with Zolton and Magmuth.

## Round 3 (2026-10-09, Nick: "It looks like you just slapped some clip art on there ... None of these things that you added feel realistic")

Diagnosis: every added feature was drawn in its own visual language (crisp, saturated, separately lit pictures with their own detail scale) laid over a soft painted planet. Rule from here: a feature is made of the planet's own material: the same noise family, the flow's swirled coordinates, the same light, softness and haze, the palette of the bands. Changes:
- Islands drawn into bands.png: muted green land in archipelagos strung along the flow, veiled by the band's own cloud, faint shadow; the life band is one of the zones, whiter and cellular. No sprite layers, no rock cones, no fog sheet.
- Night: one faint glow map in the band's streaks (sea-green, some violet), cities as small warm clusters on the larger islands; rides with the bands.
- Squalls: plumes.png is a tracer on each storm's own streamline (the swirled latitude), so fresh cloud wells up in the eye, spirals out along the arms and runs downwind; an animated mask window reveals it, so cloud spreads instead of a picture scaling. Colour is the zones' cream.
Saiphus now 69 KB packaged (was 84).
