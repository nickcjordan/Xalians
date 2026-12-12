# Hypnopet surface

Run from the repository root in PowerShell. The input must be a clean sculpt-654 rig with the V39 vertex order and oral and nose masks. Use a separate output directory for each working look. Keep the pinned scene and the source rig read-only.

~~~powershell
$pet = 'C:\dev\art-data\studio\blockout\hypnopet'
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
