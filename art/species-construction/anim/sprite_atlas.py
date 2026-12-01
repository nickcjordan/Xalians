"""Akinza sprites pass 1 (sprites-pass1-brief.md): pack the furred sprite frames into xalians-frame-atlas-v2 and build
the standalone review player. PIL, numpy and scipy, no Blender.

  python art/species-construction/anim/sprite_atlas.py pack <sprites1 dir> <clips spec json> <rig dir> --sprite-box lo,hi
      <sprites1>/frames/<clip>/NNNN.png (192 px straight-alpha RGBA cells), <sprites1>/frames-raw/<clip>/sockets.json
      (clip_frames.py --sockets) and <sprites1>/eyes/eye-sockets.json (sprite_eyes.py) -> <sprites1>/atlas/:
      manifest.json, one sheet per clip and facing, sha256.txt; <sprites1>/atlas-pack.json (status numbers).
  python art/species-construction/anim/sprite_atlas.py player <sprites1 dir>
      <sprites1>/player.html: one standalone page with the sheets as data URIs and the v2 reader inlined.

Atlas (docs/design/creature-asset-contract.md section 8, decision 12): one fixed 192 px cell for both clips (the
clips4 sprite camera), with its scale in pixels per meter. Each frame is trimmed to its pixels with any alpha and packed
into its clip's sheet at least GAP (4) px from every other frame, with its offset back into the cell. Alpha is straight
(not premultiplied); every fully transparent pixel in a frame's rect and in the GAP/2 px around it carries the color of
the nearest pixel with alpha (alpha unchanged), so a smoothed sampler does not pull black into the outline. `anchor` is
the continuous ground socket at idle frame 0; facing the other way mirrors every cell x as x' = 2*ax - x.

Sockets per frame in cell pixels (continuous, origin top-left, y down), from the posed rig of that frame: ground,
head, emitter, carry (clip_frames.py --sockets); eye_l and eye_r, each eye's cornea front (sprite_eyes.py); status, the
bottom-center of a status icon up to STATUS_W (16) px wide at the head socket's column, STATUS_CLEAR (4) px above the
highest drawn pixel (alpha > 0 in the frame) under the icon. Per clip and facing, `statusBarY`: STATUS_CLEAR px above the
clip's highest drawn pixel, one steady height for a health bar. Per facing, each socket's visibility (eye_r is behind the
head from the side). Clips: `idle` (90 frames, loops, no events) and `sig.night-stalk` (45 frames, plays once, markers
set (the clip spec's conceal) and recover, entry and then = idle frame 0).
"""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
import atlas_profile

CELL = 192
FPS = 30
GAP = 4
STATUS_W = 16
STATUS_CLEAR = 4
SOCKETS = ['ground', 'head', 'eye_l', 'eye_r', 'emitter', 'status', 'carry']
CLIPS = {'idle': dict(src='idle', frames=90), 'sig.night-stalk': dict(src='stalk', frames=45)}
ROOT = Path(__file__).resolve().parents[3]
READER = ROOT/'art/creature-motion-pilot/runtime/atlas-player-v2.mjs'


# the clip spec's settle event is `conceal`; the contract names a self act's settle event `set` (section 6)
CONTRACT_EVENT = {'conceal': 'set'}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def trim(im):
    A = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(A)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1
    return im.crop((x0, y0, x1, y1)), (x0, y0)


def bleed(tile, border):
    """The tile with `border` transparent px around it, every pixel with alpha 0 given the RGB of the nearest pixel
    with alpha (Euclidean, scipy's distance transform); alpha is unchanged."""
    a = np.asarray(tile)
    h, w = a.shape[:2]
    out = np.zeros((h+2*border, w+2*border, 4), np.uint8)
    out[border:border+h, border:border+w] = a
    empty = out[..., 3] == 0
    _, (iy, ix) = ndimage.distance_transform_edt(empty, return_indices=True)
    out[..., :3] = out[iy, ix, :3]
    return Image.fromarray(out, 'RGBA')


def shelf(sizes, limit=4096):
    """Shelf packing in frame order: rows left to right, wrapped at a width near the square root of the total area;
    each size here already includes its GAP/2 px border, so frame rects end up GAP px apart."""
    area = sum(w*h for w, h in sizes)
    width = min(limit, max(max(w for w, _ in sizes), int(math.ceil(math.sqrt(area)*1.05))))
    if any(w > limit or h > limit for w, h in sizes):
        raise ValueError('A tile exceeds the texture limit')
    x = y = row_h = 0
    out = []
    for w, h in sizes:
        if x and x+w > width:
            x, y, row_h = 0, y+row_h, 0
        out.append((x, y))
        x += w
        row_h = max(row_h, h)
    if y+row_h > limit:
        raise ValueError('Sheet exceeds the texture limit; paging is not supported')
    return out, width, y+row_h


def status_point(A, head_x):
    """Bottom-center of a status icon STATUS_W px wide at head_x, STATUS_CLEAR px above the highest drawn pixel (alpha
    > 0) under it; and the clearance from that point to the nearest drawn pixel anywhere (pixel boxes)."""
    cols = np.arange(A.shape[1])+.5
    band = np.abs(cols-head_x) <= STATUS_W/2
    rows = np.nonzero((A[:, band] > 0).any(1))[0]
    top = int(rows.min())
    y = top-STATUS_CLEAR
    ys, xs = np.nonzero(A > 0)
    dx = np.maximum(0, np.maximum(xs-head_x, head_x-(xs+1)))
    dy = np.maximum(0, np.maximum(ys-y, y-(ys+1)))
    return [round(float(head_x), 3), float(y)], dict(bandTopRow=top, nearestDrawnPx=round(float(np.hypot(dx, dy).min()), 3))


def cmd_pack(a):
    S = Path(a.sprites)
    profile = atlas_profile.load(getattr(a, 'inventory', None))
    clip_map = atlas_profile.clips(profile) if profile else CLIPS
    cell = (profile['cell']['w'], profile['cell']['h']) if profile else (CELL, CELL)
    spec = json.loads(Path(a.spec).read_text())
    rig = json.loads((Path(a.rig)/'rig.json').read_text())
    eyes = json.loads((S/'eyes/eye-sockets.json').read_text())
    out = S/'atlas'
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Atlas output must be empty; archive superseded outputs before rebuilding')
    socks, eye, image_sizes = {}, {}, {}
    for name, c in clip_map.items():
        raw = json.loads((S/'frames-raw'/c['src']/'sockets.json').read_text())
        rows = raw['rows']
        image_sizes[name] = raw.get('imageSize', [raw['sprite'], raw['sprite']])
        socks[name] = {r['frame']: r for r in rows}
        eye[name] = {r['frame']: r for r in eyes['clips'][c['src']]}
        assert sorted(socks[name]) == list(range(c['frames'])) == sorted(eye[name]), name
    px = lambda uvp, name: atlas_profile.cell_point(uvp, image_sizes[name], cell)
    anchor = px(socks['idle'][0]['uv']['ground'], 'idle')
    # scale: the sprite camera's ortho width (source units: the sprite box's larger side seen from side_left, plus the
    # 6 percent margin each side, as lookdev.place_camera) in meters through the rig's source-to-meters scale
    box = np.array([float(v) for v in a.sprite_box.split(',')])
    ortho = max(box[4]-box[1], box[5]-box[2])*1.12
    assert abs(ortho-eyes['orthoSource']) < 1e-9
    m_per_px = ortho*rig['transform']['scale']/cell[1]
    ev = {e['name']: e['frame'] for e in spec['nightStalk']['events']} if not profile else {}
    clips, files, report = {}, {}, {}
    for name, c in clip_map.items():
        n = c['frames']
        if not profile:
            assert spec['idle' if name == 'idle' else 'nightStalk']['frames'] == n
        tiles, offs, alphas = [], [], []
        for f in range(n):
            im = Image.open(S/'frames'/c['src']/f'{f:04d}.png')
            assert im.mode == 'RGBA' and im.size == cell, (name, f, im.mode, im.size)
            alphas.append(np.asarray(im)[..., 3])
            t, o = trim(im)
            tiles.append(bleed(t, GAP//2))
            offs.append(o)
        pos, W, H = shelf([t.size for t in tiles])
        sheet = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        frames, srows = [], []
        for f, (t, o, p) in enumerate(zip(tiles, offs, pos)):
            sheet.paste(t, p)
            r = socks[name][f]
            sk = {k: px(r['uv'][k], name) for k in ('ground', 'head', 'emitter', 'carry')}
            if profile:
                sk['eye_l'], sk['eye_r'] = [[round(v*q, 3) for v, q in zip(eye[name][f][key], cell)] for key in ('eye_l', 'eye_r')]
            else:
                sk['eye_l'], sk['eye_r'] = px(eye[name][f]['eye_l'], name), px(eye[name][f]['eye_r'], name)
            sk['status'], st = status_point(alphas[f], sk['head'][0])
            srows.append(st)
            frame_row = dict(x=p[0]+GAP//2, y=p[1]+GAP//2, w=t.size[0]-GAP, h=t.size[1]-GAP, offset=[o[0], o[1]],
                             sockets={k: sk[k] for k in SOCKETS})
            if profile:
                frame_row['socketVisibility'] = {k: 'visible' for k in SOCKETS}
                for socket in ('eye_l', 'eye_r'):
                    frame_row['socketVisibility'][socket] = 'visible' if eye[name][f][socket+'_towardCamera'] > 0 else 'hidden'
            frames.append(frame_row)
        fname = f'{name}-side.png'
        sheet.save(out/fname, optimize=True)
        files[fname] = sha(out/fname)
        top = min(int(np.nonzero((A > 0).any(1))[0].min()) for A in alphas)
        clip = dict(frameCount=n, durationMs=round(n*1000/FPS, 3), loop=name == 'idle', markers=[])
        if profile:
            contract = c['contract']
            clip.update({k: contract[k] for k in ('durationMs', 'loop', 'markers', 'entry', 'then', 'terminal', 'travel', 'reachM') if k in contract})
        elif name != 'idle':
            clip.update(name='Night Stalk', act='akinza-defining',
                        archetype='focus',  # contract section 6: a self act (status on self) is the focus brace, events set and recover
                        markers=[dict(name=CONTRACT_EVENT.get(k, k), frame=ev[k], timeMs=round(ev[k]*1000/FPS, 3)) for k in ('conceal', 'recover')],
                        entry=dict(clip='idle', frame=0, note="frame 0 is idle frame 0's pose: start it in place of idle frame 0"),
                        then=dict(clip='idle', frame=0, note="frame 44 is idle frame 89's pose: idle frame 0 follows, so no image repeats or is skipped"))
        clip['statusBarY'] = dict(side=float(top-STATUS_CLEAR))
        clip['facings'] = dict(side=dict(sheet=fname, size=[W, H], frames=frames))
        clips[name] = clip
        report[name] = dict(statusNearestDrawnMinPx=min(x['nearestDrawnPx'] for x in srows),
                            statusNearestDrawnMinFrame=int(np.argmin([x['nearestDrawnPx'] for x in srows])),
                            statusBandClearPx=STATUS_CLEAR, highestDrawnRow=top, statusBarY=top-STATUS_CLEAR,
                            statusY=[min(f['sockets']['status'][1] for f in frames), max(f['sockets']['status'][1] for f in frames)])
    info = json.loads((S/'sprites.json').read_text()) if (S/'sprites.json').exists() else {}
    vis = {k: 'visible' for k in SOCKETS}
    vis['eye_r'] = 'hidden'
    manifest = dict(
        format='xalians-frame-atlas-v2', species='akinza', profile='full-side-208' if profile else 'slice-side-192',
        cell=dict(w=cell[0], h=cell[1]), anchor=anchor, anchorFrom=dict(clip='idle', frame=0, socket='ground'), fps=FPS,
        scale=dict(pixelsPerMeter=round(1/m_per_px, 4), metersPerPixel=round(m_per_px, 7),
                   referenceHeightCm=rig['transform']['heightCm'], referenceHeightPx=round(rig['transform']['heightCm']/100/m_per_px, 2),
                   rule='cell pixels per meter of the creature at its reference size (rig.json heightCm, the middle of the record band); '
                        "compare sizes across species through pixelsPerMeter"),
        pixels='cell pixels: origin at the cell top-left, x right, y down; pixel (i, j) covers [i, i+1) x [j, j+1); socket '
               "positions are continuous. A frame goes into the cell at its offset; the anchor goes on the creature's floor point",
        alpha='straight',
        transparentRgb=f"every fully transparent pixel in a frame's rect and in the {GAP//2} px around it carries the color of the "
                       'nearest pixel with alpha (alpha unchanged), so smoothed sampling does not darken the outline',
        frameGapPx=GAP,
        mirror=dict(formula="x' = 2*ax - x", ax='anchor[0]',
                    note='to face the other way, mirror every cell x (frame pixels and sockets) about the anchor; y is unchanged'),
        facings=dict(side=dict(camera='side_left', faces='left', socketVisibility=vis,
                               note='the creature faces left (-x); eye_r is behind the head from this side: its position is '
                                    'kept for effects that need it, hidden means a game should not draw on it')),
        sockets=SOCKETS,
        statusIcon=dict(maxWidthPx=STATUS_W, clearPx=STATUS_CLEAR),
        socketRules=dict(
            ground='the floor point midway between the two planted ankles', head="the head bone's midpoint",
            eye_l="the left eye's cornea front as the camera sees it: the eyeball center plus the radius along the eye's "
                  "forward axis (to where that axis leaves the eye globe), on the head bone (the creature's left, the near side here)",
            eye_r="the right eye's cornea front, the same way (the far side: hidden behind the head here)",
            emitter='the front of the mouth: the midline skin point at the mouth height that is farthest forward',
            status=f"the bottom-center of a status icon up to {STATUS_W} px wide at the head socket's column, {STATUS_CLEAR} px "
                   'above the highest drawn pixel (alpha > 0 in the frame) under the icon',
            statusBarY=f"per clip and facing: {STATUS_CLEAR} px above the clip's highest drawn pixel, a steady height for a bar",
            carry="midway between the two hand bones' midpoints"),
        clips=clips, files=files,
        source=dict(rig='anim/rig-p8b', fur='surface/fur-steps/s12-29c-legs3b', palette='T7',
                    clips='anim/clips4 (akinza_clips.py, clip_frames.py at 8e3286ad), approved F40',
                    render=info.get('render'), camera='clips4 sprite camera: look-dev side_left, azimuth 90, elevation 0, '
                    "ortho, fitted to the union of both clips' skin bounds 6 cm out, 6 percent margin"))
    if profile:
        manifest['socketVisibilityPerFrame'] = True
        manifest['socketVisibilityRule'] = 'Per-frame overrides facing defaults; an eye whose forward axis points away from the camera is hidden. Anatomical cornea positions remain available under lids.'
        manifest['facings']['side']['note'] = 'The creature faces left. Head turns can expose either eye; use each frame socketVisibility instead of the default facing visibility.'
        manifest['socketRules']['eye_r'] = "The right eye's anatomical cornea front, projected per pose. Its head-facing visibility is recorded on each frame."
        manifest['source']['clips'] = f"Frozen approved full set ({len(clip_map)} clips): "+', '.join(clip_map)
        manifest['source']['inventorySha256'] = sha(a.inventory)
        manifest['source']['camera'] = 'Fixed approved side_left sprite projection, azimuth 90, elevation 0; unchanged physical scale. Square images are padded once on the left; widened faint already uses the common cell.'
    (out/'manifest.json').write_bytes((json.dumps(manifest, indent=1)+'\n').encode())
    lines = [f'{sha(out/f)}  {f}' for f in sorted(p.name for p in out.iterdir() if p.is_file() and p.name != 'sha256.txt')]
    (out/'sha256.txt').write_bytes(('\n'.join(lines)+'\n').encode())
    (S/'atlas-pack.json').write_text(json.dumps(report, indent=1))
    print('packed', {k: (v['facings']['side']['size'], (out/v['facings']['side']['sheet']).stat().st_size) for k, v in clips.items()},
          'anchor', anchor, 'px per m', manifest['scale']['pixelsPerMeter'], json.dumps(report))


# ---------------------------------------------------------------- player

PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Akinza Sprite Player</title>
<style>
:root {
  --page: #f4f5f6; --ink: #1b2026; --muted: #56606b; --line: #c9ced4; --panel: #ffffff;
  --night: #18212a; --day: #e8ecef; --key: #1f4f8a; --key-ink: #ffffff; --mark: #f2a516;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --page: #101419; --ink: #e6e9ec; --muted: #a3acb6; --line: #333c46; --panel: #1a2028; --key: #7fb0e8; --key-ink: #0d1620; }
}
:root[data-theme="dark"] { --page: #101419; --ink: #e6e9ec; --muted: #a3acb6; --line: #333c46; --panel: #1a2028; --key: #7fb0e8; --key-ink: #0d1620; }
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--page); color: var(--ink); font: 16px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
main { max-width: 1120px; margin: 0 auto; padding: 16px; }
h1 { font-size: 22px; margin: 4px 0 4px; }
p.sub { margin: 0 0 14px; color: var(--muted); font-size: 14px; }
.controls { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 10px; }
button { font: inherit; font-weight: 600; min-height: 48px; min-width: 48px; padding: 0 18px; border-radius: 6px; border: 2px solid var(--key);
  background: var(--panel); color: var(--key); cursor: pointer; touch-action: manipulation; }
button.primary { background: var(--key); color: var(--key-ink); }
button:focus-visible, input:focus-visible { outline: 3px solid var(--mark); outline-offset: 2px; }
label.toggle { display: inline-flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 6px; font-size: 15px; cursor: pointer; }
label.toggle input { width: 22px; height: 22px; margin: 0; }
#status { font: 14px/1.4 ui-monospace, "Cascadia Mono", Consolas, monospace; background: var(--panel); border: 1px solid var(--line);
  border-radius: 6px; padding: 8px 10px; margin-bottom: 14px; min-height: 2.9em; overflow-wrap: anywhere; }
.stages { display: flex; flex-wrap: wrap; gap: 14px; align-items: flex-start; }
figure { margin: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 8px; max-width: 100%; }
figure canvas { display: block; image-rendering: pixelated; image-rendering: crisp-edges; }
figcaption { font-size: 13px; color: var(--muted); margin-top: 6px; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 14px 0 6px; font-size: 14px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.legend canvas { width: 16px; height: 16px; }
.facts { font-size: 13px; color: var(--muted); margin-top: 12px; }
.facts code { font-size: 12px; overflow-wrap: anywhere; }
</style>
</head>
<body>
<main>
<h1>Akinza sprites</h1>
<p class="sub">Idle loops; Night Stalk plays once and hands back to idle frame 0. Side facing, 192 px cell, 30 fps, read through the xalians-frame-atlas-v2 reader.</p>
<div class="controls">
  <button id="stalk" class="primary" type="button">Night Stalk</button>
  <button id="pause" type="button" aria-pressed="false">Pause</button>
  <button id="step" type="button" aria-label="Step one frame">Step</button>
  <label class="toggle"><input id="sockets" type="checkbox"> Socket dots</label>
  <label class="toggle"><input id="entry" type="checkbox" checked> Start at idle frame 0</label>
  <label class="toggle"><input id="mirror" type="checkbox"> Face right (mirrored)</label>
</div>
<div id="status" aria-live="polite">loading</div>
<div class="stages" id="stages"></div>
<div class="legend" id="legend" hidden></div>
<div class="facts" id="facts"></div>
</main>
<script type="module">
__READER__
const MANIFEST = __MANIFEST__;
const SHEETS = __SHEETS__;
const VIEW2X = __VIEW2X__;
const FACTS = __FACTS__;
const BG = { night: getComputedStyle(document.documentElement).getPropertyValue('--night').trim(), day: getComputedStyle(document.documentElement).getPropertyValue('--day').trim() };
const atlas = await atlasFromSources(MANIFEST, (s) => SHEETS[s]);
const cell = MANIFEST.cell;
const full = [0, 0, cell.w, cell.h];
const stages = [
  { bg: 'night', scale: 1, view: full, label: 'Night, actual size (192 px cell)' },
  { bg: 'night', scale: 2, view: VIEW2X, label: `Night, 2x (the frames' union box, x ${VIEW2X[0]} to ${VIEW2X[2]}, y ${VIEW2X[1]} to ${VIEW2X[3]})` },
  { bg: 'day', scale: 1, view: full, label: 'Light, actual size' },
  { bg: 'day', scale: 2, view: VIEW2X, label: 'Light, 2x' },
];
const host = document.getElementById('stages');
const k = Math.max(1, Math.round(window.devicePixelRatio || 1));
for (const st of stages) {
  const fig = document.createElement('figure');
  const c = document.createElement('canvas');
  const w = (st.view[2] - st.view[0]) * st.scale, h = (st.view[3] - st.view[1]) * st.scale;
  c.width = w * k; c.height = h * k; c.style.width = `${w}px`; c.style.height = `${h}px`;
  const cap = document.createElement('figcaption');
  cap.textContent = st.label;
  fig.append(c, cap);
  host.append(fig);
  st.ctx = c.getContext('2d');
  st.w = w; st.h = h;
}
const MARKS = {
  ground: 'square', head: 'circle', eye_l: 'ring', eye_r: 'cross', emitter: 'diamond', status: 'triangle', carry: 'plus',
};
function mark(ctx, shape, x, y, r) {
  ctx.beginPath();
  if (shape === 'square') ctx.rect(x - r, y - r, 2 * r, 2 * r);
  else if (shape === 'circle' || shape === 'ring') ctx.arc(x, y, r, 0, Math.PI * 2);
  else if (shape === 'diamond') { ctx.moveTo(x, y - r * 1.3); ctx.lineTo(x + r * 1.3, y); ctx.lineTo(x, y + r * 1.3); ctx.lineTo(x - r * 1.3, y); ctx.closePath(); }
  else if (shape === 'triangle') { ctx.moveTo(x, y - r * 1.3); ctx.lineTo(x + r * 1.2, y + r); ctx.lineTo(x - r * 1.2, y + r); ctx.closePath(); }
  if (shape === 'cross' || shape === 'plus') {
    const d = shape === 'cross' ? r * 0.9 : r * 1.2;
    const segs = shape === 'cross' ? [[-d, -d, d, d], [-d, d, d, -d]] : [[-d, 0, d, 0], [0, -d, 0, d]];
    for (const lw of [4, 2]) {
      ctx.lineWidth = lw; ctx.strokeStyle = lw === 4 ? '#101418' : '#f2a516';
      ctx.beginPath(); for (const [a, b, c2, d2] of segs) { ctx.moveTo(x + a, y + b); ctx.lineTo(x + c2, y + d2); } ctx.stroke();
    }
    return;
  }
  ctx.lineWidth = 1.5; ctx.strokeStyle = '#101418';
  if (shape === 'ring') { ctx.lineWidth = 3.5; ctx.stroke(); ctx.lineWidth = 1.5; ctx.strokeStyle = '#f2a516'; ctx.stroke(); return; }
  ctx.fillStyle = '#f2a516'; ctx.fill(); ctx.stroke();
}
const legend = document.getElementById('legend');
for (const [name, shape] of Object.entries(MARKS)) {
  const s = document.createElement('span');
  const c = document.createElement('canvas'); c.width = 32; c.height = 32;
  const x = c.getContext('2d'); x.scale(2, 2); mark(x, shape, 8, 8, 4);
  s.append(c, document.createTextNode(name)); legend.append(s);
}
const showSockets = document.getElementById('sockets');
showSockets.addEventListener('change', () => { legend.hidden = !showSockets.checked; draw(); });
const mirror = document.getElementById('mirror');
mirror.addEventListener('change', () => draw());
const hidden = document.createElement('span');
hidden.textContent = 'hollow = hidden in this facing; dashed line = ground (anchor); solid line = the clip\'s status bar height';
legend.append(hidden);
const seq = createSequencer(MANIFEST, 'idle');
const fd = frameDurationMs(MANIFEST);
const log = { shown: [], events: [] };
window.__sprites = { seq, log, manifest: MANIFEST, api: { socketAt, socketInCell, mirrorX, socketVisible, statusBarY } };
let lastEvent = '';
function draw() {
  const clip = seq.clip, frame = seq.frame();
  for (const st of stages) {
    const ctx = st.ctx;
    ctx.setTransform(k, 0, 0, k, 0, 0);
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = BG[st.bg]; ctx.fillRect(0, 0, st.w, st.h);
    const flipX = mirror.checked;
    // a mirrored stage shows the view window mirrored about the anchor too (x' = 2*ax - x), so the anchor stays put
    const vx0 = flipX ? mirrorX(MANIFEST, st.view[2]) : st.view[0];
    const ax = (MANIFEST.anchor[0] - vx0) * st.scale, ay = (MANIFEST.anchor[1] - st.view[1]) * st.scale;
    drawFrame(ctx, atlas, clip, 'side', frame, ax, ay, st.scale, flipX);
    if (showSockets.checked) {
      const line = st.bg === 'night' ? 'rgba(232,236,239,.6)' : 'rgba(24,33,42,.55)';
      ctx.save(); ctx.setLineDash([4, 4]); ctx.strokeStyle = line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(0, ay + 0.5); ctx.lineTo(st.w, ay + 0.5); ctx.stroke();
      const by = (MANIFEST.clips[clip].statusBarY.side - st.view[1]) * st.scale;
      ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(0, by); ctx.lineTo(st.w, by); ctx.stroke(); ctx.restore();
      for (const name of MANIFEST.sockets) {
        const [sx, sy] = socketAt(MANIFEST, clip, 'side', frame, name, { scale: st.scale, flipX });
        const r = st.scale === 1 ? 2.5 : 3.5;
        if (socketVisible(MANIFEST, 'side', name, { clip, index: frame })) mark(ctx, MARKS[name], ax + sx, ay + sy, r);
        else { ctx.beginPath(); ctx.arc(ax + sx, ay + sy, r + 1, 0, Math.PI * 2); ctx.lineWidth = 1.5; ctx.strokeStyle = '#101418'; ctx.stroke(); }
      }
    }
  }
  const q = seq.queued ? ' | Night Stalk queued: starts at idle frame 0' : '';
  document.getElementById('status').textContent = `${clip} frame ${frame} of ${MANIFEST.clips[clip].frameCount} (${Math.round(seq.timeMs)} ms)${q}${lastEvent ? ' | last marker: ' + lastEvent : ''}`;
}
function tick(dt) {
  const r = seq.advance(dt);
  for (const e of r.events) { lastEvent = `${e.name} at ${Math.round(e.atMs)} ms`; log.events.push(`${e.clip}:${e.name}@${Math.round(e.atMs)}`); }
  log.shown.push(`${r.clip}:${r.frame}`);
  if (log.shown.length > 2000) log.shown.splice(0, 1000);
  draw();
}
let paused = false, last = null, acc = 0;
function loop(now) {
  if (last !== null && !paused) {
    acc += Math.min(250, now - last);
    while (acc >= fd) { acc -= fd; tick(fd); }
  }
  last = now;
  requestAnimationFrame(loop);
}
document.getElementById('stalk').addEventListener('click', () => {
  seq.play('sig.night-stalk', { atEntry: document.getElementById('entry').checked });
  if (seq.clip === 'sig.night-stalk') lastEvent = '';
  draw();
});
const pauseBtn = document.getElementById('pause');
pauseBtn.addEventListener('click', () => { paused = !paused; pauseBtn.textContent = paused ? 'Play' : 'Pause'; pauseBtn.setAttribute('aria-pressed', String(paused)); });
document.getElementById('step').addEventListener('click', () => { if (!paused) pauseBtn.click(); tick(fd); });
document.getElementById('facts').innerHTML = FACTS;
draw();
requestAnimationFrame(loop);
window.__sprites.ready = true;
</script>
</body>
</html>
'''


def cmd_player(a):
    S = Path(a.sprites)
    A = S/'atlas'
    m = json.loads((A/'manifest.json').read_text())
    sheets = {}
    for c in m['clips'].values():
        for side in c['facings'].values():
            sheets[side['sheet']] = 'data:image/png;base64,'+base64.b64encode((A/side['sheet']).read_bytes()).decode()
    lo = [CELL, CELL]
    hi = [0, 0]
    for c in m['clips'].values():
        for side in c['facings'].values():
            for fr in side['frames']:
                lo = [min(lo[0], fr['offset'][0]), min(lo[1], fr['offset'][1])]
                hi = [max(hi[0], fr['offset'][0]+fr['w']), max(hi[1], fr['offset'][1]+fr['h'])]
                for p in fr['sockets'].values():
                    lo = [min(lo[0], math.floor(p[0])), min(lo[1], math.floor(p[1]))]
                    hi = [max(hi[0], math.ceil(p[0])), max(hi[1], math.ceil(p[1]))]
    view = [max(0, lo[0]-6), max(0, lo[1]-6), min(CELL, hi[0]+6), min(CELL, hi[1]+6)]
    info = json.loads((S/'sprites.json').read_text()) if (S/'sprites.json').exists() else {}
    r = info.get('render', {})
    facts = ('Render: ' + (r.get('way', '') or '') + f"; Cycles {r.get('samples', '')} samples, {r.get('filterWidth', '')} px filter, "
             f"OpenImageDenoise, seed {r.get('seed', '')}; film transparent, straight-alpha RGBA. Rig rig-p8b, fur s12-29c-legs3b, palette T7. "
             f"Sheets: " + ', '.join(f"<code>{k}</code> {Path(A/k).stat().st_size//1024} KB" for k in sheets) + '. '
             f"Scale {m['scale']['pixelsPerMeter']} px per meter ({m['scale']['referenceHeightCm']} cm reference height = "
             f"{m['scale']['referenceHeightPx']} px). Anchor {m['anchor']} (the ground socket at idle frame 0); mirrored x' = 2*ax - x. "
             'Straight alpha, edge colors spread into transparent pixels, frames 4 px apart. Manifest <code>atlas/manifest.json</code>.')
    reader = READER.read_text().replace("import { playbackIssue, frameVisibilityIssue } from './atlas-clip-rules.mjs';", (READER.parent/'atlas-clip-rules.mjs').read_text())
    html = (PAGE.replace('__READER__', reader).replace('__MANIFEST__', json.dumps(m))
            .replace('__SHEETS__', json.dumps(sheets)).replace('__VIEW2X__', json.dumps(view)).replace('__FACTS__', json.dumps(facts)))
    (S/'player.html').write_text(html, encoding='utf-8')
    size = (S/'player.html').stat().st_size
    print('player.html', size, 'bytes', round(size/1024/1024, 2), 'MB', 'view2x', view)
    assert size < 8*1024*1024, 'player over 8 MB'


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    k = sub.add_parser('pack')
    k.add_argument('sprites')
    k.add_argument('spec')
    k.add_argument('rig')
    k.add_argument('--sprite-box', required=True)
    k.add_argument('--inventory', type=Path, help='Frozen full-set inventory; omitted preserves the slice profile')
    q = sub.add_parser('player')
    q.add_argument('sprites')
    a = p.parse_args()
    {'pack': cmd_pack, 'player': cmd_player}[a.cmd](a)
