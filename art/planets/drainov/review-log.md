# Drainov review log

## What is drawn, and from which quote (packages/content/json/planets.json, Drainov)

- **Ruined ground.** "a massive, sprawling factoryscape mired by smog and other industrial pollutants" (p2), "a desolated hellscape of urban decay melting into acid swamps" (p4). Stained umber and grey waste, rust and ochre drifts, burnt patches, pale chemical crust where swamps have dried back (in patches, never a rim). The old street grid appears only as faint dark seams in seven turned districts, broken by decay and fading near the swamps. It is visible only on a close look.
- **Acid swamps.** "the acidic swamps that mire the surface" (p5), "bubbling acid swamps" (p6), "chemicals seeped into the waterways" (p2). About a quarter of the ground: lowland mires of dark oily water, bile-olive in the shallows and near-black in the deeps, with broad oil slicks showing thin-film color on a blue, violet, gold and teal ring.
- **Smog.** "blanketed in a miasma of toxic smog" (p4), "toxic plumes of thick green smoke" (p4), "slow-drifting clouds of neurotoxic gases" (p6). Its own spin (83.3 s against the ground's 112.9 s): a thin veil plus heavy olive-mustard banks rolled by five slow eddies, with relief. The sunlight is filtered yellow (multiply gradient), and a miasma thickens toward the limb.
- **Plants that still run.** "abandoned processing facilities and chemical plants continued to chug along on automated systems" (p4). On the deep night side only: a diffuse sodium-amber lace over the old districts, spread wide as if seen through smog.
- **Toxic releases (signature event).** "a catastrophic electric fire culminating in a plant-wide meltdown ... set off a chain reaction along the entire feedstock system that vented hazardous chemicals across the grid" (p3), and "annual meltdowns, explosions, and leaks" (p4). Three sites, each a feedstock line of ten plants. Each fires once per ground turn, about 9 s before its site faces the viewer. The plants catch one after another at 0.42 s intervals, as windows onto `relfire.png`. Then dense chlorine-yellow gas, made of the smog's own billows (`relgas.png`), spreads east through an all-soft window over about 30 s and thins away.

## Choices

- **Palette.** Murky olive-mustard smog over rust and umber ground with dark olive swamps. This keeps it distinct from Floria's saturated green and Luminax's sandy tan. Meaning never rests on a red/green contrast. The gas reads by being paler and denser than the smog, and the fire is amber.
- **Sun.** Sun at (-.74, -.3, .52), eased, soft (.16, .8). The terminator is curved, with enough night to show the plant lights.
- **Limb.** A hazy world, so there is no bright hairline. The dark stroke sits on the deep-night mask only, because on the dusk side it read as an outline.
- **Smog tiles cross-fade.** The smog covers the whole world, and the kit's hair of overlap between map copies drew it twice, which showed a bright vertical seam. `build.py`'s `feather_map` gives each copy wrapped columns past its ends and cross-fades them over about 18 units.
- **Gas window shape.** The gas window uses its own gradient (`-gwin`), soft all the way out. The cloud's shape comes from the map, not from an oval.
- **Size.** Packaged 102 KB, 89 animations.

## What I checked

- Ran `check.py` rounds r1 to r16. The final run is r16: PASS.
- Looked at the sheets, map sizes and both page widths.
- Looked at event frames for all three sites (bursts at 4.0, 40.5 and 78.2 s; fullest at 18.0, 54.5 and 92.2 s), cropped at 2x.
- Looked at brightened night-side crops across the turn, and at crops of the surface map.
- **Defects fixed along the way:**
  - smog seam (vertical bright line)
  - dotted line on the night limb (sun and miasma circles now end at R - 1.5)
  - bead-like fire cores
  - lights that were bright orbs
  - confetti-grain oil slicks
  - a variable-reuse bug that gave the gas a speckled texture
  - a dome-shaped gas head

## Still weak

- At sheet scale, the release at its fullest still reads partly as a pale soft oval, brightest over the feedstock line. Up close it is a textured cloud.
- The fire chain is subtle on the day side; it reads best as it nears the terminator.
- Sites 1 and 3 read less clearly than site 2. Site 1 is at -0.25 latitude among smog banks. Site 3 is a fallback at the equator with no district behind it, so its plants have no ruined grid under them.
- The overall look is murky and low-contrast by design (a smog world). At 48 px it is an olive-khaki disc with rust patches, recognizable but not striking.
- A few tiny shallow pools show as small olive flecks on the ground map.
- The grid of the factoryscape is very faint, close to invisible at 1000 px.

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit, then: swamp shores frayed by a fine noise and blended over a wider margin, the swamp water raised to near the ground value at the shore and mottled, and the dark mud ring round every swamp replaced by a soft wet margin (together they read as camouflage cut-outs); night lights and the release fire chain made fewer and fainter (bead chains); the release head no longer a glowing oval, its gas softer and less saturated. Passed validation.

## Round 7 (my pass before Nick's review, 2026-10-13)

Soloed each piece against Nick's rule that every feature reads plainly (2026-10-12).

1. **Toxic releases did not read.** The plume was an olive puff indistinguishable from the smog, and the fires were faint. Now: a white-hot meltdown flash at the head of the feedstock line (swells and dies in about five seconds), the fire running down the line behind it as one continuous burning line (separate points read as a ladder), and a paler, billowed chlorine plume. Fixed on the way: the fire windows' gradients ran to black, so each window's rim painted dark bands across its neighbor's fire; they now fade to transparent.
2. **Plant lights were nearly invisible.** About twice as many, tighter in their districts, brighter, with a stronger glow on the smog above.
3. **Oil sheen** raised from .5 to .75 so the film on the swamps shows toward the sun's reflection.

Bursts at 4.0, 40.5 and 78.2 s. Playback median 16.7 ms, slowest tenth 24.1 ms (was 21.1). Check r17: PASS, 92 KB.

## Round 8 (Nick, 2026-10-13: "this one also feels jumpy")

Two causes. The machine: another session's job (a Creature Studio face search, 44 Python workers plus Blender renders) had held the CPU at 100% since 19:45, and under it even Floria, smooth when the machine is idle, fell to about 20 frames a second. The code: Drainov did more per frame than Floria (12.5 ms against 8.3 at 120 Hz before the load started), from full-map layers drawn under masks that change every frame. Cut, with frames compared before and after (mean difference under 0.3 of 255, no visible change): the release maps cut down to their three sites; the fires' and the plants' glow on the smog are warm veils turning with the ground instead of the smog seen through a mask on another spin; the oil film carries the swamp mask in its own alpha and no longer drifts under it. Tried and reverted: a separate small mask per site and copy (18 masks) measured slower than one shared mask. Clean timing waits on the machine going quiet.
