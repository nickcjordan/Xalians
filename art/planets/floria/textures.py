"""Floria's maps for the living planet: a world wholly under the World Trees' canopy (groves rising and falling, the crowns as a
fine pile with real relief), marshy wetlands lying in the old shallow-sea basins under a low mist, the humid weather above
them and its shadow, and the toxic fungal infestations (the ochre front, the violet rot behind it, and each site's growth
field, which the build sweeps a threshold through); then the lens and the sun.

Run from the repo root: python art/planets/floria/textures.py  (writes art/planets/floria/out/)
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


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def px_dist(n):
    a, b = np.gradient(n)
    return np.abs(n) / (np.sqrt(a * a + b * b) + 1e-6)


def cells(n, seed, wob):
    """Voronoi cells on the sphere: (f2 - f1) / (f2 + f1), 0 on a seam and near 1 at a cell's heart, and each pixel's cell."""
    r = np.random.default_rng(seed)
    pts = r.normal(size=(n, 3))
    pts /= np.linalg.norm(pts, axis=1, keepdims=True)
    j = fbm(*S(11 + seed % 7), octaves=3) * wob
    dd, ii = cKDTree(pts).query(np.stack([CX + j, CY - j, CZ + j * .5], -1).reshape(-1, 3), k=2)
    f1, f2 = dd[:, 0].reshape(H, W), dd[:, 1].reshape(H, W)
    return (f2 - f1) / (f2 + f1), ii[:, 0].reshape(H, W)


# ---- the shape of the world. "The planet was mostly comprised of nothing but shallow oceans dotted with featureless continents of
# smooth rock" (p2), until the World Trees' "deep roots drained the world of its water" (p8): the old sea floors are the marshy
# wetlands now, the old continents the high forest. No body of open water shows ("so thick no body of rock nor water could be
# identified from orbit", p7), so the basins read as lower, darker, wetter canopy, not as lakes.
warp = fbm(*S(1.2), octaves=3)
X, Y, Z = S(1.9)
base = pct(fbm(X + warp * .6, Y - warp * .5, Z + warp * .3, octaves=6), .5, 99.5)
base = base + fbm(*S(9.0), octaves=3) * .035  # a frayed margin, inlets and fingers of marsh into the forest
ALAT = np.abs(LAT)
EQ = np.exp(-(LAT / .5) ** 2)  # the hot, wet middle of the world
SEA = np.percentile(base, 28)
land = smooth(SEA - .05 + EQ * .03, SEA + .14 + EQ * .03, fblur(base, 1.5 * K))  # the old continents, grading over a wide margin
up = np.clip((base - SEA) / (1 - SEA), 0, 1)  # how far above the old shore

# ---- the land under the forest. The old continents were "featureless continents of smooth rock" (p2), worn by a deluge "washing
# the entire world smooth with the force of its impact" (p2): broad swells, not ranges, cut by the valleys that deluge drained
# through. The valleys branch: main valleys run long, tributaries reach out from them; their floors are wetter, and near the
# basins they open out into marsh.
X, Y, Z = S(2.3)
vw = fbm(*S(6), octaves=3) * .22
dv1 = px_dist(rnoise(X + vw + warp * .3, Y - vw, Z + vw, 13))
X, Y, Z = S(5.2)
dv2 = px_dist(rnoise(X + vw * 1.6, Y + vw, Z - vw * 1.4, 14))
vgate = smooth(.45, .75, pct(fbm(*S(2.1), octaves=3), 0, 100))  # valleys run out, fading at both ends
import scipy.ndimage as ndi


def valley_lines(dist, width, gate, min_len):
    """The center lines of the valleys, as soft strokes that fade where the gate does. A piece that closes on itself (a loop) or
    is too short to be a valley is dropped."""
    line = (dist < width) & (gate > .15)
    lab, n = ndi.label(line)
    keep = np.zeros_like(line)
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sl is None:
            continue
        m = lab[sl] == i + 1
        ext = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start)
        holes = ndi.binary_fill_holes(m).sum() - m.sum()
        diag = math.hypot(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start)
        length = m.sum() / (2 * width)  # the line's length, from its area and width
        # no loops, no hairpins (a line much longer than the span it covers turns back on itself), nothing too short
        if ext >= min_len and holes < m.sum() * .05 and length < 1.7 * diag and sl[1].start > 0 and sl[1].stop < W:
            keep[sl] |= m
    return keep * gate


c1 = valley_lines(dv1, 1.5 * K, vgate, 70 * K)
near1 = smooth(.1, .5, np.exp(-dv1 / (30 * K)))  # tributaries only near a main valley
c2 = valley_lines(dv2, 1.0 * K, vgate * near1, 30 * K)
# a valley seen from orbit is a broad, soft, shallow depression: the center line blurred wide, so it tapers where its line fades
v_main = fblur(c1.astype(float), 9 * K)
v_main = np.clip(v_main / np.percentile(v_main[v_main > .01], 99), 0, 1)
v_trib = fblur(c2.astype(float), 5 * K)
v_trib = np.clip(v_trib / max(np.percentile(v_trib[v_trib > .01], 99), 1e-3), 0, 1)
valley = np.maximum(v_main, v_trib * .55) * smooth(.0, .3, up)
v_floor = smooth(.55, 1.0, valley)  # the lowest part of a valley: a little wetter
swell = smooth(.0, 1.0, up) ** .8  # the uplands' broad swell
X, Y, Z = S(3.4)
massif = (1 - np.abs(rnoise(X + warp * .4, Y, Z - warp * .3, 6))) ** 5 * smooth(.25, .7, up)  # lines of the tallest World Trees along the swells
lowl = fbm(*S(3.6), octaves=5) * .5 + .5  # the old sea floors' own gentle undulation
ground = .55 * swell + .12 * massif - .3 * valley * land + .14 * lowl * (1 - land) + .03 * fbm(*S(9), octaves=3)
gshade = np.clip(relief(fblur(ground, 2.4 * K), 19), .6, 1.4)  # the land's own light and shade, seen through the canopy

wet = 1 - land  # 1 in the old basins
# the marsh is a mosaic: hummocks of forest stand in it, and toward its margin the forest takes over patch by patch
X, Y, Z = S(11.0)
hum = fbm(X + warp, Y, Z, octaves=4) * .5 + .5
wet = wet * smooth(.25, .5, hum + wet * .45 - .2)
wet = np.clip(np.maximum(wet, v_floor * smooth(.6, .15, up) * .8), 0, 1)  # the valleys' floors open into marsh near the basins

# ---- the canopy: "a sphere of massive interwoven branches" whose canopies "covered the breadth of cities" (p8). City-sized crowns
# are below a pixel here, so the canopy is a pile at several scales: groves of World Trees rising and falling over hundreds of
# miles; within them crowns of uneven size (large where the groves stand tallest, small elsewhere), each its own height, with
# dark gaps between them and the taller ones casting small shadows down-sun; and a fine grain under all of it.
X, Y, Z = S(5.0)
grove = fbm(X + warp * .4, Y - warp * .3, Z, octaves=5) * .5 + .5
X, Y, Z = S(16.0)
billow = fbm(X, Y + warp * .2, Z, octaves=4) * .5 + .5  # the crowns' clumping


def vcells(n, seed, dens, wob):
    """Voronoi cells on the sphere from points thinned by a density field, so cells are large where it is low and small where it is
    high: (f2 - f1) / (f2 + f1), each pixel's cell, and the number of cells."""
    r = np.random.default_rng(seed)
    pts = r.normal(size=(n, 3))
    pts /= np.linalg.norm(pts, axis=1, keepdims=True)
    u = ((np.arctan2(pts[:, 1], pts[:, 0]) % (2 * math.pi)) / (2 * math.pi) * W).astype(int) % W
    v = np.clip(((np.arcsin(pts[:, 2]) / math.pi + .5) * H).astype(int), 0, H - 1)
    pts = pts[r.uniform(0, 1, n) < dens[v, u]]
    j = fbm(*S(11 + seed % 7), octaves=3) * wob
    dd, ii = cKDTree(pts).query(np.stack([CX + j, CY - j, CZ + j * .5], -1).reshape(-1, 3), k=2)
    f1, f2 = dd[:, 0].reshape(H, W), dd[:, 1].reshape(H, W)
    return (f2 - f1) / (f2 + f1), ii[:, 0].reshape(H, W), len(pts)


edgeC, idC, NC = vcells(120000, 3, np.clip(.25 + .75 * (1 - smooth(.45, .85, grove)), .2, 1), .006)  # crowns: big in the tall groves
edgeF, idF, NF = vcells(260000, 4, np.clip(.3 + .7 * smooth(.2, .8, billow), .25, 1), .004)  # the understorey of small crowns
crR = np.random.default_rng(21)
hC = crR.uniform(.5, 1.45, NC)[idC]  # each crown its own height
hF = crR.uniform(.6, 1.3, NF)[idF]
domeC = smooth(.0, .8, edgeC) ** .6 * hC
domeF = smooth(.0, .7, edgeF) ** .6 * hF
big_w = smooth(.4, .8, grove)  # where the big crowns stand
dome = domeC * (.35 + .4 * big_w) + domeF * (.65 - .4 * big_w)
grain = fbm(*S(90), octaves=2)
dry = fblur(1 - wet, 2.5 * K)  # softened for the height, so the forest's edge is a slope, not a cliff
h = (.22 * grove + .08 * billow) * (.35 + .65 * dry)  # the canopy's own height above the land
shade = np.clip(relief(fblur(h, .8 * K), 11), .65, 1.3) * gshade
crown = (dome + grain * .08) * (.3 + .7 * dry)
hard = np.clip(relief(fblur(crown, .7 * K), .55), .9, 1.08)  # gentle: strong crown relief read as moss or bubble wrap  # the crowns lit and shadowed
cast = np.roll(np.roll(fblur(crown, .5 * K), int(1.5 * K), axis=0), int(2 * K), axis=1)  # the crown up-sun of each point
hard = hard * (1 - smooth(.04, .3, cast - crown) * .16)  # small shadows cast down-sun by the taller crowns
gaps = smooth(.14, .0, edgeC) * (.06 + .04 * big_w) + smooth(.16, .0, edgeF) * .03  # dark gaps between crowns
# the forest's color: deep viridian in the valleys and between the groves, emerald on the flanks, a lime-gold where the crowns
# stand tallest in the sun. Three kinds of World Tree lean whole regions blue-green, olive or yellow-green. Value follows the land:
# dark in the valleys, light on the swells.
region = smooth(-.35, .4, fbm(*S(1.6), octaves=3))  # blue-green to yellow-green
olive = smooth(.1, .5, fbm(*S(1.3) , octaves=3) * .7 + fbm(*S(4), octaves=2) * .3)  # olive stands
lo_c = lerpc(hexc('#0a3028'), hexc('#18360f'), region)
mid_c = lerpc(hexc('#24785a'), hexc('#5a861e'), region)
top_c = lerpc(hexc('#6eaa78'), hexc('#9eae4e'), region)  # muted: a lime top read as toy felt
lo_c = lo_c + (np.array(hexc('#262e10'), float) - lo_c) * (olive * .7)[..., None]
mid_c = mid_c + (np.array(hexc('#5e6a26'), float) - mid_c) * (olive * .7)[..., None]
top_c = top_c + (np.array(hexc('#a8a85a'), float) - top_c) * (olive * .7)[..., None]
g = np.clip(grove * .35 + billow * .15 + swell * .55 + massif * .25 - valley * .25, 0, 1)
forest = lo_c + (mid_c - lo_c) * smooth(.12, .5, g)[..., None]
clump = fbm(*S(34), octaves=3) * .5 + .5  # clumps of crowns between the grove and crown scales
forest = forest + (top_c - forest) * (smooth(.4, .9, g) * (.6 + .25 * np.clip(dome, 0, 1) + .3 * (clump - .5)) * .75)[..., None]
tint = np.random.default_rng(5).uniform(-1, 1, NC)[idC]  # each crown a shade apart, like a canopy of mixed trees
forest = forest * (1 + .025 * tint * (1 - wet))[..., None]
forest = forest * (1 - gaps * .5)[..., None]  # half strength: crown-sized speckle read as sandpaper at full size
forest = forest + (np.array(hexc('#123a2e'), float) - forest) * (v_floor * .14)[..., None]  # the valley floors: wetter, darker growth
# ---- the wetlands: "marshy wetlands" (p8): lower and darker than the forest, with moss flats and olive and bronze reed beds,
# threaded by dark channels where the water runs hidden under the growth, the main ones continuing the valleys
X, Y, Z = S(10.0)
cw = fbm(*S(13), octaves=3) * .2
d2 = px_dist(rnoise(X + cw * 2, Y + cw, Z - cw, 9))
ch = np.maximum(fblur(c1.astype(float), 2.5 * K) * 2.5, np.exp(-(d2 / (1.3 * K)) ** 2) * .2 * smooth(.3, .55, fbm(*S(3.3), octaves=2) * .5 + .5)) * smooth(.4, .9, wet)
ch = fblur(ch, .5 * K)
mott = fbm(*S(24), octaves=3) * .5 + .5
reeds = smooth(.1, .5, fbm(*S(6.5), octaves=4))
algae = smooth(-.05, .45, fbm(*S(2.8), octaves=6) + (lowl - .5) * .6)  # broad moss and algae flats on the old sea floor's rises
depth = smooth(.0, .5, fblur(1 - land, 6 * K))  # the deep middle of a basin, darker than its edge
margin_ = smooth(.0, .35, wet) * smooth(.9, .5, wet)  # reed belts round a basin's edge
pools = smooth(.42, .75, fbm(*S(14), octaves=4) * .5 + .5 + (depth - .5) * .4) * smooth(.4, .9, wet)  # standing water, broken by the growth
marsh = lerpc(hexc('#163c2c'), hexc('#264e34'), mott)  # sedge, dark with the water under it
marsh = marsh + (lerpc(hexc('#36703a'), hexc('#548a40'), mott) - marsh) * (algae * .6 * (1 - depth * .4))[..., None]  # moss and algae flats
marsh = marsh + (lerpc(hexc('#545a2e'), hexc('#6e6834'), mott) - marsh) * (reeds * (1 - algae) * .45 + margin_ * .25)[..., None]  # olive and bronze reed beds
marsh = marsh + (np.array(hexc('#082a28'), float) - marsh) * (depth * smooth(.6, .2, lowl) * .5 + pools * .35)[..., None]  # deep wet hollows, dark teal
marsh = marsh + (np.array(hexc('#06221f'), float) - marsh) * (np.clip(fblur(ch, 1.6 * K), 0, 1) * .35)[..., None]  # the hidden channels
marsh = marsh * (.95 + .09 * smooth(.0, .7, edgeF) ** .7 * hF / 1.3)[..., None]  # tussocks and hollows: the marsh has a grain too
margin = smooth(.0, .5, wet) * smooth(1.0, .5, wet)
col = forest * (1 - wet[..., None]) + marsh * wet[..., None]
col = col + (np.array(hexc('#4c7a3a'), float) - col) * (margin * .12)[..., None]
mshade = np.clip(relief(fblur(lowl, 2.0 * K), 14), .85, 1.15)  # the basins' own swells and hollows, lit
col = col * (shade * hard * (1 + (mshade - 1) * wet))[..., None]
# climate by latitude: the hot middle wetter and deeper green; cooler forest toward the poles, bluer and duller; the polar
# swells paled where Floria's coldest weather (its data's "Temperature Low", -4 C) frosts the crowns
col = col * (1 - .1 * EQ)[..., None]
cool = smooth(.7, 1.2, ALAT)
lum = col.mean(-1, keepdims=True)
col = col + (lum * np.array([.82, 1.0, 1.02]) - col) * (cool * .35)[..., None]
pall = smooth(1.15, 1.42, ALAT + (swell - .5) * .25 + fbm(*S(7), octaves=3) * .08)
col = col + (np.array(hexc('#9aa89a'), float) * (shade * hard)[..., None] - col) * (pall * .4)[..., None]
# the low mist lying over the basins: the water "disbursed amongst the grand forests" (p8) rising again as a humid veil
mistn = fbm(X * .5 + 3, Y * .5, Z * 1.2, octaves=5) * .5 + .5
mist = fblur(wet, 4 * K) * smooth(.6, .9, mistn) * .03  # faint: a grey mist read as holes in the planet
col = col + (np.array(hexc('#b8d0b0'), float) - col) * mist[..., None]
# the crowns are about a map pixel across, so at full size they shimmered as a sandpaper grain: soften the finest scale by half,
# keeping the groves, clumps and gaps
col = col + (np.stack([fblur(col[..., i].astype(np.float32), .9 * K) for i in range(3)], -1) - col) * .6
save('canopy.png', col, 'RGB')
SHADE = shade * hard
FOREST_COL = col.copy()
# where the sun can catch standing water in the marsh: the pools, broken by the growth, for the build's sheen
sw = np.clip(pools * smooth(.5, .95, wet) * (1 - reeds * .6) * (.6 + .4 * smooth(.3, .7, mott)), 0, 1)
Image.fromarray((fblur(sw, .8 * K) * 255).astype(np.uint8), 'L').resize((1024, 512), Image.LANCZOS).save(os.path.join(P.OUT, 'sheen.png'))

# ---- the weather: Floria's "meteorological patterns" (p1), now the trees' water "disbursed amongst the grand forests" (p8)
# coming back as cloud: heaped convective cells over the hot forest, gathered into systems over the wet basins, thin at their
# edges. Each heap is a dome of cloud lit on its sun side with a shaded flank, the way cumulus looks from above; nothing is
# stretched east-west and nothing is blurred along a direction.
CYC = [(.4, .7, .5, .6, .34), (-.6, -.5, -.6, -.5, .34), (.7, -.6, .3, .45, .3)]
Xc, Yc, Zc = swirl(CX, CY, CZ, CYC)
w1 = fbm(Xc * 2.0, Yc * 2.0, Zc * 2.0, octaves=3)
cover = fbm(Xc * 2.6 + w1 * .7, Yc * 2.6 - w1 * .7, Zc * 2.6, octaves=6) * .5 + .5  # where the weather is
cover = cover + fblur(1 - land, 10 * K) * .1  # humid heaped systems gather over the wet basins
base_c = smooth(.47, .74, cover)  # the systems, thinning gradually toward their edges
def billowed(x, y, z, octaves=5):
    """Billowed noise (the absolute value of each octave): rounded heaps with creases between them, the way cumulus tops look."""
    a_, f_, s_, n_ = 1.0, 1.0, 0.0, 0.0
    for o in range(octaves):
        s_ += a_ * np.abs(rnoise(x * f_ + 3.3 * o, y * f_ + 7.1 * o, z * f_ + 1.9 * o, o + 3))
        n_ += a_
        a_ *= .5
        f_ *= 2.07
    return s_ / n_


heaps = smooth(.0, .75, fblur(billowed(Xc * 7 + w1, Yc * 7, Zc * 7), .8 * K))
ctop = fblur(base_c * (.35 + .65 * heaps), .5 * K)  # the cloud's top surface
# toward the poles the lens squeezes many map pixels into one screen pixel and samples them without smoothing, so fine heaps there
# alias into staircase steps: soften the cloud's fine detail with latitude
ctop = ctop + (fblur(ctop, 2.5 * K) - ctop) * smooth(.75, 1.15, ALAT)[..., None][..., 0]
alpha = np.clip(smooth(.14, .5, ctop) * .94, 0, .94)  # firmer edges: a wide thin veil read as grey fog over the basins  # thin at the edges, the forest showing through
csh = np.clip(relief(fblur(ctop, 1.1 * K), 7), .74, 1.14)  # heaped tops lit on the sun side, flanks in shade  # lit sun side, shaded flank
c = np.zeros((H, W, 4))
c[..., :3] = lerpc(hexc('#9aa898'), hexc('#eef0e6'), smooth(.15, .8, ctop)) * csh[..., None]  # not paper white
c[..., 3] = alpha * 255
save('clouds.png', c, 'RGBA')
sh = np.zeros((H, W, 4))
sh[..., :3] = hexc('#04140c')
sh[..., 3] = np.roll(np.roll(fblur(alpha, 1.5 * K), int(4 * K), axis=0), int(6 * K), axis=1) * (1 - alpha * .8) * .6 * 255  # the shadow falls down-sun of the cloud
Image.fromarray(np.clip(sh, 0, 255).astype(np.uint8), 'RGBA').resize((1024, 512), Image.LANCZOS).save(os.path.join(P.OUT, 'cloudshade.png'))

# ---- the infestations: settlement on Floria "was met with herds of crazed, stampeding, plant-like Xalians, freakish overgrowths
# of forest and jungle, and massive infestations of toxic fungi" (p9). The fungus takes the canopy crown by crown: the same crowns,
# lit the same way, shifted to a dull olive-ochre at the spreading front and a muted grey-mauve where it has eaten in. One map
# holds an infestation at each of four sites in the high forest; the build opens a growing window onto one at a time.
br = np.random.default_rng(909)
SITES = []
forest_pt = fblur((1 - wet) * smooth(.15, .4, up), 12 * K)  # how wholly forest the neighbourhood of a point is
for k in range(4):
    best = None
    for _ in range(600):
        lo0 = (k * math.pi / 2 + br.uniform(.1, 1.4)) % (2 * math.pi)
        la0 = br.uniform(-.5, .5)
        u, v = int(lo0 / (2 * math.pi) * W) % W, int((la0 / math.pi + .5) * H)
        if best is None or forest_pt[v, u] > best[0]:
            best = (forest_pt[v, u], lo0, la0)
    SITES.append((best[1], best[2], br.uniform(.22, .26)))
cellr = np.random.default_rng(13).uniform(0, 1, NC)[idC]
GROW = []
inf = np.zeros_like(h)
age = np.zeros_like(h)
for lo0, la0, r0 in SITES:
    a = np.array([math.cos(lo0) * math.cos(la0), math.sin(lo0) * math.cos(la0), math.sin(la0)])
    d = np.arccos(np.clip(CX * a[0] + CY * a[1] + CZ * a[2], -1, 1)) / r0
    lobes = fbm(CX * 5 + lo0, CY * 5, CZ * 5 + la0, octaves=5) * 1.35  # ragged, reaching out in fingers along the canopy
    fing = 1 - np.abs(rnoise(CX * 14 + lo0, CY * 14, CZ * 14, 3))  # runners along the crowns' gaps
    reach = d + lobes * .75 - fing ** 4 * .25 - cellr * .1 + (grove - .5) * .4  # it runs first through the shaded hollows
    # crown by crown: near the heart every crown is taken, toward the front fewer and fewer, so its edge is a scatter, not a line
    inf = np.maximum(inf, smooth(1.1, .8, reach) * (cellr < 1.9 - reach * 1.1))
    age = np.maximum(age, smooth(.7, .15, reach))
    # when the fungus reaches each point: 1 at the heart, falling to 0 past its farthest runner. The build reveals the infestation
    # by sweeping a threshold down this field, so it spreads along its own fingers and hollows instead of through a round window
    GROW.append(np.clip((1.12 - reach) / 1.12, 0, 1) ** .8)
inf = fblur(inf * smooth(.7, .2, wet), .6 * K)
# The canopy dying in place: the same crowns at the same light and value, only their color shifted, so it reads as a sick stand of
# forest, visible but not loud. A dull olive-ochre at the advancing front; a muted grey-mauve where it is oldest.
L = FOREST_COL.mean(-1, keepdims=True)
def hue_of(hx):
    c_ = np.array(hexc(hx), float)
    return c_ / c_.mean()
sick = L * lerpc(hexc('#a89a5a'), hexc('#8c7c52'), cellr) / np.array(hexc('#a89a5a'), float).mean() * 1.3  # ochre to olive-brown, a little paler than the healthy canopy
stain = FOREST_COL + (sick - FOREST_COL) * (.8 + .15 * cellr)[..., None]
fu = np.zeros((H, W, 4))
fu[..., :3] = stain * (inf > .002)[..., None]  # empty elsewhere, so the map compresses
fu[..., 3] = np.clip(fblur(inf, 1.2 * K), 0, 1) * .9 * 255
save('fungus.png', fu, 'RGBA')
# where it has eaten in longest: a muted grey-mauve, its own map, so the build can open it later than the front
rot = FOREST_COL + (L * hue_of('#8a7488') * 1.2 - FOREST_COL) * (.8 + .15 * cellr)[..., None]
ra = np.clip(fblur(age * inf, 1.4 * K) * .8, 0, 1)
ro = np.zeros((H, W, 4))
ro[..., :3] = rot * (ra > .002)[..., None]
ro[..., 3] = ra * 255
save('rot.png', ro, 'RGBA')
# each site's growth field, cut out around it from a 1024-wide copy (the reveal needs no more), with its box in map pixels
GW = 1024
with open(os.path.join(P.OUT, 'sites.txt'), 'w') as fh:
    for i, (lo0, la0, r0) in enumerate(SITES):
        g = np.array(Image.fromarray((np.clip(fblur(GROW[i], .8 * K), 0, 1) * 255).astype(np.uint8), 'L').resize((GW, GW // 2), Image.LANCZOS))
        u0 = int(round(lo0 / (2 * math.pi) * GW))
        v0 = int(round((la0 / math.pi + .5) * GW / 2))
        hh = int(2.2 * r0 * GW / (2 * math.pi)) + 4
        hw = int(hh / math.cos(la0)) + 4
        g = np.roll(g, GW // 2 - u0, axis=1)[max(0, v0 - hh):v0 + hh, GW // 2 - hw:GW // 2 + hw]
        Image.fromarray(g, 'L').save(os.path.join(P.OUT, 'grow%d.png' % i))
        fh.write('%.5f %.5f %.5f %d %d %d %d\n' % (lo0, la0, r0, u0 - hw, max(0, v0 - hh), g.shape[1], g.shape[0]))

lens()
# a hot star ("the immense heat of Floria's star", p8): a full, bright day and a wide, humid terminator
sun(direction=(-.72, -.28, .64), soft=(.18, .86), night_color='#03080e', night_alpha=.9, eased=True)
# the terminator: a warm tint on the day side of it (the hot star low in a humid sky), multiplied in, then the night's own cool
N_ = 512
yy, xx = np.mgrid[0:N_, 0:N_]
xn, yn = (xx + .5) / N_ * 2 - 1, (yy + .5) / N_ * 2 - 1
r2 = xn * xn + yn * yn
sv = np.array([-.72, -.28, .64])
sv /= np.linalg.norm(sv)
lam = xn * sv[0] + yn * sv[1] + np.sqrt(np.clip(1 - r2, 0, 1)) * sv[2]
warm = np.exp(-((lam - .12) / .16) ** 2) * (r2 < 1)
dm = np.ones((N_, N_, 3)) * 255
dm = dm + (np.array(hexc('#ffd8a8'), float) - dm) * (warm * .4)[..., None]
cool_ = np.exp(-((lam + .06) / .12) ** 2) * (r2 < 1)
dm = dm + (np.array(hexc('#a8c8d8'), float) - dm) * (cool_ * .35)[..., None]
save('dusk.png', dm, 'RGB')
dn = np.zeros((N_, N_, 4))
dn[..., :3] = 255
dn[..., 3] = np.clip((.02 - lam) / .2, 0, 1) * 255  # the night side proper, for the dark limb stroke (none on the lit limb)
save('deepnight.png', dn, 'RGBA')
print('ok')
