# Telypso review log

## What is drawn, and from which quote

- **Jungle and fungal forest** (surface.png): "covered in dense flora" (p3); "Its fungi shifted hues, pulsing in melodic patterns as if breathing in unison to form planetwide mosaics at will" (p3); "A small, kaleidoscopic explosion of color" (p1). Canopy over all the land in broad hue regions (teal, indigo, violet, plum, rose, a little amber), broken into a soft mosaic of about 640 colonies with faint seams. Lilac-grey moss on the uplands. Long, even swells in the height field for "Hills would literally roll like waves" (p4). Lit from the upper left.
- **Quicksilver rivers and sea** (surface.png, seaglint.png): "glimmering rivers", "rivers shimmered with quicksilver qualities, their colors swimming like oil on water" (p3); "The shorelines of the sea" (p4). The sea is about a quarter of the world: dark blue steel with paler streaks along the eddies' flow, with a faint oil sheen (blue, violet, rose, gold) tinting it. Where it faces the sun's reflection it turns silver (a screen-space window round the reflection point). The rivers are zero lines of noise: thin in the uplands, widest at the coast, carved into the valleys. Closed noise loops get opened into arcs.
- **Valley mist** (baked into surface.png): "Towering forests of mushrooms ascended from humid, smothering mists" (p3). Pale aqua to lilac mist lying in the lowlands and along the rivers.
- **Fluorescent mist** (mist.png, drawn as light): "beautiful, fluorescent mists" (p3). Broad veils, aqua, violet, rose and copper by region, that drift west against the ground and the cloud (spin_west, 181.7 s). The quote for that motion is "Physics on Telypso operated more like suggestions than immutable laws" (p4).
- **Golden membranous cloud** (cloud.png): "The clouds shined like a bright membranous nebula comprised of shimmering, golden light" (p3). Thin pale-gold sheets with faint filaments, wound by four slow eddies, blowing east at 103.3 s per turn (the ground takes 139.1 s).
- **Ultraviolet sun, galactic-center night**: "glittered like multicolored glass under an ultraviolet sun" (p3) gives a faintly violet daylight (a multiply gradient). "at the very center of the galaxy of Xalia, surrounded by blackholes, supernovas ..." (p1) gives a night overlay that is indigo, not black.
- **The jungle's light** (glow.png, opaque light map): "Its bioluminescent jungles ... glittered like multicolored glass" (p3) and the fungi "breathing in unison" (p3). A faint, diffuse glow in the canopy on the deep night side, one color per colony, all of it breathing together (opacity 0.45 to 1 over 9.7 s).
- **Waves through the forests** (signature event, wave.png): "Reverberating through its mushroom forests comes great waves of spiritual sorrow and suffering" (p8); "The whole of Telypso was like a single living thing" (p6). The material is the forest's own grain with each colony's hue rotated, drawn as light. A ring-shaped window (radial gradient, transparent inside and outside) runs outward from a site, with a smaller after-swell following 6 s behind. There are three sites, each firing once per ground turn, starting 9 s before it faces the viewer.
- **Energy geysers** (geyser.png): "Energy geysers burst into the sky, showering the world with sparkling colors" (p3). A many-colored vapor wells up over a vent and is drawn east into a plume, with fine luminance grain inside it and no dots. Four vents fire in turn on a 53.9 s clock. Each is the vent nearest the facing point at that moment, opened by a growing window that runs downwind.

## Choices and why

- **Palette.** Violet, indigo and teal jungle with rose and amber regions, golden cloud, and a steel sea. There is no green, so it stays apart from Floria. It is brighter and more saturated than Grimedes's dark violet, and it carries the history's "kaleidoscopic" color. Gold against violet sits on the blue/amber axis, so it is safe for Nick's red-green colorblindness. The waves read mainly by brightening, not by hue alone.
- **Sun.** Saiphus's direction (-.72, -.28, .64), eased, with a wide terminator (.16, .8) for a humid world. Night alpha is .95, in indigo.
- **Limb.** A dark night-side stroke only, with no bright hairline (a misty world). The air rim and haze are lilac.
- **Mist, waves and glint are drawn with screen blending.** They are light in the air: as normal layers they greyed the sea and painted the land like clay.
- **Light maps are saved as opaque, premultiplied RGB** (seaglint, glow). A translucent glint map showed a dark line where its two tile copies met. Screening black changes nothing, and opaque tiles join cleanly.
- **Mask gradients fade to transparent white, not black.** Overlapping rings with black edges painted a hard dark circle over each other. The geyser window uses the same fix.
- **Size.** The packaged size was 172 KB at first. The overlay maps are now saved with their color flattened under zero alpha. Softened 512-wide copies (`*-small.png`) are used for the map-size planet, and the two light maps are opaque. It now packs to 113 KB.

## What I checked

`check.py telypso --tag r9` passes: 76 animations, 113 KB packaged. I looked at the sheet, the map sizes, the phone and wide pages, and full frames at 5 to 36 s (geyser one, wave one), 66 to 74 s (wave two) and 8 to 16 s (geyser plume). I also cropped and enlarged the sea seam (fixed), the ring edge (fixed), a geyser, and the night limb. No seams, no hard outlines, no beads at 1000 px, and the poles are clean.

## Still weak

- The land's fine texture reads a little like felt or crumpled paper at 1000 px. It is far from Zolton's photographic crispness.
- The sea reads as quicksilver mainly near the glint. Away from it, it is a plain dark steel-grey that can look like smoke in the terminator.
- The golden cloud reads as soft gold smears, not convincingly as a "membranous nebula".
- The geysers are small: at 150 px they are a pink streak at most.
- The night glow is faint and mostly lilac, short of "multicolored glass".
- The mist's westward drift is real but slow (181.7 s per turn), so most viewers will not notice it.
- The colony mosaic is subtle: the seams barely show.

## Orchestrator finish (2026-10-10)

Rebuilt on the current kit, then: the sea glint cut to a faint sheen in the oil streaks (a broad grey mirror made every sea a flat cut-out), shores widened, biome zones blended over a wide margin, the gold cloud thinned to membranes, and the limb fixed (a darkening circle stopped short of the disc clip, and the air rim is now drawn above the disc). Passed validation.
