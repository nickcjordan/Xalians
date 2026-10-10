"""Telypso's maps for the living planet: an old world of dense jungle and fungal forest laid out in a few broad biomes that follow
its terrain and drainage, dark quicksilver rivers and sea, mist lying in the valleys and over the water, thin golden cloud drawn
out by the wind, the jungles' own light by night, and the material of two events (the waves that pass through the forests, the
energy geysers); then the lens and the ultraviolet sun (planetlib).

Run from the repo root: python art/planets/telypso/textures.py  (writes art/planets/telypso/out/)
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

use(os.path.dirname(os.path.abspath(__file__)))
rng = np.random.default_rng(1704)


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def ramp(t, stops):
    """A piecewise color ramp: stops are (position, hex), positions rising from 0 to 1."""
    out = np.zeros(t.shape + (3,))
    out[...] = hexc(stops[0][1])
    for (p0, c0), (p1, c1) in zip(stops[:-1], stops[1:]):
        u = np.clip((t - p0) / (p1 - p0), 0, 1)
        a, b = np.array(hexc(c0), float), np.array(hexc(c1), float)
        seg = t >= p0
        out[seg] = (a + (b - a) * u[..., None])[seg]
    return out


def mix(col, c, w):
    """Lay color c (hex or array) over col with weight w."""
    c = np.array(hexc(c), float) if isinstance(c, str) else c
    return col + (c - col) * w[..., None]


def save_rgba(name, m, rgb_blur=0):
    """Save an RGBA map with its color flattened where it is transparent (color under zero alpha still costs bytes), and
    optionally softened: these maps carry their detail in alpha, and a smooth color field costs far less."""
    m = m.copy()
    if rgb_blur:
        for i in range(3):
            m[..., i] = fblur(m[..., i], rgb_blur)
    a = m[..., 3:4] / 255
    flat = (m[..., :3] * a).sum(axis=(0, 1)) / max(a.sum(), 1e-6)
    w = smooth(.004, .03, a)
    m[..., :3] = m[..., :3] * w + flat * (1 - w)
    save(name, m, 'RGBA')


def px_dist(n):
    a, b = np.gradient(n)
    return np.abs(n) / (np.sqrt(a * a + b * b) + 1e-6)


def lonlat(v):
    return math.atan2(v[1], v[0]) % (2 * math.pi), math.asin(v[2])


# ---- the height field: one field carries continents, ridgelines, hills and the river valleys; the sea is simply where it lies
# low, so the shores follow the land's own shape ("dense flora, glimmering rivers", p3; "The shorelines of the sea", p4)
warp = fbm(*S(1.3), octaves=3)
X, Y, Z = S(2.0)
cont = pct(fbm(X + warp * .55, Y - warp * .45, Z + warp * .3, octaves=6), .5, 99.5)
X, Y, Z = S(2.8)
rid = (1 - np.abs(rnoise(X + warp * .5, Y - warp * .3, Z, 31))) ** 6  # long, sharp ridgelines
hills = fbm(*S(7), octaves=3)
# "Hills would literally roll like waves" (p4): long, even swells in the land, laid in one direction
hw = fbm(*S(3), octaves=2)
swell = np.sin((CX * 9 + CY * 4 + CZ * 6) * 2.2 + hw * 5)
h0 = cont + rid * .05 * smooth(.4, .7, cont) + hills * .025
SEA0 = np.percentile(h0, 26)
land0 = np.clip((h0 - SEA0) / (1 - SEA0), 0, 1)

# the rivers: "Telypso's rivers shimmered with quicksilver qualities" (p3). Zero lines of noise, measured in map pixels, gated to
# run from the uplands down to the coast and widest at the coast; they are carved into the height field, so they lie in valleys
X, Y, Z = S(2.6)
rw = fbm(*S(6), octaves=3) * .35
dmain = px_dist(rnoise(X + rw, Y - rw, Z + rw * .5, 21))
X, Y, Z = S(6.5)
rw2 = fbm(*S(13), octaves=2) * .3
dtrib = px_dist(rnoise(X + rw2, Y + rw2, Z - rw2, 23))
POLEG = smooth(1.3, 1.1, np.abs(LAT))  # a distance-measured line smears into a band where the map's rows crowd together
rgate = smooth(.3, .5, pct(fbm(*S(2.2), octaves=3), 0, 100))
down = smooth(.7, .05, land0)  # 1 near the coast, 0 high up: rivers widen downstream
river = np.exp(-(dmain / ((.5 + 1.8 * down) * K)) ** 2) * smooth(.8, .45, land0) * rgate * POLEG
trib = np.exp(-(dtrib / ((.35 + .4 * down) * K)) ** 2) * smooth(.6, .25, land0) * smooth(.45, .62, pct(fbm(*S(4.4), octaves=2), 0, 100)) * POLEG * .8
riv = np.clip(np.maximum(river, trib), 0, 1) * smooth(SEA0 - .004, SEA0 + .02, h0)
lab, _n = ndi.label(riv > .3)
cut_r = np.random.default_rng(9)
for i_, sl in enumerate(ndi.find_objects(lab)):
    if sl is None:
        continue
    comp = lab[sl] == i_ + 1
    near = ndi.binary_dilation(comp, iterations=int(3 * K))
    if max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) < 40 * K:
        riv[sl][near] = 0
    elif ndi.binary_fill_holes(comp).sum() > comp.sum() * 2.5:  # a zero line closed on itself is a ring, not a river: open it
        yy_, xx_ = np.mgrid[0:comp.shape[0], 0:comp.shape[1]]
        cy_, cx_ = yy_[comp].mean(), xx_[comp].mean()
        a0 = cut_r.uniform(0, 2 * math.pi)
        keep = np.cos(np.arctan2(yy_ - cy_, xx_ - cx_) - a0) > .1
        riv[sl][near & ~keep] = 0
riv = fblur(riv, .4 * K)
valley = fblur(riv, 5 * K)
Hf = fblur(h0 - valley * .05 - fblur(riv, 1.5 * K) * .02, 1.0 * K)
SEA = np.percentile(Hf, 26)  # about a quarter of the world is sea
shore = smooth(SEA - .01, SEA + .009, Hf)  # 0 at sea, 1 on land; the meeting is softened by color and mist, not blur
land_h = np.clip((Hf - SEA) / (1 - SEA), 0, 1)
coast = np.exp(-((Hf - SEA) / .03) ** 2)  # a band on both sides of every shore

# ---- the biomes: "Its fungi shifted hues ... to form planetwide mosaics" (p3); "Its bioluminescent jungles" (p3); "Towering
# forests of mushrooms" (p3). A few broad zones, each coherent inside, laid out by terrain and drainage: teal colonies along the
# rivers and coasts, violet jungle over the lowland plains, indigo fungal forest on the uplands, rose colonies in a few broad
# patches. Brightness and pattern carry the land more than hue. No green: Telypso is not Floria.
zA = pct(fbm(*[v + warp * .5 for v in S(.9)], octaves=4), 0, 100)
zB = pct(fbm(*[v + 7 - warp * .4 for v in S(1.2)], octaves=4), 0, 100)
zC = pct(fbm(*[v + 13 for v in S(1.0)], octaves=4), 0, 100)
brk = fbm(*S(4), octaves=3) * .12  # breaks the zones' edges into the land's own grain
w_up = smooth(.5, .77, land_h * .55 + zA * .6 + rid * .08 + brk)  # indigo fungal forest: the uplands of some regions
w_wet = smooth(.52, .76, zB * .65 + smooth(.5, .05, land_h) * .1 + fblur(riv, 16 * K) * 1.2 + brk) * (1 - w_up)  # teal colonies
w_rose = smooth(.66, .88, zC + brk)  # zones blend over a wide margin: a narrow one read as cut-out patches * (1 - w_up) * (1 - w_wet * .8)  # rose colonies
col = np.zeros((H, W, 3))
col[...] = hexc('#54449a')  # violet jungle
col = mix(col, '#8c4880', w_rose)
col = mix(col, '#2c3676', w_up)
col = mix(col, '#2a6c80', w_wet)
# the pattern within, carried by brightness: darker stands and lighter clearings at several sizes, a crisp canopy grain, darker
# growth along the drainage, pale moss and stone on the ridgelines
mott = fbm(*S(16), octaves=3)
stands = smooth(.5, .68, pct(fbm(*[v + warp * .3 for v in S(7)], octaves=5), 0, 100))
clear = smooth(.62, .8, pct(fbm(*S(11), octaves=4), 0, 100)) * (1 - w_up)
grain = fbm(*S(85), octaves=2)
col = col * (1 - stands * .2)[..., None] * (1 + clear * .22)[..., None] * (.96 + .08 * mott[..., None]) * (1 + .06 * grain[..., None])
col = col * (1 - (fblur(riv, 2.5 * K) * .25)[..., None])
col = mix(col, '#8a84a8', fblur(rid, .6 * K) * w_up * .4)
# relief: a gentle modulation of the large forms, with the ridgelines alone drawn sharp
shade = np.clip(relief(fblur(Hf, 2.0 * K), 9), .86, 1.14) * np.clip(relief(fblur(rid * smooth(.3, .6, land_h), .8 * K) * .05, 22), .86, 1.14)
col = col * shade[..., None]
col = mix(col, '#262a48', coast * shore * .35)  # wet coastal flats, dark like the sea beside them

# ---- the sea and the rivers: "Telypso's rivers shimmered with quicksilver qualities, their colors swimming like oil on water"
# (p3). Dark liquid metal mirroring the violet sky, with slow streaks along the eddies and an oil sheen in them; shallows lighter
# toward the shore, so land and sea meet by tone, not by an edge. It turns silver only near the sun's reflection (seaglint.png)
EDD = [(.3, .8, .5, 2.4, .35), (-.6, -.5, -.2, -2.0, .3), (.1, -.7, .6, 1.8, .3), (-.2, .9, -.3, -2.2, .28)]
sx, sy, sz = swirl(CX, CY, CZ, EDD)
oil = fbm(sx * 2.4, sy * 2.4, sz * 5.5, octaves=4)
oilp = pct(oil, 0, 100)
sheen = ramp(pct(fbm(sx * 2.0 + 3, sy * 2.0, sz * 2.0 + oil * .8, octaves=3), 0, 100),
             [(0, '#3a4a78'), (.3, '#4a3c74'), (.55, '#5c3c66'), (.78, '#5a5038'), (1, '#2e5460')])
sky = pct(fbm(*S(1.2), octaves=2), 0, 100)
sea_c = lerpc(hexc('#1a1a32'), hexc('#2c2a52'), sky)  # the violet sky in the mirror
sea_c = mix(sea_c, sheen, .25 + .2 * smooth(.3, .9, oilp))
sea_c = sea_c * (.9 + .2 * oilp)[..., None]
shallow = smooth(SEA - .05, SEA, Hf) * (1 - shore)
sea_c = mix(sea_c, '#2c3658', shallow * .55)
surface = col * shore[..., None] + sea_c * (1 - shore[..., None])
riv_c = sea_c * .8 + np.array(hexc('#3a3e66'), float) * .2  # dark quicksilver threads
surface = mix(surface, riv_c, riv * .5)

# ---- the mist that lies in the valleys and along the shores: "Towering forests of mushrooms ascended from humid, smothering
# mists" (p3). Pale and faint, it softens the lowlands and blurs where land meets water
mn = fbm(*S(10), octaves=4) * .5 + .5
lowm = np.clip(fblur(smooth(.3, .02, land_h) * shore * smooth(.45, .8, mn), 2 * K) * .2 + fblur(coast, 2 * K) * .22 * smooth(.25, .7, mn)
               + valley * .3 * smooth(.35, .7, mn), 0, .3)
surface = mix(surface, '#9a94c4', lowm)
save('surface.png', surface, 'RGB')

# the sea's mirror near the sun: broad and soft, the build shows it only round the sun's reflection on the disc
sg_ = np.zeros((H, W, 4))
sg_[..., :3] = lerpc(hexc('#8a88c0'), hexc('#d8daf4'), smooth(.2, .95, oilp))
sg_[..., 3] = (1 - smooth(SEA - .012, SEA + .006, Hf)) * (.06 + .22 * smooth(.45, .95, oilp)) * 255  # a faint sheen in its oil streaks: a broad grey mirror read as a flat cut-out
save_rgba('seaglint.png', sg_, 2.0 * K)

# ---- the fluorescent mist: "beautiful, fluorescent mists" (p3). Drawn as light, in two parts: where it lies (the valleys, the
# coasts, the sea: mistbed.png, fixed to the ground), and its own glowing veils (mist.png), which the build slides west through
# that bed, against the ground and the cloud ("Physics on Telypso operated more like suggestions than immutable laws", p4)
bed = np.clip(fblur(smooth(.35, .05, land_h) * shore, 4 * K) * .7 + fblur(coast, 6 * K) * .45 + (1 - shore) * .08 + fblur(riv, 14 * K) * 1.1, 0, 1)
Image.fromarray((np.clip(bed, 0, 1) * 255).astype(np.uint8), 'L').convert('RGB').resize((512, 256), Image.LANCZOS).save(os.path.join(P.OUT, 'mistbed.png'))
X, Y, Z = S(1.0)
mv = pct(fbm(X * 3.0 + warp * .6, Y * 3.0, Z * 6.0, octaves=5), 0, 100)
mreg = pct(fbm(X * 1.1 + 9, Y * 1.1, Z * 1.1, octaves=3), 0, 100)
mm = np.zeros((H, W, 4))
mm[..., :3] = ramp(mreg, [(0, '#5aa0b4'), (.4, '#7a74c0'), (.75, '#9a76b4'), (1, '#a8907c')])
mm[..., 3] = fblur(smooth(.4, .85, mv), 2.5 * K) * .55 * smooth(1.35, 1.0, np.abs(LAT)) * 255
save_rgba('mist.png', mm, 3.0 * K)

# ---- golden cloud: "The clouds shined like a bright membranous nebula comprised of shimmering, golden light" (p3). Thin sheets
# drawn out east and west by the wind, wound by a few slow eddies, with fine filaments; lit on their sun-facing edges and a little
# shadowed on the far ones, so each reads as a membrane with a rim of light
CYC = [(.6, .5, .62, 1.6, .32), (-.5, -.7, -.5, -1.4, .3), (.2, -.9, .4, 1.3, .26), (-.8, .3, .5, -1.5, .28)]
X, Y, Z = swirl(CX, CY, CZ, CYC)
w1 = fbm(X * 1.6, Y * 1.6, Z * 1.6, octaves=3)
cover = pct(fbm(X * 2.0 + w1, Y * 2.0 - w1, Z * 5.0 + w1 * 1.5, octaves=6), 0, 100)
fil = (1 - np.abs(rnoise(X * 4 + w1 * 1.5, Y * 4, Z * 18 + w1, 5))) ** 8
sheet = smooth(.6, .8, cover)
ca = np.clip(sheet * .38 + fil * smooth(.45, .7, cover) * .3, 0, .6)  # thin membranes, not gold blobs
ca = fblur(ca, .8 * K)
gy_, gx_ = np.gradient(fblur(ca, 3 * K))
facing = (gx_ * .55 + gy_ * .45) * 60 * K  # the sheet's edge that faces the light
lit = np.clip(facing, 0, 1) * smooth(.02, .2, ca)
dark = np.clip(-facing, 0, 1) * smooth(.02, .2, ca)
c = np.zeros((H, W, 4))
cc = lerpc(hexc('#c89a58'), hexc('#f4dca4'), smooth(.6, .95, cover))
cc = mix(cc, '#fff6e0', lit * .55)
cc = cc * (1 - dark * .25)[..., None]
c[..., :3] = cc
c[..., 3] = np.clip(ca + lit * .08, 0, .75) * 255
save_rgba('cloud.png', c, .8 * K)

# ---- the jungles' own light by night: "Its bioluminescent jungles ... glittered like multicolored glass" (p3). A faint, diffuse
# glow in the canopy, its color following the biomes (cyan in the teal colonies, magenta in the rose, violet in the jungle, blue
# in the fungal forest), the valley mist glowing faintly with it
gcol = np.zeros((H, W, 3))
gcol[...] = hexc('#9a6af0')
gcol = mix(gcol, '#f070c0', w_rose)
gcol = mix(gcol, '#5a7af0', w_up)
gcol = mix(gcol, '#40d8d8', w_wet * .9)
patch = smooth(.4, .8, fbm(*S(5), octaves=4) * .5 + .5)
g = shore * patch * (.6 + .4 * smooth(-.3, .5, mott)) * (1 - w_up * .4)
g = fblur(g, 2.0 * K) * .6 + fblur(g, 6 * K) * .5 + lowm * .8
b = np.zeros((H, W, 4))
b[..., :3] = gcol
b[..., 3] = np.clip(g * .45, 0, .32) * 255
save_rgba('glow.png', b, 3.0 * K)

# ---- the waves through the forests: "Reverberating through its mushroom forests comes great waves of spiritual sorrow and
# suffering" (p8), on a world whose fungi "shifted hues, pulsing in melodic patterns" (p3). The material is the forest's light
# with each biome's hue turned to another (the teal colonies to rose, the jungle to gold, the fungal forest to cyan, the rose to
# violet), drawn as light; the build opens a ring-shaped window onto it that runs outward from a site
wcol = np.zeros((H, W, 3))
wcol[...] = hexc('#e0a050')
wcol = mix(wcol, '#9a60f0', w_rose)
wcol = mix(wcol, '#40c8e0', w_up)
wcol = mix(wcol, '#f060a8', w_wet * .9)
wcol = mix(wcol, '#f0e0f8', lowm * .8)
wv = np.zeros((H, W, 4))
wv[..., :3] = wcol
wv[..., 3] = np.clip(shore * (.34 + .24 * smooth(-.3, .5, mott)) + lowm * .25, 0, .6) * 255
save_rgba('wave.png', wv, 2.5 * K)

# the wave sites: three, on land, spread round the world in the middle latitudes
WAVES = []
cand = rng.normal(size=(4000, 3))
cand /= np.linalg.norm(cand, axis=1, keepdims=True)
for v in cand:
    lo_, la_ = lonlat(v)
    u_, w_ = int(lo_ / (2 * math.pi) * W) % W, int((la_ / math.pi + .5) * H)
    if abs(la_) < .55 and land_h[w_, u_] > .25 and all(abs(np.angle(np.exp(1j * (lo_ - q[0])))) > 1.5 for q in WAVES):
        WAVES.append((lo_, la_))
    if len(WAVES) == 3:
        break

# ---- the energy geysers: "Energy geysers burst into the sky, showering the world with sparkling colors" (p3). At each site a
# column of bright, many-colored vapor wells up over the vent and is drawn east by the wind, sparkling in fine grain (no dots)
GEYS = []
for v in cand[::-1]:
    lo_, la_ = lonlat(v)
    u_, w_ = int(lo_ / (2 * math.pi) * W) % W, int((la_ / math.pi + .5) * H)
    if abs(la_) < .7 and .1 < land_h[w_, u_] < .6 and all(np.dot(v, q) < .9 for q in GEYS):
        GEYS.append(v)
    if len(GEYS) == 10:
        break
ep = np.zeros_like(LAT)
sp = fbm(X * 9, Y * 9, Z * 24, octaves=5) * .5 + .5  # the cloud's own streaks, finer
for v in GEYS:
    lo0, la0 = lonlat(v)
    dlo = np.angle(np.exp(1j * (LON - lo0))) * math.cos(la0)
    dla = LAT - la0
    d = np.arccos(np.clip(CX * v[0] + CY * v[1] + CZ * v[2], -1, 1))
    along = np.clip(dlo, 0, None)
    width = .02 + along * .22
    tail = np.exp(-(dla - along * .08) ** 2 / (2 * width ** 2)) * smooth(-.02, .02, dlo) * np.exp(-along / .5)
    head = np.exp(-(d / .045) ** 2) * .85
    ep = np.maximum(ep, np.maximum(head, tail * .85))
ep = ep * smooth(.2, .6, sp + (ep - .5) * .9)
spark = fbm(*S(110), octaves=2) * .5 + .5  # the sparkle: fine luminance grain inside the vapor, not points
ghue = pct(fbm(X * 6 + 4, Y * 6, Z * 14, octaves=3), 0, 100)
gc = ramp(ghue, [(0, '#48e4f0'), (.35, '#9a84ff'), (.65, '#ff74d4'), (1, '#ffd070')])
gc = gc + (255 - gc) * (smooth(.62, .9, spark) * .2)[..., None]
gm = np.zeros((H, W, 4))
gm[..., :3] = gc
gm[..., 3] = np.clip(fblur(ep, 1.5 * K) * (.75 + .4 * spark), 0, .92) * 255
save_rgba('geyser.png', gm)

with open(os.path.join(P.OUT, 'sites.txt'), 'w') as fh:
    for lo_, la_ in WAVES:
        fh.write('wave %.5f %.5f\n' % (lo_, la_))
    for v in GEYS:
        fh.write('geyser %.5f %.5f\n' % lonlat(v))

# map-size copies (512 wide) of the overlay maps, their color softened: at 150 px the color detail is below a pixel, and the
# softer copies cost a third less to send
for n_, rb, ab in (('wave', 4, 1), ('glow', 4, 1), ('cloud', 2, 0), ('seaglint', 3, 1), ('mist', 3, 0), ('geyser', 2, 0)):
    im_ = Image.open(os.path.join(P.OUT, n_ + '.png')).resize((512, 256), Image.LANCZOS)
    r_, g_, b_, a_ = im_.split()
    rgb_ = Image.merge('RGB', (r_, g_, b_)).filter(ImageFilter.GaussianBlur(rb))
    Image.merge('RGBA', (*rgb_.split(), a_.filter(ImageFilter.GaussianBlur(ab)) if ab else a_)).save(os.path.join(P.OUT, n_ + '-small.png'))

lens()
# "glittered like multicolored glass under an ultraviolet sun" (p3): a bright day with a wide, humid terminator; the night side is
# not black but takes a faint indigo from the sky at the galaxy's heart ("at the very center of the galaxy of Xalia, surrounded
# by blackholes, supernovas, and constantly new and rarified cosmic spectacles", p1)
sun(direction=(-.72, -.28, .64), soft=(.16, .8), night_color='#0a0818', night_alpha=.95, eased=True)
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
sun_ = np.array([-.72, -.28, .64])
sun_ /= np.linalg.norm(sun_)
lam = xn * sun_[0] + yn * sun_[1] + np.sqrt(np.clip(1 - r2, 0, 1)) * sun_[2]
dn = np.zeros((N, N, 4))
dn[..., :3] = 255
dn[..., 3] = np.clip((-.02 - lam) / .14, 0, 1) * (r2 < 1) * 255  # deep night only: the jungle's glow never shows in daylight
save('deepnight.png', dn, 'RGBA')
print('ok', len(WAVES), 'waves', len(GEYS), 'geysers')
