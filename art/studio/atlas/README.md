# Sprite atlas tools

Use Python 3.14 with Pillow 12 and NumPy 2. The browser reader and Node tests have no dependencies. The [wire format and worked example](../../../docs/design/creature-frame-atlas-v2.md) cover both sides of the packer.

## Pack and check

From this directory, put the input frames folder and profile outside the repository. The destination must be new or empty. Replace the fixture command with your render run when the frames are available.

```powershell
$work = Join-Path $env:TEMP 'atlas-example'
python fixture.py "$work/frames"
@'
{"name":"studio-hd","scales":[1,2],"facings":["side","three_quarter"],"clips":"all","fps":{"idle":12},"sheetFormat":"webp","quality":90,"maxSheetPx":4096}
'@ | Set-Content "$work/profile.json" -Encoding utf8
python pack.py "$work/frames" "$work/sprites" --profile "$work/profile.json"
python validate.py "$work/sprites" --frames "$work/frames"
```

Omit `sheetFormat` for lossless WebP. PNG is also supported. Packing uses a process pool across available CPUs. Use `--jobs 4` on any of the three commands to limit peak memory on shared machines. Run full packs sequentially. Each scale is generated from the master. The final table counts unique occupied area divided by sheet area and counts repeated nonempty frames as shared. A nonzero exit means the result failed.

Use `fixture.py <folder> --tiny` for the three-clip sample. Add `--allow-missing` to validation for a partial pack. Without `--frames` validation checks metadata, layout and sheet integrity only. With source frames, require exact lossless reconstruction or at least 38 dB opaque RGB PSNR and exact alpha. Quality 90 can fail on sharp color boundaries. Choose lossless when fidelity is uncertain.

## View

Serve the viewer, runtime and atlas from a common HTTP root. This example keeps all output outside the checkout.

```powershell
Copy-Item viewer,runtime $work -Recurse -Force
python -m http.server 8000 --bind 127.0.0.1 --directory $work
```

Open [the dev viewer](http://127.0.0.1:8000/viewer/?atlas=../sprites). Fit uses the largest sheets. Stage caps Fit at game size, one CSS pixel per 1x pixel. Selecting an explicit scale maps every sheet pixel to one device pixel. On narrower screens the canvas can pan within its own viewport. The blue solid outline marks the cell and the amber dashed outline marks the trim. Click the canvas for keyboard focus. Space pauses or resumes, left and right step frames, and up and down change the clip or Stage base.

Stage uses an available loop as the base and requires at least one loop. Trigger an action to see the transition back to the base. Faint holds until you select a new base or action. Play all runs every one-shot in manifest order with 600 ms of idle between shots and releases faint after a 400 ms hold. Click Play all again to stop. The Shadow and Event flash toggles control the floor ellipse and a 250 ms glow at the emitter on emit. Other markers retain their text labels. Clip mode replays one-shots after 400 ms of clip time.

## Embed

Run `python viewer/build_embed.py "$work"` and inline the contents of `viewer-embed.css` and `viewer-embed.js` in style and script tags. Then mount into an empty container.

```js
const view = await window.XaliansAtlasViewer.mount(container, {
  atlasBase: './sprites', scale: 'fit', mode: 'clip', controls: 'minimal',
  clip: 'idle', facing: 'side', background: 'arena', flipX: false,
  autoplay: true, speed: 1
});
view.pause();
view.setFacing('three_quarter');
view.resume();
await view.setBase('move');
await view.play('act.light');
// When removing this viewer
view.destroy();
```

Use a relative folder with no query or fragment. A sandboxed iframe needs scripts enabled. When the sandbox gives it an opaque origin, serve public atlas files with CORS enabled for that origin. The viewer does not use browser storage. Set `--viewer-bg`, `--viewer-fg`, `--viewer-accent`, `--viewer-muted` and `--viewer-line` on a parent to theme the controls. Defaults follow the document root's `data-theme="light"` or `data-theme="dark"`, then the system color scheme. Set `--viewer-height` to size a compact canvas.

Options are optional except for `atlasBase`. Use `controls: 'full'` (default), `'minimal'` (click the canvas to pause or resume, with a live caption) or `'none'` (only the canvas). Choose `arena`, `gray`, `light` or `check` for the background. Clip mode defaults to Fit. Set `fitScale: 1` to use the 1x atlas for Fit on a small card. Fit uses the largest scale by default. The option must be a number from the profile's scales. Native scale selection ignores it. Starting in `mode: 'stage'` picks a native scale using the device pixel ratio unless explicitly set. The percentage is the ratio of drawn device pixels to atlas pixels. The first facing and idle are the usual defaults. Use a positive speed multiplier. The module exports the same asynchronous `mount` as the bundle.

Mount the bundle once per page and reuse the same relative atlas path. Players share compressed responses and active decoded sheets until the last user releases them. Offscreen players and hidden tabs suspend playback without changing the user's pause choice. Await `play` and `setBase` for page loading. In Clip mode play selects a clip. In Stage it starts a shot or switches to a loop. Setting a base enters Stage. Destroy each handle before removing or replacing its container.

## Game use

```js
import { loadAtlas, loadClip, AtlasPlayer, socketAt } from './runtime/atlas-v2.mjs';

const atlas = await loadAtlas('./sprites', { scale: 1, clips: ['idle'] });
const player = new AtlasPlayer(atlas, { facing: 'side' });
await loadClip(atlas, 'act.light');
player.play('act.light', { onMarker: event => console.log(event.name) });

function render(ctx, dtMs, x, y) {
  const events = player.update(dtMs);
  player.draw(ctx, x, y);
  const [dx, dy] = socketAt(atlas.manifest, player.name, player.facing,
    player.elapsedMs, 'emitter', { flipX: player.flipX });
  return { events, emitter: [x + dx, y + dy] };
}
```

Load a clip before drawing it. Loading without a clip list decodes every sheet. Use `clips: []` for metadata only. The loader picks the smallest available scale at least as large as the device pixel ratio, or the largest available. Pass `fetch` and `createImageBitmap` for a non-browser host. Release decoded bitmaps with `atlas.images.forEach(image => image.close())` when finished.

## Tests

From the repository root run `python -m unittest discover -s art/studio/atlas/tests` and `node --test art/studio/atlas/runtime`. Run `python -m unittest discover -s tests` from `art/studio` for the existing suite.
