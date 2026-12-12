# Creature frame atlas v2

A sprite profile is a set of pre-rendered views of one species version, look and finish. This document defines the handoff from rendering to packing and from packing to playback. The v1 motion pilot remains separate. All files use relative paths, UTF-8 JSON, finite numbers, case-sensitive identifiers and zero-based indices. The [source schema](../../art/studio/atlas/schema/frames-v1.schema.json) and [atlas schema](../../art/studio/atlas/schema/atlas-v2.schema.json) define field shapes. The checks below also compare fields, files and decoded pixels.

## Render folder

Write `frames.json` and one `<clip>/<facing>/<index>.png` for every sample of every view. Start at `0000.png` and pad to at least four digits. Each file is a single 8-bit straight-alpha RGBA PNG with sRGB color. The whole frame uses that facing's fixed master canvas. Clip and facing names use ASCII letters, numbers, underscores, hyphens and periods separating nonempty components. Never use path separators or create colliding clip and facing prefixes.

The format is `xalians-sprite-frames-v1`. Supply nonempty `species`, `assetVersion`, `look` and `finish`, positive integer `masterScale`, positive `pixelsPerMeter`, a `facings` map, a unique `sockets` list and a `clips` map. All pixel measurements here use master pixels. Coordinates start at the upper left, increasing right and down. A facing records `canvas` as integer width and height, `origin` as the fixed ground point under the body's center, camera angles `azimuthDeg` and `elevationDeg`, and direction `faces`, for example `right`. Play clips in place, including hovering poses.

Each clip records a Boolean `loop`, positive `fps`, positive integer `frameCount`, positive `durationMs`, an `events` array, optional `travel` and `sockets[facing][socket]`. Each socket track is an array of exactly one absolute [x, y] pair per frame. The contract names ground, head, eye_l, eye_r, emitter, status and carry. Include every declared track in every view. Ground equals the origin throughout.

Events have a nonempty `name` and `timeMs` in the half-open interval [0, durationMs). Repeated names are allowed. Duration must agree with frameCount × 1000 / fps within one frame interval. Travel is absent, null or an object with nonnegative `distanceM` in meters and times satisfying 0 ≤ fromMs < toMs ≤ durationMs. The game moves the origin over that window and owns the outcome of each act.

## Profile selection and sampling

The packer reads a separate settings object. Supply a nonempty `name`, distinct positive integer `scales` and distinct selected `facings`. Select `clips` with an ordered list or `"all"` (default, preserving input order). The optional `fps` map overrides individual rates. A rate must divide the source rate exactly. For divisor k, retain indices 0, k, 2k and so on while in range, including the corresponding socket samples. The result has ceil(frameCount / k) samples. Keep duration, event times and travel. Reject results outside the same one-frame tolerance.

For scale s, masterScale / s must be an integer factor f. Both dimensions must divide evenly by f. Divide pixelsPerMeter, origin and dimensions by f. For every output pixel convert each sRGB channel c in [0, 1] to linear light using c / 12.92 below or at 0.04045 and ((c + 0.055) / 1.055)^2.4 otherwise. Average alpha and alpha-weighted linear RGB over the corresponding f × f box. Divide the weighted color by mean coverage when positive. Convert linear L back with 12.92L below or at 0.0031308 and 1.055L^(1/2.4) − 0.055 otherwise. Quantize to eight bits, with zero RGB wherever stored alpha is zero. The unit factor has the same transparent black convention. Scale each master independently before trimming.

Choose `sheetFormat` from `webp-lossless` (default), `webp` (lossy RGB with integer `quality` from 0 through 100, default 90) and `png`. Alpha is always lossless. `maxSheetPx` limits each page dimension including padding and defaults to 4096. Exceeding it fails the pack.

## Delivery folder

At the root, `profile.json` has format `xalians-sprite-profile-v1`, the selected name, species, assetVersion, scales, facings, sheetFormat, maxSheetPx and lossy quality when applicable. The `totalBytes` object maps each decimal scale string to the sum of encoded page bytes at that scale. JSON metadata is excluded. Each scale lives in `<s>x/` with a self-contained `atlas.json` and its pages.

The scale manifest has format `xalians-frame-atlas-v2`, the same species, assetVersion, look, finish and sockets, the profile name in `profile`, numeric `scale`, scaled pixelsPerMeter, facings, pages and clips. Each facing replaces canvas with scaled `cell`, uses the scaled origin and preserves angles and direction. Each entry of `pages` records `file`, integer `size` [width, height], file length `bytes` and lowercase hex `sha256` over the file bytes. Page files are `<clip>.<facing>.<localIndex>.webp` or `.png`, numbered from zero within each clip and facing. Pages never mix views or clips. Assign global indices in selected clip and facing order.

Clip metadata keeps loop, sampled fps and frameCount, durationMs, travel (null when absent) and events renamed to `markers`. Each `facings[facing]` entry contains equal-length `frames` and `sockets[socket]` tracks. Subtract the master origin from each socket, divide by f and round to the nearest 0.1 pixel, ties to even. Ground is always [0, 0].

Each frame is [page, x, y, w, h, dx, dy]. Page indexes the global pages array. Copy the half-open rectangle [x, x + w) × [y, y + h) to [dx, dy] on an otherwise transparent cell. All values are integers. The rectangle tightly encloses all scaled pixels of positive alpha. A fully transparent sample uses exactly [-1, 0, 0, 0, 0, 0, 0] and needs no page. Equal-sized, pixel-identical trimmed images in one clip and facing share a rectangle even when their offsets differ. Leave at least two clear pixels around page boundaries and between distinct rectangles. Unused pixels have zero alpha.

The validator checks byte counts, hashes, dimensions, format, padding, bounds, tracks, timing and required names. With source frames it reconstructs every retained sample. Lossless modes compare all canonical RGBA bytes exactly. For lossy WebP, sum squared RGB errors over pixels with source alpha 255 across a scale and divide by the number of channel samples. PSNR is 10 log10(255² / MSE) dB, infinite for zero error. Fail below 38 dB or on any alpha difference at any coverage.

## Worked example

Consider a 48 × 40 side view at masterScale 4, origin [24, 32], 1600 pixels per meter and five idle frames at 12 fps lasting 416.667 ms. Select this profile.

```json
{"name":"tiny","scales":[2],"facings":["side"],"clips":["idle"],"fps":{"idle":6},"sheetFormat":"png"}
```

The 2x cell is 24 × 20, origin [12, 16], with 800 pixels per meter. Keep frames 0, 2 and 4. In the tiny fixture the first tile starts at [2, 2] in the cell. The second is identical eight pixels farther right. All three share one 8 × 10 tile on the 12 × 14 page `2x/idle.side.0.png`. The relevant arrays inside `clips.idle.facings.side` are shown below, omitting other socket tracks.

```json
{
  "frames": [[0,2,2,8,10,2,2], [0,2,2,8,10,10,2], [0,2,2,8,10,2,2]],
  "sockets": {
    "ground": [[0,0],[0,0],[0,0]],
    "head": [[-8.9,-11.5],[-0.9,-11.5],[-8.9,-11.5]]
  }
}
```

At 200 ms, index 1 uses the second placement. The source head [22.25, 9] becomes [(22.25 − 24) / 2, (9 − 32) / 2] rounded to [-0.9, -11.5]. With the origin at [100, 200], draw the tile at [98, 186] and put the head at [99.1, 188.5]. A horizontal flip mirrors around x = 100, so the tile spans x = 94 through 102 (exclusive) and the head moves to [100.9, 188.5].

## Playback

The required loops are idle, move, guard and held. Required one-shots are hurt, evade, displaced, faint, act.light and act.heavy. Partial fixtures can skip the required-name check with `--allow-missing`. Explicit clips take precedence. Missing react uses up to the first 300 ms of guard once, celebrate uses idle, sig.* uses the caller's archetype clip, and missing .start, .loop or .end uses act.heavy once. Other missing names throw.

Use durationMs as the loop period. Clamp negative time to zero, take the floor of local milliseconds × fps / 1000, and clamp to the final sample. A completed one-shot holds its final sample when drawn directly. Markers fire in chronological order over (previousMs, currentMs], with `atMs` reporting occurrence time on that clip's clock. Pass a negative previous time to include events at zero.

The [reader](../../art/studio/atlas/runtime/atlas-v2.mjs) returns a resolved clip with its underlying name. Pass the fallback archetype as the third argument of resolveClip or loadClip, or in the options to play, drawFrame or socketAt. The player's update returns markers, carries excess time into the base loop and holds faint at its last frame until replaced. A draw scale multiplies the offset from the scaled origin. Flip negates the horizontal coordinate around that same origin. Socket sampling returns the corresponding relative displacement. Add the game position to get world canvas pixels.
