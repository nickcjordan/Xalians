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
hz_a = wblur(smooth(.6, .85, hz), 2 * K) * .75 * (1 - .6 * np.exp(-((LAT - .3) / .13) ** 2))  # about a fifth of the sky, soft-edged; thinner over the life band (LIFE_LA)
h = np.zeros((H, W, 4))
h[..., :3] = lerpc(hexc('#d0a830'), hexc('#e8d060'), smooth(.55, 1, hz))  # sulfur yellow, saturated enough to show on the pale zones
h[..., 3] = hz_a * 255
save('haze.png', h, 'RGBA')

# ---- the life band: "a thin life band in its upper atmosphere ... islands of floating landmass appear to hover across the sky.
# Separated by a sea of clouds and dense fog ... from little more than flying boulders to landmasses that are hundreds of miles
# across" (p2). Everything here is made of the planet's own material, so nothing sits on it like a sticker: the band is one of the
# bright zones, a little whiter and broken into small convective cells; the islands are muted land seen through the same haze,
# drawn out along the flow in archipelagos, partly under the band's own cloud, with only a faint shadow. At this distance land
# hundreds of miles across is a fleck: the band reads as a zone with something in it, not as a picture of islands.
LIFE_LA, LIFE_W = .3, .1
from scipy.ndimage import gaussian_filter  # noqa: E402


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


env = np.exp(-np.abs((LAT - LIFE_LA) / (LIFE_W * 1.1)) ** 2.5)
storm_core = np.zeros_like(LAT)
for lo, la, r, s in STORMS:
    dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
    storm_core = np.maximum(storm_core, smooth(1.6, .9, np.sqrt((dlo / (r * 1.6)) ** 2 + ((LAT - la) / r) ** 2)))
env = env * (1 - storm_core)
# the sea of clouds: the zone's own streaks, whitened, with small convective cells in the flow's coordinates
cells = fbm(X * 30, Y * 30, Z * 60, octaves=3)
deck = lerpc(hexc('#ece2da'), hexc('#fbf6f0'), smooth(.25, .85, fine))
col = col + (deck - col) * (env * .7)[..., None]
col *= (1 + .05 * cells * env)[..., None]
# the islands: archipelagos strung out along the flow, their shapes from the swirled coordinates, so they share its grain
ir = np.random.default_rng(31)
isl = np.zeros_like(LAT)
CITIES = []
for i in range(30):
    lo, la = ir.uniform(0, 2 * math.pi), LIFE_LA + ir.normal(0, LIFE_W * .3)
    big = ir.choice([.008, .012, .018, .028, .04], p=[.3, .3, .2, .13, .07])
    for j in range(ir.integers(1, 5)):
        lo2, la2 = lo + ir.normal(0, big * 2.5), la + ir.normal(0, big * .6)
        rr = big * ir.uniform(.5, 1.0) if j else big
        dlo = np.angle(np.exp(1j * (LON - lo2))) * math.cos(la2)
        e = np.sqrt((dlo / (rr * 2.4)) ** 2 + ((LATW - la2) / (rr * .8)) ** 2)
        if e.min() > 1.3:
            continue
        isl = np.maximum(isl, smooth(.45, .62, 1.1 - e + turb2 * .35 + cells * .12))
    if big >= .028:
        CITIES.append((lo, la, big))
isl = fblur(isl, .6 * K)
# land color: olive plains and tan uplands, muted, then seen through the haze that lies over everything at this distance
land = lerpc(hexc('#6f8a46'), hexc('#a49a6a'), smooth(-.1, .6, cells))  # green plains, tan where it rises
land = land * np.clip(relief(fblur(isl, 1.5 * K) + cells * .05, 8), .9, 1.1)[..., None]
veil = .18 + .32 * smooth(.2, .8, fbm(X * 12 + 5, Y * 12, Z * 30, octaves=4) * .5 + .5)  # the band's cloud drifts over parts of them
land = land + (col - land) * veil[..., None]
# a faint shadow on the cloud just down-sun of each island: enough to say they stand above it
sh = np.roll(np.roll(isl, int(2.5 * K), axis=1), int(1.5 * K), axis=0)
col = col * (1 - (np.clip(sh - isl, 0, 1) * .16)[..., None])
col = col + (land - col) * isl[..., None]
save('bands.png', col, 'RGB')
ISL = isl

# ---- the night side's own light: "floating colonies of bright, colorful airborne algae and bioluminescent zooplankton" and
# "glimmering cities suspended in an infinite sky" (p2). Light seen from far off is faint and diffuse: the colonies are a soft
# glow lying in the life band's own cloud, following its streaks and gathering in patches, mostly sea-green with violet in places;
# the cities are small clusters of warm points on the larger islands, the way lit towns look from orbit.
glow = smooth(.5, .9, fbm(X * 9 + 2, Y * 9, Z * 26, octaves=5) * .5 + .5)  # in the flow's streaks
patch = smooth(.0, .5, fbm(X * 3 + 7, Y * 3, Z * 6, octaves=3))
g = glow * patch * np.exp(-((LAT - LIFE_LA) / (LIFE_W * 1.3)) ** 2) * (1 - ISL)
g = fblur(g, 1.2 * K) * .9 + fblur(g, 6 * K) * .5
hue = smooth(.1, .6, fbm(X * 2 + 3, Y * 2, Z * 4, octaves=2))
b = np.zeros((H, W, 4))
b[..., :3] = lerpc(hexc('#58d8b0'), hexc('#9a86e0'), hue * .7)
b[..., 3] = np.clip(g * 1.7, 0, .85) * 255
cg = np.random.default_rng(77)
pts = np.zeros_like(LAT)
for (lo, la, big) in CITIES:
    for k in range(cg.integers(5, 12)):
        lo2, la2 = lo + cg.normal(0, big * .5), la + cg.normal(0, big * .25)
        dlo = np.angle(np.exp(1j * (LON - lo2))) * math.cos(la2)
        pts = np.maximum(pts, np.exp(-(dlo ** 2 + (LAT - la2) ** 2) / .0022 ** 2) * cg.uniform(.6, 1))
pts = pts * smooth(.2, .6, ISL)
cl = np.clip(pts * 1.6 + fblur(pts, 2.5 * K) * 1.2, 0, 1)
w_ = cl / np.maximum(np.maximum(cl, b[..., 3] / 255), 1e-3)
b[..., :3] = b[..., :3] * (1 - w_[..., None]) + np.array(hexc('#ffcf8a'), float) * w_[..., None]
b[..., 3] = np.maximum(b[..., 3], cl * 255)
save('bio.png', b, 'RGBA')

# ---- where the storms are thick, for lightning and the Benthane squalls
sm = np.zeros_like(fine)
for lo, la, r, s in STORMS:
    dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
    sm = np.maximum(sm, smooth(1.3, .6, np.sqrt((dlo / (r * 1.6)) ** 2 + ((LAT - la) / r) ** 2)))
m = np.zeros((H, W, 4))
m[..., :3] = 255
m[..., 3] = sm * 255
Image.fromarray(m.astype(np.uint8), 'RGBA').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, 'stormmask.png'))
with open(os.path.join(P.OUT, 'storms.txt'), 'w') as fh:
    for lo, la, r, s in STORMS:
        fh.write('%.5f %.5f %.5f\n' % (lo, la, r))

# ---- the Benthane squalls: "plumes of concentrated Benthane gas from the deeper layers ... would jettison themselves high into
# the sky as a result of enormous shifts in atmospheric pressure caused by the immense superstorms stirring beneath them" (p5).
# Drawn the way outbreaks on a giant planet look: fresh bright cloud welling up out of the storm and spreading downwind as a
# plume of the same cloud material as the bands, in the flow's coordinates, sheared by it. One map holds a plume beside each of
# four storms; the build reveals each with a growing mask, so the cloud spreads rather than a picture swelling.
pl = np.zeros((H, W, 4))
pa = np.zeros_like(LAT)
for i in range(4):
    lo, la, r, s = STORMS[i]
    dlo = np.angle(np.exp(1j * (LON - lo)))
    t = np.clip(dlo / (r * 7), 0, 1)  # 0 at the storm, 1 at the tail's end, downwind (east)
    # a tracer on the storm's own streamline: the swirled latitude wraps it into the storm's spiral at the head and draws it out
    # along the band downwind, widening and thinning as it goes
    across = (LATW - la) / (r * (.45 + .8 * t ** .7))
    tr = np.exp(-across ** 2) * smooth(-1.4 * r, .1 * r, dlo) * (1 - t) ** 1.3
    core = np.exp(-((dlo * math.cos(la)) ** 2 + (LAT - la) ** 2) / (r * .7) ** 2)  # where it wells up, in the storm's eye: broad, not a dot
    pa = np.maximum(pa, np.maximum(tr, core * .6))
wisp = fbm(X * 5 + 9, Y * 5, Z * 22, octaves=5) * .5 + .5  # streaks drawn out along the flow, like the bands' own
pa = pa * smooth(.2, .6, wisp + (pa - .4) * 1.0)  # fuller where it is thick, streaky at its edges
ph = fblur(pa * (.6 + .4 * wisp), 1.0 * K)
pl[..., :3] = lerpc(hexc('#e4dad8'), hexc('#fdf8f0'), np.clip((relief(ph, 14) - .85) / .3, 0, 1) * .6 + wisp * .4)
pl[..., 3] = np.clip(pa * .95, 0, .85) * 255
save('plumes.png', pl, 'RGBA')

lens()
# a gas giant's deep, scattering atmosphere: a wide soft terminator
sun(direction=(-.72, -.28, .64), soft=(.16, .8), night_color='#0a0610', night_alpha=.93, eased=True)
# dawn: "sunrises that light the entire world and all its clouds beautiful shades of orange and pink" - a warm band along the
# terminator, on the disc
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
sun_ = np.array([-.72, -.28, .64])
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
dn[..., 3] = np.clip((-.03 - lam) / .12, 0, 1) * (r2 < 1) * 255  # deep night only: the glowing algae never show in daylight
save('deepnight.png', dn, 'RGBA')
print('ok')
