"""Veridium's maps for the living planet: a silvered metal world, its titanium and aluminum plated uplands and iron-rich lowland
soil lit as one height field, veins of heavy metal, silvery mineral-plated vegetation, and liquid metal rivers that follow the
land's own drainage; the faint long ridges and terraced plains of something that may have been built; the steam and smoke of its
factories; the furnaces' scattered night light; and the material of the forges firing (molten metal running hot down the rivers).
Then the lens and the sun (planetlib).

Run from the repo root: python art/planets/veridium/textures.py  (writes art/planets/veridium/out/)
"""
import heapq
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
use(HERE)


def fblur(a, r):
    """A float blur that wraps east to west (wblur rounds to 8 bits, and shading a rounded height field terraces it)."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def rridged(x, y, z, octaves=5, seed=0):
    """Ridged noise on the rotated lattice, so its creases never line up with the map's rows."""
    a, f_, s, n = 1.0, 1.0, 0.0, 0.0
    for o in range(octaves):
        r = 1 - np.abs(rnoise(x * f_ + 5.3 * o, y * f_ + 11.9 * o, z * f_ + 2.1 * o, seed + o))
        s += a * r * r
        n += a
        a *= .5
        f_ *= 2.07
    return s / n


# ---- the shape of the world: broad plateaus and basins ("a silvered world formed almost entirely of metal", p1), worn ranges on
# the high ground, and the faintest large-scale regularity of something built ("the planet may not be a planet at all, but rather
# an alien superstructure", p3): a few very long straight ridges along great circles, broken and worn, and plains that step down
# in low terraces in places. Never panels, grids or lines of light.
warp = fbm(*S(1.1), octaves=3)
X, Y, Z = S(1.9)
cont = pct(fbm(X + warp * .6, Y - warp * .5, Z + warp * .3, octaves=7), .5, 99.5)
X, Y, Z = S(5.0)
rng_ = rridged(X + warp * .4, Y - warp * .3, Z, octaves=5, seed=3)  # mountain ranges, sharp crests
up = smooth(.42, .8, cont)
X, Y, Z = S(16)
fine = fbm(X, Y, Z, octaves=4)
X, Y, Z = S(8)
hills = fbm(X + warp * .3, Y, Z - warp * .2, octaves=5)  # rolling ground everywhere, so water wanders between low hills
h = cont * .58 + rng_ * .26 * (.35 + .65 * up) + hills * .03 + fine * .008
# terraced plains, in a few broad regions
gate_t = smooth(.6, .72, pct(fbm(*S(1.4), octaves=3) + 0.0, 0, 100))
nst = 6.0
t_ = h * nst
terr = (np.floor(t_) + smooth(.3, .7, t_ - np.floor(t_))) / nst
gy_, gx_ = np.gradient(fblur(cont, 6 * K))
flat_ = smooth(.0025, .001, np.sqrt(gx_ ** 2 + gy_ ** 2) / K)  # terraces only on the plains, never on slopes
h = h + (terr - h) * gate_t * flat_ * .5
# the long straight ridges: great circles, each only in a few long, worn stretches
lr = np.random.default_rng(606)
lines = np.zeros_like(h)
for i in range(5):
    n = lr.normal(size=3)
    n /= np.linalg.norm(n)
    d = np.abs(CX * n[0] + CY * n[1] + CZ * n[2])  # sine of the distance to the great circle
    along = fbm(*S(2.2 + i * .3), octaves=3) * .5 + .5
    lines = np.maximum(lines, np.exp(-(d / .0055) ** 2) * smooth(.5, .66, along) * (.6 + .4 * lr.random()))
lines = fblur(lines, .8 * K)
h = h + lines * .035

# ---- the liquid metal rivers ("Liquid metal rivers carve chrome tracks through iron-rich soil", p1): the land's own drainage. The
# height field is filled from its lowest basins (priority flood), each point drains to its steepest neighbour, and the flow is
# accumulated, so the rivers branch, gather and end in pools in the basins exactly where the light says the land is low.
HD, WD = 512, 1024


def up2(a):
    return zoom(a, (H / a.shape[0], W / a.shape[1]), order=1, mode='grid-wrap')


DEEP = .03  # a hollow deeper than this keeps its own pool; shallower ones fill and spill


def flood(hh, seeds, wob):
    """Priority flood from the seed cells: every other cell is raised just enough to drain to one of them. Across a filled
    hollow the rise per step wavers with `wob`, so the way out wanders like a river instead of running ruler-straight."""
    h_, w_ = hh.shape
    hl = hh.ravel().tolist()
    wl = (2e-6 * (1 + 12 * wob)).ravel().tolist()
    filled = list(hl)
    done = bytearray(h_ * w_)
    heap = []
    for k in np.flatnonzero(seeds.ravel()).tolist():
        heap.append((hl[k], k))
        done[k] = 1
    heapq.heapify(heap)
    while heap:
        z, k = heapq.heappop(heap)
        i, j = divmod(k, w_)
        for di, dj in NB:
            ii = i + di
            if ii < 0 or ii >= h_:
                continue
            kk = ii * w_ + (j + dj) % w_
            if done[kk]:
                continue
            done[kk] = 1
            nz = hl[kk]
            if nz <= z + wl[kk]:
                nz = z + wl[kk]
            filled[kk] = nz
            heapq.heappush(heap, (nz, kk))
    return np.array(filled).reshape(h_, w_)


NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def drainage(hh):
    """Fill the shallow hollows, keep the deep basins as places where rivers end; then each cell's steepest neighbour and the
    flow gathered through it. Returns the flow, the filled surface, the basins (label per cell, 0 outside) and their sinks."""
    from scipy.ndimage import label, minimum_filter
    h_, w_ = hh.shape
    nb = NB
    wob = zoom(np.clip(fbm(*S(30), octaves=3) * .5 + .5, 0, 1), (h_ / H, w_ / W), order=1)
    f1 = flood(hh, hh <= np.percentile(hh, .3), wob)
    depth = f1 - hh
    lab, nl = label(depth > 1e-4)
    seeds = hh <= np.percentile(hh, .3)
    dmax = np.zeros(nl + 1)
    np.maximum.at(dmax, lab.ravel(), depth.ravel())
    big = dmax > DEEP
    big[0] = False
    lmin = (hh <= minimum_filter(hh, size=3, mode=('nearest', 'wrap')))
    seeds = seeds | (big[lab] & lmin & (depth >= dmax[lab] * .8))
    f2 = flood(hh, seeds, wob)
    fa = f2
    jr = np.random.default_rng(8)
    lat_ = ((np.arange(h_) + .5) / h_ - .5) * math.pi
    coslat = np.cos(lat_)[:, None] * np.ones((1, w_))
    best = np.zeros((h_, w_))
    rec = -np.ones((h_, w_), np.int64)
    idx = np.arange(h_ * w_).reshape(h_, w_)
    for di, dj in nb:
        sh = np.roll(fa, -dj, axis=1)
        si = np.roll(idx, -dj, axis=1)
        if di == -1:
            sh = np.vstack([np.full((1, w_), np.inf), sh[:-1]])
            si = np.vstack([np.full((1, w_), -1), si[:-1]])
        elif di == 1:
            sh = np.vstack([sh[1:], np.full((1, w_), np.inf)])
            si = np.vstack([si[1:], np.full((1, w_), -1)])
        dist = np.sqrt((dj * coslat) ** 2 + di * di)
        drop = (fa - sh) / dist * (1 + .7 * jr.random((h_, w_)))  # Rho8: a random lean among the downhill ways, so no ruler lines
        better = drop > best
        best = np.where(better, drop, best)
        rec = np.where(better, si, rec)
    acc = coslat.ravel().tolist()
    recl = rec.ravel().tolist()
    for k in np.argsort(-fa.ravel(), kind='stable').tolist():
        r = recl[k]
        if r >= 0:
            acc[r] += acc[k]
    basin = np.where(big[lab], lab, 0)
    return np.array(acc).reshape(h_, w_), fa, basin, dmax


hs = zoom(fblur(h, 6.0) + fbm(*S(18), octaves=3) * .016, (HD / H, WD / W), order=1)  # smoothed first (fewer, larger basins), with a wander in it
cache = os.path.join(P.OUT, 'drain.npz')
key = float(hs.sum()) + 5 + DEEP  # + the drainage version
if os.path.exists(cache) and abs(float(np.load(cache)['key']) - key) < 1e-6:
    z_ = np.load(cache)
    acc, fa, basin, dmax = z_['acc'], z_['fa'], z_['basin'], z_['dmax']
else:
    acc, fa, basin, dmax = drainage(hs)
    np.savez(cache, acc=acc, fa=fa, basin=basin, dmax=dmax, key=key)



la = np.log(acc + 1)
POLE = smooth(1.25, 1.05, np.abs(LAT))  # the map's polar rows crowd together: no threads there
r1 = up2((acc > 260).astype(float))  # tributaries
r2 = up2((acc > 1400).astype(float))  # trunks
r3 = up2((acc > 7000).astype(float))  # great rivers
riv = np.clip(fblur(r1, .85 * K) * 1.6 * .4 + fblur(r2, 1.0 * K) * 1.7 * .7 + fblur(r3, 1.4 * K) * 1.9, 0, 1) * POLE
# pools: where a basin's rivers end, liquid metal lies level in its lowest ground, filling it further the more the basin drains
nb_ = int(basin.max()) + 1
bot = np.full(nb_, np.inf)
np.minimum.at(bot, basin.ravel(), hs.ravel())
inflow = np.zeros(nb_)
np.maximum.at(inflow, basin.ravel(), acc.ravel())
lev = dmax[:nb_] * np.clip(np.sqrt(inflow / 80000), .0, .32) * (inflow > 2500)
lev[0] = 0
bf = np.round(up2(basin.astype(float) * 0) + zoom(basin, (H / HD, W / WD), order=0)).astype(int)  # basin labels at full size
hf = fblur(h, 1.5 * K) + fbm(*S(34), octaves=3) * .012  # the pool's shore follows the real ground, not the smoothed one
pf = np.where((bf > 0) & (lev[bf] > 0), (bot[bf] + lev[bf] - hf) / np.maximum(lev[bf], 1e-6), -1)
lake = smooth(.0, .3, np.clip(pf, -1, 1))
from scipy.ndimage import label as _label  # noqa: E402
_l, _n = _label(lake > .5)
_sz = np.bincount(_l.ravel())
lake = lake * (_sz[_l] > 260 * K * K)  # no specks: a pool is a basin's worth of metal or nothing
lake = fblur(lake, .5 * K) * POLE
metal = np.clip(np.maximum(riv, lake), 0, 1)
near = np.clip(fblur(metal, 9 * K) * 4, 0, 1)  # the land along the rivers
h2 = h - metal * .03 - fblur(metal, 3 * K) * .03  # the rivers sit in channels they carved

# ---- the ground, lit as one height field
hl = fblur(h2, .7 * K)
# light at two scales: the broad landforms (plateaus, scarps, basins) carry most of it, the small relief less
shade = np.clip(1 + (relief(fblur(h2, 2.5 * K), 22) - 1) + (relief(hl, 11) - 1) * .8, .45, 1.35)
# the fine grain of the crust under the same light: a granular micro relief everywhere (without it the ground read as fog)
micro = fbm(*S(110), octaves=3) * .6 + fbm(*S(260), octaves=2) * .4
gym, gxm = np.gradient(micro)
mg = gxm * .55 + gym * .45
shade = shade * np.clip(1 + mg / mg.std() * .055, .82, 1.18)
X, Y, Z = S(40)
grain = fbm(X, Y, Z, octaves=3)
X, Y, Z = S(7)
patch = fbm(X + warp, Y, Z, octaves=4) * .5 + .5
# lowland soil: "iron-rich soil, which is filled with valuable ores" (p1): dark warm gunmetal with rusty bronze ore in it
soil = lerpc(hexc('#2a2623'), hexc('#43392f'), smooth(.25, .75, patch))
ore = smooth(.62, .8, fbm(*S(24), octaves=3) * .5 + .5 + patch * .2)
soil = soil + (np.array(hexc('#5e4a36'), float) - soil) * (ore * .5)[..., None]
# the plated uplands: "The surface is largely coated in titanium and aluminum" (p1): silver, a little blue in the titanium
rel = fblur(h2, 2 * K) - fblur(h2, 28 * K)  # height above the land round about: valleys are negative
vall = np.clip(fblur(metal, 14 * K) * 3, 0, 1)  # the river valleys
soilm = smooth(.3, .85, vall * .55 - rel * 9 + (.5 - cont) * .9 + (patch - .5) * .5 + fine * .2)
soilm = fblur(soilm, 1.5 * K)
plate = 1 - soilm  # the plating covers most of the world; the iron-rich soil lies in the valleys the rivers carved
silver = lerpc(hexc('#3e4043'), hexc('#666a6e'), smooth(.2, .9, patch * .2 + up * .5 + rng_ * .4))
silver = silver + (np.array(hexc('#4a5262'), float) - silver) * (smooth(.4, .9, fbm(*S(3.1), octaves=3) * .5 + .5) * .35)[..., None]
col = soil + (silver - soil) * plate[..., None]
# the veins: "veins of heavy metals striking their way deep into the dull, metallic crust" (p1): dark lead and bronze threads,
# zero lines of a noise field, running out in places; part of the crust, not drawn over it
X, Y, Z = S(5.5)
vw = fbm(*S(13), octaves=2) * .2
vn = rnoise(X + vw, Y - vw, Z, 9)
gy, gx = np.gradient(vn)
vd = np.abs(vn) / (np.sqrt(gx * gx + gy * gy) + 1e-6)
vein = np.exp(-(vd / (.8 * K)) ** 2) * smooth(.55, .7, pct(fbm(*S(2.6), octaves=3), 0, 100)) * POLE
vein = fblur(vein, .5 * K)
col = col + (lerpc(hexc('#3a3634'), hexc('#6a4e34'), smooth(.3, .7, patch)) - col) * (vein * .55)[..., None]
# the factoryscape from orbit: "its factories coming to coat nearly the entirety of its surface" (p5): a fine granular mottle of
# slightly different tones over most of the land, like built-up ground seen from far off; never a grid
from scipy.spatial import cKDTree  # noqa: E402
cr = np.random.default_rng(5)
cp = cr.normal(size=(60000, 3))
cp /= np.linalg.norm(cp, axis=1, keepdims=True)
jit = fbm(*S(30), octaves=2) * .004
_, ci = cKDTree(cp).query(np.stack([CX + jit, CY - jit, CZ], -1).reshape(-1, 3))
cell = cr.random(60000)[ci].reshape(H, W)
district = smooth(.35, .65, fbm(*S(3.4), octaves=4) * .5 + .5 + near * .2)
col = col * (1 + ((cell - .5) * .07 * district)[..., None])
# "silvery, mineral-plated vegetation" (p1), "shining metallic trees and silvery underbrush" (p5): a dull iridescent canopy in
# the lowlands along the rivers, its plates shifting from brass to steel blue to lilac with the fine grain
X, Y, Z = S(55)
canopy = fbm(X, Y, Z, octaves=3) * .5 + .5
vegm = smooth(.45, .75, near * .35 + patch * .5 - plate * .5 + fbm(*S(9), octaves=4) * .45) * (1 - smooth(.6, .9, plate)) * POLE
irid = fbm(*S(14), octaves=3) * .5 + .5
vc = lerpc(hexc('#8a8270'), hexc('#76848e'), smooth(.25, .6, irid))
vc = vc + (np.array(hexc('#86799a'), float) - vc) * smooth(.55, .85, irid)[..., None]
vc = vc * (.7 + .3 * canopy)[..., None]
vegm = vegm * smooth(.3, .55, canopy + vegm * .3)
col = col + (vc - col) * (vegm * .6)[..., None]
col = col * (1 + grain * .03)[..., None]
col = col * shade[..., None]
# the rivers and pools: chrome, reflecting a pale sky; their banks shade them like everything else
chrome = lerpc(hexc('#7a8592'), hexc('#9ea8b3'), smooth(.2, .8, fbm(*S(20), octaves=2) * .5 + .5))
chrome = chrome * np.clip(1 + (shade - 1) * .5, .8, 1.15)[..., None]
# a pool is a dark mirror of the sky, lighter at its rim where it meets the bank at a glancing angle
deep_ = smooth(.35, .9, fblur(lake, 1.2 * K)) * lake
pool_c = lerpc(hexc('#2c3239'), hexc('#454d57'),  # dark: pale blue pools read as cut-out lozenges
                  smooth(.2, .8, fbm(*S(12), octaves=3) * .5 + .5))
chrome = chrome + (pool_c - chrome) * deep_[..., None]
col = col + (chrome - col) * np.maximum(metal * (1 - lake), fblur(metal * lake, .8 * K))[..., None]  # pool shores soft
save('surface.png', col, 'RGB')

# ---- the sheen: how much each part of the ground mirrors the sun (rivers most, then plating, then the canopy); the build shows it
# only where the sun's reflection falls on the disc, so a broad soft gloss slides over the metal as it turns
gyh, gxh = np.gradient(hl)
gyh, gxh = np.gradient(fblur(h2, 1.6 * K))
facing = np.clip((gxh * .55 + gyh * .45) * 22 * K + .55, 0, 1)  # the facets turned toward the sun; not the finest relief, which read as fur
polish = smooth(.2, .8, fbm(*S(2.6), octaves=3) * .5 + .5)  # some plating is brighter, some duller
glint = .6 + .4 * cell  # each small facet of the plating catches the sun its own way: a granular sheen, not a smooth wash
gloss = np.clip(metal * (1 - deep_ * .7) + plate * (.25 + .75 * facing) * (.75 + .25 * polish) * glint * (1 - metal) + vegm * .2 * (1 - metal), 0, 1)
sh_ = np.zeros((H, W, 4))
sh_[..., :3] = hexc('#fff6e8')
sh_[..., 3] = gloss * 255
save('sheen.png', sh_, 'RGBA')

# ---- the steam and smoke of the factories: "a planet of supermassive hissing pistons, roaring forges" (p5): thin pale veils
# streaming off the industrial lowlands, sheared east by the wind, on their own turn
CYC = [(.4, .7, .5, 1.1, .25), (-.6, -.5, -.3, -1.2, .22)]
XW, YW, ZW = swirl(CX, CY, CZ, CYC)
w1 = fbm(XW * 2.0, YW * 2.0, ZW * 2.0, octaves=3)
streak = fbm(XW * 2.6 + w1, YW * 2.6 - w1, ZW * 10.0 + w1, octaves=6) * .5 + .5
srcs = fblur(district * near, 18 * K)
va = smooth(.56, .8, streak + srcs * .25) * .3 * POLE
va = fblur(va, 1.2 * K)
vsh = np.clip(relief(fblur(streak, 1.5 * K), 14), .85, 1.15)
vp = np.zeros((H, W, 4))
vp[..., :3] = lerpc(hexc('#8a857c'), hexc('#b4aea4'), smooth(.5, .9, streak)) * vsh[..., None]
vp[..., 3] = va * 255
save('steam.png', vp, 'RGBA')

# ---- the night's own light: "glowing furnaces" (p5), but the world "now lies eerily silent ... the demand for Veridium's
# factories has troughed" (p10): a sparse scatter of faint warm points along the rivers in the built-up ground, and three
# brighter knots where "a few select factories have been commandeered by King Kozrak ... in the planet's shipyards" (p10)
dens = fblur(metal, 4 * K) * 3 + district * .4
dens = np.clip(dens, 0, 1) * POLE * smooth(1.1, .9, np.abs(LAT))
# the forge sites, one in each third of the world: where the rivers are densest, in the middle latitudes
rd = fblur(riv, 30 * K) * smooth(.75, .45, np.abs(LAT))
FORGES = []
rdl = rd.copy()
for s_ in range(3):  # greedy: the densest river country, then the densest well away from those already chosen
    k = int(np.argmax(rdl))
    lo0, la0 = float(LON.flat[k]), float(LAT.flat[k])
    FORGES.append((lo0, la0))
    rdl = np.where(np.abs(np.angle(np.exp(1j * (LON - lo0)))) < 1.6, -1, rdl)
imp = np.zeros_like(h)
pr = np.random.default_rng(17)
flat_d = (dens / dens.sum()).ravel()
for k in pr.choice(H * W, 700, p=flat_d):
    imp.flat[k] += pr.uniform(.25, 1.0) ** 2
for lo0, la0 in FORGES:  # the shipyards: a knot of brighter points
    for i in range(70):
        lo2, la2 = lo0 + pr.normal(0, .035) / math.cos(la0), la0 + pr.normal(0, .03)
        u, v = int(lo2 / (2 * math.pi) * W) % W, int((la2 / math.pi + .5) * H)
        imp[v, u] += pr.uniform(.4, 1.0)
lights = np.clip(fblur(imp, .7 * K) * 6, 0, 1) * .9 + np.clip(fblur(imp, 3.5 * K) * 14, 0, 1) * .35
lights = np.clip(lights, 0, 1)
li = np.zeros((H, W, 4))
li[..., :3] = lerpc(hexc('#ff9a48'), hexc('#ffd8a0'), smooth(.4, 1, lights))
li[..., 3] = lights * .85 * 255
save('lights.png', li, 'RGBA')

# ---- the forges firing: the history's "low rumble that vibrates across the surface, slowly building into a crescendo ... as its
# Xalian inhabitants work to revitalize its once booming industrial sector" (p10), and its "roaring forges, and glowing furnaces"
# (p5): the material is the rivers themselves near each forge, heated to an orange glow, with the heat's soft light on the land
# beside them. The build opens a ring-shaped window running outward from the forge, so a wave of heat runs down the channels.
fg = np.zeros_like(h)
for lo0, la0 in FORGES:
    d = np.arccos(np.clip(CX * math.cos(lo0) * math.cos(la0) + CY * math.sin(lo0) * math.cos(la0) + CZ * math.sin(la0), -1, 1))
    fg = np.maximum(fg, smooth(.34, .2, d))
hot = np.clip(riv * 1.2 + lake * .8, 0, 1) * fg
glow = np.clip(fblur(hot, 2.5 * K) * 2.2, 0, 1) * .55
fm = np.zeros((H, W, 4))
fm[..., :3] = lerpc(hexc('#d8501a'), hexc('#ffd890'), smooth(.3, 1, hot))
fm[..., 3] = np.clip(np.maximum(hot, glow), 0, 1) * 255
save('forge.png', fm, 'RGBA')
with open(os.path.join(P.OUT, 'forges.txt'), 'w') as fh:
    for lo0, la0 in FORGES:
        fh.write('%.5f %.5f\n' % (lo0, la0))

lens()
# a white sun, high on the left: most of the face lit, a curved terminator
sun(direction=(-.72, -.28, .64), soft=(.12, .62), night_color='#05060a', night_alpha=.95, eased=True)
# the sun's reflection on the disc: where the sheen shows. The half vector between the sun and the viewer, as a broad soft lobe
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
zn = np.sqrt(np.clip(1 - r2, 0, 1))
s_ = np.array([-.72, -.28, .64])
s_ /= np.linalg.norm(s_)
hv = s_ + np.array([0, 0, 1.0])
hv /= np.linalg.norm(hv)
ndh = np.clip(xn * hv[0] + yn * hv[1] + zn * hv[2], 0, 1)
lobe = (ndh ** 18 * 1.0 + ndh ** 6 * .1) * (r2 < 1)
lm = np.zeros((N, N, 4))
lm[..., :3] = 255
lm[..., 3] = np.clip(lobe, 0, 1) * 255
save('lobe.png', lm, 'RGBA')
lam = xn * s_[0] + yn * s_[1] + zn * s_[2]
dn = np.zeros((N, N, 4))
dn[..., :3] = 255
dn[..., 3] = np.clip((-.02 - lam) / .14, 0, 1) * 255  # deep night only, for the furnace lights
save('deepnight.png', dn, 'RGBA')
print('ok', 'plated %.0f%%' % (100 * plate.mean()), 'basins', int((dmax > DEEP).sum()), 'rivers %.1f%%' % (100 * (riv > .3).mean()), 'pools %.1f%%' % (100 * (lake > .5).mean()), 'forges', FORGES)
