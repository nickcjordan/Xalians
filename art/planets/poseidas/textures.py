"""Poseidas's maps for the living planet: a deep ocean over drowned continents (dark abyss, paler shelves where the
old land lies under the water, turquoise shallows round a scarce dotting of sandy islands), the planktonic soup tinting the
water along its currents and eddies, the algae blooms' material in the same currents, the storm clouds with their cyclones and
shadow, and the faint light of the underwater cities; then the lens and the sun (planetlib), the sun's glint on the water and a
deep-night mask.

Run from the repo root: python art/planets/poseidas/textures.py  (writes art/planets/poseidas/out/)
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
ONLY = set(sys.argv[1:]) or {'sea', 'clouds', 'night', 'disc'}  # stages to draw (all by default); a builder's shortcut while tuning
CACHE = os.environ.get('POSEIDAS_CACHE')  # optional folder to keep the swirled currents in between runs (never in out/)
SUN = (-.74, -.36, .52)  # a far, pale sun from the upper left: the terminator curves across the right of the disc


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def px_dist(n):
    a, b = np.gradient(n)
    return np.abs(n) / (np.sqrt(a * a + b * b) + 1e-6)


def axis(lo, la):
    return (math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la))


POLAR = smooth(.75, 1.2, np.abs(LAT))  # where an east-west stretch must ease off


def zs(z, iso, k):
    """Stretch noise east-west by scaling the sphere's z by k (against iso across), easing back to iso toward the poles: near a
    pole z hardly changes with latitude, so a full stretch there draws its features out into spokes pointing at the pole."""
    return z * (k + (iso - k) * POLAR)


def ang_to(lo, la):
    a = axis(lo, la)
    return np.arccos(np.clip(CX * a[0] + CY * a[1] + CZ * a[2], -1, 1))


# ---- the sea floor: "Poseidas once possessed significant landmass, including temperate continents ... climate change long ago
# caused the planet's sea level to rise, submerging most of its land and leaving only a small dotting of secluded islands" (p1).
# One height field: the drowned continents are broad shelves, their old high ground runs in broad swells ("vast island chains",
# p2) whose highest knolls still break the surface as small islands strung along them.
warp = fbm(*S(1.2), octaves=3)
warp2 = fbm(*S(3.1), octaves=3)  # a second, finer warp bends the contours so no stretch of coast runs straight
X, Y, Z = S(1.7)
cont = pct(fbm(X + warp * .6 + warp2 * .18, Y - warp * .5 - warp2 * .14, Z + warp * .3 + warp2 * .16, octaves=6), .5, 99.5)
shelf = smooth(.5, .68, cont)  # 1 on a drowned continent
X, Y, Z = S(3.6)
chain = fblur((1 - np.abs(rnoise(X + warp * .4, Y, Z - warp * .3, 3))) ** 2, 3 * K)  # the old ranges: broad swells, not lines
X, Y, Z = S(20)
knob = fbm(X, Y, Z, octaves=4) * .5 + .5  # the knolls along them
h = cont * .62 + chain * shelf * .2 + smooth(.45, .85, knob) * .16 * shelf * smooth(.4, .8, chain) + knob * .03
h = fblur(h, 1.4 * K)  # wide enough that no contour of the value noise runs straight
SEA = np.percentile(h, 99.95)  # only a fourteenth of a percent still stands above the water: "scarce"
# the coast broken by fine noise near the waterline, so no shore runs in straight facets
coastn = fblur(fbm(*S(48), octaves=3) * .006 + fbm(*S(110), octaves=2) * .0025, 1.2 * K)  # blurred: fine value noise draws straight facets
hn = h + coastn * smooth(SEA - .02, SEA, h)
land = np.clip(fblur(smooth(SEA, SEA + .003, hn), 1.8 * K), 0, 1) * .5  # half strength, so an island is a pale fleck in its lagoon; blurred enough to round off: islands a few map pixels across took the grid's diamond shape  # soft-edged, and the shallows show through the beach  # the islands
depth = np.clip((SEA - hn) / (SEA - np.percentile(h, 2)), 0, 1)  # 0 at the shore, 1 in the deepest abyss
reefn = fbm(*S(70), octaves=3) * .5 + .5
lagoon = fblur(smooth(.13, .0, depth + (reefn - .5) * .03) ** 1.7, 2.6 * K)  # the shallows round each island, fading out gradually
shoal = smooth(.22, .03, fblur(depth, 3 * K) + fblur(fbm(*S(9), octaves=4), 2 * K) * .045)  # rounded: no corners on the shallows  # the shallows over the old ranges
shelfw = smooth(.66, .2, fblur(depth, 4 * K) + fbm(*S(9), octaves=3) * .05)  # the drowned continents, their edges rounded and wavering

# ---- the currents: the planet's own flow, a few broad gyres and a field of eddies, densest where "the current from Poseidas's
# poles met with the planktonic soup of its more temperate and tropical oceans" (p4), at mid-latitudes. Everything in the water
# (its tone, the plankton, the blooms) is drawn in these swirled coordinates, so it all curls together.
er = np.random.default_rng(4)
BLOOMS = [(.75, .5), (2.95, -.46), (4.95, .42), (6.0, -.52)]  # (longitude, latitude): where the polar water meets the soup
ED = []
for i in range(54):
    la = er.uniform(-1.1, 1.1)
    ED.append(axis(er.uniform(0, 2 * math.pi), la) + (er.choice([-1, 1]) * er.uniform(2.0, 4.5), er.uniform(.04, .11)))
for lo, la in BLOOMS:  # the meeting waters curl hardest: eddies strung along the front
    for j in range(6):
        ED.append(axis(lo + er.normal(0, .22), la + er.normal(0, .07)) + (er.choice([-1, 1]) * er.uniform(3.5, 6.0), er.uniform(.04, .08)))
GYRES = [axis(1.8, .5) + (1.2, .55), axis(4.6, -.45) + (-1.1, .6), axis(3.2, .55) + (-1.0, .5), axis(.2, -.5) + (1.1, .55)]
cf = CACHE and os.path.join(CACHE, 'poseidas-currents.npy')
if cf and os.path.exists(cf):
    XC, YC, ZC = np.load(cf)
else:
    XC, YC, ZC = swirl(CX, CY, CZ, GYRES + ED)
    if cf:
        np.save(cf, np.stack([XC, YC, ZC]))

# ---- the water: deep navy in the abyss, blue over the drowned continents, turquoise over the shallows, the pale turquoise of
# lagoons round the islands; the floor's relief faintly seen through the shallower water. Its tone drifts with the currents.
tone = fbm(XC * 3.0, YC * 3.0, zs(ZC, 3.0, 5.0), octaves=5) * .5 + .5
col = lerpc(hexc('#071736'), hexc('#0c2a5a'), smooth(.25, .8, tone))  # the abyss
col = col + (lerpc(hexc('#0f3d78'), hexc('#175a93'), smooth(.3, .8, tone)) - col) * (shelfw * .85)[..., None]  # the drowned continents
col = col + (lerpc(hexc('#1c6a9e'), hexc('#2a88b0'), knob) - col) * (shoal * .75)[..., None]  # shallows over the old ranges
lag_c = lerpc(hexc('#1e6e9c'), hexc('#3f98aa'), smooth(.25, 1, lagoon))  # from the shelf's blue to a turquoise at the beach
reef = np.exp(-((depth - .03) / .014) ** 2) * smooth(.45, .8, reefn)  # a broken reef band offshore, never a ring
lag_c = lag_c * (1 + reef * .12)[..., None]
col = col + (lag_c - col) * (lagoon * .85)[..., None]  # lagoons and reefs
floor = np.clip(relief(fblur(h, 2 * K), 90), .85, 1.15)  # the sea floor, lit from the upper left, seen through the water
col *= (1 + (floor - 1) * (shoal * .8 + shelfw * .25))[..., None]
# the planktonic soup: "a vast planktonic soup that stretched hundreds of kilometers across" (p4), drifting in the temperate
# and tropical seas; the blue-green of its algae tints the water in patches drawn out along the currents
soup_p = smooth(.48, .72, fbm(XC * 2.0 + 5, YC * 2.0, zs(ZC, 2.0, 3.0), octaves=4) * .5 + .5)
fil = fbm(XC * 8 + 3, YC * 8, zs(ZC, 8, 12), octaves=5) * .5 + .5
soup = soup_p * smooth(.4, .75, fil) * smooth(1.15, .8, np.abs(LAT)) * (1 - lagoon)
soup = fblur(soup, .8 * K)
col = col + (lerpc(hexc('#1d6a78'), hexc('#2f8a86'), fil) - col) * (soup * .38)[..., None]
# the islands: "Scarce Sandy Islands": dull tan-grey sand, darker and wetter at the shore, with a little low scrub inland (the
# old "flora ... almost miraculously compatible", p2), under the same upper-left relief light as the sea floor
ih = np.clip((hn - SEA) / .01, 0, 1)
grit = fbm(*S(90), octaves=3) * .5 + .5
sand = lerpc(hexc('#8e8c80'), hexc('#aaa696'), smooth(.0, .5, ih) * (.6 + .4 * grit))
scrub = smooth(.35, .7, ih) * smooth(.5, .7, fbm(*S(40), octaves=3) * .5 + .5)
sand = sand + (np.array(hexc('#5f6550'), float) - sand) * (scrub * .55)[..., None]
sand *= np.clip(relief(fblur(hn, 2.2 * K) + fblur(grit, .6 * K) * .0012, 90), .95, 1.05)[..., None]  # barely shaded: a few pixels lit on one half and dark on the other read as a faceted diamond
col = col + (sand - col) * land[..., None]
col += (fbm(*S(60), octaves=2) * 2.5)[..., None]  # a fine grain of wave texture, under a level a viewer can name
if 'sea' in ONLY:
    save('sea.png', col, 'RGB')

# ---- the blooms: "a supermassive toxic algae bloom" where the polar current meets the soup (p4), "an algae bloom so large it
# could be seen from space" (p11), and since then "occasional smaller blooms" (p5). The material is the soup's own: milky
# blue-green water drawn into the same eddies and filaments, far denser. One map holds a bloom at each meeting of the waters;
# the build opens a growing window onto each in turn, so the bloom spreads through the currents rather than a picture swelling.
if 'sea' in ONLY:
    # each bloom its own shape: drawn out east-west along the current, tilted and sized differently, its streaks from its own
    # slice of the noise (so no two repeat the same swirl)
    rag = fbm(XC * 4 + 2, YC * 4, ZC * 4, octaves=4)  # its edge frays along the same currents
    LOOK = [(.78, .15, .25, 0), (.62, .19, -.3, 1), (.9, .13, .1, 2), (.55, .2, -.15, 3)]  # half-length, half-width, tilt, seed
    ba = np.zeros_like(LAT)
    for (lo, la), (a_, b_, tilt, sd) in zip(BLOOMS, LOOK):
        dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
        dla = LAT - la - dlo * tilt
        e = np.sqrt((dlo / a_) ** 2 + (dla / b_) ** 2) + rag * .55
        env = smooth(1.25, .0, e) ** 2.2  # fades out into the blue, no outline
        near = env > .002
        o = 17.3 * sd
        f2 = smooth(.66, .99, 1 - np.abs(fbm(XC[near] * (4.5 + sd * .6) + o, YC[near] * (4.5 + sd * .6), zs(ZC, 5, 8)[near] + o, octaves=5))) ** 1.5
        f3 = (1 - np.abs(fbm(XC[near] * 13 + o, YC[near] * 13, zs(ZC, 13, 20)[near], octaves=3))) ** 6
        bd = smooth(.45, .8, fbm(XC[near] * 3 + 7 + o, YC[near] * 3, zs(ZC, 3, 5)[near], octaves=5) * .5 + .5)
        v = np.zeros_like(LAT)
        strength = smooth(.2, .8, fbm(XC[near] * 2.5 + o, YC[near] * 2.5, ZC[near] * 2.5, octaves=3) * .5 + .5)  # colour strength varies along it
        v[near] = env[near] * np.clip(bd * .3 + f2 * (.55 + .45 * strength) + f3 * .4 * strength, 0, 1)  # bright swirls along its filaments, like a plankton bloom seen from orbit; still no solid core (it read as a flat leaf)
        ba = np.maximum(ba, v)
    ba = ba * (1 - land)
    ba = np.clip(fblur(ba, 1.2 * K) * .6 + fblur(ba, 3.5 * K) * .45, 0, 1)  # soft filaments inside a softer haze of colour  # soft filament edges: colour in the water, not paint on it
    b = np.zeros((H, W, 4))
    dense = smooth(.35, 1.0, ba)
    b[..., :3] = lerpc(hexc('#3fb0aa'), hexc('#cfe4c0'), dense)  # milky: a pale algal teal, chalky olive where thickest, lighter than the sea so it reads by brightness, not hue alone
    b[..., 3] = np.clip(ba * 1.8, 0, .9) * 255  # strong enough to see at a glance: at half strength nobody could find a bloom
    save('bloom.png', b, 'RGBA')
    # where the sun's glint may show: open water, roughened by slicks and wind lanes that follow the currents, dimmer over the
    # reefs, nothing on the islands (a luminance mask, so opaque grey); and the blooms as a dark layer that dims it further while
    # one is open (milky water scatters the light instead of mirroring it)
    slick = fbm(XC * 16 + 3, YC * 16, zs(ZC, 16, 28), octaves=4) * .5 + .5
    wind = fbm(XC * 6 + 1, YC * 6, zs(ZC, 6, 30), octaves=4) * .5 + .5  # long wind lanes
    gs = (1 - land) * (1 - lagoon * .5) * (.12 + .88 * smooth(.25, .8, slick * .55 + wind * .45))
    Image.fromarray((np.clip(gs, 0, 1) * 255).astype(np.uint8), 'L').convert('RGB').resize((256, 128), Image.LANCZOS).save(os.path.join(P.OUT, 'glintsea.png'))
    bd = np.zeros((H, W, 4))
    bd[..., 3] = np.clip(ba * 1.6, 0, .85) * 255
    Image.fromarray(bd.astype(np.uint8), 'RGBA').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, 'bloomdark.png'))
    with open(os.path.join(P.OUT, 'blooms.txt'), 'w') as fh:
        for lo, la in BLOOMS:
            fh.write('%.5f %.5f\n' % (lo, la))

# ---- the weather: "intense storms and hurricanes, with frequent season changes spurring ravaging cyclones, ferocious squalls"
# (p9), and "a vicious storm season in Poseidas's distant polar regions" (p4). Hurricanes are spiral bands of cloud round a
# small clear eye; the storm tracks toward the poles are crowded with lows whose cloud curls in comma shapes; the subtropics are
# clearer, so the sea shows. All of it one cloud: the same noise, winds and light, the hurricanes only wind it tighter.
# hurricanes at different stages: (lon, lat, turn, size, eye, winding, overcast, side the main band trails from)
CYC = [(1.4, .3, 1, .24, .85, 1.5, .3, 2.2),  # mature: a small eye, the band wound in tight
       (3.9, -.26, -1, .3, .0, 1.0, .12, 4.1),  # forming: loose, no eye yet, mostly one long band
       (5.6, .22, 1, .18, .25, 1.2, .2, .9)]  # young
cr = np.random.default_rng(9)
LOWS = []
for i in range(10):
    la = cr.choice([-1, 1]) * cr.uniform(.8, 1.15)
    LOWS.append((cr.uniform(0, 2 * math.pi), la, (1 if la > 0 else -1) * cr.uniform(1.6, 2.4), cr.uniform(.1, .16)))
if 'clouds' in ONLY or 'night' in ONLY:
    X, Y, Z = swirl(CX, CY, CZ, [axis(lo, la) + (s, r * 1.5) for lo, la, s, r in LOWS])  # the hurricanes wind nothing: see below
    wv = fbm(X * 2 + 9, Y * 2, Z * 2, octaves=3)
    c1 = fbm(X * 3.2 + wv * .6, Y * 3.2 - wv * .5, zs(Z, 3.2, 5.0), octaves=7, gain=.55) * .5 + .5  # drawn out east-west by the winds
    c2 = fbm(X * 14 + 4, Y * 14, zs(Z, 14, 18), octaves=4) * .5 + .5  # cells and tufts
    alat = np.abs(LAT)
    cover = (.06 * np.exp(-(LAT / .12) ** 2)  # a broken line of cloud on the equator
             - .12 * np.exp(-((alat - .42) / .16) ** 2)  # clear subtropics
             + .08 * np.exp(-((alat - 1.0) / .2) ** 2)  # the storm tracks toward the poles
             + .05 * smooth(1.2, 1.45, alat))  # the polar storms
    dens = c1 + cover + (c2 - .5) * .3
    eye = np.ones_like(LAT)
    # the hurricanes, in two layers. The spiral is only a density envelope in the storm's own polar coordinates (a log spiral:
    # density a function of r and theta - a*log r): a dense ring of overcast round a soft clear eye, two or three bands tapering
    # and thinning outward, one side heavier. The texture is lumpy cumulus sampled on the unwarped sphere, the same cells as the
    # rest of the cloud, multiplied in: it is never wound, so it stays billowy and the spiral is carried only by where it lies.
    cu = fbm(CX * 30 + 3, CY * 30, CZ * 30, octaves=5) * .5 + .5
    cu2 = fbm(CX * 70 + 7, CY * 70, CZ * 70, octaves=3) * .5 + .5
    lumps = smooth(.2, .9, fblur((cu * .75 + cu2 * .25).astype(np.float32), 2.6 * K))  # soft and low in contrast: strong lumps made the storms look like cotton balls with holes  # blurred in float: value noise thresholded raw read as faceted, low-poly cells
    stormA = np.zeros_like(LAT)
    for lo, la, t, r, eyew, wind, cdow, side in CYC:
        a3 = np.array(axis(lo, la))
        e1 = np.cross(a3, [0, 0, 1.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(a3, e1)
        d = ang_to(lo, la) / r
        th = np.arctan2(CX * e2[0] + CY * e2[1] + CZ * e2[2], CX * e1[0] + CY * e1[1] + CZ * e1[2])
        nb = 2 if eyew < .3 else 3
        u = th - t * wind * np.log(d + .05)
        bands = smooth(.42, .92, .5 + .5 * np.cos(nb * u + (lumps - .5) * 1.0))
        bands = bands ** (1 + d * .6)  # thinner as they go out
        bands = bands * smooth(3.6, .6, d) * smooth(.2, .6, d)
        lop = .5 + .5 * np.cos(th - side)  # one side heavier
        ring = smooth(1.15 if eyew > .3 else .9, .3, d) * (1 if eyew > .3 else smooth(-.2, .5, d) * .6 + .4)
        env = np.clip(ring * (.75 + .25 * lop) + bands * (.35 + .65 * lop), 0, 1)
        # the storm's own cover, soft at every edge: the envelope times the lumps, not a threshold of them, so the bands feather
        # out into tufts instead of ending in a rope's edge
        stormA = np.maximum(stormA, np.clip(env * (.75 + .35 * lumps) * (1.05 + cdow), 0, 1) ** 1.1)
        quiet = smooth(2.8, 1.3, d)  # the base cloud gives way round the storm, so the spiral is what shows
        dens = dens * (1 - quiet * .3) + (env * .22 + ring * cdow * 1.2) * (.5 + .5 * lumps)  # colour: the ring brightest
        eye = eye * (1 - smooth(.2, .05, d) * eyew * .55)  # a thin-clouded eye a little wider: fully clear, with the cloud's shadow in it, it read as a black pinhole
    for lo, la, s, r in LOWS:
        dens = dens + smooth(1.3, .2, ang_to(lo, la) / r) * .08
    ca = np.maximum(smooth(.47, .78, dens), stormA) * eye
    ca = np.clip(fblur(ca, .5 * K), 0, 1)
    ch = fblur(dens * (.7 + .3 * eye), .9 * K)
    shade = np.clip(relief(ch, 9), .88, 1.1)  # gentle: steep shading split the overcast into flat grey planes
if 'clouds' in ONLY:
    c = np.zeros((H, W, 4))
    c[..., :3] = lerpc(hexc('#aebdd4'), hexc('#f5f8fc'), smooth(.55, .95, np.minimum(dens, np.percentile(dens, 97)))) * shade[..., None]  # storms no whiter than other thick cloud
    c[..., 3] = np.clip(ca * 1.05, 0, .95) * 255
    save('clouds.png', c, 'RGBA')
    # their shadow on the sea, cast down and to the right (the sun is upper left)
    sh = np.roll(np.roll(ca, int(5 * K), axis=1), int(3 * K), axis=0)
    s_ = np.zeros((H, W, 4))
    s_[..., :3] = hexc('#020814')
    s_[..., 3] = np.clip(fblur(sh, 3.5 * K) * .3, 0, 1) * 255  # soft: a thin streak of cloud must not draw a dark arc on the sea
    Image.fromarray(s_.astype(np.uint8), 'RGBA').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, 'cloudshadow.png'))  # soft: half a map is plenty
# ---- the night: "its underwater cities now serve as centers of commerce and science" (p12), built "deeper and deeper beneath
# the ocean" (p11). Light from cities under the sea reaches the surface faint and spread: a soft blue-green glow over the shelves
# where the old rigs stood, no points.
if 'night' in ONLY:
    # a few faint settlements strung along the drowned shelves' edges, each a scatter of small lights joined by threads along the
    # shelf break; the water spreads each light and the sea's own texture breaks it, so no single lamp shows
    ci = np.random.default_rng(12)
    on_shelf = smooth(.3, .6, shelfw) * smooth(.98, .75, shelfw) * (1 - lagoon)
    cand = np.argwhere((on_shelf[::4, ::4] > .6) & (np.abs(LAT[::4, ::4]) < 1.0)) * 4
    pts = np.zeros_like(LAT)
    sites = []
    for k in range(12):
        v, u = cand[ci.integers(len(cand))]
        sites.append((LON[v, u], LAT[v, u]))
        for j in range(ci.integers(6, 14)):
            v2 = int(np.clip(v + ci.normal(0, 6 * K), 0, H - 1))
            u2 = int(u + ci.normal(0, 10 * K)) % W
            pts[v2, u2] = max(pts[v2, u2], ci.uniform(.25, .8))
    near = np.zeros_like(LAT)
    for lo, la in sites:
        dlo = np.angle(np.exp(1j * (LON - lo))) * math.cos(la)
        near = np.maximum(near, np.exp(-(dlo ** 2 + (LAT - la) ** 2) / .035 ** 2))
    thread = np.exp(-((shelfw - .55) / .06) ** 2) * near * smooth(.4, .7, fbm(*S(26), octaves=3) * .5 + .5) * .25
    pts = fblur(pts, 1.4 * K)
    pts = pts / max(np.percentile(pts[pts > 1e-4], 99.9), 1e-6)
    texn = fbm(XC * 20, YC * 20, zs(ZC, 20, 26), octaves=3) * .5 + .5
    gl = (fblur(pts, 4.5 * K) * 2.2 + fblur(thread, 3 * K) * .4)  # each settlement a soft glow under the water, no points * (.45 + .55 * texn) * (1 - land)
    gl = np.clip(gl / np.percentile(gl[gl > .01], 99.7), 0, 1)
    g = np.zeros((H, W, 4))
    g[..., :3] = hexc('#e6e2cc')  # one warm-white colour (teal read as bloom): the shape is all in its alpha
    g[..., 3] = np.clip(gl * .42, 0, .34) * 255
    Image.fromarray(g.astype(np.uint8), 'RGBA').resize((1024, 512), Image.LANCZOS).save(os.path.join(P.OUT, 'cities.png'))

if 'disc' in ONLY:
    lens()
    sun(direction=SUN, soft=(.1, .52), night_color='#020610', night_alpha=.95, eased=True)
    N = 512
    yy, xx = np.mgrid[0:N, 0:N]
    xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
    r2 = xn * xn + yn * yn
    zn = np.sqrt(np.clip(1 - r2, 0, 1))
    s3 = np.array(SUN, float)
    s3 /= np.linalg.norm(s3)
    lam = xn * s3[0] + yn * s3[1] + zn * s3[2]
    # the sun's glint on the water: where the surface faces halfway between the sun and the viewer, a soft broad sheen with a
    # brighter heart; the waves spread it, so it is wide and never a point
    hv = s3 + np.array([0, 0, 1.0])
    hv /= np.linalg.norm(hv)
    nh = np.clip(xn * hv[0] + yn * hv[1] + zn * hv[2], 0, 1)
    core = nh ** 110 * .2  # a gentle peak, wide: the waves spread the sun's image into a lobe, never a shape
    halo = nh ** 28 * .2 + nh ** 8 * .05  # the broad sheen round it
    gl_ = (core + halo) * smooth(.0, .3, lam) * (r2 < 1)
    gi = np.zeros((N, N, 4))
    gi[..., :3] = lerpc(hexc('#c8dcf4'), hexc('#fff3d6'), np.clip(nh ** 60 * 1.2, 0, 1))  # warm towards the peak, cooler sheen
    gi[..., 3] = np.clip(gl_, 0, 1) * 255
    save('glint.png', gi, 'RGBA')
    dn = np.zeros((N, N, 4))
    dn[..., :3] = 255
    dn[..., 3] = np.clip((.0 - lam) / .16, 0, 1) * (r2 < 1) * 255  # deep night only: the cities' faint glow never shows by day
    save('deepnight.png', dn, 'RGBA')
    # the night side for the limb's dark stroke, carried past the disc's edge (the kit's night mask stops at the edge in hard
    # pixels, which stepped the stroke into a dotted line round the limb)
    lm = np.zeros((N, N, 4))
    lm[..., :3] = 255
    lm[..., 3] = np.clip(1 - smooth(-.1, .42, lam) * 1.3, 0, 1) * 255
    save('limbnight.png', lm, 'RGBA')
    # the lit side for the air's glow outside the disc, also carried past the edge, so the glow fades out with the light
    # instead of leaving a lit sliver beside the night limb
    ld = np.zeros((N, N, 4))
    ld[..., :3] = 255
    xg, yg = xn * 1.1, yn * 1.1  # this one spans 1.1 radii, to reach the glow outside the disc
    lam2 = xg * s3[0] + yg * s3[1] + np.sqrt(np.clip(1 - xg * xg - yg * yg, 0, 1)) * s3[2]
    ld[..., 3] = smooth(-.12, .3, lam2) * 255
    save('limbday.png', ld, 'RGBA')

print('ok')
