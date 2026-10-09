"""Saiphus's maps for the living planet: a banded gas giant (deep belts and bright zones with sheared, curling edges and storm
ovals), the faster sulfuric haze above them, the life band with its floating islands under fog, and the night side's
bioluminescent algae; then the lens and the sun (planetlib), with a dawn band along the terminator.

Run from the repo root: python art/planets/saiphus/textures.py  (writes art/planets/saiphus/out/)
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

use(os.path.dirname(os.path.abspath(__file__)))
rng = np.random.default_rng(1630)

# ---- the storms: great ovals set on the boundaries between bands, turning the flow around them ("violent and relentless
# storms", and the "immense superstorms" stirring below the Benthane squalls)
STORMS = []  # (longitude, latitude, radius, spin)
for lo, la, r, s in [(1.0, -.38, .16, 3.2), (3.6, .64, .1, -2.8), (5.2, -.1, .08, 2.6), (2.3, .04, .06, -2.4), (4.4, -.62, .07, 2.2), (.2, .74, .06, -2.0)]:
    STORMS.append((lo, la, r, s))
axes = [(math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la), s, r * 1.4) for lo, la, r, s in STORMS]
X, Y, Z = swirl(CX, CY, CZ, axes)
LATW = np.arcsin(np.clip(Z, -1, 1))  # latitude after the storms have wound the flow

# ---- the bands: zones (bright) and belts (dark) by latitude, their edges sheared into waves and curls by the flow
turb = fbm(X * 3.0, Y * 3.0, Z * 9.0, octaves=4)  # stretched along latitude: the flow is east-west
turb2 = fbm(X * 7.0 + 3, Y * 7.0, Z * 20.0, octaves=4)
lat_w = LATW + turb * .06 + wblur(turb2 * .5 + .5, 1.5 * K) * .012  # wavy band edges, not frayed
# the band profile: a sum of a few sines of latitude, unequal widths
prof = (np.sin(lat_w * 7.2 + .4) * .55 + np.sin(lat_w * 12.6 + 1.3) * .3 + np.sin(lat_w * 19.0 + 2.1) * .15)
zone = smooth(-.25, .35, prof)  # 1 in a bright zone, 0 in a dark belt
fine = fbm(X * 4.0, Y * 4.0, Z * 20.0, octaves=4) * .5 + .5  # fine streaks within each band (no hairline octave: it frayed the band edges)
# palette: pale cream and sand zones, ochre and dusty rose belts, a deeper russet in the darkest belts
belt_c = lerpc(hexc('#9a6a74'), hexc('#c4949a'), smooth(.2, .8, fine))  # dusty rose
deep = smooth(-.55, -.85, prof)
belt_c = belt_c + (np.array(hexc('#5e3c56'), float) - belt_c) * (deep * .7)[..., None]  # plum in the deepest belts
zone_c = lerpc(hexc('#e6d2c0'), hexc('#f8ece0'), smooth(.25, .85, fine))  # pale peach and cream
col = belt_c + (zone_c - belt_c) * zone[..., None]
# the polar regions: duller and bluer, with fewer bands
polar = smooth(.95, 1.3, np.abs(LAT))
col = col + (lerpc(hexc('#7a7088'), hexc('#a49ab0'), fine) - col) * (polar * .7)[..., None]  # lavender-grey poles
# the storm ovals: pale cores ringed by darker collars, the big one rose-red
for i, (lo, la, r, s) in enumerate(STORMS):
    ax = (math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la))
    d = np.arccos(np.clip(CX * ax[0] + CY * ax[1] + CZ * ax[2], -1, 1)) / r
    dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
    oval = np.sqrt((dlo / (r * 1.6)) ** 2 + ((LAT - la) / r) ** 2)  # wider than tall
    core = smooth(1.0, .55, oval) * (.8 + .2 * fine)
    collar = smooth(1.45, 1.0, oval) * smooth(.6, 1.0, oval)  # a soft darker ring, not a stamped outline
    core_c = np.array(hexc('#3c3450') if i == 0 else hexc('#fbf3e8'), float)  # the superstorm dark, the others pale
    col = col + (core_c - col) * (core * (.85 if i == 0 else .7))[..., None]
    col = col * (1 - (collar * .12)[..., None])
# shading: the cloud tops have a little relief from the fine streaks
soft = wblur(fine * .5 + zone * .5, 1.2 * K)
col *= np.clip(relief(soft, 10), .9, 1.1)[..., None]  # saved with the life band's cloud sea, below

# ---- the upper haze: thin sulfuric streaks ("Sulfuric acid clouds sweep haphazardly across the sky") blowing faster than the
# bands, yellowish and translucent, with the life band's fog
X2, Y2, Z2 = CX * 2.2, CY * 2.2, (CZ + CX * .12) * 18.0  # long streaks, tilted a little across the bands
hz = pct(fbm(X2 + 11, Y2, Z2, octaves=6), 0, 100)
hz_a = wblur(smooth(.6, .85, hz), 2 * K) * .75 * (1 - .92 * np.exp(-((LAT - .3) / .13) ** 2))  # about a fifth of the sky, soft-edged; kept off the life band (LIFE_LA) so the islands sit on clean cloud
h = np.zeros((H, W, 4))
h[..., :3] = lerpc(hexc('#d0a830'), hexc('#e8d060'), smooth(.55, 1, hz))  # sulfur yellow, saturated enough to show on the pale zones
h[..., 3] = hz_a * 255
save('haze.png', h, 'RGBA')

# ---- the life band: "a thin life band in its upper atmosphere ... islands of floating landmass appear to hover across the sky.
# Separated by a sea of clouds and dense fog ... from little more than flying boulders to landmasses that are hundreds of miles
# across" (p2). Drawn as three things a reader knows: a band of heaped white cumulus (the sea of clouds), islands of green land
# with a sliver of rock showing beneath them, and each island's shadow cast on the cloud below with a gap between them, which is
# what says they float.
LIFE_LA, LIFE_W = .3, .1
from scipy.ndimage import gaussian_filter  # noqa: E402


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))

rows = np.where(np.abs(lat - LIFE_LA) < .26)[0]
r0, r1 = rows[0], rows[-1] + 1
bLON, bLAT = LON[r0:r1], LAT[r0:r1]
bP = np.stack([CX[r0:r1], CY[r0:r1], CZ[r0:r1]], -1).reshape(-1, 3).astype(np.float64)
storm_core = np.zeros_like(bLAT)
for lo, la, r, s in STORMS:
    dlo = np.angle(np.exp(1j * (bLON - lo))) * math.cos(la)
    storm_core = np.maximum(storm_core, smooth(1.6, .9, np.sqrt((dlo / (r * 1.6)) ** 2 + ((bLAT - la) / r) ** 2)))


env = np.exp(-np.abs((bLAT - LIFE_LA) / (LIFE_W * 1.05)) ** 2.5)  # a flat-topped band with soft edges
bx_, by_, bz_ = (bP[:, j].reshape(bLAT.shape) for j in range(3))
clump = smooth(-.15, .45, fbm(bx_ * 8 + 2, by_ * 8, bz_ * 16, octaves=3))  # heaped in some places, flat fog in the lanes between
cu_h = (np.abs(fbm(bx_ * 26 + 1, by_ * 26, bz_ * 40, octaves=3)) + .45 * np.abs(fbm(bx_ * 70, by_ * 70 + 2, bz_ * 100, octaves=2))) * (.6 + .4 * clump)  # billows: rounded heaps with creased gaps, 15 to 30 px across on the large planet
cu_h = fblur(cu_h / cu_h.max(), 1.2 * K)
cover = smooth(.05, .3, cu_h)
lit = np.clip(relief(cu_h, 12), .7, 1.3)  # gentle: steep shading split the heaps into two flat tones
cu_c = lerpc(hexc('#d8ccd4'), hexc('#fffbf6'), np.clip((lit - .75) / .5, 0, 1) * .7 + smooth(.1, .7, cu_h) * .3)  # bright sunward tops, darker lee sides
cu_c = cu_c + (255 - cu_c) * (np.exp(-((bLAT - (LIFE_LA - LIFE_W * .95)) / .025) ** 2) * .35 * smooth(.1, .5, cu_h))[..., None]  # the deck's sunlit upper edge
cu_a = (.8 + .15 * cover) * env * (1 - storm_core)
band = col[r0:r1]
band = band * (1 - (env * (1 - cover) * .05)[..., None])  # shade in the gaps
col[r0:r1] = band + (cu_c - band) * cu_a[..., None]
save('bands.png', col, 'RGB')

# the islands: archipelagos of a larger landmass and its islets, shaped by noise inside a long oval
nz = fbm(bP[:, 0].reshape(bLAT.shape) * 70, bP[:, 1].reshape(bLAT.shape) * 70, bP[:, 2].reshape(bLAT.shape) * 70, octaves=4)
ir = np.random.default_rng(31)
isl = np.zeros_like(bLAT)
CITIES = []  # (lon, lat) of the lights on the larger islands, for the night
BIG = [(.5, .1), (2.1, .07), (3.7, .095), (5.3, .07)]  # four large landmasses spread round the band, so one is always in view
for i in range(16):
    if i < len(BIG):
        lo, big = BIG[i]
        la = LIFE_LA + ir.normal(0, LIFE_W * .15)
    else:
        lo, la = ir.uniform(0, 2 * math.pi), LIFE_LA + ir.normal(0, LIFE_W * .32)
        big = ir.choice([.014, .02, .026], p=[.4, .35, .25])
    parts = [(lo, la, big)] + [(lo + ir.normal(0, big * 2.2), la + ir.normal(0, big * 1.1), big * ir.uniform(.2, .45)) for _ in range(ir.integers(2, 6))]
    for (lo2, la2, rr) in parts:
        dlo = np.angle(np.exp(1j * (bLON - lo2))) * math.cos(la2)
        e = np.sqrt((dlo / (rr * 1.5)) ** 2 + ((bLAT - la2) / rr) ** 2)
        isl = np.maximum(isl, smooth(.5, .62, 1.15 - e + nz * .42))
    if i < len(BIG) + 2:  # a city on each large island and two of the smaller ones
        CITIES.append((lo + ir.normal(0, big * .2), la + ir.normal(0, big * .1), big))
inner = fblur(isl, 1.5 * K)  # the land rises inland
forest = smooth(.0, .35, fbm(bP[:, 0].reshape(bLAT.shape) * 150 + 9, bP[:, 1].reshape(bLAT.shape) * 150, bP[:, 2].reshape(bLAT.shape) * 150, octaves=3))
top = lerpc(hexc('#7c9c44'), hexc('#3c5e30'), forest * smooth(.4, .9, inner))  # open plains, forest inland
top = top * np.clip(relief(inner + nz * .15, 22), .8, 1.2)[..., None]
shore = smooth(.85, .4, inner) * isl
top = top + (np.array(hexc('#d4c49a'), float) - top) * (shore * .55)[..., None]  # pale rock at the rim
# the underside: the rock each island stands on, hanging beneath it and tapering, dark at its root. Strictly, from above, the
# shadow alone gives the height away; the rock is drawn because it is how a floating island is recognized at a glance
lift = int(round(9 * K))
deep_ = fblur(isl, 2.5 * K)  # deep inland on the big islands, shallower on the islets, so every island has its cone
hang = np.zeros_like(isl)
for k_ in range(1, lift + 1):
    t_ = .12 + .78 * k_ / lift  # a long cone under the big islands, a stub under the islets
    hang = np.maximum(hang, np.roll(isl * smooth(t_, t_ + .05, deep_), k_, axis=0))  # the island's own footprint, narrowing, shifted down
under = np.clip(hang - isl, 0, 1)
rock = lerpc(hexc('#8a6a4e'), hexc('#2c1e1c'), smooth(0, 1, 1 - fblur(isl, 3 * K) * 1.8))  # lit just under the land, dark toward the root
it = np.zeros((H, W, 4))
c_ = top * isl[..., None] + rock * under[..., None]
a_ = np.maximum(isl, under)
it[r0:r1, :, :3] = c_ / np.maximum(a_, 1e-3)[..., None]
it[r0:r1, :, 3] = a_ * 255
save('islands.png', it, 'RGBA')
# their shadows on the cloud sea, cast away from the sun (east and south) and standing off from the land: the islands float
sh = np.zeros((H, W, 4))
sh[..., :3] = hexc('#7a6888')  # the cloud's own shade, not a hole
sh[r0:r1, :, 3] = np.clip(fblur(np.roll(np.roll(np.maximum(isl, hang), int(6 * K), axis=1), int(5 * K), axis=0), 2 * K), 0, 1) * 120  # one offset, down and right, away from the sun, soft, touching the island's foot
save('islandshade.png', sh, 'RGBA')
# fog drifting through the band, thin wisps that veil a few islands at a time
fogn = fbm(CX * 6 + 3, CY * 6, CZ * 22, octaves=5) * .5 + .5
fog = smooth(.55, .8, fogn) * np.exp(-((LAT - LIFE_LA) / (LIFE_W * 1.3)) ** 2) * .55
# and fog banked round each island's foot, lapping over its edge in places
bank = np.clip(fblur(np.maximum(isl, hang), 3 * K) * 2.2 - isl * 1.4, 0, 1) * smooth(.35, .7, fogn[r0:r1])
fog[r0:r1] = np.maximum(fog[r0:r1], bank * .75)
fg = np.zeros((H, W, 4))
fg[..., :3] = hexc('#fbf4ec')
fg[..., 3] = fog * 255
save('fog.png', fg, 'RGBA')

# ---- the night side's own light: "floating colonies of bright, colorful airborne algae and bioluminescent zooplankton" and
# "glimmering cities suspended in an infinite sky" (p2). The colonies are soft rounded mats of glow, in clusters drawn out a little
# along the wind, each colony one color (teal, sky blue, violet or pink), mottled inside, with a halo. Two maps hold different
# colonies and cross-fade without the sum dropping, so blooms brighten and dim in turn. The cities are clusters of warm
# pinpoints on three of the large islands, kept clear of the algae so the two lights read apart.
pal = [hexc('#5ce8c8'), hexc('#64bcf4'), hexc('#a488f0'), hexc('#ec80cc')]  # teal, sky, violet, pink, a little softened
city_lo = [c[0] for c in CITIES]


def colonies(seed):
    """Swarms of tiny lights with a soft shared glow: each colony a drifting cloud of points, one hue with a few of a second."""
    g = np.random.default_rng(seed)
    dens = np.zeros(bLAT.shape + (3,))  # light per color channel, added up
    for i in range(20):
        while True:
            lo = g.uniform(0, 2 * math.pi)
            if min(abs(np.angle(np.exp(1j * (lo - c)))) for c in city_lo) > .2:
                break
        la = LIFE_LA + g.normal(0, LIFE_W * .55)
        k1 = g.integers(0, 4)
        c1, c2 = np.array(pal[k1], float), np.array(pal[(k1 + g.choice([1, 3])) % 4], float)
        L, Wd = g.uniform(.04, .09), g.uniform(.012, .022)  # drawn out along the wind
        n = int(g.integers(60, 140))
        lo_p = lo + g.normal(0, L / 2, n)
        la_p = la + g.normal(0, Wd / 2, n) + .25 * Wd * np.sin((lo_p - lo) / L * 4)
        for j in range(n):
            col_ = c2 if g.random() < .2 else c1
            x0 = int(((lo_p[j] % (2 * math.pi)) / (2 * math.pi)) * W)
            y0 = int(round((la_p[j] / math.pi + .5) * H)) - r0
            if 0 <= y0 < bLAT.shape[0]:
                dens[y0, x0 % W] += col_ / 255 * g.uniform(.5, 1)
    pt = np.stack([fblur(dens[..., k], .7 * K) for k in range(3)], -1) * 16  # the points: a pixel or two each
    halo = np.stack([fblur(dens[..., k], 3.5 * K) for k in range(3)], -1) * 2.6 + np.stack([fblur(dens[..., k], 9 * K) for k in range(3)], -1) * 4  # their glow: close, then a wide soft bloom
    light = pt + halo
    a_ = np.clip(light.max(-1), 0, 1)
    rgb = np.clip(light / np.maximum(light.max(-1, keepdims=True), 1e-4), 0, 1) * 255
    rgb = rgb + (255 - rgb) * np.clip(pt.max(-1) - 1.2, 0, 1)[..., None] * .7  # only the brightest points whiten
    b = np.zeros((H, W, 4))
    b[r0:r1, :, :3] = rgb
    b[r0:r1, :, 3] = a_ * 255
    return b


bA, bB = colonies(11), colonies(12)
# the cities: a cluster of warm pinpoints, each with a small halo, on the land
cg = np.random.default_rng(77)
pts = np.zeros_like(bLAT)
for (lo, la, big) in CITIES:
    for k in range(cg.integers(14, 22)):
        lo2, la2 = lo + cg.normal(0, big * .45), la + cg.normal(0, big * .2)
        dlo = np.angle(np.exp(1j * (bLON - lo2))) * math.cos(la2)
        pts = np.maximum(pts, np.exp(-(dlo ** 2 + (bLAT - la2) ** 2) / .0042 ** 2) * cg.uniform(.75, 1))
cities = np.clip(pts * 2.2 + fblur(pts, 3 * K) * 3 + fblur(pts, 8 * K) * 3, 0, 1)  # bright points in a warm glow
for b in (bA, bB):
    a0 = b[r0:r1, :, 3] / 255
    a1 = np.maximum(a0, cities)
    w_ = np.where(a1 > 0, cities / np.maximum(a1, 1e-3), 0)
    b[r0:r1, :, :3] = b[r0:r1, :, :3] * (1 - w_[..., None]) + np.array(hexc('#ffd690'), float) * w_[..., None]
    b[r0:r1, :, 3] = a1 * 255
save('bio.png', bA, 'RGBA')
save('bio2.png', bB, 'RGBA')

# ---- the Benthane squall: "plumes of concentrated Benthane gas from the deeper layers ... would jettison themselves high into
# the sky" (p5). Drawn as a giant planet's eruptions do look from above: a bright head boiling up out of the storm, its far side
# in shadow, and a long tail of fresh cloud that the high winds pull out downwind, curling as it goes. Two pictures, scaled and
# faded by the build.
from scipy.ndimage import gaussian_filter  # noqa: E402
N2 = 256
yy, xx = (np.mgrid[0:N2, 0:N2] + .5) / N2 * 2 - 1
ang, rad = np.arctan2(yy, xx), np.hypot(xx, yy)
bil = fbm(np.float32(xx * 3 + 1), np.float32(yy * 3), np.float32(xx * 0 + 2.2), octaves=3)
bil2 = fbm(np.float32(xx * 7 + 3), np.float32(yy * 7), np.float32(xx * 0 + 5.5), octaves=2)
u = np.full_like(xx, 9.0)
hd = np.zeros_like(xx)
for (ox, oy, rr) in [(-.08, .02, .5), (.3, -.06, .34), (-.36, .22, .3), (.08, -.36, .3), (.46, .2, .26), (-.18, -.4, .22), (.2, .34, .28)]:
    ul = np.hypot(xx - ox, (yy - oy) * 1.1) / rr  # a cluster of lobes: one big boiling head and the smaller heads round it
    u = np.minimum(u, ul)
    hd = np.maximum(hd, np.sqrt(np.clip(1 - ul * ul, 0, 1)) * rr * 2)
hd = gaussian_filter(hd * (1 + .18 * bil + .05 * bil2), 2.5)
gy_, gx_ = np.gradient(hd)
lt = np.clip(.62 + (gx_ * .62 + gy_ * .5) * 70 + hd * .25, 0, 1)
head_a = smooth(1.08, .55, u + .15 * bil2)  # soft edge, so it boils out of the cloud rather than sitting on it
shad_a = gaussian_filter(np.roll(np.roll(head_a, 30, 1), 20, 0), 6) * .6 * (1 - head_a)  # its shadow, attached, on the lee side
head = np.zeros((N2, N2, 4))
hc = lerpc(hexc('#6e98a4'), hexc('#f2fff8'), lt)  # a cold sea-green cast: gas from the deep, not the warm cloud deck
a_ = head_a + shad_a
head[..., :3] = (hc * head_a[..., None] + np.array(hexc('#24182e'), float) * shad_a[..., None]) / np.maximum(a_, 1e-3)[..., None]
head[..., 3] = np.clip(a_, 0, 1) * 255
save('plume.png', head, 'RGBA')
# the tail: fresh cloud drawn out downwind, bright and thick near the head, curling north a little and fraying as it thins
FW, FH = 640, 220
fy, fx = np.mgrid[0:FH, 0:FW] + .5
fx, fy = fx / FW, fy / FH * 2 - 1
fy = fy + .5 * fx ** 1.5 - .12 * np.sin(fx * 7) * fx  # curls away north as it goes
half = .16 + .5 * fx ** .6  # narrow at the head, fanning out
fib = (1 - np.abs(fbm(np.float32(fx * 3), np.float32(fy * 6 / half), np.float32(fx * 0 + 4.1), octaves=4))) ** 2.5
lump = fbm(np.float32(fx * 6), np.float32(fy * 3), np.float32(fx * 0 + 1.7), octaves=4) * .5 + .5
shape = smooth(1.0, .5, np.abs(fy) / half + (lump - .5) * .8)
fa = shape * (1 - fx) ** .9 * smooth(0, .14, fx)  # no edge where it leaves the head * (.55 + .45 * smooth(.25, .7, lump)) * (.5 + .7 * fib)
gy_, gx_ = np.gradient(gaussian_filter(lump, 1.5))
lt = np.clip(.8 + gy_ * 25 + (lump - .5) * .3, 0, 1)
tail = np.zeros((FH, FW, 4))
tail[..., :3] = lerpc(lerpc(hexc('#9cb8bc'), hexc('#c8b4bc'), fx), lerpc(hexc('#f0fff8'), hexc('#f6ece8'), fx), lt)  # cold near the head, taking the deck's warm color as it thins
tail[..., 3] = np.clip(fa * 1.6, 0, 1) * 255
save('fan.png', tail, 'RGBA')

lens()
# a gas giant's deep, scattering atmosphere: a wide soft terminator
sun(direction=(-.86, -.32, .36), soft=(.16, .8), night_color='#0a0610', night_alpha=.93, eased=True)
# dawn: "sunrises that light the entire world and all its clouds beautiful shades of orange and pink" - a warm band along the
# terminator, on the disc
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
sun_ = np.array([-.86, -.32, .36])
sun_ /= np.linalg.norm(sun_)
lam = xn * sun_[0] + yn * sun_[1] + np.sqrt(np.clip(1 - r2, 0, 1)) * sun_[2]
dawn = np.exp(-((lam - .06) / .2) ** 2) * (r2 < 1)
dw = np.zeros((N, N, 4))
dw[..., :3] = lerpc(hexc('#ff8a5a'), hexc('#ff9ab0'), np.clip((yn + 1) / 2, 0, 1))
dw[..., 3] = dawn * .28 * 255
save('dawn.png', dw, 'RGBA')
# drawn as a warm tint multiplied into the clouds on the day side of the terminator (a bright band added on top of the night read
# as a false second terminator)
warm = np.exp(-((lam - .14) / .14) ** 2) * (r2 < 1) * (lam > -.02)
dm = np.ones((N, N, 3)) * 255
dm = dm + (lerpc(hexc('#ffc4a0'), hexc('#ffbcd0'), np.clip((yn + 1) / 2, 0, 1)) - dm) * (warm * .45)[..., None]
save('dawnmul.png', dm, 'RGB')
dn = np.zeros((N, N, 4))
dn[..., :3] = 255
dn[..., 3] = np.clip((-.08 - lam) / .2, 0, 1) * (r2 < 1) * 255  # deep night only: the glowing algae never show in daylight
save('deepnight.png', dn, 'RGBA')
print('ok')
