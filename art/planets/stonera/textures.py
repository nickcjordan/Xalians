"""Stonera's maps for the living planet: a dark, cratered and canyon-cut stone giant as one lit height field (craters with rims,
bowls and ejecta, canyons with lit and shadowed walls, cleaved mountains), murky mineral lakes in a few crater floors, the
Chasm (a vast blasted basin, a strip-mine spiraling down into an ocean of liquid metal) and the rubble hanging over it, dust in
high grey dust-cloud decks and dust in the thin air, and the material of the meteor impacts; then the lens and the sun.

Run from the repo root: python art/planets/stonera/textures.py  (writes art/planets/stonera/out/)
"""
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

use(os.path.dirname(os.path.abspath(__file__)))
PXR = W / (2 * math.pi)  # map pixels per radian


def fblur(a, r):
    """A float blur that wraps east to west (wblur rounds to 8 bits, and shading a rounded height field terraces it)."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def rridged(x, y, z, octaves=5, o0=0):
    """Ridged noise on the rotated lattices, so its crests never line up with the map's rows."""
    a, f_, s, n = 1.0, 1.0, 0.0, 0.0
    for o in range(octaves):
        r = 1 - np.abs(rnoise(x * f_ + 5.3 * o, y * f_ + 11.9 * o, z * f_ + 2.1 * o, o0 + o))
        s += a * r * r
        n += a
        a *= .5
        f_ *= 2.1
    return s / n


def px_dist(n):
    """Distance in map pixels to the zero line of a noise field."""
    a, b = np.gradient(n)
    return np.abs(n) / (np.sqrt(a * a + b * b) + 1e-6)


def unit(lo, la):
    return np.array([math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la)])


def frame(v):
    e1 = np.cross(v, [0, 0, 1.0])
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(v, e1)


def patch(lo, la, ext):
    """Rows and columns (wrapped) of the map around a point, `ext` radians each way."""
    v0, v1 = int(((la - ext) / math.pi + .5) * H) - 1, int(((la + ext) / math.pi + .5) * H) + 2
    cw = min(math.pi * .98, ext / max(math.cos(la), .15))
    u0, u1 = int((lo - cw) / (2 * math.pi) * W) - 1, int((lo + cw) / (2 * math.pi) * W) + 2
    return np.ix_(np.arange(max(0, v0), min(H, v1)), np.arange(u0, u1) % W)


# ---- the Chasm: "a hole deep enough into Stonera's surface that it exposed the long-theorized subsurface ocean" (p9); "nearly
# a quarter of Stonera's surface has been blasted into space ... Where the earth was ripped away, a gaping hole now descends into
# a deep ocean of liquified metal" (p10); "A planetary strip-mine now dominates the Chasm, spiraling deep into the hollow earth"
CH_LO, CH_LA = 2.35, -.1
CH = unit(CH_LO, CH_LA)
RB = .86  # the wound's long half-axis (radians): nothing is cratered or canyoned within about this of its center
dC = np.arccos(np.clip(CX * CH[0] + CY * CH[1] + CZ * CH[2], -1, 1))
ce1, ce2 = frame(CH)
thC = np.arctan2(CX * ce2[0] + CY * ce2[1] + CZ * ce2[2], CX * ce1[0] + CY * ce1[1] + CZ * ce1[2])
# the wound's own coordinates: an elongated, warped ellipse, its outline torn by noise along the angle into lobes and spurs
_rot = .5
_px, _py = dC * np.cos(thC - _rot), dC * np.sin(thC - _rot)
_px = _px + fbm(*S(2.4), octaves=3) * .09
_py = _py + fbm(*S(2.6), octaves=3) * .09
xa, yb = _px / .86, _py / .48
phiW = np.arctan2(yb, xa)
wd = np.sqrt(xa * xa + yb * yb)
wd = wd / (1 + .22 * fbm(np.cos(phiW) * 1.8 + 4, np.sin(phiW) * 1.8, .3 + 0 * wd, octaves=3) + .07 * fbm(*S(12), octaves=3))



def wd_at(v):
    lo, la = math.atan2(v[1], v[0]) % (2 * math.pi), math.asin(max(-1, min(1, v[2])))
    return float(wd[min(H - 1, int((la / math.pi + .5) * H)), int(lo / (2 * math.pi) * W) % W])


# ---- the land: "rocky craters, and rugged, inhospitable mountains that have been cleaved into various spires and canyons" (p2)
warp = fbm(*S(1.4), octaves=3)
X, Y, Z = S(2.0)
cont = pct(fbm(X + warp * .6, Y - warp * .5, Z + warp * .2, octaves=6), .5, 99.5)  # old highlands and low dusty plains
X, Y, Z = S(5.5)
ridge = rridged(X + warp * .5, Y - warp * .3, Z, octaves=5, o0=3)
mountains = ridge ** 2.2 * smooth(.45, .8, cont)
X, Y, Z = S(16)
spires = rridged(X + warp * .3, Y, Z, octaves=3, o0=8) ** 5 * smooth(.6, .9, cont)  # crests split into spires
h = cont * .32 + mountains * .30 + spires * .10 + fbm(*S(30), octaves=4) * .025

# canyons: "deep fissures" (p2) and the planet's "Deep Canyons" (its terrain). A few great gorge systems, each a long wandering
# trough with side branches, carved with a flat floor and steep walls; and fine fissures in broken fragments across the land
POLEF = smooth(1.22, 1.0, np.abs(LAT))  # distance-measured lines smear into bands where the map's rows crowd near the poles
cg = np.random.default_rng(404)
SEGS = []  # (a, b, half-width in radians)


def walk(p0, head, n, step, w0, turn):
    pts = [p0]
    p_, hd = p0, head
    for i in range(n):
        e1, e2 = frame(p_)
        hd += cg.normal(0, turn)
        q = p_ + step * (math.cos(hd) * e1 + math.sin(hd) * e2)
        q /= np.linalg.norm(q)
        SEGS.append((p_, q, w0 * (.7 + .5 * math.sin(i * .9 + cg.uniform(0, 6)) ** 2)))
        pts.append(q)
        p_ = q
    return pts


for c in range(5):
    while True:
        v = cg.normal(size=3)
        v /= np.linalg.norm(v)
        if abs(v[2]) < .6 and wd_at(v) > 1.6:
            break
    # the first two are the great systems, running a long way across the globe: the mark the world keeps at every turn
    if c < 2:
        pts = walk(v, cg.uniform(0, 2 * math.pi), 24, .09, .075, .12)
    else:
        pts = walk(v, cg.uniform(0, 2 * math.pi), int(cg.integers(9, 14)), .085, .038, .28)
    for j in range(2, len(pts) - 1, 2):  # side canyons
        if cg.random() < .75:
            e1, e2 = frame(pts[j])
            walk(pts[j], cg.uniform(0, 2 * math.pi), int(cg.integers(2, 5)), .06, .02, .45)
P3 = np.stack([CX, CY, CZ], -1)
dist = np.full(CX.shape, 9.0, np.float32)
wmap = np.full(CX.shape, .01, np.float32)
for a_, b_, w_ in SEGS:
    ab = (b_ - a_).astype(np.float32)
    t = np.clip(((P3 - a_.astype(np.float32)) @ ab) / float(ab @ ab), 0, 1)
    dd = np.linalg.norm(P3 - (a_.astype(np.float32) + t[..., None] * ab), axis=-1)
    m = dd / w_ < dist / wmap
    dist = np.where(m, dd, dist)
    wmap = np.where(m, w_, wmap)
del P3
wall = fbm(*S(22), octaves=4)
dn = dist / wmap + wall * .3 + fbm(*S(60), octaves=2) * .08  # ragged walls, with alcoves
canyon = smooth(1.15, .7, dn) * smooth(1.02, 1.25, wd)
cwide = smooth(.03, .075, wmap)
X, Y, Z = S(7.5)
cw_ = fbm(*S(7), octaves=3) * .28
dmin = px_dist(rnoise(X + cw_ * .7, Y, Z - cw_, 22))
gmin = smooth(.6, .72, fbm(*S(5.5), octaves=3) * .5 + .5) * POLEF * smooth(.98, 1.15, wd)  # broken into fragments
fissure = smooth(1.2, .4, dmin / (.9 * K)) * gmin
h = h - canyon * (.1 + .16 * cwide) - fissure * .018
canyon_floor = canyon

# ---- craters: "torrential impacts have left the planet covered in deep fissures, rocky craters" (p2). Every scale, from basins
# to pocks, each a bowl with a raised rim and an ejecta blanket in the height field; big ones wipe out what was there; the young
# ones keep bright rays. None inside the Chasm: the rubble over it "shield[s] the Chasm from the meteor bombardment" (p10)
cr = np.random.default_rng(1607)
RIMN = fbm(*S(13), octaves=3)
fresh = np.zeros_like(h)  # bright young ejecta and rays (albedo, not height)
lakes = np.zeros_like(h)
CRATERS = []
for n_, lo_r, hi_r in [(7, .13, .26), (45, .05, .11), (260, .022, .05), (1100, .009, .022)]:
    for i in range(n_):
        v = cr.normal(size=3)
        v /= np.linalg.norm(v)
        r = math.exp(cr.uniform(math.log(lo_r), math.log(hi_r)))
        if abs(v[2]) > .93 or wd_at(v) < 1.0 + r * 2.5:
            continue
        CRATERS.append((v, r, cr.random()))
CRATERS.sort(key=lambda c: -c[1])  # the big old basins first; small fresh pocks on top
for k, (v, r, age) in enumerate(CRATERS):
    lo, la = math.atan2(v[1], v[0]) % (2 * math.pi), math.asin(v[2])
    ix = patch(lo, la, r * 3.2)
    px, py, pz = CX[ix], CY[ix], CZ[ix]
    ang = np.arccos(np.clip(px * v[0] + py * v[1] + pz * v[2], -1, 1))
    e1, e2 = frame(v)
    th = np.arctan2(px * e2[0] + py * e2[1] + pz * e2[2], px * e1[0] + py * e1[1] + pz * e1[2])
    d = ang / r * (1 + .12 * RIMN[ix])
    young = age < .22
    worn = .45 + .55 * (1 - age) if not young else 1.0  # old craters are softened and partly filled
    depth = .9 * r ** .9 * worn
    bowl = np.where(d < 1, depth * (d * d - 1), 0)
    if r > .09:
        bowl = np.maximum(bowl, -depth * .75)  # a big crater's flat floor
    rim = depth * .45 * np.exp(-((d - 1) / (.16 + .1 * (1 - worn))) ** 2)
    ej = depth * .22 * np.exp(-np.clip(d - 1, 0, None) / .55) * (d > 1) * worn
    er = smooth(1.25, .8, d) * .75  # what the impact erased
    loc = h[ix]
    h[ix] = loc * (1 - er) + loc.mean() * er + bowl + rim + ej
    if young:
        rays = smooth(.55, .85, fbm(np.cos(th) * 3.2 + k, np.sin(th) * 3.2, d * .35, octaves=3) * .5 + .5)
        bright = np.maximum(smooth(1.4, .9, d) * .3, rays * np.exp(-np.clip(d - 1, 0, None) / 1.6) * smooth(.8, 1.1, d) * .45)
        fresh[ix] = np.maximum(fresh[ix], bright * (1 if r < .06 else .6))
    if .035 < r < .1 and age > .5 and cr.random() < .32:
        # "small bodies of water, mostly in the form of toxic, murky lakes dyed brown or grey by heavy mineral sediment" (p6)
        lakes[ix] = np.maximum(lakes[ix], smooth(.62, .5, d))

# ---- carving the Chasm into the same height field: "blown a hole deep enough into Stonera's surface that it exposed the
# long-theorized subsurface ocean" (p9). A torn wound: walls broken into slumped terraces at uneven heights (step lines that are
# contours of noise, so they wander, break and merge), rubble fans spilling in from the walls, a rubble floor whose low ground
# the liquid metal fills to a level (an irregular shore round rubble islands), a broken raised lip, and outside it an ejecta
# blanket thrown out in streaks with fractures radiating across the crust
tW = np.clip(1 - wd, 0, 1)  # 0 at the lip, rising inward
basin = smooth(1.0, .93, wd)
X, Y, Z = S(5)
qn = fbm(X, Y, Z, octaves=3)
q = tW * 5.0 + qn * 2.0
qf = q - np.floor(q)
stepped = np.floor(q) + smooth(.4, 1.0, qf)  # flat benches, steep risers, along wandering broken lines
wall_h = .3 - .52 * np.clip(stepped / 3.0, 0, 1) ** .9
X, Y, Z = S(9)
rubble = rridged(X + qn * .3, Y, Z, octaves=4, o0=12)  # broken blocks and slumps
X, Y, Z = S(22)
blocks = rridged(X, Y, Z, octaves=3, o0=5)
fan = smooth(.55, .85, fbm(np.cos(phiW) * 3.2 + 1, np.sin(phiW) * 3.2, tW * 1.5, octaves=3) * .5 + .5) * smooth(.05, .2, tW) * smooth(.85, .35, tW)
wall_h = wall_h + fan * .16 * smooth(.9, .3, tW) + rubble * .09 * smooth(.0, .3, tW) + blocks * .05
floor_h = -.3 + rubble * .2 + fbm(*S(6), octaves=4) * .18 + fbm(*S(20), octaves=3) * .04
fw = smooth(.3, .62, tW + qn * .15)
h_w = np.minimum(wall_h, wall_h * (1 - fw) + floor_h * fw)
METAL_L = np.percentile(h_w[tW > .45], 45)
h_lev = fblur(h_w, 3 * K)  # the level found on the smoothed floor: one coherent body with a few islands, not a speckle of pools
metal = smooth(METAL_L + .022, METAL_L - .018, h_lev) * basin  # a wider shore: the narrow one drew a pale rim round the pool  # liquid metal fills the wound's low ground to a level
h_w = np.maximum(h_w, METAL_L)
rimh = .08 * np.exp(-((wd - 1.0) / .07) ** 2) * (.4 + .8 * smooth(-.2, .5, fbm(*S(5.5), octaves=3)))  # broken raised lip
outside = smooth(.98, 1.05, wd)
ray = smooth(.45, .85, fbm(np.cos(phiW) * 7, np.sin(phiW) * 7, wd * .5, octaves=4) * .5 + .5)
ejecta = np.exp(-np.clip(wd - 1, 0, None) / .55) * (.3 + .7 * ray) * outside
h = h + ejecta * (.03 + .05 * blocks)
# fractures radiating across the crust: zero lines of a noise that varies fast around the wound and slowly away from it
fr_n = fbm(np.cos(phiW) * 6 + 2, np.sin(phiW) * 6, wd * 1.1, octaves=3)
fdist = px_dist(fr_n)
frac = smooth(1.3, .4, fdist / (1.3 * K)) * smooth(1.0, 1.15, wd) * smooth(2.6, 1.4, wd) * smooth(.4, .6, fbm(*S(4), octaves=2) * .5 + .5) * POLEF
h = h - frac * .05
h = h * (1 - basin) + fblur(h_w, .6 * K) * basin + rimh
fresh *= 1 - basin
lakes *= 1 - basin

# ---- light on the height field, from the upper left, in float
hb = fblur(h, .7 * K)
gy, gx = np.gradient(hb)
sl = gx * .55 + gy * .45
sl_n = sl / np.percentile(np.abs(sl), 97)
shade = np.clip(1 + sl_n * .42, .32, 1.55)
cav = hb - fblur(hb, 10 * K)  # bowls and canyon floors darker, crests a little lighter
cav = np.clip(cav / np.percentile(np.abs(cav), 98), -1, 1)
lake = smooth(.3, .7, fblur(lakes, .8 * K))
# cast shadows: walls and rims throw shade down-sun into bowls, canyons and the pit, marched toward the light in the map
TAN = .005 / K  # the sun's height, in height units per map pixel
hs_ = hb - fblur(hb, 45 * K)  # only relief casts shade, not the broad swell of the land
sh_ = np.zeros_like(hb)
for k_ in range(1, int(40 * K)):
    dx_, dy_ = int(round(k_ * .77)), int(round(k_ * .63))
    sh_ = np.maximum(sh_, np.roll(np.roll(hs_, dx_, axis=1), dy_, axis=0) - hs_ - k_ * TAN)
shadow = fblur(smooth(0, .02, sh_), 1.0 * K)

# ---- color: "A dark, desolate and rocky planet" (p1); dark basalt lowlands and paler ash-grey uplands in broad regions (the
# pattern that carries at map size), "carpeted in valuable minerals and rare earth metals" (p3) as faint rust and ochre patches;
# young ejecta pale
tone = fbm(*S(11), octaves=4) * .5 + .5
region = smooth(.32, .68, cont * .85 + tone * .25 - .05)
col = lerpc(hexc('#36322e'), hexc('#8a847b'), np.clip(region * .85 + mountains * .35, 0, 1))
mineral = smooth(.62, .82, fbm(*S(4.5), octaves=5) * .5 + .5) * (1 - basin)
col = col + (lerpc(hexc('#6a4c38'), hexc('#7a6440'), tone) - col) * (mineral * .4)[..., None]
dust = smooth(.4, .1, np.abs(sl_n)) * smooth(.45, .2, cont) * smooth(.3, .7, fbm(*S(8), octaves=3) * .5 + .5)  # dust settled on the flats
col = col + (np.array(hexc('#6e665c'), float) - col) * (dust * .3)[..., None]
col = col + (lerpc(hexc('#a39d94'), hexc('#bdb6aa'), tone) - col) * (fresh * .55)[..., None]
col = col * (1 - (canyon_floor * (.1 + .25 * cwide))[..., None])
# the ejecta: pale fresh rock thrown out in streaks, darker rust-stained spoil close to the lip ("A planetary strip-mine now
# dominates the Chasm", p10)
col = col + (np.array(hexc('#9a9288'), float) - col) * (ejecta * ray * .45 * smooth(1.2, 1.6, wd + .3 * (1 - ray)))[..., None]
X, Y, Z = S(14)
tail = smooth(.5, .85, fbm(X, Y, Z, octaves=3) * .5 + .5)
spoil = np.exp(-np.clip(wd - 1, 0, None) / .2) * outside * tail
col = col + (np.array(hexc('#6a4a36'), float) - col) * (spoil * .45)[..., None]
# the wound: walls cut through strata (bands by height, broken by the noise), the floor dark rubble, rust on the benches
steep = smooth(.3, 1.2, np.abs(sl_n))
strata = smooth(.3, .7, np.sin(h_w * 40 + qn * 6) * .5 + .5) * steep  # layering shows only where a wall is steep
w_col = lerpc(hexc('#3a3530'), hexc('#6a6157'), np.clip(strata * .25 + rubble * .45 + blocks * .3 + tone * .15 - .05, 0, 1))
w_col = w_col + (np.array(hexc('#704c34'), float) - w_col) * (tail * smooth(.05, .3, tW) * smooth(.7, .4, tW) * .35)[..., None]
w_col = w_col * (.6 + .4 * smooth(.75, .1, tW))[..., None]  # deeper is darker: little light reaches the floor
col = col * (1 - basin[..., None]) + w_col * basin[..., None]
col = col * (shade * (1 + cav * .1) * (1 - shadow * .32))[..., None]
# lakes: flat murky water in crater floors, brown or grey, with a faint sky sheen; drawn after the light (water is level)
lk_hue = smooth(.3, .7, fbm(*S(3), octaves=2) * .5 + .5)
lake_c = lerpc(hexc('#5e4c3a'), hexc('#5a5852'), lk_hue) * (1 + .1 * fbm(*S(60), octaves=2))[..., None]  # murky brown or grey
# taken from the ground round it, darker and tinted: near black the lakes read as holes, and a fixed tone read as a pale coin
# wherever the ground round them lies in shadow
around = np.stack([fblur(col[..., c].astype(np.float32), 4 * K) for c in range(3)], -1)
lake_c = around * .72 * (lake_c / np.maximum(lake_c.mean(-1, keepdims=True), 1)) ** .5 / np.maximum((lake_c / np.maximum(lake_c.mean(-1, keepdims=True), 1)) ** .5, 1e-3).mean(-1, keepdims=True)
col = col + (lake_c - col) * (lake * .8)[..., None]
# the metal ocean: a near-black steel mirror sitting low in the wound; its shore darkened along the foot of the walls; the sky's
# reflection, the sun's highlight and the ripple sheens are drawn by the build from metalglint.png
X, Y, Z = S(30)
rip = fbm(X, Y * .5, Z * 1.6, octaves=4) * .5 + .5
swell = fbm(*S(10), octaves=3) * .5 + .5
metal_c = lerpc(hexc('#141619'), hexc('#2a2d31'), smooth(.3, .8, rip * .6 + swell * .4))  # dark steel, its own slow swell
foot = np.clip(fblur(metal, 3 * K) - metal, 0, 1)  # the rock just above the shore, under the walls
col = col * (1 - (smooth(.02, .35, foot) * .35)[..., None])
col = col * (1 - metal[..., None]) + metal_c * metal[..., None]
col = col * 1.15 + (fbm(*S(90), octaves=1) * 3)[..., None]
save('surface.png', col, 'RGB')

# the liquid metal's mirror: white where the metal is, stronger along a few long slow ripple sheens drawn out across the wound
# from the planet's noise (the build tints it with the sky and opens it only toward the limb and at the sun's reflection)
_sx, _sy = _px * np.cos(.3) + _py * np.sin(.3), -_px * np.sin(.3) + _py * np.cos(.3)
sheen = smooth(.55, .85, fbm(_sx * 3 + 1, _sy * 22, swell * .6, octaves=3) * .5 + .5)
gl = np.zeros((H, W, 4))
gl[..., :3] = hexc('#a8a7a4')  # the grey sky, as a dark mirror shows it
gl[..., 3] = smooth(.4, .95, fblur(metal, 1.6 * K)) * np.clip(.2 + .8 * sheen, 0, 1) * 255
save('metalglint.png', gl, 'RGBA')

# ---- the rubble over the Chasm: "nearly a quarter of Stonera's surface has been blasted into space, frozen in orbit like a great
# gusher of earth that hovers around the planet, shielding the Chasm" (p10). A thin veil of fine debris over the basin, thickest
# along one side where the gusher leans, in grains of the ground's own color, with its faint shadow on the ground
gush = np.exp(-((wd - .6) / .5) ** 2) * (.55 + .45 * np.cos(phiW - 2.2)) * smooth(1.35, .95, wd)
X, Y, Z = S(48)
grain = smooth(.52, .78, fbm(X, Y, Z, octaves=3) * .5 + .5)
X, Y, Z = S(10)
clump = smooth(.35, .75, fbm(X + warp, Y, Z, octaves=4) * .5 + .5)
deb_a = np.clip(gush * (.06 * clump + .22 * grain * clump), 0, .2)
deb_h = fblur(deb_a, 1.0 * K)
dsh = np.clip(relief(deb_h, 30), .7, 1.35)
db = np.zeros((H, W, 4))
db[..., :3] = lerpc(hexc('#3e3832'), hexc('#6a6258'), grain) * dsh[..., None]
db[..., 3] = deb_a * 255
save('debris.png', db, 'RGBA')
dshd = np.zeros((H, W, 4))
dshd[..., 3] = np.roll(np.roll(fblur(deb_a, 2.5 * K), int(5 * K), axis=1), int(4 * K), axis=0) * .45 * 255  # its shadow, down-sun
save('debrisshadow.png', dshd, 'RGBA')

# ---- dust in the thin air: "The debris from such collisions have launched enormous swathes of dirt into the air, dying the sky a
# dusty grey" (p2): long pale swathes sheared by the wind, thin enough to see the ground through
CYC = [(.4, .7, -.6, 1.1, .25), (-.6, -.3, .7, -1.2, .22), (.1, -.9, -.3, .9, .2)]
X, Y, Z = swirl(CX, CY, CZ, CYC)
w1 = fbm(X * 2.0, Y * 2.0, Z * 2.0, octaves=4)
streak = fbm(X * 2.2 + w1 * 1.1, Y * 2.2 - w1, Z * 8.0 + w1 * 1.3, octaves=6) * .5 + .5
swath = smooth(.5, .78, streak) * smooth(-.2, .5, fbm(*S(1.2), octaves=2))
sd = fblur(streak, 1.2 * K)
dshade = np.clip(relief(sd, 12), .85, 1.15)
du = np.zeros((H, W, 4))
du[..., :3] = lerpc(hexc('#8e867a'), hexc('#b2aa9c'), streak) * dshade[..., None]
du[..., 3] = np.clip(swath * .42, 0, .4) * POLEF * 255
save('dust.png', du, 'RGBA')
# grey skies: "dying the sky a dusty grey" (p2) and the planet's "Gray Skies": high decks of grey dust-cloud in their own flow,
# thin and soft, veiling the craters under them in places; lit softly from above
CYC2 = [(-.3, .8, .5, -.5, .3), (.7, .2, -.6, .6, .26), (-.5, -.6, -.6, .45, .24)]
X, Y, Z = swirl(CX, CY, CZ, CYC2)
v1 = fbm(X * 1.6, Y * 1.6, Z * 1.6, octaves=3)
deck = fbm(X * 2.4 + v1 * .9, Y * 2.4 - v1 * .8, Z * 6.0 + v1, octaves=6) * .5 + .5
cl_a = smooth(.5, .74, deck) * (.55 + .45 * smooth(-.3, .4, fbm(*S(1.5), octaves=2)))
cd_ = fblur(deck, 1.5 * K)
csh = np.clip(relief(cd_, 10), .88, 1.12)
cl = np.zeros((H, W, 4))
cl[..., :3] = lerpc(hexc('#a8a298'), hexc('#d6d0c6'), smooth(.5, .85, deck)) * csh[..., None]
cl[..., 3] = np.clip(cl_a * .5, 0, .5) * POLEF * 255
save('clouds.png', cl, 'RGBA')


# ---- the impacts: "As Stonera completes its orbit each year, the world crosses through the Jorian Belt, subjecting itself to a
# planetwide bombardment of asteroids and meteors" (p2). At twelve sites away from the Chasm, the material of a strike: its heat
# lighting the ground (the flash: the surrounding rock lit by it, slopes facing the strike brightest, so the light takes the
# shape of the terrain), the heat left behind (a dull glow and molten splash in blotches), and the dust it throws up (pale
# ground-colored dust in radial streaks and billows). The build opens a window onto a few of them in turn.
ir = np.random.default_rng(88)
SITES = []
while len(SITES) < 12:  # spread in longitude, kept apart, none in or at the edge of the Chasm
    lo, la = ir.uniform(0, 2 * math.pi), ir.uniform(-.62, .62)
    v = unit(lo, la)
    if wd_at(v) > 1.5 and all(abs(math.remainder(lo - a, 2 * math.pi)) > .3 for a, _ in SITES):
        SITES.append((lo, la))
fire = np.zeros_like(h)
flash = np.zeros_like(h)
GN = np.percentile(np.sqrt(gx * gx + gy * gy), 95)
idust = np.zeros_like(h)
X, Y, Z = S(20)
bil = fbm(X, Y, Z, octaves=4) * .5 + .5
for j, (lo, la) in enumerate(SITES):
    v = unit(lo, la)
    ix = patch(lo, la, .45)
    px, py, pz = CX[ix], CY[ix], CZ[ix]
    d = np.arccos(np.clip(px * v[0] + py * v[1] + pz * v[2], -1, 1))
    e1, e2 = frame(v)
    th = np.arctan2(px * e2[0] + py * e2[1] + pz * e2[2], px * e1[0] + py * e1[1] + pz * e1[2])
    rays = smooth(.5, .85, fbm(np.cos(th) * 3.5 + j * 7, np.sin(th) * 3.5, d * 14, octaves=3) * .5 + .5)
    splash = smooth(.62, .88, bil[ix] * .8 + (1 - d / .1) * .3)  # a few molten blotches thrown out, not a disc
    fi = np.exp(-(d / .006) ** 2) * .5 + np.exp(-(d / .09) ** 2) * splash * .45
    fire[ix] = np.maximum(fire[ix], fi)
    r0, c0 = (la / math.pi + .5) * H, lo / (2 * math.pi) * W
    rr, cc = np.meshgrid(ix[0].ravel(), ix[1].ravel(), indexing='ij')
    dxp = ((cc - c0 + W / 2) % W - W / 2) * math.cos(la)
    dyp = rr - r0
    nrm = np.sqrt(dxp * dxp + dyp * dyp) + 1e-6
    facing = np.clip((gx[ix] * dxp + gy[ix] * dyp) / nrm / GN, 0, 1)  # slopes rising away from the strike face it
    fl = np.exp(-(d / .15) ** 1.4) * facing ** .8 * (.55 + .45 * bil[ix]) * 1.8 + np.exp(-(d / .005) ** 2) * .7  # light falling on the slopes that face it; a pinpoint at most
    flash[ix] = np.maximum(flash[ix], fl)
    du_ = smooth(1.0, .15, d / .24 + (bil[ix] - .5) * .45) * (.88 + .12 * rays) * (.6 + .4 * bil[ix]) * 1.3  # rays faint: strong ones drew a star
    idust[ix] = np.maximum(idust[ix], du_)
fi_ = np.zeros((H, W, 4))
fi_[..., :3] = lerpc(hexc('#ff5a18'), hexc('#fff0c8'), smooth(.25, 1.0, fire))
fi_[..., 3] = np.clip(fire, 0, 1) * 255
save('impactfire.png', fi_, 'RGBA')
fl_ = np.zeros((H, W, 4))
fl_[..., :3] = lerpc(hexc('#ffb070'), hexc('#fff2dc'), smooth(.3, .9, flash))
fl_[..., 3] = np.clip(flash, 0, 1) * 255
save('impactflash.png', fl_, 'RGBA')
bl_ = fblur(idust * .7 + bil * .3 * smooth(.05, .3, idust), 1.5 * K)
ish = np.clip(relief(fblur(bl_, 1.5 * K), 28), .7, 1.3)  # the plume as a rising mass: lit on its sun side, shaded on the far side
ida = np.clip(idust * 1.6, 0, .95)
dsh_ = np.clip(np.roll(np.roll(fblur(ida, 2 * K), int(9 * K), axis=1), int(7 * K), axis=0) - ida, 0, 1) * .55  # its shadow on the ground, down-sun
idm = np.zeros((H, W, 4))
dcol = lerpc(hexc('#8a7e6e'), hexc('#ddd2bd'), smooth(.3, .8, bil)) * ish[..., None]
a_tot = ida + dsh_ * (1 - ida)
idm[..., :3] = (dcol * ida[..., None] + np.array(hexc('#1e1a16'), float) * (dsh_ * (1 - ida))[..., None]) / np.maximum(a_tot, 1e-4)[..., None]
idm[..., 3] = a_tot * 255
save('impactdust.png', idm, 'RGBA')
with open(os.path.join(P.OUT, 'impacts.txt'), 'w') as fh:
    for lo, la in SITES:
        fh.write('%.5f %.5f\n' % (lo, la))
with open(os.path.join(P.OUT, 'chasm.txt'), 'w') as fh:
    fh.write('%.5f %.5f %.5f\n' % (CH_LO, CH_LA, RB))

lens()
# a thin atmosphere: a crisper terminator than the gas giant's, still curved
SUN = (-.78, -.30, .55)
sun(direction=SUN, soft=(.1, .5), night_color='#050507', night_alpha=.95, eased=True)

print('ok', len(CRATERS), 'craters', 'sites', ' '.join('%.2f' % a for a, _ in sorted(SITES)))
