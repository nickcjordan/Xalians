# Studio sprites

This package joins a Hypnopet V39 furred look and its baked motion library without changing the sculpt, weights, rest skeleton or materials. It writes straight-alpha Cycles PNG layers, a frame-atlas v2 profile, an embedded viewer, a delivery card and independent review images reconstructed from the packed pages.

Use the repository root on Windows, Python 3.14 with NumPy, Pillow 12 and SciPy, Node 24 and the pinned studio Blender. Keep products outside the checkout. Use a fresh output directory for each set of inputs or angles. The launcher calls the same slot-locked `runner.run_blender` as `art/studio/runner.py blender`, with `--python-exit-code 1` and optional Cycles counters. The CPU draws every frame unless a run folder is declared for the GPU, as described under Render device.

## Assemble and measure

In PowerShell, set the three input paths and output directory. The following commands use the rehearsal inputs.

```powershell
$p = 'art/studio/sprites'
$root = 'C:/dev/art-data/studio/blockout/hypnopet'
$look = "$root/sprites/v1/inputs/look-draft-1/furred.blend"
$clips = "$root/clips/v1"
$sheet = 'C:/dev/art-data/studio/hypnopet-look/refs/sheet-turnaround-v2.png'
$out = "$root/sprites/v1/rehearsal"
python "$p/run.py" --log sprites1-assemble assemble "$look" "$clips" "$out"
python "$p/run.py" --log sprites1-measure measure "$out" --scale 2 --side 0 5 --three-quarter 40 15
```

For the v2 bridge rehearsal run the following setup in the same shell. For production replace the look, clips and output with the paths authorized in GO FINAL.

```powershell
$clips = "$root/clips/v2"
$out = "$root/sprites/v1/rehearsal/bridge-v2"
```

Each clip release includes `animated.blend` and `clips.json`. The v1 path reads the rig's driver expressions and additive channels from the motion file. For a final release use the reviewed `rig_bridge.py` in the delivered clips folder. Use the approved look and clips paths and a fresh output directory. Check each command succeeds before continuing.

```powershell
python "$p/run.py" --log sprites1-final-assembly assemble "$look" "$clips" "$out" --bridge
python "$p/run.py" --log sprites1-final-bounds measure "$out" --scale 4 --side 20 5 --three-quarter 45 15
```

The bridge release also supplies `reference.npz`. Assembly calls its install function before assigning actions, reopens the saved scene, runs its consumer check and writes `consumer.json` for all samples including endpoints. Measurement and job startup verify every result and the independent skin floor sweep. `transfer.md` contains both tables. The gate rejects a pose or control error above 0.000001, a full-skin minimum below -1 mm, a missing sample, or a changed scene.

The first angle is azimuth in degrees from +X toward the front (-Y). The second is elevation above the horizon. Measurement sweeps every integer source pose, excluding duplicate endpoints. Each view includes all evaluated mesh vertices, coat points and a conservative radius allowance, plus 4 percent per edge, rounded out to the two-pixel grid at 1x. Use `--field path/to/measure.json` to preserve a previous measurement's field. The sweep rejects a changed scale or camera angles and any pose that no longer fits. The viewer reserves extra headroom for high sockets when the overlay is on. The camera uses 400 pixels per meter at 1x. Seven empties use a fixed ground, a skull midpoint, both iris centers on the gaze axes, a horn tip, an upright head-relative status marker and a closed-lip carry position. The renderer cross-checks their projected coordinates against Blender's camera.

`measure.json` records 3D sockets, floor minima in millimeters, motion selections, the two fixed canvases and sampled root errors. Each root test compares every evaluated root to the weighted position of the three referenced vertices of the deformed body. Motion checks compare each posed bone matrix with the source action. A partial sweep resumes at clip boundaries for the same scene and angles.

## Run A on the third look

The first full run uses the frozen third look, clips v3, one layer at three samples and only Pass A. Start with the paths above for `$p`, `$root` and `$sheet`. Use a fresh output folder. The floor switch is the one supplied on the coat modifier. Its value is verified again when the saved scene reopens.

```powershell
$a = "$root/sprites/v1/run-a"
$lookA = "$root/sprites/v1/inputs/look-draft-3/furred.blend"
$clips3 = "$root/clips/v3"
python "$p/run.py" --log sprites1-a-v3-assembly assemble "$lookA" "$clips3" "$a" --bridge --floor-clamp
python "$p/run.py" --log sprites1-a-v3-bounds measure "$a" --scale 4 --side 20 5 --three-quarter 45 15
python "$p/job.py" start "$a" --threads 12 --stages A --samples 3 --timing --clips idle move act.light act.heavy hurt evade guard held displaced faint sig.empathic-steadying sig.chromatic-horn-trance
python "$p/job.py" status "$a"
python "$p/boards.py" "$a" 2 --pass-a --available
# After completion
$logs = (Get-Content art/studio/runner.json -Raw | ConvertFrom-Json).work
python "$p/cost.py" "$a" "$logs/logs/sprites1-run-a.log" --job
python "$p/product.py" "$a" "$sheet" 1 3 --page-budget 41943040 --jobs 4
```

The contact boards select the nearest distinct Pass A frames to the measured extremes. The 40 MiB limit applies only to the separate page preview, including metadata. It is copied into the numbered product beside the independently validated lossless atlas. A different run directory or look, motion, clip manifest, scale, sample count or seed invalidates the cache.

## Render

```powershell
python "$p/job.py" start "$out" --threads 12 --stages motion R --timing
python "$p/job.py" status "$out"
python "$p/boards.py" "$out" 1 --available
```

The detached supervisor records its PID and state in `job.json`. Blender writes `blender.pid` and `cache/times.jsonl`. The runner log is under the configured studio logs directory using `sprites1-<output directory name>.log`. Check `job.log` for failures. Stop after the active frame with the following command.

```powershell
python "$p/job.py" stop "$out"
```

Between frames Blender reads `control.json`. Set `threads` to 1 through 24, `pause` to true to hold the loaded scene, or `stop` to true to release it. Start clears pause and stop. If you omit `--threads`, it keeps the last allocation, initially 12. If stopped or interrupted, repeat the start command. A worker writes a temporary PNG and renames it after saving its timing record. It drops any interrupted final log line on restart. Cache settings pin the source, scene and measurements by SHA-256. Resume checks the full PNG stream, mode, dimensions and content. It schedules only missing or damaged layers. Each cache file uses `cache/<clip>/<facing>/<zero-based source index>/<one-based layer>.png`. Blender frame one maps to cache index zero.

`motion` samples four distinct poses per action. `R` requests one second of idle and all of hurt and act.light at 12 fps. `A` requests every other source frame. `B` adds odd indices except for held and idle. Repeated stages share cached files. The rehearsal uses 16 samples per layer. The first job can choose a different fixed value with `--samples`. All subsequent jobs inherit that value. Each layer uses no denoising and a deterministic seed shared across poses, different for each layer. By default all other light-path settings come from the look. Do not change them in a live cache.

## Render device

Every product so far was drawn on the CPU, and that stays the default. A run folder can instead be declared for the laptop's GPU (OptiX) before its first frame:

```powershell
python "$p/job.py" start "$out" --stages proof --samples 9 --device OPTIX
```

The declaration is written to `render-device.json` and becomes part of `cache/settings.json`, so later jobs on that folder inherit it without the flag. One device per product: a cache that has frames refuses the other device, and the repair, yawn, full-rate and emote adoption steps refuse to combine folders drawn on different devices. A CPU folder has no declaration file and keeps the settings signature it always had, so existing caches stay valid. Only the production queue uses the declared device. The measurement and trial modes of `render.py` stay on the CPU.

A GPU job runs under `gpu_watch.py`. It reads the machine's used graphics memory twice a second, refuses to start without a reading or above 6,000 MiB, stops Blender's process tree as soon as a reading passes 6,000 MiB, and writes the readings to `gpu-memory.log`. Every half minute it also logs the card's temperature, load, power draw and the driver's headroom to its thermal limit, and it stops a render that sits at that limit for about two minutes. A stopped job resumes from its cache with the same start command. The job log ends with the peak memory, the hottest reading and the least headroom. This laptop crashed three times at the 8 GB ceiling in earlier work. Do not raise the limit to make a render fit; draw that product on the CPU. Only OptiX is offered because only OptiX was measured, and there is no fallback to CUDA or the CPU.

Measured on run E's scene and 26 preflight views on 2026-12-22 (`docs/design/creature-studio-orchestrator-cost.md` on branch `studio-orchestrator-lean`, GPU trial result): 2.4 s a view against 12.5 s, peak graphics memory 2,067 MiB. At delivered size a GPU frame differs from the CPU frame by less than two CPU frames with different seeds differ from each other. The GPU frame is darker by about 0.4 of one 8-bit level on average, with alpha lower by 0.2. Two GPU runs with the same seed are not bit-identical: up to 0.002% of covered pixels differ by one level, so a check that compares a redrawn GPU frame by hash will fail.

Not yet done: a full 968-view GPU set, and the Stable and export steps on GPU masters. Compare the first full GPU set against run E's product at delivered size before it replaces anything. The 0.4 level difference is a look change, so whether a product uses the GPU is Nick's decision. He approved it on 2026-12-22 for the next sprite set, on the condition that it does not strain the machine: report the peak memory, hottest reading and least headroom from the first full set, and go back to the CPU if the guard stops it.

## Run B and emission

Use the approved look release and a separate output from Run A. These commands use the same field and preserve the origin. If the source changes between the glow review and the full render, keep the glow review separate and start with a fresh directory. The CPU budget and choice to enable the halo are set by the review. Set `$threads` to the current allocation. Start each new job after the preceding job completes. Read job status and save timing counters before replacing its log.

```powershell
$clips = "$root/clips/v3"
$look = "$root/look/v2/furred.blend"
$out = "$root/sprites/v1/run-b"
$field = "$p/hypnopet-field.json"
$reference = 'C:/dev/art-data/studio/hypnopet-look/refs/glow-b-inner-glow.png'
$threads = 10
python "$p/run.py" --log sprites1-b-assembly --limit $threads assemble "$look" "$clips" "$out" --bridge --floor-clamp --emit
python "$p/run.py" --log sprites1-b-bounds --limit $threads measure "$out" --scale 4 --side 20 5 --three-quarter 45 15 --field "$field"
python "$p/job.py" start "$out" --threads $threads --stages glow --passes 3 --samples 3 --timing
python "$p/job.py" status "$out"
# After the 60 layer images, use the S5 settings from the glow review
python "$p/halo_board.py" "$out" "$reference" 1 --layers 3 --settings "$out/halo.json"
python "$p/grain.py" "$out" idle 1 --passes 3 --clamp-board 1
```

The nine glow poses and one idle pose use the real controls at the source indices in `plan.GLOW_POSES`. The proof board enables compositing only in memory. Check the `strength-` panels for 0.6, 1.0 and 1.5 times the selected weights and the idle panels for the rest test. Use `--aura 0.55` for the idle test and `--settings` to supply a custom JSON. The field file contains only the scale, angles, canvases and origins measured on run A. Omit `--field` for a new fit to the supplied rig and coat. For a separate test of the wiring on look v1 use a dedicated assembly and measurement as above. Then run `python "$p/run.py" --limit 3 render "$out" --threads 3 --glow-proof 3` and `python "$p/halo_board.py" "$out" "$reference" 0`. The latter test uses a private `proof/` directory and four poses with full glow plus idle at rest. It never alters the delivered actions or populates the regular render cache.

The Emit pass is saved from the same Cycles render as the PNG. The production assembly also uses `--horn-mask`. An additional value AOV reads the supplied look_horn attribute on visible skin, leaving the material output unchanged. It supplies a separate HornMask coverage channel in every emission sidecar. At export the weighted mask and emitted hue isolate the horn. The horn control determines the strength of its own blur. Rest has zero horn bloom. The Blender 5.2 writer uses a temporary uncompressed multilayer EXR and extracts the linear RGB Emission channels as compressed half floats in `NNN.emit.npz`. Cycles has already weighted them by coverage. A missing or unreadable sidecar schedules that layer again. Export takes the linear mean before the blur. `halo.json` beside the profile is copied from the package on first job startup. For the approved production setup it enables the outer glow, leaves `restAura` at zero and uses a separate `hornBloom` configuration. Assemblies without the horn pass start with both effects disabled. Tune the two standard deviations in millimeters, their weights, the share inside the coat, the opacity multiplier and maximum alpha, the reach and the width of the edge fade. Re-export without modifying the rendering cache. `saturationRange` and `neutralShare` reduce the contribution from ivory and the white eye reflections. The larger of the horn control and half the coat control above one, clamped to the unit interval, controls the halo. With `restAura` at its default of zero, zero gain bypasses compositing. A positive `restAura` adds an exterior-only halo from bright saturated gold in the rendered color. Its strength falls with increasing emission gain. See `export.json` for the exact settings and every active sample with margins and faded edges.

Use a fresh directory for the full run. Preserve the glow review separately before using its former path. The closed-mouth v4 actions replace the v3 test actions, so even the glow frames require a new cache. Set the look path to the approved release. The source manifest drives both passes, the stage, and the boards. A clip with open and close markers appears midway between those markers on the glance sheet. Other new clips default to their midpoint.

```powershell
$threads = 22
$out = "$root/sprites/v1/run-b"
$field = "$p/hypnopet-field.json"
$reference = 'C:/dev/art-data/studio/hypnopet-look/refs/glow-b-inner-glow.png'
$clips = "$root/clips/v4"
$look = "$root/look/v3/furred.blend"
python "$p/run.py" --log sprites1-b-assembly --limit $threads assemble "$look" "$clips" "$out" --bridge --floor-clamp --emit --horn-mask --mouth-exception emote.happy
python "$p/run.py" --log sprites1-b-bounds --limit $threads measure "$out" --scale 4 --side 20 5 --three-quarter 45 15 --field "$field"
$logs = (Get-Content art/studio/runner.json -Raw | ConvertFrom-Json).work
$first = @("sig.empathic-steadying","sig.chromatic-horn-trance","act.heavy","act.light","emote.happy","idle")
$names = (Get-Content "$out/source.json" -Raw | ConvertFrom-Json).rows.name
$order = $first + @($names | Where-Object { $_ -notin $first })
python "$p/job.py" start "$out" --threads $threads --stages A --samples 3 --split-samples --timing --clips $order
python "$p/cost.py" "$out" "$logs/logs/sprites1-run-b.log" --job --first 40
# After all Pass A views have layer one, use the original first product settings
python -c "from pathlib import Path; import json, sys; p=Path(sys.argv[1]); d=json.loads(p.read_text(encoding='utf-8-sig')); d['hornBloom']=dict(enabled=True,sigmaMm=[4.3,7.2],weights=[1.16,.59],innerShare=.48,maxAlpha=.66); d.pop('innerBloom',None); d.pop('glowDepth',None); d.pop('coatLight',None); p.write_text(json.dumps(d,indent=2),encoding='utf-8')" "$out/halo.json"
python "$p/run.py" --log sprites1-b-gain --limit $threads render "$out" --threads $threads --gain-proof
python "$p/halo_board.py" "$out" "$reference" 2 --layers 1 --recheck --settings "$out/halo.json"
python "$p/product.py" "$out" "$sheet" 1 6 --jobs 4 --page-budget 46137344
python "$p/job.py" start "$out" --stages A --passes 2 --timing
# During layer two, restore current settings and compare effects on the first layer
python -c "from pathlib import Path; import json, sys; d=json.loads(Path(sys.argv[1]).read_text()); d.pop('glowDepth',None); d.pop('coatLight',None); Path(sys.argv[2]).write_text(json.dumps(d,indent=2),encoding='utf-8')" "$p/halo.json" "$out/halo.json"
python "$p/glow_compare.py" "$out" "$out/products/1/halo.json" "$out/halo.json"
python "$p/glow_compare.py" "$out" "$out/products/1/halo.json" "$out/halo.json" --inner "$reference"
# Once both idle F1 views have two layers
python "$p/grain.py" "$out" idle 1 --passes 2
python "$p/grain.py" "$out" idle 1 --passes 2 --clamp-board 7 --settings "$out/halo.json"
# After the second layer completes, publish the fallback
python "$p/product.py" "$out" "$sheet" 2 7 --jobs 6 --page-budget 46137344
node "$p/check_viewer.mjs" "$out"
python "$p/depth_board.py" "$out" "$reference"
python "$p/depth_board.py" "$out" "$reference" --corrected
python -c "from pathlib import Path; import json, sys; d=json.loads(Path(sys.argv[1]).read_text()); d.pop('coatLight',None); Path(sys.argv[2]).write_text(json.dumps(d,indent=2),encoding='utf-8')" "$p/halo.json" "$out/halo.json"
python "$p/product.py" "$out" "$sheet" 3 8 --repeat --jobs 5 --page-budget 46137344
node "$p/check_viewer.mjs" "$out"
python "$p/spill_board.py" "$out" "$reference"
Copy-Item "$p/halo.json" "$out/halo.json"
python "$p/product.py" "$out" "$sheet" 4 9 --repeat --jobs 2 --page-budget 46137344
node "$p/check_viewer.mjs" "$out"
```

Run B stopped before the 24 fps upgrade on look v3. Product 3 repeats the 12 fps schedule with the corrected interior glow. Product 4 repeats it again with the approved strong ivory spill and half rim. Build the spill comparison from the third export before replacing it. Preserve its cache. The `--repeat` flag publishes a new number using the same render step and leaves every preceding release intact. The depth comparison reads the complete nine-sample Pass A export and the matching emission sidecars. Run it before changing the settings or rebuilding the frames. The comparison does not modify the atlas or enable an effect.

The depth adjustment reads the coat shader's emitted green, which varies with surface orientation, limb side, lock tip and rim. The only stored color passes are the display PNG and linear Emit. There is no separate linear unlit layer. The adjustment uses fixed thresholds after the inner bloom and applies only to emitting gold above a coat control of 1. At 2.7 its full strength is 0.56. The amber correction shifts only green in the midtones and falls to zero below 113 or above 230. The mask rejects eye circles, horn coverage, non-emitting areas and the ivory emission spectrum. Mixed fibers share coverage. Compare new looks against the peak and ramp boards before carrying the constants to a different shader.

## Run C on look v4 and clips v4 plus v5

Keep Run B as the fallback. Start in a fresh output folder. Each pass uses one layer of nine samples and the same random seed. Use the input paths above for `$p`, `$root` and `$sheet`. Wait for each detached job to report complete before starting another job on that folder. Check the logs and stop on any error. The preflight reuses 14 regular Pass A views, including the closest measured poses to the field edges for faint, displaced, happy and held. Keep at least eight clear master pixels in each facing.

```powershell
$threads = 22
$out = "$root/sprites/v1/run-c"
$clips = "$root/clips/v4"
$look = "$root/look/v4/furred.blend"
$field = "$p/hypnopet-field.json"
$logs = (Get-Content art/studio/runner.json -Raw | ConvertFrom-Json).work
python "$p/run.py" --log sprites1-c-assembly --limit $threads assemble "$look" "$clips" "$out" --bridge --floor-clamp --emit --horn-mask --mouth-exception emote.happy
python "$p/run.py" --log sprites1-c-bounds --limit $threads measure "$out" --scale 4 --side 20 5 --three-quarter 45 15 --field "$field"
Copy-Item "$p/run-c.json" "$out/halo.json"
python "$p/job.py" start "$out" --threads $threads --stages preflight --samples 9 --timing
python "$p/job.py" status "$out"
# After preflight completes
python "$p/preflight.py" "$out"
if ($LASTEXITCODE) { throw 'Check field margins' }
python "$p/cost.py" "$out" "$logs/logs/sprites1-run-c.log" --job
Copy-Item "$out/cost/job-results.json" "$out/cost/preflight.json"
python "$p/job.py" start "$out" --threads $threads --stages A --timing
# After the remaining 462 views
python "$p/cost.py" "$out" "$logs/logs/sprites1-run-c.log" --job
Copy-Item "$out/cost/job-results.json" "$out/cost/a.json"
```

Add the two clips from v5 on a copy. The bridge checks all actions and endpoints. The extension requires exact agreement on all existing clip records and the original scene identity. The measurement reuses the original 473 poses and sweeps 99 new poses. These commands run sequentially for a rebuild. When running concurrently, share the CPU allocation between the two jobs.

```powershell
$emotes = "$out/emotes"
$more = "$root/clips/v5"
python "$p/run.py" --log sprites1-c-extend --limit 3 extend "$out" "$more" "$emotes"
python "$p/run.py" --log sprites1-c-emote-bounds --limit 3 measure "$emotes" --scale 4 --side 20 5 --three-quarter 45 15 --field "$field"
Copy-Item "$out/halo.json" "$emotes/halo.json"
python "$p/emotes.py" "$emotes" --field-only
python "$p/job.py" start "$emotes" --threads 3 --stages emotes --samples 9 --timing
# After four previews, inspect both facings. This proof uses the earlier E finish.
python "$p/emotes.py" "$emotes"
# After approval of cheer and completion of both jobs
python "$p/adopt.py" "$out" --hold-yawn
python "$p/job.py" start "$out" --threads $threads --stages A --clips emote.cheer --timing
# After the 38 remaining cheer views
python "$p/cost.py" "$out" "$logs/logs/sprites1-run-c.log" --job
Copy-Item "$out/cost/job-results.json" "$out/cost/cheer.json"
```

Adoption archives the original source, measurement, transfer proof and timing data under `parent-v4/`. It keeps the original 476 cache entries, admits both cheer previews, reserves the yawn in `alternate.json` and leaves its original F28 pair under `emotes/` for comparison. The scene contains all actions. The reserved clip is absent from the published timeline until a replacement is selected.

### Finish and publish

Stable uses the pinned Blender Open Image Denoise CPU libraries on neutral gray. It preserves the original broad tones, transparent strand colors and alpha, and protects dark linework. It stores separate PNGs and checksums under `stable/`. The settings, implementation hash and DLL hashes live beside `halo.json` in `denoise.json` and `denoise-library.json`. Use a single watcher on each cache. If running `stable_cache.py "$out" --watch --jobs 2` at low priority during rendering, stop it by creating `$out/stop-denoise`, wait for exit, and remove that marker before restarting. Always run a final non-watching sweep after the last raw frame.

Full uses a mask-normalized shade map with two 33-pixel box filters on each 4x master. Gold and ivory strengths are both 1. The effect falls to zero as fur glow goes from 1 to 2.69. It runs after Stable and before the sparkle clamp, halo, colored horn bloom, inner bloom, glow depth, ivory spill and half rim. The packed profile records the settings in `spriteFinish`. The input to the atlas packer remains the standard studio-hd profile. To replay the comparison sheets run `noise_board.py`, `peak_board.py` and `rest_board.py` on the cached output. Rest depth was previewed after the glow before moving to its approved production order.

### Isolated yawn

Wait for the replacement look before this preflight. The scene still checks all 587 consumer samples before narrowing the measurement to the 60 unique yawn poses. The comparison uses matching color settings on both versions. Only the two F28 views run before review.

```powershell
$yawn = "$out/yawn"
$repair = "$root/look/v4b/furred.blend"
python "$p/run.py" --log sprites1-y-assembly --limit 3 assemble "$repair" "$more" "$yawn" --bridge --floor-clamp --emit --horn-mask --mouth-exception emote.yawn --yawn-only
python "$p/run.py" --log sprites1-y-bounds --limit 3 measure "$yawn" --scale 4 --side 20 5 --three-quarter 45 15 --field "$field"
Copy-Item "$out/halo.json" "$yawn/halo.json"
python "$p/job.py" start "$yawn" --stages yawn --threads 3 --samples 9 --timing
# Once complete
python "$p/yawn.py" "$out"
# Only after approval
python "$p/job.py" start "$yawn" --stages A --threads $threads --samples 9 --timing
# Once all 60 Pass A views exist
python "$p/stable_cache.py" "$yawn" --jobs 2
'{"emote.yawn":"yawn"}' | Set-Content -Encoding ascii "$out/alternate.json"
```

For the 15-clip release, select the approved yawn above before publishing. If the yawn would delay release by more than about 15 minutes, publish these 14 clips first with the reservation left at null. Complete both final Stable sweeps before packing the combined release.

```powershell
python "$p/stable_cache.py" "$out" --jobs 2
python "$p/boards.py" "$out" 10 --pass-a
python "$p/product.py" "$out" "$sheet" 1 15 --jobs 7 --page-budget 46137344
node "$p/check_viewer.mjs" "$out"
```

### Run C product 2

Keep product 1 unchanged. Use the combined fifteen-clip product above. The additional scene loads the approved v4b file with the full action library. Its new sweep must match the original measurements, reference poses and controls for all 572 frames. Two queues share this scene. Wait for each detached job to finish before collecting its counters or starting the next. If interrupted, resume with the same start command. To stop at the next frame use `python "$p/job.py" stop "$full"`.

```powershell
$full = "$out/full-rate"
python "$p/run.py" --log sprites1-f-assembly --limit 22 assemble "$repair" "$more" "$full" --bridge --floor-clamp --emit --horn-mask --mouth-exception emote.happy --mouth-exception emote.yawn --mouth-exception emote.cheer
python "$p/run.py" --log sprites1-f-bounds --limit 22 measure "$full" --scale 4 --side 20 5 --three-quarter 45 15 --field "$field"
Copy-Item "$out/halo.json" "$full/halo.json"
python "$p/job.py" start "$full" --threads 22 --samples 9 --stages lips --timing
python "$p/job.py" status "$full"
# After the 52 mouth repairs
python "$p/cost.py" "$full" "$logs/logs/sprites1-full-rate.log" --job
Copy-Item "$full/cost/job-results.json" "$full/cost/lips.json"
python "$p/stable_cache.py" "$full" --jobs 2
python "$p/lip_board.py" "$out"
# Inspect review/preflight-lips.jpg before starting the in-betweens
python "$p/job.py" start "$full" --threads 22 --samples 9 --stages between --timing
# After the last in-between
python "$p/cost.py" "$full" "$logs/logs/sprites1-full-rate.log" --job
Copy-Item "$full/cost/job-results.json" "$full/cost/between.json"
python "$p/stable_cache.py" "$full" --jobs 2
python "$p/product.py" "$out" "$sheet" 2 16 --jobs 10 --page-budget 46137344
node "$p/check_viewer.mjs" "$out/products/2"
node "$p/check_runtime.mjs" "$out"
```

#### Pass B and mouth repairs

1. Keep the v4 Pass A render cache intact. Its indices start at zero on the 24 fps timeline. Pass A takes every other frame. For the repair queue, read the mouth control on those samples. Values below 0.62 select even indices 4 through 32 for `emote.happy` and 6 through 26 for `emote.cheer`, inclusive. Render these 15 and 11 poses in both facings with v4b under `full-rate`. This supplies 52 replacements without overwriting v4. Yawn already uses v4b under `yawn`.
2. Run `python "$p/lip_board.py" "$out"` after the Stable cache is available. It applies the same Stable and Full finish to both looks and compares happy F11 and cheer F13 in both views. Board labels start at one. Inspect `review/preflight-lips.jpg` for the dark opening and tongue. Check that all four entries in `review/preflight-lips.json` show changed pixels and zero outside the mouth.
3. Run the `between` queue for the missing odd indices. The brief keeps the slower idle and held loops at 12 fps to limit the number of cached frames and atlas pages. The reviewer accepted the existing quick dip on held F10. The other thirteen clips advance at 24 fps with their original timing. Reuse a hold only when every bone matrix, socket, control, bound and floor measurement matches. Of 412 extra views, 20 are exact holds and two reuse yawn F28 (index 27) from preflight. The other 390 come from v4b in `full-rate`. The total is 988 views per scale.
4. Check `frameSources` in `export.json` for the relative cache folder and zero-based source index of each pose. The product builder runs `python "$p/compare_rates.py" "$out" "$out/products/1" 16` after packing and building the review boards. Use that command separately only on a working copy with both reviews available. It checks the original timeline, the v4b routing, all 524 unchanged views and the 52 repairs at both scales. Alpha must match exactly. The checker allows a one-level filtering difference in a two-pixel border around the mouth crop. Check the four `review/mouth-emote.*-*-16.jpg` strips at 400 percent through opening and closure. Read `review/steps-16.md` and its JSON for median and largest steps and any step more than twice both neighbors. Only the original held F10 dip was flagged.

#### Repack product 2 without Blender

Run in PowerShell from the repository root with the dependencies above. Leave both published folders alone. Make a fresh working copy named `run-c` under a different parent. Keep all three scene timestamps because the cache checks them. The first copy includes the base, `yawn` and `full-rate` scenes, metadata, raw layers and Stable caches. The second supplies the product 1 manifest, atlas and quality baseline for comparison.

```powershell
$p = 'art/studio/sprites'
$base = 'C:\dev\art-data\studio\blockout\hypnopet\sprites\v1'
$source = "$base\run-c"
$copy = "$base\repack-$(Get-Date -Format yyyyMMdd-HHmmss)\run-c"
$sheet = 'C:/dev/art-data/studio/hypnopet-look/refs/sheet-turnaround-v2.png'
New-Item -ItemType Directory -Path $copy -ErrorAction Stop
robocopy.exe "$source" "$copy" /E /COPY:DAT /DCOPY:T /XJ /R:1 /W:1 /XD products review frames atlas page-atlas parent-v4 emotes cost /NFL /NDL /NJH /NJS
if ($LASTEXITCODE -ge 8) { throw 'Cache copy failed' }
robocopy.exe "$source\products\1" "$copy\products\1" /E /COPY:DAT /DCOPY:T /XJ /R:1 /W:1 /NFL /NDL /NJH /NJS
if ($LASTEXITCODE -ge 8) { throw 'Baseline copy failed' }
python "$p/product.py" "$copy" "$sheet" 2 16 --jobs 10 --page-budget 46137344
if ($LASTEXITCODE) { throw 'Repack failed' }
node "$p/check_viewer.mjs" "$copy/products/2"
if ($LASTEXITCODE) { throw 'Viewer check failed' }
node "$p/check_runtime.mjs" "$copy"
if ($LASTEXITCODE) { throw 'Runtime check failed' }
```

The builder exports frames from the cache, packs and validates the game atlas, builds the compressed page preview and writes the review and viewer to `$copy/products/2`. To rebuild product 1 too, replace the second copy and its error check with `python "$p/product.py" "$copy" "$sheet" 1 15 --jobs 7 --page-budget 46137344`. Wait for a successful build before packing product 2.

#### Export finish

The glow is baked into the sprites during export. A halo extends beyond the silhouette. Inner bloom softens the brightest locks. A depth adjustment restores shadows in glowing gold. Ivory spill warms nearby cream fur and a half-strength rim lights the gold tips. The spill is strongest within five game pixels and fades to zero at nineteen. The rim fades out at two and a half pixels inside the edge. The masks use the original coverage before compositing, weighted emission spectra, the horn mask and protected eye circles. They leave alpha intact. A coat level of one skips both final effects. The colors and thresholds are specific to the delivered Hypnopet shaders.

## Run D on look v5

Use PowerShell at the repository root with the Visual Studio x64 tools environment loaded. Set `$env:STUDIO_DATA` to the studio data directory containing `blockout` and `hypnopet-look`. Use a fresh run directory. Keep the stage R copy separate. While sharing the machine, require 9 GB free before starting Blender, pause below 4 GB, and use eight threads or fewer. The launcher uses the studio runner and the shared slot. Run the following setup once.

```powershell
$p = 'art/studio/sprites'
$root = "$env:STUDIO_DATA/blockout/hypnopet"
$refs = "$env:STUDIO_DATA/hypnopet-look/refs"
$sheet = "$refs/sheet-turnaround-v2.png"
$clips = "$root/clips/v5"
$old = "$root/sprites/v1/run-c/products/2"
$d = "$root/sprites/v1/run-d"
$r = "$d/rehearsal"
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
node "$p/check_viewer.mjs" "$old"
New-Item -ItemType Directory -Path "$r/look"
Copy-Item "$root/look/work5/F2d/*" "$r/look" -Include *.blend,*.json,bib.npz -Exclude *.eyes.json
$out = $r
$look = "$r/look/furred.blend"
$threads = 8
$tag = 'R'
```

Run the next block first on the rehearsal copy and then on the approved look after the final handoff. Check the exit status of every command. Stop on a failure. Measurement fits each view at 400 pixels per meter on the 1x grid. Compare the new sizes and origins with hypnopet-field.json. The sweep tests all packed strand lengths against the posed meshes and counts crossings on both sides of a fold separately from single contacts. The 8-pixel master margin gate is before glow.

```powershell
$cpp = (Resolve-Path "$p/strand_probe.cpp").Path
Push-Location "$out"
cl.exe /nologo /std:c++17 /EHsc /LD /O2 "$cpp"
Pop-Location
$eye = @()
if ($tag -eq 'D') { $eye = @('--eye-mask') }
python "$p/run.py" --log "sprites2-$tag-assembly" --limit $threads assemble "$look" "$clips" "$out" --bridge --floor-clamp --emit --horn-mask @eye --mouth-exception emote.happy --mouth-exception emote.yawn --mouth-exception emote.cheer
python "$p/run.py" --log "sprites2-$tag-bounds" --limit $threads measure "$out" --scale 4 --side 20 5 --three-quarter 45 15 --sweep $threads
Copy-Item "$old/halo.json" "$out/halo.json"
if ($tag -eq 'R') {
    python "$p/single_scene.py" "$out" --rehearsal
    python "$p/run.py" --log sprites2-R-locate --limit $threads crossing_trial "$out" --threads $threads
} else {
    python "$p/single_scene.py" "$out"
}
python "$p/job.py" start "$out" --threads $threads --stages proof --samples 9 --timing
python "$p/job.py" status "$out"
```

The rehearsal originally ran the measurement without `--sweep`, followed by `python "$p/run.py" --log sprites2-R-sweep --limit $threads sweep "$out" --threads $threads`. The combined command above avoids evaluating the same pose twice. After the proof job completes, use the unchanged release 6 finish for the comparison. The rehearsal also marks projected exit points.

```powershell
python "$p/stable_cache.py" "$out" --jobs 2
python "$p/coat_boards.py" "$out" "$old" "$refs" --jobs 2 --glow-test
if ($tag -eq 'R') {
    python "$p/crossing_board.py" "$out" "$old" "$refs"
} else {
    python "$p/eye_board.py" "$out"
}
```

The optional sampling diagnosis is confined to the rehearsal. Use eight threads or fewer with 9 GB free. It compares faint F32 at 9, 18 and 36 samples in separate caches, through Stable and Full. It checks the 9-sample finish against the original proof pixel for pixel.

```powershell
python "$p/run.py" --log sprites2-R-snout --limit 8 render "$r" --threads 8 --faint-trial
python "$p/snout_board.py" "$r"
```

To test visible eye coverage on the original rehearsal, rerender only the six matched pairs in a separate cache. Production records EyeMask beside HornMask in the same camera samples. A positive sample means the camera saw an eyeball. An occluded eye leaves an empty mask. The exporter applies the coat finish to the visible lids and forelock. For exact continuity with the previous open eyes, retain the previous finish on the box-filter footprints of visible eye pixels. The board compares 4x, 2x and 1x pixel values before writing the 2x and enlarged crops.

```powershell
python "$p/run.py" --log sprites2-R-eyes --limit 8 render "$r" --threads 8 --eye-trial
python "$p/eye_board.py" "$r"
```

On GO FINAL set the following variables and repeat the assembly, measurement, sweep and proof blocks above. The ten standard pairs plus five additional ear poses now give 30 views. The comparison includes idle F25, steadying F22 and faint F32 in lids-1.jpg. The glow test uses inner bloom 0.26 and depth 0.67. Keep the release 6 comparison and the final production finish separate. The settings in halo.json can change after proof without invalidating the raw renders.

```powershell
$out = $d
$look = "$root/look/v5/furred.blend"
$threads = 22
$tag = 'D'
```

For the parallel run, the 09:05 review authorized drawing after the independent framing and consumer checks while the strand sweep continued. Keep at least 9 GB free when sharing the machine. In a fresh shell with the same variables, during the combined sweep above, run this block in place of the original proof launch. Use three logical CPUs for the sweep and 19 for drawing. The two processes use separate partial measurements. Run single_scene.py without --plan-only after the complete sweep. It checks the measurements against the render plan. Both jobs use the studio slot lock. The sweep report is required before publication.

```powershell
python "$p/run.py" --log sprites2-D-field --limit 19 measure "$out" --scale 4 --side 20 5 --three-quarter 45 15
Copy-Item "$old/halo.json" "$out/halo.json"
python "$p/single_scene.py" "$out" --plan-only
python "$p/job.py" start "$out" --threads 19 --stages proof --samples 9 --timing
```

The first preflight job saved 20 views before the memory guard stopped it. With the coat builder finished, the reviewer set the reserve to 4 GB. Repeating the same proof command reused the 20 checked views and completed the other ten. The sweep, final proof masters, cameras, lights, mouth exceptions and both mattes were checked before the restart. The D1 review approved Half shade, 0.26 inner bloom and 0.67 depth. Apply the settings after building the preflight comparisons. Check the 16-second mean on the unshared 22-thread views. The assembled scene stays fixed during both passes.

A takes the even source indices. Four odd-length clips round up individually, giving 288 frames per facing. B fills 206 more frames per facing and keeps idle and held at 12 fps. An odd sample identical to an adjacent pose in every matrix, socket, bound, control and floor height shares its image. All samples come from one folder. No adoption, mouth repair scene or alternate clip is needed.

```powershell
$env:PYTHONPATH = (Resolve-Path "$p").Path
python -c "from pathlib import Path; from job import read, save; from coat_boards import proof_settings; save(Path(r'$out/halo.json'),proof_settings(read(Path(r'$old/halo.json')),.5,'depth'))"
python "$p/job.py" start "$out" --threads 22 --samples 9 --stages A --timing
python "$p/repair_candidates.py" "$out"
python "$p/job.py" status "$out"
# During A, repeat as clips finish
python "$p/stable_cache.py" "$out" --jobs 1
python "$p/draft_strips.py" "$out" A
# When A finishes, verify Stable before starting B. Pack product 1 during B.
python "$p/stable_cache.py" "$out" --jobs 2
if ($LASTEXITCODE) { throw "Inspect the flagged Stable frame before continuing" }
python "$p/job.py" start "$out" --threads 22 --samples 9 --stages B --timing
python "$p/stable_cache.py" "$out" --jobs 2
python "$p/product.py" "$out" "$sheet" 1 1 --previous "$old" --jobs 3 --page-budget 46137344
node "$p/check_viewer.mjs" "$out/products/1"
python "$p/job.py" status "$out"
# After B completes
python "$p/stable_cache.py" "$out" --jobs 2
python "$p/product.py" "$out" "$sheet" 2 2 --previous "$old" --jobs 8 --page-budget 46137344
node "$p/check_viewer.mjs" "$out/products/2"
node "$p/check_runtime.mjs" "$out"
node "$p/check_viewer.mjs" "$old"
```

Review uses native atlas pixels. Each product includes the original-speed loops, a twelve-second reel with event excerpts and the full chain. The idle comparison measures consecutive frames inside the eroded intersection of the gold regions. Use the full-size strips to distinguish motion from shimmer. For a repack, keep the approved plan, sweep, motion archive, scene timestamps, raw and Stable caches, measurement, transfer and settings. Use a separate working copy retaining the original folder name. Preserve product 1 for the product 2 comparison.

### Product 3 with lighter glow shadows

Start with the working frames and export of product 2 intact. The review selected depth 0.25 after comparing 0.67, 0.45, 0.25 and zero on heavy F16 and steadying F22. The repeat changes only glow depth. It exports the 112 views above unit fur glow from the existing Stable masters and hard-links the remaining 876 working PNGs on the same volume before replacing the working directory. It checks the decoded lossless cells at both scales against product 2 before publication. Every alpha byte and every channel of each unaffected cell must match. The page preview is lossy and has its own validation.

```powershell
$env:PYTHONPATH = (Resolve-Path "$p").Path
python -c "from pathlib import Path; from job import read, save; from pack_product import verified; d=Path(r'$out'); verified(d); cfg=read(d/'products/2/halo.json'); cfg['glowDepth']['strength']=.25; save(d/'halo.json',cfg)"
python "$p/product.py" "$out" "$sheet" 3 3 --depth-only --previous "$old" --jobs 2 --page-budget 46137344
node "$p/check_viewer.mjs" "$out/products/3"
node "$p/check_runtime.mjs" "$out"
```

If packing fails after the depth export, repeat the product command with the same settings. A retry accepts the original export record or its exact counterpart with the new halo and input hashes. It repeats the same 112 views and verifies the retained images again.

### Product 4 with the look v6 face repairs

Use the product 3 working PNGs, measurements, original caches and depth 0.25 configuration. Keep v5 and v6 in separate render folders. The second assembly must have identical bridge samples, animation, poses, camera fields and bounds. Only the face material and cast shadows change. Use the delivered v6 scene with its skull-relative lining. The render worker selects the surface treatment per view in memory. It never changes the animated blink value on the rig.

The candidate set uses blink at least 0.5 plus open side mouths. After idle and held sampling and the faint holds there are 249 candidate masters. The original camera eye pass narrows that list to 165. Zero eye pixels selects the full nap with the six eye and lid shadows disabled, even when the rig blink is below 1. Visible eye pixels keep the original lid shading. In profile an opening mouth also needs the lining, with the same original lids if the eye is visible. The 89 full closures and 76 lining-only masters supply 171 cells. All other cells must match product 3 exactly. Use the lossless atlas for this comparison. Lossy sheet compression can change RGB in neighboring frames.

```powershell
$fix = "$out/repair"
python "$p/run.py" --log sprites2-repair-assemble --limit 20 assemble "$root/look/v6/furred.blend" "$clips" "$fix" --bridge --floor-clamp --emit --horn-mask --eye-mask --mouth-exception emote.happy --mouth-exception emote.yawn --mouth-exception emote.cheer
Copy-Item "$out/halo.json" "$fix/halo.json"
python "$p/run.py" --log sprites2-repair-measure --limit 20 measure "$fix" --scale 4 --side 20 5 --three-quarter 45 15
python "$p/job.py" start "$fix" --threads 22 --stages repair --samples 9 --timing
python "$p/job.py" status "$fix"
# During rendering, repeat this pair to stage completed replacements.
python "$p/stable_cache.py" "$fix" --jobs 1
python "$p/repair_export.py" "$out" --partial
# After the repair job completes
python "$p/stable_cache.py" "$fix" --jobs 2
python "$p/product.py" "$out" "$sheet" 4 4 --face-repair --previous "$old" --jobs 8 --page-budget 46137344
node "$p/check_viewer.mjs" "$out/products/4"
node "$p/check_runtime.mjs" "$out"
node "$p/check_viewer.mjs" "$old"
```

The first review stopped the original broader run after 29 views. Ten fully closed views qualified for reuse. The other 19 went back to their v5 working pixels, checked at both scales. A fresh run with the commands above skips those 19 trials entirely. The rendered layers stay in the separate repair cache. Each finished replacement updates the working PNGs only. Publication checks the full timeline against product 3 and includes `repair-used.md`. In the profile and export, resolve a frame through `frameSources` first. Use the repair folder for source indices in `repairMasters` for that clip and facing. The subset in `closedMasters` uses the full closure treatment.

#### Packing with limited scratch space

Run D serialized the following steps in place of the product 4 call above. Finish the Stable sweep first and stop any partial exports. Keep all raw renders, Stable outputs, frame manifests, prior numbered products and review boards. The lossless and page validators both use the finished 4x PNGs. Only after both validations and any desired PNG comparisons can those temporary packer inputs be released. The subsequent review reads the packed lossless cells.

```powershell
python "$p/repair_export.py" "$out"
python "$p/pack_product.py" "$out" --jobs 8
python "$p/page.py" "$out" --budget 46137344 --jobs 8
python "$p/review.py" "$out" "$sheet" 4 --previous "$old"
python "$p/compare_rates.py" "$out" "$out/products/3" 4 --face-repair
$env:PYTHONPATH = (Resolve-Path "$p").Path
python -c "from pathlib import Path; from product import snapshot; import sys; print(snapshot(Path(sys.argv[1]), 4, 4, 46137344, True))" "$out"
```

Run the same viewer and runtime checks as above. To rebuild released working PNGs without rendering, use a working copy named `run-d` with the original scenes and their modification times, settings, both caches, both Stable folders, product 3 and the 0.25 finish. Allow room for the temporary PNGs. Rebuild the entire v5 timeline before applying the v6 overrides. Leave any published product 4 intact.

```powershell
python "$p/export.py" "$out" B --jobs 2
python "$p/repair_export.py" "$out"
```

## Run E on look v7

Start at the repository root with the x64 Visual Studio tools loaded and STUDIO_DATA set to the directory containing blockout. Use a fresh output folder. The old product supplies framing, finish, predicted eye visibility and comparison images. Every master comes from the new scene.

```powershell
$p = 'art/studio/sprites'
$root = "$env:STUDIO_DATA/blockout/hypnopet"
$old = "$root/sprites/v1/run-d/products/4"
$out = "$root/sprites/v1/run-e"
$sheet = "$env:STUDIO_DATA/hypnopet-look/refs/sheet-turnaround-v2.png"
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
node "$p/check_viewer.mjs" "$old"
New-Item -ItemType Directory -Path $out -ErrorAction Stop
Copy-Item "$old/halo.json" "$out/halo.json"
python "$p/run.py" --log sprites3-E-assembly --limit 22 assemble "$root/look/v7/furred.blend" "$root/clips/v5" "$out" --bridge --floor-clamp --emit --horn-mask --eye-mask --mouth-exception emote.happy --mouth-exception emote.yawn --mouth-exception emote.cheer
python "$p/run.py" --log sprites3-E-bounds --limit 22 measure "$out" --scale 4 --side 20 5 --three-quarter 45 15 --field "$old/measure.json"
python "$p/single_scene.py" "$out" --plan-only --matte-reference "$old"
python "$p/job.py" start "$out" --threads 22 --stages proof --samples 9 --timing
python "$p/job.py" status "$out"
```

Wait for a complete proof job. Check the 26 finished views at both scales. The displayFrames list is one-based. The poses list holds the corresponding zero-based cache indices, so Faint F32 uses F31. The material switch operates on all four lids and all six shadow flags in memory. When the new eye matte differs in visibility from the prediction, the worker repeats just that view in the correct state and checks it before publishing. A single eye pixel selects normal shading. The profile lining remains in the v7 scene through both states.

```powershell
python "$p/stable_cache.py" "$out" --jobs 2
$cpp = (Resolve-Path "$p/strand_probe.cpp").Path
Push-Location "$out"
cl.exe /nologo /std:c++17 /EHsc /LD /O2 "$cpp"
Pop-Location
python "$p/run.py" --log sprites3-E-sweep --limit 22 sweep "$out" --threads 22
python "$p/single_scene.py" "$out" --matte-reference "$old"
```

After review, use one queue. Its first pass takes every second frame per clip. The second adds only the remaining distinct poses. Keep one Blender active at a time. Monitor free memory, disk, render costs and the Stable worker. Stop if Stable fails. Rendering stops on a view above 60 seconds or a mean above 30 seconds. Check the status and logs before resuming.

```powershell
python "$p/job.py" start "$out" --threads 22 --stages A B --samples 9 --timing
python "$p/job.py" status "$out"
# During rendering use the Stable watcher described above. After completion stop it and recheck.
python "$p/stable_cache.py" "$out" --jobs 2
python "$p/product.py" "$out" "$sheet" 1 1 --previous "$old" --jobs 8 --page-budget 46137344
node "$p/check_viewer.mjs" "$out/products/1"
node "$p/check_runtime.mjs" "$out"
node "$p/check_viewer.mjs" "$old"
```

The matte-reference option selects the full-rate first publication. Check all 988 cells against the earlier product at both scales. The comparison requires the same holds, eye closures, timing, sockets and export finish. The page preview uses a separate lossy encoding. Preserve scene.blend, motion.npz, the measurements, raw layers and Stable cache for repairs.

## Earlier glow trials

The comparison sheets use identical first-layer inputs across columns. The newer horn uses a 2 mm light core with 44 percent screen blending and highlight roll-off. The surrounding light follows the measured hue and reaches the crown at 34 percent strength outside the eye disks. The inner bloom comparison keeps this horn across all columns. It mixes 6 and 10 mm blurs of the linear emission at 60 and 40 percent, reducing direct light on the gold coat to preserve the green quartiles. The selected strength of 0.5 applies at a coat control of 2.7. The sheet labels the original 0.35 recommendation. Review selected 0.5 for the softer ear and shoulder. It falls linearly to zero at 1. Compare the matching 2x gold pixels in `review/inner-bloom-1.json` with green quartiles 140, 171 and 204. The selection requires red and alpha above 200 and blue below 140. The comparison checks for unchanged alpha and eye pixels. Keep these early comparisons separate from the packed nine-sample boards.

The gain board uses F21 from steadying and four extra 3-sample probe images for heavy F16 and trance F24. Those even Blender frames are outside the 12 fps schedule. Store them in `gain-proof/` to keep them separate from the single 9-sample layers on Pass B. For a check limited to the Pass A cache, skip the probe render and add `--pass-a` to the board command.

To test the horn AOV and closed-mouth actions before production, assemble v4 and look v2 into a separate output with the production flags, then measure it with the same angles. Omit `--field` for the full framing sweep. After the checks pass use `python "$p/run.py" --limit 3 render "$out" --threads 3 --horn-proof` and `python "$p/halo_board.py" "$out" "$reference" 1 --horn-proof`. This writes eight three-sample comparisons under `horn-proof/` and `review/horn-bloom-1/`. No proof frames are used in a production export.

The first numbered release with Emit publishes a full atlas, page preview, viewer, card, boards, strips and animations at 3 samples per pixel. The second uses 9 samples at 12 fps. With `--split-samples`, the even indices take two renders of 3 and 6 samples. Export weights both color and emission by sample count. The optional third product adds one 9-sample render at each odd index except for idle and held. It retains the even frames. Use `--passes 2` on both jobs. The split schedule persists with the cache. Additional approved layers each add a numbered release. The full products include comparison with quality 90, the card, animation and stage WebPs, both strip scales and the page preview when requested. The publisher checks the page hashes, then renames a temporary directory to `products/<number>`. Finished numbers cannot be overwritten. Serve any numbered directory over HTTP to view that version.

`--passes N` requests quality steps 1 through N. A single 9-sample render on an odd index covers steps 1 and 2. `--clips idle hurt` limits a job to those actions. Finish the same number of layers across each clip's samples and views. Export reads a snapshot of the completed layers. By default unequal layer sets are an error. Use `--common` to export only the common contiguous prefix while later layers render. All layers are averaged using premultiplied alpha in linear light, then converted back to straight-alpha sRGB. The cache retains the raw masters. Export removes small disconnected alpha specks and stops for inspection if a separate shape exceeds 32 pixels. The review counts islands again after packing.

The optional `sparkleClamp` setting in `halo.json` limits the positive tail of each linear premultiplied channel to its 5 by 5 local median plus the threshold. The 4x master stays in the cache untouched. Only use the clamp on export. A fully opaque 9 by 9 neighborhood and a low local gradient in the smoothed median are required. A 36 mm circle around each eye socket protects the iris and glints. Inspect the flank, cheek ruff and eye comparisons and the rates in `review/clamp-test-1.json` before carrying these settings to another look.

The grain probe takes a clip, a one-based Blender frame and an optional layer count. On both scales it counts pixels differing by over 25 sRGB levels in any channel from the 5 by 5 median. It requires an opaque window and local median range at most 15 per channel. This includes real texture. For two or more layers it also compares the first two single layers of the exact same pose to isolate variation between seeds. Use a frame already rendered at that layer count.

```powershell
$pose = (Get-Content "$out/measure.json" -Raw | ConvertFrom-Json).poses.idle[0] + 1
python "$p/grain.py" "$out" idle $pose --passes 1
```

## Pack and review

For rehearsal set `$stage = 'R'` and `$round = 1`. For individual production rebuilds use A with its current review number or B with the requested full-rate review number.

```powershell
python "$p/export.py" "$out" $stage --jobs 2
python "$p/pack_product.py" "$out" --jobs 2
python "$p/review.py" "$out" "$sheet" $round
python -m http.server 8027 --bind 127.0.0.1 --directory "$out"
```

Open [the viewer](http://127.0.0.1:8027/). Pause, choose a facing and enable Sockets. Toggle Flip to verify both eyes and the horn tip. The pack script builds studio-hd lossless WebP first, runs the atlas validator against the exported frames, builds the embed, exercises all samples in the runtime in both orientations and tries quality 90 in a temporary folder. A subthreshold lossy PSNR is reported without replacing the lossless product. Only the rehearsal uses `--allow-missing`.

Each strip label gives the time span from its pictured sample up to the next pictured sample, with exact event times in that interval. The stills, strips, alpha checks, looping clip movies and stage sequence use the atlas pages. Animation durations come from the runtime frame boundaries with the final hold clipped at the exact clip duration. The rehearsal stage repeats the available idle and actions. In the full product it plays each shot with a return to idle, then guard and three move cycles. `sprites-card.md` lists the sizes, timings, seam measurements and game loader.

## Page preview and loops

After a lossless pack, generate the smaller, separately labeled preview from exactly the same sheet pixels. The default 48 MiB budget covers both scales, both manifests and the profile. The tool tries integer WebP qualities from 100 down, dropping a candidate as soon as it exceeds the budget. It leaves the lossless atlas untouched and checks the selected preview against the exported PNGs. A PSNR below 38 dB appears as a failed quality check in the report. Validation errors such as altered alpha still stop publication. If no quality fits, the tool fails without replacing any existing preview.

```powershell
python "$p/page.py" "$out" --budget 50331648 --jobs 4
```

Serve `page-atlas/` as the atlas base for the page. A 32 MiB limit also applies to each file. If the full Pass B preview falls below 36 dB on either scale, it switches to two separately validated profiles. Mount `./page-atlas/cards` with `scale: 'fit', fitScale: 1` for the original 1x rates and `./page-atlas/stage` with 2x at 12 fps. Otherwise mount `./page-atlas` for both. Check `review/page-preview.json` for the selected bases, per-clip rates, PSNR and any full-rate trial. The selected profile or split report is `page-preview.json`. Read the byte counts and PSNR in `review/page-preview.json` and the validator output in `review/page-validation.txt`. Rebuild the preview after each new lossless product. Use `--page-budget` with `product.py` to build and include a separate preview in the numbered folder. With Emit, numbered products default to a 44 MiB preview budget. Earlier profiles omit preview files unless a budget is specified.

The card reports each 2x loop seam beside the median and largest adjacent steps on the dark background. The loop sheets show the last two and first two packed frames. A seam over 1.5 times the median is marked for inspection. This is a screening heuristic. Inspect each boundary in motion as well.

## Checks

```powershell
$env:PYTHONPATH = (Resolve-Path art/studio).Path
python -m unittest discover -s art/studio/tests -v
python -m unittest discover -s art/studio/atlas/tests -v
node --test art/studio/atlas/runtime/atlas-v2.test.mjs
python -m unittest discover -s art/studio/sprites -v
node "$p/check_runtime.mjs" "$out"
```

For the initial isolated CPU comparison on the draft cameras, use the commands below before a timed production run. They use a square 0.8 m field and measure both facings at 2x and 4x. Production timing instead uses the measured fields and actual job angles.

```powershell
python "$p/run.py" --log sprites1-cost --timing render "$out" --benchmark 4 16 48
python "$p/cost.py" "$out" "$logs/logs/sprites1-cost.log"
python "$p/run.py" --log sprites1-bounce --timing render "$out" --bounce-trial
```
