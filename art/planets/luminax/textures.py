"""Luminax's maps for the living planet. The world is tidally locked to its twin suns, so its ground never turns under the light:
the day face, the terminator and the night face are fixed places on the map, and the ground's light (both suns' Lambert light
and their glints on the glassy flora and the solar farms) is baked into it. Only the weather and the light move.

Maps: the ground (dry scorched plains, patchy grassland, pearly flora oases, silver solar-farm grids, ION-9 blast zones, the
smooth wind-scoured night side with its still oceans), the prismatic shimmer on the canopies and the moving window that plays
over it, the hot-air streaks and the storm deck the winds carry to the dark side, the ION-9 misfires' light on the ground; then
the lens and the twin suns' light on the disc (a two-colored terminator).

Run from the repo root: python art/planets/luminax/textures.py  (writes art/planets/luminax/out/)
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
    """A float blur that wraps east to west (wblur rounds to 8 bits, and shading a rounded height field terraces it)."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def save_small(name, arr, mode, n=160):
    """A smooth screen-space overlay, stored small (the browser scales it up smoothly): a fifth of the bytes."""
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode).resize((n, n), Image.LANCZOS).save(os.path.join(P.OUT, name))


def norm(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


# ---- the twin suns, fixed in the sky of a tidally locked world: a white-gold sun and, a little apart, a blue-white one
SUN_A = norm((-.72, -.28, .64))
SUN_B = norm((-.60, -.44, .66))
COL_A, COL_B = np.array(hexc('#ffe2b0'), float), np.array(hexc('#d4e2ff'), float)
LON0 = math.pi  # the map longitude at the disc's center (build.py shifts the ground a quarter turn so the map's wrap is out of sight)

# where every map point sits on the disc (the viewer looks along -z; screen y runs down, as the map's latitude does)
lo_ = LON - LON0
VX, VY, VZ = np.cos(LAT) * np.sin(lo_), np.sin(LAT), np.cos(LAT) * np.cos(lo_)
LAM_A = VX * SUN_A[0] + VY * SUN_A[1] + VZ * SUN_A[2]
LAM_B = VX * SUN_B[0] + VY * SUN_B[1] + VZ * SUN_B[2]
LAM = (LAM_A + LAM_B) / 2
INS = np.clip(LAM_A, 0, None) * .5 + np.clip(LAM_B, 0, None) * .5  # how hard the suns beat down
LIT = smooth(-.14, .2, LAM)  # the day face (1) against the night face (0): the land's character changes across the terminator
NIGHT = smooth(-.02, -.3, LAM)  # well into the night


def site(xn, yn):
    """A place on the disc (screen units of the radius) as map longitude and latitude."""
    la = math.asin(yn)
    return LON0 + math.asin(xn / math.cos(la)), la


def gdist(lo, la):
    v = (math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la))
    return np.arccos(np.clip(CX * v[0] + CY * v[1] + CZ * v[2], -1, 1))


def px_dist(n):
    """How far, in map pixels, a point lies from the zero line of a noise field: lines of even width."""
    gy_, gx_ = np.gradient(n)
    return np.abs(n) / (np.sqrt(gx_ * gx_ + gy_ * gy_) + 1e-6)


# ---- the ground's shape: broad uplands and lowlands, long river valleys cut into the plains, a few scarps; on the night face
# the same land worn "into a featureless, smooth surface dotted with lifeless oceans" (p1)
warp = fbm(*S(1.4), octaves=3)
X, Y, Z = S(2.2)
base = pct(fbm(X + warp * .45, Y - warp * .35, Z + warp * .2, octaves=5), .5, 99.5)
X, Y, Z = S(6.0)
ridge = ridged(X + warp * .3, Y, Z, octaves=3)
fine = fbm(*S(26), octaves=3) * .5 + .5
smooth_base = fblur(base, 7 * K)
SEA = np.percentile(smooth_base, 24)
ocean = smooth(SEA + .015, SEA - .02, smooth_base) * NIGHT  # still water in the night face's basins
UP = np.percentile(base, 66)
upland = smooth(UP - .06, UP + .16, fblur(base, 4 * K))
# river valleys: dry watercourses that still carry a green fringe, wandering down off the uplands; main valleys and tributaries
cw = fbm(*S(3.5), octaves=3) * .22
X, Y, Z = S(1.7)
d1 = px_dist(rnoise(X + warp * .5 + cw, Y - warp * .4, Z + cw, 31))
X, Y, Z = S(4.0)
d2 = px_dist(rnoise(X + cw, Y + warp * .3, Z - cw, 32))
low = smooth(UP + .05, UP - .15, base)
POLE = smooth(1.25, 1.05, np.abs(LAT))  # the map's rows crowd at the poles, where a line measured in pixels smears
vgate = smooth(.3, .55, pct(fbm(*S(2.3), octaves=3), 0, 100))  # the valleys run in long reaches and die out, never closing into loops
valley = (np.exp(-(d1 / (3.2 * K)) ** 2) + np.exp(-(d2 / (1.6 * K)) ** 2) * .5) * low * vgate * POLE
fringe = (np.exp(-(d1 / (14 * K)) ** 2) + np.exp(-(d2 / (7 * K)) ** 2) * .5) * low * smooth(.3, .7, vgate + .2) * POLE  # the green either side
# scarps: a few long cliff lines where the land steps up, sharp and directional, the only bold relief
X, Y, Z = S(1.2)
sc_n = rnoise(X + warp * .3, Y, Z - warp * .2, 41)
sc_gate = smooth(.45, .7, pct(fbm(*S(1.9), octaves=2), 0, 100))
step = smooth(-.05, .05, sc_n)  # the land on one side stands higher
scarp_line = np.exp(-(px_dist(sc_n) / (2.4 * K)) ** 2) * sc_gate * POLE
h = base * .55 + upland * .14 + ridge * .05 * upland - valley * .03  # the uplands' edges are the escarpments
h = h * LIT + smooth_base * .5 * (1 - LIT)
bb = fblur(base, 2 * K)
PAN = np.percentile(bb, 3)
pan = fblur(smooth(PAN + .04, PAN - .02, bb), 2 * K) * LIT  # dry salt flats in the lowest basins

# ---- the blast zones: "Entire land masses have been decimated" by ION-9's misfires, "the sun-scorched blast zones left behind"
# (p12, p13). Ground fused by concentrated sunlight along the beam's track: a narrow glassy dark heart on the track, darker
# streaks radiating out across it, ragged edges; three, the ones the misfires keep striking (build.py)
STRIKES = [  # screen position, radius (radians), sweep direction (radians, screen), sweep length (in radii)
    ((-.6, .1), .09, .5, 2.6),
    ((-.12, .4), .1, -.4, 2.6),
    ((.08, -.48), .08, -.9, 2.6),
]
scorch = np.zeros_like(LAT)
glass = np.zeros_like(LAT)
TRACKS = []
TRACKGEO = []
for (xy, r, dirn, ln) in STRIKES:
    lo, la = site(*xy)
    hl = r * ln / 2
    p0 = (lo - math.cos(dirn) * hl / math.cos(la), la - math.sin(dirn) * hl)
    p1 = (lo + math.cos(dirn) * hl / math.cos(la), la + math.sin(dirn) * hl)
    TRACKS.append((p0, p1, r))
    dx = np.angle(np.exp(1j * (LON - p0[0]))) * math.cos(la)
    dy = LAT - p0[1]
    ex, ey = (p1[0] - p0[0]) * math.cos(la), p1[1] - p0[1]
    el = math.hypot(ex, ey)
    traw = (dx * ex + dy * ey) / (el * el)
    t = np.clip(traw, 0, 1)
    perp = (dx * ey - dy * ex) / el
    wob = r * (.16 * np.sin(t * 2 * math.pi * 1.3 + lo * 5) + .12 * fbm(t * 6 + lo, la * 3, 1.7, octaves=3))  # the beam wandered as the panels shifted
    ds = np.sqrt(((traw - t) * el) ** 2 + (perp - wob) ** 2)
    TRACKGEO.append((ds, r))
    rays = smooth(.0, .6, fbm(traw * 5 + lo * 3, np.abs(perp - wob) / r * .5, la * 7, octaves=3))  # streaks running out across the track
    edge = 1 + .6 * fbm(dx / r * 1.6 + lo, dy / r * 1.6, 2.3, octaves=4)
    dstr = np.sqrt(((traw - t) * el) ** 2 + perp ** 2)  # from the straight line of the track
    patch = smooth(.35, .6, fbm(dx / r * 2.2 + lo * 3, dy / r * 2.2, 4.1, octaves=4) * .5 + .5)  # fused in patches, not one band
    heart = smooth(.9, .25, dstr / (r * .7) * edge) * (.35 + .65 * patch)
    burn = np.maximum(heart, (.4 + .6 * rays) * smooth(2.2, .5, ds / r * edge) * smooth(1.25, .9, traw) * smooth(-.25, .1, traw) * .8)
    scorch = np.maximum(scorch, burn)
    glass = np.maximum(glass, heart)

# ---- the day face: "a dry, sweltering landscape" (p1) with "patchy grasslands and short, scattered vegetation" (p2). Broad
# regions of different ground: pale grassland on the plains, darker scrub in long belts, bare rust-ochre uplands with darker rock
# on their crests, green fringes along the valleys
X, Y, Z = S(1.5)
belt = fbm(X * 1.0 + warp * .6, Y * 1.0, Z * 2.4, octaves=4)  # stretched east-west: belts, not spots
scrub = smooth(.55, .78, pct(belt, 0, 100)) * (1 - upland) * LIT
X, Y, Z = S(5.5)
grassn = fbm(X + warp * .4, Y, Z - warp * .3, octaves=4) * .5 + .5
mott = (fine - .5) * .5 + (grassn - .5) * .5  # what little mottle there is
plains = lerpc(hexc('#cdb47a'), hexc('#dcc690'), smooth(.3, .7, grassn))  # pale straw grassland
uplands = lerpc(hexc('#b07a52'), hexc('#c8986a'), smooth(.2, .8, ridge * .6 + fine * .4))  # bare rust-ochre
uplands = uplands * (1 - smooth(.55, .85, ridge) * .18)[..., None]  # darker rock along the crests
col = plains + (uplands - plains) * (upland * .85)[..., None]
col = col + (lerpc(hexc('#7e7246'), hexc('#8e8050'), grassn) - col) * (scrub * .8)[..., None]  # scrub belts
col = col + (np.array(hexc('#6e7444'), float) - col) * (np.clip(fringe, 0, 1) * .55 * (1 - upland * .6))[..., None]  # green along the valleys
col = col + (np.array(hexc('#5a6236'), float) - col) * (np.clip(valley, 0, 1) * .6)[..., None]  # the valley floors: a darker green thread
col = col + (lerpc(hexc('#d8caa8'), hexc('#e4d6b8'), fine) - col) * (pan * .55)[..., None]  # salt flats
col = col * (1 + mott * .16)[..., None]

# ---- the oases: "Oases of uniquely translucent and alabaster white flora ... pearly and glassy hues" with "strange,
# crystalline leaves" (p6): large, coherent regions of pearly canopy, gathered along the valleys where water lies under the plains
X, Y, Z = S(2.6)
oas_f = fbm(X - warp * .5, Y + warp * .3, Z, octaves=4) + np.exp(-(d1 / (60 * K)) ** 2) * .12 * low
OAS = np.percentile(oas_f[LIT > .5], 88)
oas = smooth(OAS - .06, OAS + .08, oas_f + (fine - .5) * .08) * LIT * (1 - pan) * smooth(.4, .05, scorch) * (1 - upland * .7)
oas = fblur(oas, 2.0 * K)
clump = fbm(*S(30), octaves=2) * .5 + .5
pearl = lerpc(hexc('#ccc8bc'), hexc('#e2ded2'), smooth(.25, .85, clump))
tint = fbm(*S(9), octaves=3)  # a faint mother-of-pearl drift: rose, gold, ice blue
pearl = pearl + np.stack([tint * 10, tint * 2, -tint * 10], -1)
col = col + (pearl - col) * (oas * .42)[..., None]  # pale but part of the ground: at .68 they read as white smudges

# ---- the solar farms: "massive solar farms so large they could be seen as great shining silver grids from space" (p8). An
# albedo pattern laid over the plains, not a shape: dark, faintly bluish panel fields on the world's grid of longitude and
# latitude, their extent irregular and fading into the grassland, and shining where the suns' glint falls on them
X, Y, Z = S(2.0)
farmn = fbm(X + 5 + warp * .3, Y, Z, octaves=4)
FARM = np.percentile(farmn[LIT > .5], 82)
farm = smooth(FARM - .02, FARM + .12, farmn) * LIT * smooth(.15, .45, LAM) * (1 - upland) * (1 - oas) * smooth(.3, .05, scorch) * smooth(1.0, .8, np.abs(LAT))
farm = farm * (.6 + .4 * smooth(.3, .6, fbm(*S(14), octaves=2) * .5 + .5))  # fields here and there not built
CU, CV = 2 * math.pi / 620, math.pi / 400  # one field: about 3.3 by 2.6 map pixels
fu, fv = (LON / CU) % 1.0, ((LAT + math.pi / 2) / CV) % 1.0
iu, iv = np.floor(LON / CU), np.floor((LAT + math.pi / 2) / CV)
hsh = (np.sin(iu * 12.9898 + iv * 78.233) * 43758.5453) % 1.0
gap = smooth(.18, .0, np.minimum(fu, fv))  # the pale line between fields
panel = lerpc(hexc('#5c6676'), hexc('#717a88'), hsh * .5 + fine * .5)
panel = panel + (np.array(hexc('#b8b0a0'), float) - panel) * (gap * .14)[..., None]
col = col + (panel - col) * (farm * .62)[..., None]

# blast zones over everything they burned
seared = lerpc(hexc('#7c5e48'), hexc('#9a7a5e'), fine)
col = col + (seared - col) * (scorch * (1 - glass) * .45)[..., None]
col = col + (lerpc(hexc('#5a4a3c'), hexc('#76604a'), smooth(.2, .8, fine + ridge * .3)) - col) * (fblur(glass, 1.5 * K) * .35)[..., None]  # fused glass, soft: dark streaks read as scribbles

# ---- the dusk band and the night face: the wind's work, "the laws of thermodynamics forces hot air to rapidly surge from one
# end of the world to the other. These intense winds have over time eroded the dark side" (p1): streaks scoured along the wind
# (east), then a smooth grey plain and still dark seas
X, Y, Z = S(3.0)
scour = fbm(X * 1.0, Y * 1.0, Z * 14.0, octaves=5) * .5 + .5  # stretched along the latitude lines: the wind blows east
dusk = smooth(.22, .02, LAM) * smooth(-.32, -.08, LAM)
plain = lerpc(hexc('#7c7684'), hexc('#a59ea6'), smooth(.25, .85, smooth_base + scour * .3))
night_col = plain + (lerpc(hexc('#141c2a'), hexc('#24303e'), smooth(.0, .6, scour)) - plain) * ocean[..., None]
col = col * LIT[..., None] + night_col * (1 - LIT)[..., None]
col = col * (1 + (scour - .5) * .22 * dusk)[..., None]

# ---- light: low relief (the land is carried by its pattern), the scarps the one bold relief; both suns' light, brightest under
# them; one broad, soft twin glint, broken by the ground's own sheen: the glassy canopies, the panels, the fused glass catch it
hs = fblur(h, 1.0 * K)
col *= np.clip(relief(hs, 14 * LIT + 2), .78, 1.22)[..., None]
cliff = fblur(scarp_line, .6 * K)
gy_, gx_ = np.gradient(fblur(step, 1.2 * K))
face = np.clip((gx_ * .55 + gy_ * .45) * 60 * K, -1, 1)  # which way the cliff faces the light
col *= (1 + face * cliff * .2 * LIT * 0)[..., None]  # (a sharp cliff line read as a ruled stroke; the step's own relief carries it)
col *= (.9 + .2 * smooth(.1, .9, INS))[..., None]
HA, HB = norm(SUN_A + [0, 0, 1]), norm(SUN_B + [0, 0, 1])
front = VZ > 0
specA = np.clip(VX * HA[0] + VY * HA[1] + VZ * HA[2], 0, 1) ** 22 * front
specB = np.clip(VX * HB[0] + VY * HB[1] + VZ * HB[2], 0, 1) ** 22 * front
X, Y, Z = S(8)
sheen = smooth(.35, .85, fbm(X, Y, Z * 3, octaves=3) * .5 + .5)  # the glassy ground's sheen, broken up
gl = (oas * .25 + farm * .9 + glass * .7 + pan * .2 + .06) * (.4 + .6 * sheen) * LIT
col = col + (specA * .2)[..., None] * COL_A * gl[..., None] + (specB * .17)[..., None] * COL_B * gl[..., None]
col += (fine - .5)[..., None] * 3
save('ground.png', col, 'RGB')
grass = scrub
if os.environ.get('LUMINAX_DEBUG'):  # masks for the builder's own look, not used by build.py
    for nm_, a_ in (('oas', oas), ('farm', farm), ('valley', valley), ('fringe', fringe), ('scorch', scorch), ('upland', upland), ('scarp', scarp_line), ('scrub', scrub)):
        Image.fromarray((np.clip(a_, 0, 1) * 255).astype(np.uint8), 'L').resize((1024, 512)).save(os.path.join(P.OUT, 'debug-%s.png' % nm_))

# ---- the prismatic shimmer: "Their prism-like structure refracting the intense light ... These prismatic canopies of
# gem-shaped plant-life soon began refracting so much of the light spectrum back into the atmosphere that Luminax's entire sky was
# lit up in a perpetual rainbow" (p6). The canopies' own facets, split into soft pastel hues and lying only on the oases (a
# little on the farms' glass); the build plays a slowly drifting window over it, so the colors come and go like light on glass
X, Y, Z = S(40)
facet = fbm(X, Y, Z, octaves=2) * .5 + .5
hue = (fbm(*S(7), octaves=3) * .9 + facet * .5 + LON / (2 * math.pi) * 3) % 1.0
spec = np.stack([.5 + .5 * np.cos(2 * math.pi * (hue + o)) for o in (0, .33, .67)], -1) * 255
pr = np.zeros((H, W, 4))
pr[..., :3] = spec * .42 + 255 * .58  # pastel: the colors of light, not of paint
pr[..., 3] = np.clip(oas * smooth(.3, .8, facet) * .3 + farm * .08, 0, 1) * LIT * 255
save('prism.png', pr, 'RGBA')
gm = smooth(.5, .8, fbm(*S(5), octaves=3) * .5 + .5)  # the window: soft patches that drift over the canopies
Image.fromarray((gm * 255).astype(np.uint8), 'L').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, 'glintmask.png'))

# ---- the hot wind: thin heat-hazed streaks blowing off the day face, fast and high
X, Y, Z = S(2.4)
w1 = fbm(X, Y, Z * 2, octaves=3)
st = fbm(X * 1.2 + w1, Y * 1.2 - w1, Z * 16 + w1 * 2, octaves=6) * .5 + .5
sa = fblur(smooth(.6, .85, st), 1.5 * K) * .15
s_ = np.zeros((H, W, 4))
s_[..., :3] = lerpc(hexc('#f2e6d0'), hexc('#fffaf0'), smooth(.5, .9, st))
s_[..., 3] = sa * 255
save('streaks.png', s_, 'RGBA')

# ---- the storm deck: "freakish weather patterns on the 'dark side' of the planet" and "eons of torrential storms" (p1). Heaped
# storm cloud carried along the wind; the build lets it thicken only as it crosses into the dusk and the night, so the storms
# build where the hot air meets the cold. A few great cells wind the flow
CELLS = [(.4, .5, 1.8, .2), (2.1, -.3, -2.0, .18), (3.4, .2, 2.2, .22), (4.9, -.55, -1.7, .16), (5.8, .05, 1.9, .2)]
axes = [(math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la), s, r) for lo, la, s, r in CELLS]
X, Y, Z = swirl(CX, CY, CZ, axes)
b1 = fbm(X * 3, Y * 3, Z * 6, octaves=4)
heap = fbm(X * 4 + b1 * .8, Y * 4 - b1 * .6, Z * 11 + b1, octaves=6) * .5 + .5
dk = smooth(.42, .66, heap)
dh = fblur(heap, 1.0 * K)
dsh = np.clip(relief(dh, 14), .82, 1.14)
dc = np.zeros((H, W, 4))
dc[..., :3] = lerpc(hexc('#b4b0bc'), hexc('#f4f0ec'), smooth(.4, .85, heap)) * dsh[..., None]
dc[..., 3] = np.clip(dk * .95, 0, .92) * 255
save('deck.png', dc, 'RGBA')
Image.fromarray((np.clip(smooth(.4, .62, heap), 0, 1) * 255).astype(np.uint8), 'L').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, 'deckmask.png'))

# ---- the misfires: "ION-9 has begun to haphazardly shift the panels of the Solar Cannon, resulting in misfirings toward
# Luminax's surface to devastating effect" (p12). Not a machine but light striking the ground: under the beam's track the land
# brightens sharply in its own colors (ion.png, screen-blended, a short drag of glare along the track), and behind it the same
# ground pattern glows amber as it cools (ember.png). The build opens moving windows onto both.
hotA, emA, coreA = np.zeros_like(LAT), np.zeros_like(LAT), np.zeros_like(LAT)
for ds, r in TRACKGEO:
    hotA = np.maximum(hotA, np.exp(-(ds / (r * .3)) ** 2) * .85 + .3 * np.exp(-(ds / (r * .8)) ** 2))
    coreA = np.maximum(coreA, np.exp(-(ds / (r * .1)) ** 2))
    emA = np.maximum(emA, np.exp(-(ds / (r * .5)) ** 2) * .9 + .25 * np.exp(-(ds / (r * 1.1)) ** 2))
lum = (col[..., 0] * .3 + col[..., 1] * .55 + col[..., 2] * .15) / 255
im = np.zeros((H, W, 4))
im[..., :3] = np.clip(col * 1.3 + np.array(hexc('#302008'), float), 0, 255)  # the ground's own colors, lit hard and warm
im[..., :3] = im[..., :3] + (np.array(hexc('#fff2d4'), float) - im[..., :3]) * (coreA * (.5 + .5 * lum))[..., None]  # white only in the beam's thin heart
im[..., 3] = np.clip(hotA * (.6 + .5 * lum) + coreA * .3, 0, 1) * 255
save('ion.png', im, 'RGBA')
em = np.zeros((H, W, 4))
em[..., :3] = lerpc(hexc('#8a4a24'), hexc('#f0a660'), np.clip(lum * 1.3, 0, 1))  # the ground's pattern as heat: brighter where it was pale
em[..., 3] = np.clip(emA * (.2 + .35 * lum), 0, 1) * 255
save('ember.png', em, 'RGBA')
with open(os.path.join(P.OUT, 'tracks.txt'), 'w') as fh:
    for (p0, p1, r) in TRACKS:
        fh.write('%.5f %.5f %.5f %.5f %.5f\n' % (p0[0], p0[1], p1[0], p1[1], r))

# ---- the lens, then the twin suns' light on the disc. Each sun lights its own hemisphere with a soft terminator; past the
# first one's edge only the other shines, so dusk falls in two steps, gold then ice blue
lens()
N_, xn, yn, r2 = P.N, P.xn, P.yn, P.r2
inside = r2 < 1
zn = np.sqrt(np.clip(1 - r2, 0, 1))
la_ = xn * SUN_A[0] + yn * SUN_A[1] + zn * SUN_A[2]
lb_ = xn * SUN_B[0] + yn * SUN_B[1] + zn * SUN_B[2]
dA, dB = smooth(-.1, .42, la_), smooth(-.1, .42, lb_)
day = np.clip((dA + dB) * .62, 0, 1)
dark = np.zeros((N_, N_, 4))
dark[..., :3] = hexc('#04050e')
dark[..., 3] = (1 - day) * (.9 + .1 * smooth(.95, .99, np.sqrt(r2))) * smooth(1.0 + 1 / 256, .9938, np.sqrt(r2)) * 255  # deepening to full at the night limb, where the lens squeezes the lit ground's last pixels into a pale line  # as the kit's sun(): the night stops at the disc's edge
save('night.png', dark, 'RGBA')
nm = np.zeros((N_, N_, 4))
nm[..., :3] = 255
nm[..., 3] = np.where(inside, np.clip(1 - day * 1.3, 0, 1) * 255, 0)
save_small('nightmask.png', nm, 'RGBA', 256)
onlyA, onlyB = dA * (1 - dB), dB * (1 - dA)
tw = np.ones((N_, N_, 3)) * 255
tw = tw + (np.array(hexc('#ffb878'), float) - tw) * (np.clip(onlyA * 1.8, 0, 1) * .75)[..., None]
tw = tw + (np.array(hexc('#9ab8ff'), float) - tw) * (np.clip(onlyB * 1.8, 0, 1) * .75)[..., None]
save_small('twin.png', tw, 'RGB')
# where the storm deck may stand: thin over the day face, building through the dusk, full in the night
lam = (la_ + lb_) / 2
dm = np.zeros((N_, N_, 4))
dm[..., :3] = 255
dm[..., 3] = np.where(inside, (.08 + .92 * smooth(.5, .08, lam)), 0) * 255
save_small('deckwin.png', dm, 'RGBA')
dn = np.zeros((N_, N_, 4))
dn[..., :3] = 255
dn[..., 3] = np.where(inside, np.clip((-.02 - lam) / .14, 0, 1), 0) * 255
save_small('deepnight.png', dn, 'RGBA')
# the sky's rainbow seen edge-on: "Luminax's entire sky was lit up in a perpetual rainbow of beautifully colored lights" (p6). The
# rim of air, a pale gold glow whose hue drifts softly through the spectrum around the limb; the build turns it very slowly
M = 320
yy, xx = np.mgrid[0:M, 0:M]
rx, ry = (xx + .5) / M * 2.2 - 1.1, (yy + .5) / M * 2.2 - 1.1
rr = np.sqrt(rx * rx + ry * ry)
th = np.arctan2(ry, rx)
ring = np.exp(-((rr - 1.012) / .03) ** 2) * .8 + np.exp(-((rr - 1.03) / .06) ** 2) * .35
hue = th / (2 * math.pi) * 2 + .25 * np.sin(th * 3 + 1)
specr = np.stack([.5 + .5 * np.cos(2 * math.pi * (hue + o)) for o in (0, .33, .67)], -1) * 255
rim = np.zeros((M, M, 4))
rim[..., :3] = specr * .3 + np.array(hexc("#fff0d8"), float) * .7
rim[..., 3] = np.clip(ring, 0, 1) * 255 * .8
save('rim.png', rim, 'RGBA')
print('ok')
