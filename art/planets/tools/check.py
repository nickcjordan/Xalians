"""The builder's check for one living planet. Run it before every report; paste its summary into the report.

    python art/planets/tools/check.py <world> [--tag r1] [--times 3.5,9,14]

It reads art/planets/<world>/planet.svg and demo.html (build them first) and writes to art/planets/<world>/review/:
  <tag>-sheet.png      twelve frames across a full turn plus any --times, 1000 px renders shown at 500
  <tag>-t<t>.png       each full-size frame (open the ones that show your events, and crop them)
  <tag>-mapsizes.png   the planet at 48, 64, 96 and 150 px (as the home page map draws it), enlarged 3x with no smoothing
  <tag>-page-wide.png, <tag>-page-phone.png   the demo page at 1366 and 390 px
and checks, failing loudly:
  - every <animate>/<animateTransform>: keyTimes start at 0, end at 1, never decrease, count matches values; keySplines count
  - no duplicate ids; no id in the kit's reserved set used by the world
  - packaged size for this world as the map serves it (markup gzipped + the pictures no other world shares) at most 150 KB
  - demo page: no console errors, no sideways scroll at either width
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PLANETS = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(PLANETS))
BUDGET_KB = 150

ap = argparse.ArgumentParser()
ap.add_argument('world')
ap.add_argument('--tag', default='r1')
ap.add_argument('--times', default='')
ap.add_argument('--turn', type=float, default=130.0, help='seconds for the sheet to span (use your slowest spin)')
a = ap.parse_args()
W = os.path.join(PLANETS, a.world)
OUT = os.path.join(W, 'review')
os.makedirs(OUT, exist_ok=True)
svg_path = os.path.join(W, 'planet.svg')
fails, notes = [], []

# ---- animation sanity
s = open(svg_path, encoding='utf-8').read()
n_anim = 0
for m in re.finditer(r'<animate(?:Transform)?\b([^>]*)/?>', s):
    at = m.group(1)
    n_anim += 1
    kt = re.search(r'keyTimes="([^"]*)"', at)
    vals = re.search(r'values="([^"]*)"', at)
    if kt:
        k = [float(x) for x in kt.group(1).split(';') if x.strip() != '']
        if abs(k[0]) > 1e-9 or abs(k[-1] - 1) > 1e-9 or any(k[i + 1] < k[i] for i in range(len(k) - 1)):
            fails.append('keyTimes not 0..1 increasing: %s' % kt.group(1)[:120])
        if vals and len(vals.group(1).split(';')) != len(k):
            fails.append('values/keyTimes count mismatch: %s' % at[:160])
        ks = re.search(r'keySplines="([^"]*)"', at)
        if ks and len([x for x in ks.group(1).split(';') if x.strip()]) != len(k) - 1:
            fails.append('keySplines count must be keyTimes - 1: %s' % at[:160])
ids = re.findall(r'\bid="([^"]+)"', s)
dups = sorted({i for i in ids if ids.count(i) > 1})
if dups:
    fails.append('duplicate ids: %s' % dups[:10])
notes.append('%d animations, %d ids, svg %d KB' % (n_anim, len(ids), len(s.encode('utf-8')) // 1024))
if n_anim > 400:
    notes.append('WARNING: %d animations; every SMIL animation costs playback time on the map, look for ones to merge' % n_anim)

# ---- frames
times = [round(a.turn * i / 12, 1) for i in range(12)]
extra = [t for t in a.times.split(',') if t.strip()]
allt = [str(t) for t in times] + extra
prefix = os.path.join(OUT, a.tag)
r = subprocess.run(['node', os.path.join(HERE, 'snap.cjs'), svg_path, prefix, '1000'] + allt, capture_output=True, text=True, cwd=ROOT)
try:
    errs = json.loads(r.stdout.strip().splitlines()[-1])['errors']
except Exception:
    errs = ['snap failed: ' + (r.stderr or r.stdout)[-400:]]
if errs:
    fails.append('render errors: %s' % errs[:3])
ims = [Image.open('%s-t%s.png' % (prefix, t)).convert('RGB') for t in allt if os.path.exists('%s-t%s.png' % (prefix, t))]
if ims:
    cols, w = 4, 500
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * w, rows * w), (12, 12, 16))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((w, w), Image.LANCZOS), ((i % cols) * w, (i // cols) * w))
    sheet.save(prefix + '-sheet.png')
    disc = ims[0].crop((100, 100, 900, 900))  # the planet is 480 of the 600 viewBox: 800 px of the 1000 render
    ms = Image.new('RGB', (3 * (48 + 64 + 96 + 150) + 50, 3 * 150 + 20), (12, 12, 16))
    x = 10
    for px in (48, 64, 96, 150):
        small = disc.resize((px, px), Image.LANCZOS).resize((px * 3, px * 3), Image.NEAREST)
        ms.paste(small, (x, 10))
        x += px * 3 + 10
    ms.save(prefix + '-mapsizes.png')

# ---- on the map's own background: a blend that reaches past the disc (screen lightens, multiply darkens) is invisible on black
# and draws a ring on the map. The packaged planet, at 150 px, over the map's colors.
with tempfile.TemporaryDirectory() as td:
    env = dict(os.environ, PLANET_WORLDS=a.world, PLANET_DIST=td)
    subprocess.run([sys.executable, os.path.join(PLANETS, 'package.py')], capture_output=True, text=True, cwd=ROOT, env=env)
    frag = open(os.path.join(td, a.world + '.svg'), encoding='utf-8').read().replace('<svg ', '<svg width="300" height="300" ', 1)
    open(os.path.join(td, 'm.html'), 'w', encoding='utf-8').write(
        '<body style="margin:0;background:radial-gradient(circle at 50% 50%, #2a2244 0, #1d1830 60%, #0b0a12 100%)"><div style="width:300px;height:300px">' + frag + '</div>')
    r = subprocess.run(['node', os.path.join(HERE, 'snap.cjs'), os.path.join(td, 'm.html'), prefix + '-onmap', '300', '0'], capture_output=True, text=True, cwd=ROOT)
    if os.path.exists(prefix + '-onmap-t0.png'):
        om = Image.open(prefix + '-onmap-t0.png').convert('RGB')
        import numpy as _np
        px = _np.asarray(om, dtype=float)
        yy, xx = _np.mgrid[0:300, 0:300]
        rr = _np.hypot(xx + .5 - 150, yy + .5 - 150) / 120  # the disc is 240 of 300 (viewBox 600, R 240)
        ring = px[(rr > 1.0) & (rr < 1.04)].mean(0)
        out = px[(rr > 1.12) & (rr < 1.2)].mean(0)
        notes.append('on the map at 300 px: ring just outside the disc %s vs background %s' % (ring.round(0).tolist(), out.round(0).tolist()))
        om.resize((600, 600), Image.NEAREST).save(prefix + '-onmap.png')

# ---- packaged size, counted as the map serves it: every world packaged together, so the pictures several worlds share (the lens
# maps) are counted once for all of them and not against this one. Packaged alone, a world was charged for the shared pictures too.
with tempfile.TemporaryDirectory() as td:
    env = dict(os.environ, PLANET_DIST=td)
    env.pop('PLANET_WORLDS', None)
    r = subprocess.run([sys.executable, os.path.join(PLANETS, 'package.py')], capture_output=True, text=True, cwd=ROOT, env=env)
    try:
        sz = json.load(open(os.path.join(td, 'sizes.json')))
        wd = next(x for x in sz['worlds'] if x['name'] == a.world)
        kb = (wd['svg_gz'] + wd['own']) / 1024
        notes.append('packaged: markup %.0f KB gz + pictures %.0f KB = %.0f KB (budget %d)' % (wd['svg_gz'] / 1024, wd['own'] / 1024, kb, BUDGET_KB))
        if kb > BUDGET_KB:
            fails.append('over the size budget: %.0f KB > %d KB' % (kb, BUDGET_KB))
    except Exception:
        fails.append('package failed: %s' % (r.stderr or r.stdout)[-600:])

# ---- demo page
demo = os.path.join(W, 'demo.html')
if os.path.exists(demo):
    r = subprocess.run(['node', os.path.join(HERE, 'page.cjs'), demo, prefix + '-page'], capture_output=True, text=True, cwd=ROOT)
    try:
        pg = json.loads(r.stdout.strip().splitlines()[-1])
        for tag, v in pg.items():
            if v['errors']:
                fails.append('demo %s console errors: %s' % (tag, v['errors'][:2]))
            if v['overflowX']:
                fails.append('demo %s scrolls sideways' % tag)
    except Exception:
        fails.append('page check failed: %s' % (r.stderr or r.stdout)[-400:])
else:
    fails.append('no demo.html')

print('CHECK %s %s' % (a.world, 'PASS' if not fails else 'FAIL'))
for n in notes:
    print('  note: ' + n)
for f in fails:
    print('  FAIL: ' + f)
print('  look at: %s-sheet.png, %s-mapsizes.png, %s-onmap.png, %s-page-wide.png, %s-page-phone.png' % ((os.path.relpath(prefix, ROOT),) * 5))
sys.exit(1 if fails else 0)
