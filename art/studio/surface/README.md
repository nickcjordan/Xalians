# Hypnopet surface

Run from the repository root in PowerShell. Set `HYPNOPET_ROOT` to the asset folder containing `rig` and `look`. The input must be a clean sculpt-654 rig with the V39 vertex order and oral and nose masks. Use a separate output directory for each working look. Keep the pinned scene and the source rig read-only.

~~~powershell
$pet = $env:HYPNOPET_ROOT
$rig = "$pet\rig\v39\rigged.blend"
$out = "$pet\look\work2\rebuild"
$src = 'art\studio\surface'
python "$src\run.py" "$rig" "$out" --seed 654 --quality 1 --samples 9 --ruff-boost 1 --body-shag 1
python "$src\run.py" --script verify.py "$rig" "$out"
python "$src\run.py" --script review.py "$out" cost4 --samples 9
python "$src\sprites.py" "$out" "$out\sprites"
python -m unittest discover -s "$src"
~~~

The entry point calls the studio runner with its machine slot lock and Python exit code 1. Blender uses 12 CPU threads for the look study. Override scene.render.threads for shared production. The first command builds furred.blend, groom.json and guides.json. Use an unmodified rig for every rebuild. Seed 654 determines the strand roots, local variations and retained samples. Seeded geometry can be compared by hashing its numeric arrays in integrity.json. The compressed Blender file also contains path and session metadata.

## Closed home pose and coat switch

Use `--ruff-boost 1` to shape the layered bib, cheek tufts and raised locks around the horn at build time. The extra guide records ending in `_ruff` describe the replacement patches. Use `--body-shag 1` for wider body locks, a soft ankle fringe and a fuller pom, or `--body-shag 2` for the longer version. Both regroup the seeded guard fibers on their original roots and retain the short body coat underneath. The pom belongs to the first population and stays visible with the second population disabled.

The v4 build defaults to both switches at 1. The saved curves already include both changes. Use `--ruff-boost 0 --body-shag 0` for the v3 groom with the new smile. All settings preserve the seed, region counts and pigment assignments. Use `--threads` to set the CPU render thread count for the saved scene and applicator previews.

The saved scene uses rig["mouth"] = 1. Use 0 for the occasional open smile and -1 for the wide stretch. The pigment follows the approved V39 fold, with short parted velvet through both expressions. The guard coat is a second population on the same bound curves object. Its visibility is independent of the smile, the skin, the undercoat and the clamp. In Blender, select Hypnopet coat and use the Guard coat checkbox in Follow posed skin. For a scripted change after loading the scene in Blender 5.2 use the following.

~~~python
hair = bpy.context.scene.objects["Hypnopet coat"]
mod = hair.modifiers["Follow posed skin"]
key = mod.node_group.interface.items_tree["Guard coat"].identifier
mod.properties.inputs[key]["value"] = False  # True shows both layers
hair.update_tag()
bpy.context.view_layer.update()
~~~

## Inner lip for the v5 yawn

For look v4b, run the separate paint pass on the pinned v4 scene. This pass reads the existing mesh and curves without invoking the groom builder. Use a fresh output directory. Copy groom.json for the integrity check.

~~~powershell
$out = "$pet\look\work3"
python "$src\run.py" --script inner_lip.py "$pet\look\v4" "$out"
Copy-Item "$pet\look\v4\groom.json" "$out\groom.json"
python "$src\run.py" --script verify.py "$rig" "$out"
~~~

The rest-space fields in smile.py cover the upper return and small gaps on the inner lower wall and back corners. The existing mouth control reveals the new pigment from 0.62 to 0. Camera rays see the painted skin and velvet while indirect light retains the v4 response. The original smile_band, all strand positions and the attachment attributes stay intact. Verify the result at clips/v5 emote.yawn F28 and compare against v4 idle F1, emote.happy F10 and emote.cheer F13. Override the render thread count in memory for shared production.

## Standing double coat

Use a fresh working directory and the clean rig from the first example. The optional `--double-coat` switch grows the pile and guard hairs on seeded roots. It thins longer body and crown fibers and keeps about a third of the outer ear roots. The full V39 build at seed 654 has 1,584,654 strands. The face, ruff, ear lining, paws and pom retain their original root density. It incorporates its own K2 trim and cannot be combined with `--tufts`. Leave it off for the original build.

~~~powershell
$base = "$pet\look\work5\base"
$painted = "$pet\look\work5\painted"
python "$src\run.py" "$rig" "$base" --double-coat --pile-clips "$pet\clips\v5" --seed 654 --quality 1 --samples 9 --threads 20
python "$src\run.py" --script inner_lip.py "$base" "$painted"
Copy-Item "$base\groom.json","$base\guides.json" -Destination "$painted"
python "$src\run.py" --script verify.py "$rig" "$painted"
~~~

The V5 motion library supplies evaluated skin positions for the fold trim. The builder samples idle, several points in the evade, cheer, faint, steadying, yawn, happy and heavy in a temporary scene and reloads the clean rig before grooming. It shortens fibers that enter and exit the opposing segment, keeping the original triangle binding. Omitting `--pile-clips` skips that trim for shape trials. Both paths check the mouth and lids on the rig. The clip sweep also trims individual short shafts at intermediate jaw values in all three open-mouth clips. The affected roots are recorded in `double_coat.fold_trim.oral_roots_mm`. These samples do not guarantee clearance at other poses. Ear clearance begins with the gap to the resting ear. Long and short hairs must both be checked again on the evaluated coat.

The `regions` table in groom.json measures the final curves including compressed areas. `source_guard_locks` describes the sampled guides before the standing groom. The cheek and bib have a warm pigment ramp only where lift exceeds 25 mm. The ends on the underside of the chin sweep backward into the throat. Gold fleece above the hind stocking overlaps the sock. A shadow-only sample follows the bound coat. The ear pelt lies along the pinna in small groups with a longer rear fringe. After thinning, nine main guides and a shorter pair above the brow raise the crest. A separate contact pass trims its ends against the horn and moving ears without changing the retained roots. The matte lids and exposed orbital ring share the mask's glow response. Gold locks have less tip contrast during the pulse. The lighting, binding and control channels stay unchanged.

For a regression check, set `HYPNOPET_LOOK_REBUILD` to a verified, painted build made with both new switches omitted and `HYPNOPET_LOOK_V4B` to the pinned package. Run the surface tests to compare the root digest, paint counts and all original curve attributes.

### Optional face finish on the painted double coat

Start with the painted V39 double coat and a new output directory. This pass runs after the inner lip paint. It preserves the original curves, skin, binding and controls.

~~~powershell
$repaired = "$pet\look\work6\candidate"
python "$src\run.py" --script face_repair.py "$pet\look\v5" "$repaired" --blink-velvet --profile-lining
Copy-Item -LiteralPath "$pet\look\v5\groom.json" -Destination "$repaired"
python "$src\run.py" --script verify.py "$rig" "$repaired"
~~~

`--blink-velvet` uses a directional texture and a thin scattering layer on the lid shells at blink 0.5 and above. The original lash and pulse remain. At full closure only, native visibility drivers stop the eyes and lids from casting a second dark arc onto the muzzle. Partial blinks keep their shadows so the exposed eye stays shaded.

`--profile-lining` follows a local frame on the skull at the closed lip. For the side camera and mouth below 1, rays reaching the far facial fur through the opening take the lining color. Looking up under the raised jaw exposes the outer jowl again. The mask assumes the current left-facing game cameras and V39 smile. Recheck its projection if either changes.

Both switches default off. For selective replacement, evaluate unrounded controls at each source frame. Take the union of blink at least 0.5 in both views and open mouth in side view. Resolve shared masters after selecting views. Check raw RGBA and the visible eye matte against the original render at the same seed before packing.

### Optional cheek groom

Start from the finished v6 coat in a fresh Blender process. Use a new directory for each comparison.

~~~powershell
$trial = "$pet\look\work7\example"
python "$src\run.py" --script cheeks.py "$pet\look\v6" "$trial" --cheeks swept --cream-edge
python "$src\run.py" --script verify.py "$rig" "$trial"
~~~

`--cheeks smooth` lays a close nap against the head. `swept` gathers the ends into four fans per side. `round` gives the sides more lift. All three fill the hollow under the smile and turn the rear edge toward the neck. The default `original` keeps the v6 shape. The independent `--cream-edge` option warms the face and brings the temple gold onto the cheek. It tints both the strand pigment and the separate ivory diffuse lobe. The original emission and lid controls stay in place.

This pass updates the stored positions and their local offsets together. It keeps the v6 roots, strand order, point counts, radii and lip paint. The regional lengths and lifts in groom.json describe the saved curves. The original guide and double coat records describe the input to this pass. Recheck the evaluated coat at both sprite cameras through the motion library, including the closed smile, blinks and all three open mouths. A cheek groom affects the full set of views.

For the larger H2 color boundary use `--cheeks swept --temple near --soft-chin` or substitute `far` for a wider cream mask. Choose either `--temple` or the earlier `--cream-edge` option. The temple pass samples the median pigment of the noncream crown strands. It uses the gold fiber shader under the ivory lobe, with separate root and tip weights along each strand. The near edge runs closer to the eye. Both edges turn forward below the cheek and stop before the bib. The independent `--soft-chin` switch increases diffuse return in the two folds next to the chin. None of these color switches move the swept curves.

Use `--cheeks swept --temple mid --soft-chin` for H3. Mid follows the saved ends of the strands as well as the roots. Its gold edge drops from the temple toward the jaw, leaving the front of the cheek cream below the eye. The rear edge at the ear and the underside at the neck retain the Near weights.

## Tuft trials, 2026-12-12

**v4b remains the production coat.** Omit both trial presets and run the usual inner lip pass. K1 increased depth, but its regular lobes looked like feathers and split the bib. K2 blended the bases, restoring a continuous bib and clean silhouette, but lost the hair on the haunch. K3 gathered only the outer third of the gold fibers. The shoulder showed separate tips with visible strands. The side haunch still read as one soft patch, and the exposed flank looked stained during faint and yawn.

Luminance standard deviations on the enlarged 2x panels after Stable denoising and Full rest depth, in order of hair, tuft edge and broad patch scale.

| Coat | Three-quarter body | Side haunch |
| --- | --- | --- |
| Pick | 7.53 / 6.67 / 13.80 | 7.53 / 6.67 / 13.80 |
| v4b | 3.02 / 5.07 / 13.02 | 2.68 / 4.83 / 12.27 |
| K2 | 2.38 / 5.26 / 14.26 | 2.17 / 4.59 / 12.86 |
| K3 | 3.03 / 5.78 / 14.28 | 3.18 / 5.63 / 13.11 |

Append either option to the build command or use both to reproduce K3.

- `--tufts k2-trim` applies the tucked ivory bib and filler, cheek ruff, forelock, leg fringe and pom over the chosen body coat.
- `--tufts k3-body` applies the **rejected** body and upper arm experiment with lifted tips, loose filler and a pigment ramp that eases under the ear.

Read `groom.json` under `tuft_stats` for guide widths and long fiber arc lengths. The `Tuft shadows` object samples posed fibers for shadow rays only. Hide it with the coat when inspecting the bare rig.

## Controls and film

The armature object's fur_glow ranges from 0 to 3 with 1 at rest. The gold emits softly up to rest. Above 1, the eased pulse (1 minus the normalized remaining fraction raised to 1.9) deepens the amber, brightens the tips and warms ivory. horn_glow is pearl at 0 and fully lit at 1. Higher inputs saturate. horn_phase moves the dominant hue through one turn from 0 to 1. The ridge varies the local hue by about 32 degrees either side of that value. New properties get those defaults. Existing glow properties retain their values. The spiral band travels upward twice during a full hue cycle. The cost4 review pass forces both glows off only in the reopened in-memory scene.

Cycles emission is enabled. Blender 5.2 writes ViewLayer.Emission.R, G and B in multilayer OpenEXR files. Set image_settings.media_type to MULTI_LAYER_IMAGE before file_format. Use this layer for a halo during compositing. Combined includes the original light.

Use the named side and three_quarter cameras. Keep the lighting, color management, clamp values, transparent film, curve settings, registration and 1600 master pixels per meter. Downsample directly from the 4x PNG to 2x and 1x in linear premultiplied RGBA. The default master is 1280 square. The filter reports detached alpha islands and refuses a clipped input. For poses that exceed the field, pad at the original density and retain the pixel origin. See the companion look-card.md for offsets and samples.

## Posed and lighting proofs

~~~powershell
python "$src\run.py" --script clip_frames.py "$out" "$pet\clips\v3" --showcase --samples 6
python "$src\run.py" --script review.py "$out" posed --card "$pet\rig\v39\rig-card.json" --samples 5
python "$src\run.py" --script signatures.py "$out" --samples 9
python "$src\run.py" --script review.py "$out" detail,bare --px 600 --samples 10
~~~

clip_frames.attach imports actions locally, installs the V3 bridge and verifies playback on the original rig. All pose changes are in memory. The showcase uses steadying F20, heavy F15, trance F26 and F20, guard, faint, idle and hurt. After validating the unchanged actions it mutes the legacy idle mouth curve on the imported action and sets mouth to 1. A control check after rendering catches any change during evaluation. For current playback use clips/v4 and its matching bridge. Only emote.happy opens the mouth. For the idle and greeting comparison, replace the V3 path with the V4 path and replace --showcase with --only idle,emote.happy. Use a separate working copy since the proof writes its output to the same clips subdirectory. Omit --showcase for the earlier eight-frame set. The V3 proof checks every bound root on the eight selected samples, tests facial and guard centerlines against evaluated mouth and eyelid triangles, checks the floor envelope and renders matching surface IDs.

## Implementation

- coat.py computes rig-relative fields, pigments, pads and comb directions. strands.py samples triangles by area. fringe.py shapes the longer locks. contact.py trims the close cut through a mouth and blink sweep. smile.py parts the lip velvet and rechecks it. guards.py scatters overlapping lock centers and gathers the additional fibers into tapered tips.
- binding.py stores barycentrics and per-point local offsets. Geometry Nodes evaluate the posed triangle frame and world floor constraint.
- light.py and materials.py implement the shared studio setup, scattering, velvet, hard parts and driven glow.
- coverage.py and metrics.py compare primary ray IDs with and without the hair. The color table uses lossless film and the measured sheet medians. products.py, edges.py and speckle.py measure the actual reconstructed sprites.
- The test and board tools use the project Python with NumPy, Pillow and SciPy. They do not require Blender to be imported into that interpreter.
