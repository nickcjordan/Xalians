"""Drainov's maps for the living planet: a stained, ruined industrial waste carried by its pattern of tones (regional stains,
wind-streaked fields, drainage seams, burnt ground, pale crust, the old factoryscape's grid only as faint seams) melting softly
into near-black oily acid swamps with a thin-film sheen; the toxic smog in banks and veils on its own spin; the small lights of
the plants that still run, with the glow they cast up into the smog; the material of the toxic releases (the plants' fires
along a feedstock line, and a chlorine plume carried off along the smog's own flow); then the lens and the sun (planetlib).

Run from the repo root: python art/planets/drainov/textures.py  (writes art/planets/drainov/out/)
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


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def rgba(rgb, a):
    o = np.zeros((H, W, 4))
    a = np.clip(a, 0, 1)
    o[..., :3] = np.asarray(rgb) * (a > .004)[..., None]  # no color under nothing: the empty parts compress to nothing
    o[..., 3] = a * 255
    return o


def small_mask(name, a):
    """A soft mask (white, alpha) saved at 512 wide: halos and swamp masks need no detail."""
    m = np.zeros((H, W, 4))
    m[..., :3] = 255
    m[..., 3] = np.clip(a, 0, 1) * 255
    Image.fromarray(m.astype(np.uint8), 'RGBA').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, name))


def px_dist(n):
    """Distance to the zero line of a noise field, in map pixels."""
    a, b = np.gradient(n)
    return np.abs(n) / (np.sqrt(a * a + b * b) + 1e-6)


POLE = smooth(1.3, 1.12, np.abs(LAT))  # the lens squeezes the polar rows into slivers: keep fine detail and light off them

# ---- the shape of the ground: "urban decay melting into acid swamps" (p4). The lowlands are a mire of pools and channels that
# thins out as the land rises, with a few broad swamps in the deepest basins
warp = fbm(*S(1.4), octaves=3)
X, Y, Z = S(2.4)
base = pct(fbm(X + warp * .55, Y - warp * .45, Z + warp * .2, octaves=7), .5, 99.5)
X, Y, Z = S(7.0)
mire = fbm(X + warp * .8, Y - warp * .6, Z + warp, octaves=5)
pits = fbm(*S(18.0), octaves=3)
low = smooth(.62, .22, base)
field = fblur(mire * .55 + pits * .2 - (1 - low) * .7 + smooth(.25, .05, base) * .6, 2.0 * K) + fbm(*S(26.0), octaves=3) * .06  # a fine fray, so no shore is a smooth blob edge
thr = np.percentile(field, 74)
wet = smooth(thr - .07, thr + .09, field)  # 1 in the swamp; the shore blends over several pixels, never a cut
mud = smooth(thr - .17, thr - .01, field) * (1 - wet)  # the wet flats round every swamp, between ground and water
print('swamp fraction %.2f' % wet.mean())

# ---- the ruins of the factoryscape: "a massive, sprawling factoryscape mired by smog" (p2). A faint grid of blocks in a few
# great districts, each on its own turned frame, broken by decay and fading where the swamps have eaten in
sprawl = smooth(.05, .35, fbm(*S(1.8), octaves=4) * 1 + 0) * smooth(.0, .25, base)
decay = smooth(.15, .6, fbm(*S(26), octaves=3) * .5 + .5)
grid = np.zeros_like(base)
gr = np.random.default_rng(1702)
CELLS = []
for i in range(7):
    q = gr.normal(size=3)
    q /= np.linalg.norm(q)
    e2 = np.cross(q, gr.normal(size=3))
    e2 /= np.linalg.norm(e2)
    e3 = np.cross(q, e2)
    gx_ = q[0] * CX + q[1] * CY + q[2] * CZ
    gy_ = e2[0] * CX + e2[1] * CY + e2[2] * CZ
    gz_ = e3[0] * CX + e3[1] * CY + e3[2] * CZ
    u = np.arctan2(gy_, gx_)
    v = np.arcsin(np.clip(gz_, -1, 1))
    patch = np.exp(-(np.arccos(np.clip(gx_, -1, 1)) / .55) ** 2) * smooth(.75, .45, np.abs(v))
    jit = fbm(*S(14), octaves=2) * .003
    lines = 0
    for step, wd, strength in ((.034, 1.3, 1.0), (.0105, .8, .5)):  # trunk roads and the blocks between them
        du = np.abs(((u + jit) / step + .5) % 1 - .5) * step * np.cos(v)
        dv = np.abs(((v - jit) / step + .5) % 1 - .5) * step
        px = np.minimum(du, dv) * (W / (2 * math.pi))
        lines = np.maximum(lines, np.exp(-(px / (wd * K * .5)) ** 2) * strength)
    grid = np.maximum(grid, lines * patch)
    CELLS.append(q)
grid = grid * sprawl * (1 - decay * .8) * (1 - smooth(.0, .6, wet + mud)) * POLE
blocks = sprawl * (1 - decay * .6)

# ---- the waste, carried by its pattern of tones (relief is only a whisper): broad regional stains, wind-streaked fields,
# darker drainage seams running down to the swamps, burnt ground, pale chemical crust on the flats
X, Y, Z = S(1.7)
region = fbm(X + warp * .4, Y, Z, octaves=4) * .5 + .5
X, Y, Z = S(5.0)
stain = fbm(X + warp * .3, Y, Z, octaves=5) * .5 + .5
streak = fbm(CX * 3.2, CY * 3.2, CZ * 12.0 + warp * .6, octaves=5) * .5 + .5  # stretched along latitude: the prevailing wind
grit = fbm(*S(16.0), octaves=4) * .5 + .5
col = lerpc(hexc('#3c3328'), hexc('#5a4c38'), smooth(.25, .75, region))  # umber to dust
col = col + (lerpc(hexc('#644024'), hexc('#80602e'), grit) - col) * (smooth(.45, .8, stain) * .6)[..., None]  # rust and ochre stains
col = col + (np.array(hexc('#4c473f'), float) - col) * (blocks * .3)[..., None]  # the old built ground, grimy concrete
col = col * (.9 + .2 * smooth(.25, .8, streak))[..., None]  # wind-streaked fields
burn = smooth(.6, .78, fbm(*S(7.5), octaves=5) * .5 + .5)
col = col * (1 - (burn * .42)[..., None])
crust = smooth(.45, .75, fbm(*S(12), octaves=5) * .5 + .5)
flats = smooth(.0, .7, fblur(wet, 7 * K)) * (1 - wet) * crust
col = col + (lerpc(hexc('#76704e'), hexc('#8e8866'), smooth(.4, .9, grit)) - col) * (flats * .45)[..., None]  # pale chemical crust
# drainage and fracture seams: zero lines of a warped noise, a pixel or so wide, only on the higher ground, darker
cw = fbm(*S(10), octaves=3) * .3
seam_d = px_dist(rnoise(*(a * 6.0 for a in (CX + cw, CY - cw, CZ)), 23))
seams = fblur(np.exp(-(seam_d / (1.3 * K)) ** 2), .6 * K) * smooth(.35, .65, base) * smooth(.5, .65, fbm(*S(3), octaves=3) * .5 + .5) * POLE
col = col * (1 - (seams * .1 + grid * .3)[..., None])
h_ = fblur(base * .6 + grit * .03, 1.5 * K)
col = col * np.clip(relief(h_, 6), .9, 1.1)[..., None]  # a whisper of relief
# the mud flats and the swamps: values close to the ground's at the shore, darkening into the water
mud_c = lerpc(hexc('#30291f'), hexc('#211d16'), smooth(.0, 1, mud))
col = col + (mud_c - col) * (fblur(mud, 2 * K) * .35)[..., None]  # a soft wet margin, not a dark ring round every swamp
murk = fbm(*S(4.0), octaves=5) * .5 + .5
sw = lerpc(hexc('#2c281e'), hexc('#16160f'), smooth(.0, .9, fblur(wet, 5 * K)))  # dark, but near the ground's value at the shore: black swamps read as cut-outs  # near-black oily water
sw = sw * (.8 + .4 * murk)[..., None]  # murky, mottled water
wb = fblur(wet, 1.2 * K)
surface = col * (1 - wb[..., None]) + sw * wb[..., None]
save('surface.png', surface, 'RGB')  # no pixel grain: it cost size and read as noise
small_mask('wetmask.png', fblur(wet, 1.0 * K))

# ---- the swamps' sheen: "the acidic swamps that mire the surface" (p5), "bubbling acid swamps" (p6). Oil on the water, as a
# thin film whose color runs blue, violet, gold and teal in broad slow bands; the build shows it only on the water, brightest
# toward the sun's reflection, and lets it drift slowly over the swamps
X, Y, Z = swirl(CX, CY, CZ, [(.6, .3, .7, 2.0, .35), (-.5, -.6, .2, -1.8, .3), (.1, -.2, -.95, 1.6, .3)])
sl = fbm(X * 4, Y * 4, Z * 9, octaves=4) * .5 + .5
film = fblur((fbm(X * 6, Y * 6, Z * 12, octaves=3) * .5 + .5) * 1.4 + sl * 1.6, 2 * K)
ring = np.array([hexc('#3e5e86'), hexc('#6a4e8a'), hexc('#a08a44'), hexc('#3c7476')], float)
k_ = (film % 1) * 4
i0 = np.floor(k_).astype(int) % 4
fr = k_ - np.floor(k_)
fc = ring[i0] + (ring[(i0 + 1) % 4] - ring[i0]) * fr[..., None]
# drawn with screen blending, so black is nothing: the film's strength goes into its color and the map needs no alpha
Image.fromarray(np.clip(fc * (.35 + .55 * smooth(.35, .75, sl))[..., None], 0, 255).astype(np.uint8), 'RGB').resize((1024, 512), Image.LANCZOS).save(os.path.join(P.OUT, 'film.png'))

# ---- the smog: "blanketed in a miasma of toxic smog" (p4), "toxic plumes of thick green smoke" (p4), "slow-drifting clouds of
# neurotoxic gases" (p6). In banks and veils, not a blanket: about a third of the world under it, the waste showing broadly
# between. Murky olive-mustard in the banks, a greyer brown in the thin veils, rolled by a few slow eddies
EDDY = [(.5, .6, .62, 1.0, .28), (-.4, -.7, -.4, -1.1, .3), (.2, -.8, .5, .9, .24), (-.8, .3, -.2, -.9, .26), (.7, -.2, -.5, .8, .22)]
SX, SY, SZ = swirl(CX, CY, CZ, EDDY)
w1 = fbm(SX * 1.8, SY * 1.8, SZ * 1.8, octaves=4)
bill = fbm(SX * 2.6 + w1 * 1.1, SY * 2.6 - w1, SZ * 4.2 + w1 * 1.3, octaves=7) * .5 + .5
bank = smooth(.46, .72, bill)
veil = .15 * smooth(.45, .75, fbm(SX * 1.2 + 3, SY * 1.2, SZ * 2, octaves=3) * .5 + .5)
s_alpha = np.clip(veil + bank * .78, 0, .88)
print('smog cover (alpha > .3) %.2f' % (s_alpha > .3).mean())
sshade = np.clip(relief(fblur(bill, 1.6 * K), 18), .8, 1.2)
hue = smooth(.3, .7, fbm(SX * 1.5 + 9, SY * 1.5, SZ * 3, octaves=3) * .5 + .5)
smc = lerpc(hexc('#6a6244'), hexc('#a69a56'), smooth(.4, .85, bill))  # greyer veils, mustard banks
smc = smc + (np.array(hexc('#8c8a4a'), float) - smc) * (hue * bank * .35)[..., None]  # some banks greener ("thick green smoke")
smc = smc + (np.array(hexc('#b4aa74'), float) - smc) * (smooth(.75, .92, bill) * .25)[..., None]
smc = smc * sshade[..., None]
save('smog.png', rgba(smc, s_alpha), 'RGBA')
# the smog's own density, warm, for the light the plants and fires throw up into it
save('smoglit.png', np.array(hexc('#e0a050'), float) * np.clip(s_alpha * 1.1 + .08, 0, 1)[..., None], 'RGB')  # screen-blended: black is nothing

# ---- the plants that still run: "abandoned processing facilities and chemical plants continued to chug along on automated
# systems" (p4). Small hard points of light on the ground of the old districts, a little warm bloom round each; their glow on
# the smog above is the smog's own density lit through a soft halo mask (lighthalo.png)
lr = np.random.default_rng(88)
pts = []
for q in CELLS:
    for k in range(lr.integers(70, 110)):
        v = q + lr.normal(0, .15, 3)
        v /= np.linalg.norm(v)
        lo, la = math.atan2(v[1], v[0]) % (2 * math.pi), math.asin(v[2])
        if abs(la) > 1.0:
            continue
        u_, w_ = int(lo / (2 * math.pi) * W) % W, min(H - 1, int((la / math.pi + .5) * H))
        if sprawl[w_, u_] < .15 or wet[w_, u_] > .3:
            continue
        pts.append((lo, la, lr.uniform(.4, 1)))


def points(plist, core, bloom, bloom_w):
    """Small hard-cored lights: a core `core` map pixels across and a faint bloom, built in a local window round each."""
    out = np.zeros_like(base)
    for lo, la, b in plist:
        u0, v0 = lo / (2 * math.pi) * W, (la / math.pi + .5) * H
        sx = 1 / max(math.cos(la), .2)  # a map pixel is narrower on the sphere away from the equator
        rr = int(bloom * 4 * sx) + 3
        us = np.arange(int(u0) - rr, int(u0) + rr + 1)
        vs = np.arange(max(0, int(v0) - rr), min(H, int(v0) + rr + 1))
        uu, vv = np.meshgrid(us, vs)
        d2 = ((uu + .5 - u0) / sx) ** 2 + (vv + .5 - v0) ** 2
        g = (np.exp(-d2 / core ** 2) + np.exp(-d2 / bloom ** 2) * bloom_w) * b
        np.maximum.at(out, (vv, uu % W), g)
    return out


lp = points(pts, 1.0 * K, 4 * K, .35) * .9  # scattered through the districts like a city's lights, bright enough to find
lc = lerpc(hexc('#d08a40'), hexc('#ffe0a0'), smooth(.4, 1, lp))
save('lights.png', rgba(lc, np.clip(lp, 0, 1) * POLE), 'RGBA')
lh = np.zeros_like(base)
for lo, la, b in pts:
    dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
    lh = np.maximum(lh, np.exp(-(dlo ** 2 + (LAT - la) ** 2) / .03 ** 2) * b)
small_mask('lighthalo.png', fblur(lh, 3 * K) * .9 * POLE)

# ---- the toxic releases: "a catastrophic electric fire culminating in a plant-wide meltdown ... set off a chain reaction
# along the entire feedstock system that vented hazardous chemicals across the grid" (p3), and still "annual meltdowns,
# explosions, and leaks" (p4). Three sites, each a feedstock line of plants: relfire.png holds their fires as small hard points
# with the line between them faintly lit, firehalo.png the soft reach of their light into the smog, relgas.png the chlorine
# plume, dense over the line and carried off east along the smog's own flow, fraying as it goes
SITES = []
for j, lo0 in enumerate((.6, 2.75, 4.85)):
    best = None
    for q in CELLS:
        lo, la = math.atan2(q[1], q[0]) % (2 * math.pi), math.asin(q[2])
        dd = abs(np.angle(np.exp(1j * (lo - lo0))))
        if abs(la) < .4 and (best is None or dd < best[0]):
            best = (dd, lo, la)
    lo, la = (best[1], best[2]) if best and best[0] < .8 else (lo0, (-.25, .3, -.05)[j])
    lo = lo0 * .5 + lo * .5 if abs(np.angle(np.exp(1j * (lo - lo0)))) > .3 else lo
    ang = (.5, -.35, .2)[j]
    SITES.append([(lo + math.cos(ang) * t / max(math.cos(la), .3), la + math.sin(ang) * t) for t in np.linspace(-.16, .16, 10)])
# the fire is a continuous burning line along the feedstock (its windows light it in order); separate points read as a ladder
firepts = [(lo % (2 * math.pi), la, 1.0) for pts_ in SITES for a, b in zip(pts_[:-1], pts_[1:])
           for lo, la in ((a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s) for s in np.linspace(0, 1, 6, endpoint=False))]
fire = points(firepts, 1.5 * K, 7 * K, .6) * .75  # fireballs; the windows light them one after another, so the fire runs down the line
fh = np.zeros_like(base)
for pts_ in SITES:
    for a, b in zip(pts_[:-1], pts_[1:]):
        for t in np.linspace(0, 1, 7):
            lo, la = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
            d2 = dlo ** 2 + (LAT - la) ** 2
            fh = np.maximum(fh, np.exp(-d2 / .045 ** 2))
fire = fire * (.7 + .3 * grit)
save('relfire.png', rgba(lerpc(hexc('#ff8a20'), hexc('#fffbe0'), smooth(.45, 1.1, fire)), np.clip(fire, 0, 1)), 'RGBA')
small_mask('firehalo.png', fh)
# the plume: a tracer on the smog's own streamlines (the swirled coordinates), so the eddies bend it like everything else
SLAT = np.arcsin(np.clip(SZ, -1, 1))
SLON = np.arctan2(SY, SX)
gb = fbm(SX * 3.4 + 5, SY * 3.4, SZ * 6 + 2, octaves=6) * .5 + .5
gas = np.zeros_like(base)
for pts_ in SITES:
    lc0 = sum(p[0] for p in pts_) / len(pts_)
    lac = sum(p[1] for p in pts_) / len(pts_)
    u_, w_ = int((lc0 % (2 * math.pi)) / (2 * math.pi) * W) % W, int((lac / math.pi + .5) * H)
    slo, sla = SLON[w_, u_], SLAT[w_, u_]  # the source's place in the flow
    dlo = np.angle(np.exp(1j * (SLON - slo))) * math.cos(sla)
    t = np.clip(dlo / .85, 0, 1)  # 0 at the source, 1 at the plume's end, downwind (east)
    across = (SLAT - sla) / (.07 + .2 * t ** .8)
    tail = np.exp(-across ** 2) * smooth(-.22, .04, dlo) * (1 - t) ** 1.1
    d2 = (np.angle(np.exp(1j * (LON - lc0))) * math.cos(lac)) ** 2 + (LAT - lac) ** 2
    head = np.exp(-d2 / .07 ** 2) * .6  # the source: a denser start, not a glowing oval
    g = np.maximum(tail, head)
    fray = smooth(.3 + .35 * t, .62 + .3 * t, gb + (g - .5) * .3)  # thick near the source, fraying toward its east edge
    gas = np.maximum(gas, g * fray)
gh = fblur(np.clip(gas, 0, 1), 1.2 * K)
gsh = np.clip(relief(gh, 30), .72, 1.25)  # billows: a flat fill read as a pale patch
gcol = lerpc(hexc('#c4ca5c'), hexc('#f2f4b4'), smooth(.25, .85, gb * .6 + gas * .4)) * gsh[..., None]  # chlorine: yellow-green
save('relgas.png', rgba(gcol, np.clip(fblur(gas, 1.5 * K) * 1.15, 0, .82)), 'RGBA')
with open(os.path.join(P.OUT, 'sites.txt'), 'w') as fh_:
    for pts_ in SITES:
        fh_.write(' '.join('%.5f,%.5f' % (lo % (2 * math.pi), la) for lo, la in pts_) + '\n')

lens()
# a thick atmosphere, but a clear sunlit side: the terminator narrower and darker than a gas giant's, still curved
SUN = (-.74, -.3, .52)
sun(direction=SUN, soft=(.08, .5), night_color='#060604', night_alpha=.96, eased=True)
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
s_ = np.array(SUN) / np.linalg.norm(SUN)
zn = np.sqrt(np.clip(1 - r2, 0, 1))
lam = xn * s_[0] + yn * s_[1] + zn * s_[2]
dn = np.zeros((N, N, 4))
dn[..., :3] = 255
dn[..., 3] = np.clip((-.02 - lam) / .12, 0, 1) * (r2 < 1) * 255  # deep night: the plants' light shows only past dusk
save('deepnight.png', dn, 'RGBA')
print('ok', len(CELLS), 'districts', len(pts), 'lights')
