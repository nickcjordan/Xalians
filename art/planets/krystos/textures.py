"""Krystos's maps for the living planet: a snowball world of frozen ocean and snow-buried islands, the vast basin the asteroid
left, ice crystal peaks, the thin snow cloud of its endless winter with its fronts, the blizzards, and the faint lights of its
prisons and of APEX's warehouses; then the lens and a cold, pale sun (planetlib).

Run from the repo root: python art/planets/krystos/textures.py  (writes art/planets/krystos/out/)
"""
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

use(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = '--preview' in sys.argv
ONLY = [a[7:] for a in sys.argv if a.startswith('--only=')]  # --only=surface,clouds: skip the other maps while iterating
ONLY = ONLY[0].split(',') if ONLY else None
CACHE = os.path.join(P.OUT, '_cache')  # noise fields kept between runs while iterating; deleted by --clean
os.makedirs(CACHE, exist_ok=True)


def want(name):
    return ONLY is None or name in ONLY


def cached(name, fn):
    fp = os.path.join(CACHE, name + '.npy')
    if os.path.exists(fp):
        return np.load(fp)
    a = fn().astype(np.float32)
    np.save(fp, a)
    return a


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def unit(lo, la):
    return np.array([math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la)])


def ang_to(v):
    return np.arccos(np.clip(CX * v[0] + CY * v[1] + CZ * v[2], -1, 1))


def shade_cold(col, s):
    """Light a color by a relief factor s: brighter toward the sun; in shadow it darkens and turns blue, as snow and ice do under
    a clear cold sky (a grey shadow made the snow read as plaster)."""
    lit = np.clip(s, 1, None)
    dark = np.clip(s, 0, 1)
    tint = lerpc([.66, .75, .93], [1, 1, 1], dark)  # how much of each channel survives in shadow: blue keeps most
    return col * lit[..., None] * tint


def plates(n, seed, wob, index=False):
    """Voronoi floes on the sphere: distance to a margin, 0 on it (and each pixel's floe, with index=True)."""
    r = np.random.default_rng(seed)
    pts = r.normal(size=(n, 3))
    pts /= np.linalg.norm(pts, axis=1, keepdims=True)
    j = fbm(*S(7 + seed % 5), octaves=3) * wob
    dd, _ = cKDTree(pts).query(np.stack([CX + j, CY - j, CZ + j * .5], -1).reshape(-1, 3), k=2)
    f1, f2 = dd[:, 0].reshape(H, W), dd[:, 1].reshape(H, W)
    if index:
        return cKDTree(pts).query(np.stack([CX + j, CY - j, CZ + j * .5], -1).reshape(-1, 3), k=1)[1].reshape(H, W)
    return (f2 - f1) / (f2 + f1)


def ridged_mf(k, octaves, seed, wamt):
    """A ridged multifractal: each octave weighted by the last, so ridges branch off ridges, as eroded ranges look from orbit."""
    X, Y, Z = S(k)
    X, Y, Z = X + warp * wamt, Y - warp * wamt * .7, Z + warp * wamt * .4
    sig, wgt, amp, tot, fr = 0, 1.0, 1.0, 0, 1.0
    for o in range(octaves):
        r = (1 - np.abs(rnoise(X * fr + 3.1 * o, Y * fr + 7.7 * o, Z * fr + 1.3 * o, seed + o))) ** 2.6
        r = r * wgt
        wgt = np.clip(r * 1.8, 0, 1)
        sig = sig + r * amp
        tot += amp
        amp *= .5
        fr *= 2.07
    return sig / tot


def n01(name, k, octaves, sx=1.0, sz=1.0, off=0.0):
    """fbm on the sphere, 0..1, cached; sz stretches it north-south (larger sz: streaks run east-west)."""
    return cached(name, lambda: fbm(CX * k * sx + off, CY * k * sx, CZ * k * sz, octaves=octaves) * .5 + .5)


warp = cached('warp', lambda: fbm(*S(1.3), octaves=3))
import scipy.ndimage as ndi  # noqa: E402

# ---- the islands: "temperate weather, beautiful islands" (p1), now buried: "the oceans froze over and the plants died out,
# turning a planet of once vibrant blues and greens into a white winter wasteland" (p6). About two fifths of the world is land, in
# island chains and a few larger masses; the rest is the frozen ocean. Land and ice are one continuous height field: the ice is the
# level at zero, the land rises out of it with no step, so nothing outlines an island.
base = cached('base', lambda: pct(fbm(CX * 2.3 + warp * .55, CY * 2.3 - warp * .45, CZ * 2.3 + warp * .2, octaves=6), .5, 99.5))
# ---- the impact: "a direct collision course with a supermassive asteroid ... it rammed into the planet" (p5), "The catastrophic
# impact event instantly shattered the once idyllic paradise" (p6). One vast basin, wider than any island: a broken but complete
# ring of ranges thrown up round it, a smooth floor of refrozen sea inside, rays of debris thrown out across the ice beyond, and
# the pack round it shattered into small floes.
BLO, BLA, BR = 2.15, -.34, .4  # its centre and radius (radians)
bv = unit(BLO, BLA)
bd = ang_to(bv)
e1 = np.cross(bv, [0, 0, 1])
e1 /= np.linalg.norm(e1)
e2 = np.cross(bv, e1)
bth = np.arctan2(CX * e2[0] + CY * e2[1] + CZ * e2[2], CX * e1[0] + CY * e1[1] + CZ * e1[2])
bwob = cached('bwob', lambda: fbm(*S(2.6), octaves=4) * .1 + fbm(*S(8.0), octaves=3) * .04)
bn = bd / BR * (1 + bwob) * (1 + .1 * np.cos(2 * (bth - .7)))  # not a drawn circle: a little oval, wavering
bn_r = bn + .13 * cached('rimw', lambda: fbm(*S(11), octaves=4)) + .07 * cached('rimw2', lambda: fbm(*S(27), octaves=3))  # the rim's line broken at a finer scale: slumps and spurs
SEA = np.percentile(base, 58)
gap = smooth(.25, .6, n01('rimgap', 3.2, 3))
rimland = np.exp(-((bn_r - 1.0) / .12) ** 2) * (.8 + .2 * gap)  # nearly whole: a few low saddles, no wide breaks
coast_n = cached('coastn', lambda: fbm(*S(30), octaves=4) * .03 + fbm(*S(90), octaves=3) * .012)  # a ragged shore
T = (base - SEA) - .5 * smooth(1.08, .8, bn_r) * (1 - rimland) + .2 * rimland * (.35 + .65 * gap) + coast_n  # a low rim, drowned in drift where it sags
T = fblur(T, .6 * K)
# no islets and no pools: a scrap of land shaded as a range read as a blob with a pit, a hole of ice inside an island as a blot
lab, nlab = ndi.label(T > 0)
sizes = ndi.sum(np.ones_like(T), lab, index=np.arange(1, nlab + 1))
small = np.zeros(nlab + 1, bool)
small[1:] = sizes < 9000
T = np.where(small[lab], np.minimum(T, -.01), T)
lab, nlab = ndi.label(T <= 0)
sizes = ndi.sum(np.ones_like(T), lab, index=np.arange(1, nlab + 1))
small = np.zeros(nlab + 1, bool)
small[1:] = sizes < 6000
T = np.where(small[lab], np.maximum(T, .01), T)
T = fblur(T, .5 * K)
# inside the basin, after the islet filter (they are small on purpose): a central rebound massif, and rubble and slumped
# terraces round the floor's edge, so the floor meets the rim through broken ground and never along a clean circle
cpk = n01('cpk', 14, 4)
T = np.maximum(T, .1 * np.exp(-(bn_r / .2) ** 2) * (.5 + 1.0 * cpk) - .03) - .02
terr = (np.exp(-((bn_r - .84) / .03) ** 2) + np.exp(-((bn_r - .91) / .025) ** 2) * .8) * smooth(.45, .7, n01('terrg', 9, 3))
T = np.where(bn_r < 1.0, np.maximum(T, -.1 + .2 * terr * (.6 + .6 * n01('rub', 40, 3))), T) + .02
land = smooth(-.004, .012, T)
lh = np.clip(T / (1 - SEA), 0, 1)
# snow drifted off the land onto the shore ice in ragged tongues here and there, not a band round every coast
shore = smooth(-.06, .0, T + .05 * cached('shn', lambda: fbm(*S(18), octaves=4))) * smooth(.45, .7, n01('shg', 7, 4)) * (1 - land)

# ---- the peaks: "Ice Crystal Peaks" (planet data), "took to the icy peaks, tunneling into the mountains" (p9). Sharp ridgelines
# from ridged noise; two ridge families of different grain and orientation mixed region by region, so no two ranges share a shape.


def ridged_sharp(k, octaves, seed, wamt, sharp=1.25):
    X, Y, Z = S(k)
    w2 = fbm(*S(k * .7 + 1), octaves=3)
    X, Y, Z = X + w2 * wamt, Y - w2 * wamt * .6, Z + warp * wamt * .5
    sig, wgt, amp, tot, fr_ = 0, 1.0, 1.0, 0, 1.0
    for o in range(octaves):
        r = (1 - np.abs(rnoise(X * fr_ + 2.3 * o, Y * fr_ + 5.1 * o, Z * fr_ + 8.9 * o, seed + o))) ** sharp
        r = r * wgt
        wgt = np.clip(r * 1.6, 0, 1)
        sig = sig + r * amp
        tot += amp
        amp *= .52
        fr_ *= 2.13
    return sig / tot


def ridged_aniso(k, octaves, seed, stretch, wamt=.25):
    """Ridges drawn out along one direction (a turned frame squeezed on one axis), so they run in chains like real ranges
    instead of curling into the loops plain noise draws; the squeeze direction differs per family."""
    m = np.random.default_rng(seed).normal(size=(3, 3))
    q, _ = np.linalg.qr(m)
    X = (q[0, 0] * CX + q[0, 1] * CY + q[0, 2] * CZ) * k
    Y = (q[1, 0] * CX + q[1, 1] * CY + q[1, 2] * CZ) * k
    Z = (q[2, 0] * CX + q[2, 1] * CY + q[2, 2] * CZ) * k * stretch
    w2 = fbm(*S(k * .5 + 1), octaves=3) * wamt
    X, Y, Z = X + w2, Y - w2 * .6, Z + w2 * .4
    sig, wgt, amp, tot, fr_ = 0, 1.0, 1.0, 0, 1.0
    for o in range(octaves):
        r = (1 - np.abs(rnoise(X * fr_ + 2.3 * o, Y * fr_ + 5.1 * o, Z * fr_ + 8.9 * o, seed + o))) ** 1.4
        r = r * wgt
        wgt = np.clip(r * 1.7, 0, 1)
        sig = sig + r * amp
        tot += amp
        amp *= .5
        fr_ *= 2.17
    return sig / tot


rA = cached('rA3', lambda: ridged_aniso(4.0, 7, 3, 1.9))
rB = cached('rB3', lambda: ridged_aniso(6.0, 6, 31, 1.6))
rmix = smooth(.35, .65, n01('rmix', 2.4, 3))
ridges = rA * (1 - rmix) + rB * rmix
rangevar = .45 + .55 * smooth(.25, .75, n01('rvar', 3.3, 3))  # some ranges high, some low hills
mount = smooth(.0, .4, lh + .1 * (n01('mvar', 9, 3) - .5)) * rangevar * smooth(.0, .2, lh)  # never a step at the shore itself  # ranges reach the shore in places, a plain lies between in others
mount = np.maximum(mount, rimland * smooth(-.01, .08, T) * .6 * (.4 + .6 * gap))  # the basin's rim is a range too
# snow fills the valleys: the ridge field is floored at a snow level (varying), so valley bottoms are smooth snow plains while the
# ridgelines above them stay sharp; it scales with the ranges, so it fades out toward every shore with no scarp
vfloor = .3 + .12 * n01('vfl', 6, 3)
rf = vfloor + np.logaddexp(0, (ridges - vfloor) * 40) / 40  # a soft max: no crease where the snow meets the rock
snowfill = smooth(.0, .04, vfloor - ridges)
# land is carried by albedo, not lumps: the ridge field's relief is cut to a third, and bold relief kept only on a few long
# ridgelines (one sharp directional family, gated to some regions)
maj = cached('major', lambda: ridged_aniso(2.2, 2, 77, 3.0)) ** 4
majg = smooth(.5, .68, n01('majg', 2.0, 3))
h_rock = ((rf - vfloor) * .33 + maj * majg * .3) * mount * .7  # measured from the snow level: the valleys are not a plateau that ends in a cliff at the shore
hills = cached('hills', lambda: ridged_mf(13.0, 4, 21, .4))
h = h_rock + hills * .01 * smooth(.0, .2, lh) + np.clip(T, 0, None) * .03  # nothing steps at the coast
hs = h
# ---- the frozen ocean: pack ice in floes of widely varied size, their margins warped irregular, leads of thin dark ice between
sea = 1 - land
floor_ = smooth(.95, .68, bn_r + .1 * (n01('flw2', 7, 4) - .5))  # the basin's floor, its edge ragged


def floes(n, seed, hf):
    """Voronoi floes with a two-scale warp (so their edges are irregular, never straight cuts): distance to a margin and index."""
    r = np.random.default_rng(seed)
    pts = r.normal(size=(n, 3))
    pts /= np.linalg.norm(pts, axis=1, keepdims=True)
    j1 = fbm(*S(6 + seed % 3), octaves=3) * .04
    j2 = fbm(*S(hf), octaves=3) * (1.1 / math.sqrt(n))  # the irregular edge, scaled to the floe size
    j3 = fbm(*S(hf * 1.7 + 3), octaves=2) * (.9 / math.sqrt(n))
    q = np.stack([CX + j1 + j2, CY - j1 + j3, CZ + j1 * .5 - j2 * .5], -1).reshape(-1, 3)
    dd, ii = cKDTree(pts).query(q, k=2)
    f1, f2 = dd[:, 0].reshape(H, W), dd[:, 1].reshape(H, W)
    return np.stack([(f2 - f1) / (f2 + f1) * math.sqrt(n), ii[:, 0].reshape(H, W).astype(np.float32)])


FB = cached('floesB2', lambda: floes(260, 4, 30))  # great floes
FS = cached('floesS2', lambda: floes(5000, 6, 110))  # broken pack
near = smooth(2.4, 1.1, bn) * (1 - floor_)  # where the impact broke the pack
brk = np.clip(smooth(.5, .62, n01('brk', 2.2, 3)) + near, 0, 1)
eB, eS = FB[0], FS[0]
rB_ = np.random.default_rng(5).uniform(0, 1, 260)[FB[1].astype(int)]
rS_ = np.random.default_rng(6).uniform(0, 1, 5000)[FS[1].astype(int)]
cell = rB_ * (1 - brk) + rS_ * brk
wv = .5 + 2.2 * n01('leadw', 3.0, 3) ** 2  # leads of very different widths
lead = np.maximum(np.exp(-(eB / (.16 * wv)) ** 2) * (1 - brk), np.exp(-(eS / (.11 * wv)) ** 2) * brk)
opn = np.maximum(np.exp(-(eB / (.07 * wv)) ** 2) * (1 - brk), np.exp(-(eS / (.05 * wv)) ** 2) * brk) * smooth(.58, .72, n01('open', 2.6, 3))  # some opened to dark water
lead = lead * (.55 + .45 * smooth(.3, .5, n01('leadgate', 4, 3))) * sea * (1 - shore) * smooth(1.3, 1.1, np.abs(LAT))  # leads in the basin's refrozen floes too
lead = fblur(lead, .45 * K)
opn = fblur(opn * sea * (1 - shore) * smooth(1.25, 1.05, np.abs(LAT)), .5 * K)
grain = cached('grain', lambda: fbm(*S(24), octaves=3))
# pressure ridges in concentric arcs across the basin floor, where the refrozen sea was squeezed against the rim
arcs = np.exp(-(((bn_r * 9 + .9 * n01('arcn', 5, 3)) % 1 - .5) / .06) ** 2) * floor_ * smooth(.35, .6, n01('arcg', 6, 3)) * smooth(.25, .45, bn_r) * sea
h_all = hs + grain * .004 + lead * -.006 + arcs * .007
s_land = relief(h_all, 30)  # firm: the ranges read by their blue shadowed faces, not by dark rock
gy, gx = np.gradient(h_all)
slope = np.sqrt(gx * gx + gy * gy) * K * 22

# ---- colors. The sun is pale and cold; lit snow a soft white, so the shading shows.
drift_n = cached('drift', lambda: fbm(CX * 5.6 + warp, CY * 5.6, CZ * 24.0 + warp, octaves=5) * .5 + .5)  # drifts laid by the wind
fields = n01('fields', 1.6, 4)  # broad regions: snowfields, and plains of old blue ice the wind keeps bare
snow_c = lerpc(hexc('#dfe5ec'), hexc('#f2f4f6'), smooth(.3, .8, drift_n))
icetex = n01('icetex', 34, 3)
seaice_c = lerpc(hexc('#6c9bc0'), hexc('#a6c9de'), smooth(.25, .75, n01('ice11', 11, 3) * .6 + icetex * .4))
# "An explosion of oxygen-producing algae deep beneath the ice of Krystos' frozen oceans, fed by the nutrients given off by
# geothermal vents" (p7): seen through the bare ice as a turquoise cast in some regions, a little greener than the ice round it
algae = smooth(.48, .66, n01('alg', 2.2, 4)) * (.6 + .4 * smooth(.4, .7, n01('alg2', 7, 3))) * (1 - .8 * smooth(1.05, .8, bn))
seaice_c = seaice_c + (np.array(hexc('#3aa69c'), float) - seaice_c) * (algae * .55)[..., None]
# each floe snow-covered or swept bare, region by region; the snow on it drifted in streaks
lab_f = np.where(brk > .5, FS[1] + 260, FB[1]).astype(np.int32)  # which floe each pixel is on, great or broken
f_mean = ndi.mean(fields, labels=lab_f, index=np.arange(5260))  # each floe takes the region's value at its own extent
f_rnd = np.random.default_rng(7).uniform(0, 1, 5260)
f_val = (np.nan_to_num(f_mean, nan=.5) * .8 + f_rnd * .35)[lab_f]
# the region decides the tone gradually (snowfields to plains of old blue ice); each floe shifts it a little, so the pack reads
# as a mosaic of floes seamed by leads rather than white blots on blue
cover = smooth(.3, .62, fields * .8 + (np.nan_to_num(f_mean, nan=.5)[lab_f] - .5) * .2 + (drift_n - .5) * .25)
fshade = (.93 + .12 * f_rnd[lab_f])
bare = (1 - cover) * (1 - shore)
col_sea = snow_c * (.97 + .05 * f_rnd[lab_f])[..., None]
col_sea = col_sea + (seaice_c * fshade[..., None] - col_sea) * (bare * .85)[..., None]
col_sea = col_sea + (np.array(hexc('#56708c'), float) - col_sea) * (lead * .7)[..., None]  # leads: thin ice, blue-grey
col_sea = col_sea + (np.array(hexc('#1d3349'), float) - col_sea) * (opn * .85)[..., None]  # open water, dark
# the basin floor: one smooth sheet of refrozen sea, pale steel-blue, with snow drifted thinly across it
# the basin floor: its own refrozen sea ice, a little smoother and bluer than the pack round it, not a disc of its own color
floor_c = lerpc(hexc('#9cb8d0'), hexc('#b6cbdc'), n01('flc', 3, 3))
col_sea = col_sea + (floor_c - col_sea) * (floor_ * .3)[..., None]
col_sea = col_sea + (np.array(hexc('#e8eef4'), float) - col_sea) * (arcs * .35)[..., None]  # the ridges' snow
# the land: snow-covered permafrost (the same snow as the shore ice, so the coast is a change of texture, not an outline), dark
# rock only on steep faces where no snow lies, the crests iced
tundra_c = lerpc(hexc('#d2d1d6'), hexc('#e9e8eb'), smooth(.25, .85, drift_n * .6 + n01('tun', 30, 2) * .4))  # warmer, greyer than the sea ice
scour = smooth(.58, .82, cached('scour', lambda: fbm(CX * 9 + 3, CY * 9, CZ * 26 + warp, octaves=4) * .5 + .5)) * smooth(.05, .3, lh)
tundra_c = tundra_c + (np.array(hexc('#a7abb7'), float) - tundra_c) * (scour * .45)[..., None]  # wind-scoured streaks, darker
rock = smooth(.9, 1.5, slope) * (1 - snowfill) * smooth(.02, .1, mount) * (.5 + .5 * smooth(.4, .7, n01('crag', 12, 3)))  # a few crags, not ink
rock_c = lerpc(hexc('#62677a'), hexc('#7d8292'), n01('rockc', 40, 2))
col_land = tundra_c + (rock_c - tundra_c) * (rock * .7)[..., None]
crest = smooth(.55, .8, ridges) * smooth(.15, .4, mount) * (1 - rock * .5)
col_land = col_land + (np.array(hexc('#dcecf4'), float) - col_land) * (crest * .2)[..., None]
fast = smooth(-.05, .0, T) * .5  # fast ice: the shore ice takes on the land's tone over a few pixels, no bevel
lmix = np.clip(land + shore * .85 + fast * (1 - land), 0, 1)
col = col_sea + (col_land - col_sea) * lmix[..., None]
col = col + (floor_c - col) * (smooth(1.0, .82, bn_r) * land * .15)[..., None]  # the floor's tone climbs the rim's foot: no drawn shore
# the impact's debris: rays of grey-violet dust thrown out across the ice and land from the rim, and a blanket close round it
ray = (smooth(.6, .95, np.cos(23 * bth + n01('ray1', 3, 3) * 7)) * .6 + smooth(.72, .97, np.cos(37 * bth + 1.3 + n01('ray2', 4, 3) * 6)) * .45)
ray = ray * smooth(.4, .7, n01('raygate', 5, 3) + .1) * smooth(1.0, 1.12, bn) * smooth(2.4, 1.1, bn) ** 1.5 * (.6 + .4 * n01('raybrk', 14, 3))  # broken, thinning outward
blanket_d = np.exp(-((bn - 1.08) / .28) ** 2) * smooth(.85, 1.0, bn)
dust = np.clip(fblur(ray, 2.2 * K) * .6 + blanket_d * smooth(.35, .7, n01('dust', 9, 4)) * .5, 0, .6)
col = col + (np.array(hexc('#7a7790'), float) - col) * dust[..., None]
col = shade_cold(col, np.clip(s_land, .3, 1.55))
# the polar caps: thicker, smoother snow ("a world with no tilt to its axis", p1: both caps alike)
cap = smooth(1.12, 1.4, np.abs(LAT))
col = col + (np.array(hexc('#e4eaf0'), float) * np.clip(s_land, .9, 1.05)[..., None] - col) * (cap * .6)[..., None]
col += (grain * 3)[..., None]
peaks = h_rock
if '--debug' in sys.argv:
    for n_, a__ in (('s_land', s_land), ('h_all', h_all), ('land', land), ('mount', mount), ('rock', rock), ('lead', lead), ('shore', shore), ('lmix', lmix)):
        np.save(os.path.join(CACHE, 'dbg_' + n_ + '.npy'), a__.astype(np.float32))
if want('surface'):
    save('surface.png', col, 'RGB')

# ---- gloss: where the surface is smooth ice it shines as it turns under the sun's mirror point (the build masks this map with a
# soft spot there): the bare blue ice, the basin's glassy floor, and facets of the ice crystal crests
facet = smooth(.55, .8, n01('facet', 70, 1))
facing = np.clip((gx * .55 + gy * .45) * K * 60, 0, 1)
glint = crest * facet * smooth(.2, .6, facing)
gl = np.clip(bare * .45 + floor_ * .25 + glint * .4, 0, 1) * smooth(1.35, 1.15, np.abs(LAT))
gl = fblur(gl, 1.2 * K)
if want('gloss'):
    g = np.zeros((H, W, 4))
    g[..., :3] = lerpc(hexc('#d8f0ff'), hexc('#ffffff'), np.clip(glint * 2, 0, 1))
    g[..., 3] = gl * 255
    save('gloss.png', g, 'RGBA')

# ---- the weather: "winter storms" (p7), "an eternal meteoric winter" (p6), "callous blizzards, piercing ice storms" (p12). Not
# Zolton's wound storm: thin veils and streamers of snow cloud drawn out east-west by the wind, translucent so the ground shows,
# and along a few curving fronts a thicker band of cloud. Relief-lit softly and casting a faint blue shadow, so white cloud
# still reads over white snow.
FRONTS = [(1.0, -.55, .3, 1.7), (3.5, .3, -.28, 1.9), (5.3, -.12, .25, 1.5), (4.4, .7, -.2, 1.3)]  # head lon, lat, curl, length
axes = [(math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la), 1.1 * (1 if c > 0 else -1), .14) for lo, la, c, L in FRONTS]
XW, YW, ZW = swirl(CX, CY, CZ, axes)  # a gentle comma at each front's head, not a pinwheel
cl = cached('cl', lambda: (lambda w1: fbm(XW * 2.4 + w1 * .8, YW * 2.4 - w1 * .8, ZW * 13.0 + w1, octaves=6))(fbm(XW * 2, YW * 2, ZW * 4, octaves=3)) * .5 + .5)
fine = cached('clfine', lambda: fbm(XW * 6 + 5, YW * 6, ZW * 40, octaves=4) * .5 + .5)


def front_band(lo, la, c, L, wid=.05):
    """A front: a band curving away west of its head (a parabola in latitude), widening and fading along its length."""
    dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)  # east of the head is positive
    t = np.clip(-dlo / L, 0, 1)  # 0 at the head, 1 at the tail
    cen = la + c * np.clip(-dlo, 0, None) ** 1.6
    w = wid * (.7 + 1.0 * t)
    return np.exp(-((LAT - cen) / w) ** 2) * smooth(.08, -.04, dlo) * smooth(1.0, .55, t)


fr = np.zeros_like(cl)
for lo, la, c, L in FRONTS:
    fr = np.maximum(fr, front_band(lo, la, c, L))
veil = smooth(.5, .8, cl) * (.45 + .55 * fine) * .55
streamer = smooth(.6, .85, fine) * .28 * smooth(.25, .55, cl)  # blowing snow, thin streaks
band = fr * smooth(.3, .55, cl) * (.6 + .4 * fine) * .75
ca = np.clip(np.maximum(np.maximum(veil, streamer), band), 0, .85) * smooth(1.42, 1.2, np.abs(LAT))
ch = fblur(cl * .5 + ca * .5, 1.5 * K)
cs = np.clip(relief(ch, 10), .86, 1.1)
cc = lerpc(hexc('#c8d0de'), hexc('#f6f7fa'), smooth(.4, .9, cl * .6 + ca * .6)) * cs[..., None]


def with_shadow(color, alpha, dx, dy, k, shc):
    """RGBA: the cloud over its own faint shadow, cast down and right (the light comes from the upper left)."""
    sh = np.roll(np.roll(fblur(alpha, 1.5 * K), int(dx * K), axis=1), int(dy * K), axis=0)
    sha = np.clip(sh - alpha, 0, 1) * k
    a = np.clip(alpha + sha * (1 - alpha), 0, 1)
    w_ = alpha / np.maximum(a, 1e-3)
    out = np.zeros((H, W, 4))
    out[..., :3] = color * w_[..., None] + np.array(hexc(shc), float) * (1 - w_)[..., None]
    out[..., 3] = a * 255
    return out


if want('clouds'):
    save('clouds.png', with_shadow(cc, ca, 4, 2.5, .35, '#3a5282'), 'RGBA')

# ---- the blizzards: "callous blizzards" (p12). The snow cloud of the fronts heaped into a storm with volume: a wall of billowing
# cloud along a leading edge on its east side, the tops lit toward the sun and blue in their own shadow, and behind it (west)
# the storm streaming out in trails drawn along the wind; it casts a shadow on the ice beside it. One map holds a storm at four
# sites; the build opens a window onto each in turn that runs east with the wind, so the storm builds, advances and thins.
BLIZ = [(lo - .35, la + c * .35 ** 1.6 * .5, .85, .32) for lo, la, c, L in FRONTS]  # centre lon, lat, half-length, half-width
bil = cached('billow', lambda: 1 - np.abs(fbm(XW * 9 + 2, YW * 9, ZW * 13, octaves=5)))  # rounded heaps, the cloud's own grain
bil2 = cached('billow2', lambda: 1 - np.abs(fbm(XW * 22 + 7, YW * 22, ZW * 30, octaves=3)))
bil0 = cached('billow0', lambda: 1 - np.abs(fbm(XW * 3.5 + 4, YW * 3.5, ZW * 6, octaves=3)))  # the storm's great masses
bilm = bil0 * .45 + bil * .35 + bil2 * .2  # billows at several sizes
bz = np.zeros_like(cl)
bheight = np.zeros_like(cl)
for lo, la, rx, ry in BLIZ:
    dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
    lat_env = np.exp(-np.abs((LAT - la - dlo * .12) / (ry * (.6 + .6 * cl) * (.75 + .35 * smooth(.6, -.9, dlo / rx)))) ** 2.2)
    yy_ = (LAT - la) / ry
    edge_x = rx * (.55 - .3 * yy_ ** 2) + rx * .4 * (cl - .5) + rx * .15 * (fine - .5)  # the leading edge: bowed east at its middle, lumpy with the heaps
    front = smooth(edge_x + .08, edge_x - .22, dlo)  # a soft wall on the east side, not an outline
    head = front * smooth(-rx * 1.0, -rx * .05, dlo)  # the deck of heaped cloud behind the edge
    trail = smooth(-rx * 1.5, -rx * .1, dlo) * smooth(rx * .35, -rx * .1, dlo)  # streaming out to the west
    streaks = trail * smooth(.48, .72, fine * .7 + cl * .3) * .8
    a_ = np.maximum(head, streaks) * lat_env
    core = smooth(.35, .85, a_)  # dense in the core
    a_ = np.clip(a_ * (core * .95 + (1 - core) * (.35 + .5 * smooth(.45, .8, fine * .6 + bilm * .4))), 0, 1)  # thinning to translucent streaming edges
    bz = np.maximum(bz, a_)
    bheight = np.maximum(bheight, head * (.6 + .4 * bil0) * lat_env)  # broad masses only: the fine grain stays in the tone
bz = np.clip(bz * 1.1, 0, .94) * smooth(1.4, 1.2, np.abs(LAT))
bh = fblur(bheight, .9 * K)
bs = np.clip(relief(fblur(bheight, 2 * K), 9), .84, 1.12)  # gentle: strong relief made it quilted foam  # strong: the heaps must read as round tops with shadowed sides
bc = shade_cold(lerpc(hexc('#7e8ca6'), hexc('#ccd4e0'), smooth(.3, .9, bil0 * .5 + fine * .5)), bs)  # storm grey-blue, well below the snow's brightness: a white storm over white ice could not be found
if want('blizzard'):
    save('blizzard.png', with_shadow(bc, bz, 9, 6, .8, '#2e4274'), 'RGBA')
with open(os.path.join(P.OUT, 'blizzards.txt'), 'w') as fh:
    for lo, la, rx, ry in BLIZ:
        fh.write('%.5f %.5f %.5f %.5f\n' % (lo % (2 * math.pi), la, rx, ry))

# ---- the night's faint lights: "several high-security prison complexes" (p8) and APEX's "warehouses in remote regions of the
# tundra" (p10), "a massive cold storage facility" (p11). From orbit, small clusters: the prisons a dim warm light, APEX's sites
# a cold blue-white, on the low tundra away from the peaks. Faint, and part of the ground.
if want('lights'):
    lr = np.random.default_rng(88)
    pts_w = np.zeros_like(cl)
    pts_c = np.zeros_like(cl)
    sites = tries = 0
    while sites < 16 and tries < 5000:
        tries += 1
        lo, la = lr.uniform(0, 2 * math.pi), math.asin(lr.uniform(-.85, .85))
        u, v_ = int(lo / (2 * math.pi) * W) % W, int((la / math.pi + .5) * H)
        if land[v_, u] < .95 or peaks[v_, u] > .12 or bn[v_, u] < 1.25:
            continue
        tgt = pts_c if sites % 3 else pts_w
        for k in range(lr.integers(4, 9)):
            lo2, la2 = lo + lr.normal(0, .012), la + lr.normal(0, .007)
            dlo = np.angle(np.exp(1j * (LON - lo2))) * math.cos(la2)
            np.maximum(tgt, np.exp(-(dlo ** 2 + (LAT - la2) ** 2) / .0018 ** 2) * lr.uniform(.5, 1), out=tgt)
        sites += 1
    pw = np.clip(pts_w * .7 + fblur(pts_w, 1.5 * K) * 1.2 + fblur(pts_w, 4 * K) * 1.6, 0, 1)  # a soft glow, not beads
    pc = np.clip(pts_c * .7 + fblur(pts_c, 1.5 * K) * 1.2 + fblur(pts_c, 4 * K) * 1.6, 0, 1)
    lt = np.zeros((H, W, 4))
    lt[..., :3] = lerpc(hexc('#a8d4ff'), hexc('#ffc888'), pw / np.maximum(pw + pc, 1e-3))
    lt[..., 3] = np.maximum(pw, pc) * .85 * 255
    save('lights.png', lt, 'RGBA')

if want('sun'):
    lens()
    # a cold, pale sun on a world whose sky the impact once "blotted out": a soft, curved terminator over most of the face
    sun(direction=(-.7, -.3, .65), soft=(.14, .7), night_color='#050a18', night_alpha=.94, eased=True)
    N = 512
    yy, xx = np.mgrid[0:N, 0:N]
    xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
    r2 = xn * xn + yn * yn
    sv = np.array([-.7, -.3, .65])
    sv /= np.linalg.norm(sv)
    lam = xn * sv[0] + yn * sv[1] + np.sqrt(np.clip(1 - r2, 0, 1)) * sv[2]
    dn = np.zeros((N, N, 4))
    dn[..., :3] = 255
    dn[..., 3] = np.clip((-.02 - lam) / .14, 0, 1) * 255  # deep night only: the lights never show in daylight
    save('deepnight.png', dn, 'RGBA')

if PREVIEW:
    for n_ in ('surface', 'clouds', 'blizzard', 'gloss'):
        if os.path.exists(os.path.join(P.OUT, n_ + '.png')) and want(n_):
            im = Image.open(os.path.join(P.OUT, n_ + '.png')).convert('RGBA')
            bg = Image.new('RGBA', im.size, (40, 60, 90, 255))
            Image.alpha_composite(bg, im).convert('RGB').resize((1024, 512), Image.LANCZOS).save(os.path.join(P.OUT, '_prev_%s.png' % n_))
if '--clean' in sys.argv:
    import shutil
    shutil.rmtree(CACHE, ignore_errors=True)
    for n_ in os.listdir(P.OUT):
        if n_.startswith('_prev_'):
            os.remove(os.path.join(P.OUT, n_))
print('ok')
