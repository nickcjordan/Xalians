"""Endessa's maps for the living planet: a desert giant on the floor of a vanished ocean. The old sea floor's relief (the former
shallows as high plateaus, abyssal basins, ridges and the deep trenches), sand seas of linear and star dunes laid along the
winds, pale salt in the deepest basins and old strandlines round them, dark fused glass where the sand has been scoured off,
drifting dust, the great dust fronts, and a few well camps' lights by night; then the lens, and the light of two suns.

Run from the repo root: python art/planets/endessa/textures.py  (writes art/planets/endessa/out/)
"""
import math
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

use(os.path.dirname(os.path.abspath(__file__)))
ONLY = set(sys.argv[1:])  # build only some maps while tuning: surface, dust, front, lights, sun


def want(name):
    return not ONLY or name in ONLY


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def px_dist(n):
    """Distance in map pixels to the zero line of a smooth field."""
    a, b = np.gradient(n)
    return np.abs(n) / (np.sqrt(a * a + b * b) + 1e-6)


def rgba(rgb, a):
    m = np.zeros((H, W, 4))
    m[..., :3] = rgb
    m[..., 3] = np.clip(a, 0, 1) * 255
    return m


# ---- the winds: broad, gentle gyres that bend the flow (no tight vortices: a desert's winds curve, they do not spiral), then
# the sand and the dust are laid out in the swirled coordinates so dunes and dust streaks follow the same wind
GYRES = [(.6, .5, .9, .55), (2.4, -.35, -.8, .6), (3.9, .42, .7, .5), (5.3, -.5, -.9, .55), (1.5, -.05, .5, .45), (4.7, .1, -.55, .5)]
axes = [(math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la), s, r) for lo, la, s, r in GYRES]
X, Y, Z = swirl(CX, CY, CZ, axes)
LATW = np.arcsin(np.clip(Z, -1, 1))  # latitude in the wind's frame

# ---- the old sea floor: "once entirely covered in ocean" (p1), its cities "built in shallow waters" (p5) and its industry diving
# to "the trenches of Endessa's deepest oceans" (p6). One height field: high plateaus where the shallows were, wide abyssal
# basins, the long ridges of the deep floor, and a few trenches.
warp = fbm(*S(1.1), octaves=3)
Xb, Yb, Zb = S(1.7)
bath = pct(fblur(fbm(Xb + warp * .7, Yb - warp * .5, Zb + warp * .4, octaves=6), 1.0 * K), .5, 99.5)  # 0 deepest .. 1 shallowest
bath = np.clip(bath + smooth(.9, 1.3, np.abs(LAT)) * .4, 0, 1)  # no basins at the poles: a pale floor there read as an ice cap
bsoft = fblur(bath, 3 * K)
Xr, Yr, Zr = S(2.4)
rw = fbm(*S(5), octaves=3) * .12
ridge = (1 - np.abs(rnoise(Xr + warp * .4 + rw, Yr - warp * .3, Zr + rw, 3))) ** 7  # the spreading ridges of the deep floor
ridge = ridge * smooth(.75, .4, bath)  # on the deep floor, not the shallows
rough = fbm(*S(14), octaves=4)  # broken ground along them
# trenches: a few long arcs, zero lines of a low field, width measured in map pixels so they never smear
Xt, Yt, Zt = S(1.3)
tn = rnoise(Xt + warp * .5, Yt + warp * .3, Zt - warp * .2, 7)
tgate = smooth(.42, .58, pct(fbm(*S(1.6), octaves=2), 0, 100)) * smooth(.75, .45, bath)
tw = (3.5 + 3.5 * smooth(.3, .8, fbm(*S(4), octaves=2) * .5 + .5)) * K  # 5 to 10 px across
tdist = px_dist(tn)
tbreak = smooth(.3, .62, fbm(*S(6), octaves=3) * .5 + .5)  # drifts of sand break each trench into reaches, tapering at their ends
trench = np.exp(-(tdist / tw) ** 2) * tgate * smooth(1.25, 1.05, np.abs(LAT)) * tbreak
trench_wide = np.exp(-(tdist / (tw * 3.5)) ** 2) * tgate * smooth(1.25, 1.05, np.abs(LAT))
hbig = bath * .8 + ridge * .18 * (1 + rough * .4) - trench_wide * .12 - trench * .1

# ---- what lies on it. "the glass surface of Endessa broke down into particulates, turning the planet into an unforgiving desert
# expanse comprised of vast seas of endless rolling dunes" (p11): most of the world is sand. The old basins are the dry sea bed
# ("Endessa's oceans had been vaporized", p8): pale, fine floors where less sand lies, salt where the last water dried, faint
# strandlines on their slopes where the sea stood as it went
B26, B11 = np.percentile(bsoft, 26), np.percentile(bsoft, 4)
basin = smooth(B26 + .05, B26 - .04, bsoft)
salt_n = fbm(*S(9), octaves=4) * .5 + .5
salt = np.clip(smooth(B11 + .02, B11 - .05, bsoft) * smooth(.3, .62, salt_n + smooth(B11, B11 - .08, bsoft) * .35), 0, 1)
erg_n = pct(fbm(*S(2.3), octaves=5), 0, 100)
erg = smooth(.22, .48, erg_n) * (1 - ridge * .75) * (1 - basin * smooth(.75, .35, erg_n) * .85)
# glass: "the entire surface of the planetary sea floor had been turned to glass" (p8). Where the wind has scoured the sand off,
# the fused floor still shows: in the trenches and in patches on the deep floor, dark and cracked into plates
gp = pct(fbm(*S(3.6), octaves=5), 0, 100)
drift = smooth(.25, .65, fbm(X * 4, Y * 4, Z * 40, octaves=4) * .5 + .5)  # sand drifts lying across it along the wind
glass = np.clip(np.maximum(trench * (.55 + .5 * drift), smooth(.74, .9, gp) * smooth(B26 + .25, B26, bsoft) * (1 - salt) * .9), 0, 1)
glass = fblur(glass, .7 * K)
erg = erg * (1 - glass) * (1 - salt * .9)

# ---- the dunes, in the wind's coordinates. Linear dunes: long crests stretched along the wind, forking and wandering; star dunes
# where the winds meet (and toward the poles, where the long crests would close into rings): a network of radiating ridges
dw = fbm(X * 3, Y * 3, Z * 3, octaves=3)
lin1 = 1 - np.abs(rnoise(X * 4.5 + dw * .8, Y * 4.5 - dw * .6, Z * 42 + dw * 5, 21))
lin2 = 1 - np.abs(rnoise(X * 9 + dw, Y * 9, Z * 84 + dw * 7, 22))
lin = (lin1 ** 2.5 * .75 + lin2 ** 2.5 * .3) * smooth(1.2, .95, np.abs(LATW))
Xs, Ys, Zs = X * 30, Y * 30, Z * 30
st1 = 1 - np.abs(rnoise(Xs + dw * 2, Ys, Zs, 23))
st2 = 1 - np.abs(rnoise(Xs * 1.9, Ys * 1.9 + dw, Zs * 1.9, 24))
star = st1 ** 3 * .7 + st2 ** 3 * .35
eye = np.zeros_like(LAT)
for lo, la, s_, r_ in GYRES:
    eye = np.maximum(eye, smooth(.35 * r_, .12 * r_, np.arccos(np.clip(CX * math.cos(lo) * math.cos(la) + CY * math.sin(lo) * math.cos(la) + CZ * math.sin(la), -1, 1))))
starf = np.clip(eye + smooth(.62, .8, pct(fbm(X * 2 + 4, Y * 2, Z * 2, octaves=3), 0, 100)) + smooth(.85, 1.1, np.abs(LATW)), 0, 1)
size = .6 + .4 * smooth(.2, .8, fbm(*S(3), octaves=3) * .5 + .5)  # bigger dunes in the heart of a sand sea
dune = (lin * (1 - starf) + star * starf) * size
# the bare floor between them: fluted by the wind, streaks along it
flute = fbm(X * 6, Y * 6, Z * 90, octaves=3) * smooth(1.25, .95, np.abs(LATW))
hfine = dune * erg * .9 + flute * .06 * (1 - erg) * (1 - salt) + rough * .05 * ridge

if want('surface'):
    # ---- the light on the land: the big relief gentle, the dunes' own from the same northwest sun
    sh_big = np.clip(relief(fblur(hbig, 2.0 * K), 9), .88, 1.1)  # the land is carried by its pattern of tones; relief only modulates
    sh_fine = np.clip(relief(fblur(hfine, .6 * K), 1.2), .7, 1.26)
    hue = smooth(.2, .8, fbm(*S(1.8), octaves=4) * .5 + .5)  # some sand seas redder, some paler
    hue2 = fbm(*S(7), octaves=3) * .5 + .5
    # sand: pale gold on the old shallows, deeper apricot and rust on the lower plains
    sand_hi = lerpc(hexc('#f2d8a4'), hexc('#ecc68a'), hue)
    sand_lo = lerpc(hexc('#e0ac70'), hexc('#c8844e'), hue)
    sand = sand_lo + (sand_hi - sand_lo) * smooth(B26, .85, bsoft)[..., None]
    sand = sand * (.95 + .08 * hue2)[..., None]
    # crests catch more light and are cleaner; the interdune floors are darker and duller (the floor shows through)
    crest = smooth(.35, .8, dune)
    reg = lerpc(hexc('#a88466'), hexc('#bc9c7c'), smooth(.2, .8, hue2))  # the deflated floor: tan gravel
    reg = reg + (np.array(hexc('#6a4c3a'), float) - reg) * (smooth(.0, .6, ridge) * .6)[..., None]  # dark rock on the ridges
    # the dry sea bed: pale buff, fine-grained, paler toward the basin's heart
    bed = lerpc(hexc('#c4a07a'), hexc('#d6bc98'), smooth(B26 + .03, B11, bsoft) * .7 + hue2 * .3)
    reg = reg + (bed - reg) * basin[..., None]
    floor = reg + (sand - reg) * (.4 + .4 * crest)[..., None]
    col = reg + (floor - reg) * erg[..., None]
    col = col + (sand * 1.03 - col) * (erg * crest * .55)[..., None]
    # a thin sand cover over the bare floor outside the basins
    col = col + (sand - col) * (smooth(.15, .6, erg_n) * .35 * (1 - basin))[..., None]
    # the salt: bone-white crusts in the deepest basins, dappled, its edges ragged, the dunes running over its margins
    salt_c = lerpc(hexc('#dcc8a4'), hexc('#efe2c6'), smooth(.3, .8, salt_n))
    mott = smooth(.25, .75, fbm(*S(34), octaves=3) * .5 + .5)  # crust and mud in patches, down to the finest scale
    salt_c = salt_c * (.9 + .1 * mott)[..., None]
    col = col + (salt_c - col) * (salt * (.55 + .35 * mott))[..., None]
    # the old strandlines: where the sea stood as it boiled away, faint pale lines on the basins' slopes, broken by the sand
    lines = np.zeros_like(bath)
    for k_, a_ in enumerate((.28, .24, .2, .15)):
        lvl = B11 + (B26 + .05 - B11) * (k_ + 1) / 5
        lines = np.maximum(lines, np.exp(-(px_dist(bsoft - lvl) / (1.1 * K)) ** 2) * a_)
    lines = lines * smooth(.35, .65, salt_n + fbm(*S(20), octaves=2) * .3) * (1 - glass) * (1 - erg * .85) * smooth(B26 + .1, B26, bsoft)
    col = col + (np.array(hexc('#efe4cc'), float) - col) * lines[..., None]
    # the glass: dark fused plates with sand blown into their cracks, the sand around them darkened with its fragments
    pts = np.random.default_rng(9).normal(size=(9000, 3))
    pts /= np.linalg.norm(pts, axis=1, keepdims=True)
    j = fbm(*S(11), octaves=3) * .02
    dd, _ = cKDTree(pts).query(np.stack([CX + j, CY - j, CZ + j], -1).reshape(-1, 3), k=2)
    seam = ((dd[:, 1] - dd[:, 0]) / (dd[:, 1] + dd[:, 0])).reshape(H, W)
    crack = smooth(.04, .0, seam)
    glass_c = lerpc(hexc('#4a3a30'), hexc('#66523f'), fbm(*S(25), octaves=2) * .5 + .5)
    glass_c = glass_c + (sand_lo * .8 - glass_c) * (crack * .5)[..., None]
    halo = fblur(glass, 5 * K)
    col = col * (1 - (np.clip(halo * 1.4, 0, 1) * .22)[..., None])  # the sand darkened by ground glass, a broad field round it (no rim)
    col = col + (glass_c - col) * glass[..., None]
    # wind streaks: broad lighter and darker tracts drawn out along the wind, the way a desert reads from orbit
    ws = fbm(X * 2.5 + 9, Y * 2.5, Z * 24, octaves=5)
    col = col * (1 + ws * .09 * (1 - salt))[..., None]
    # the light
    col = col * sh_big[..., None]
    col = col * (1 + (sh_fine - 1) * (1 - glass * .7))[..., None]
    save('surface.png', col, 'RGB')

    # the glass's sheen: where the sun strikes it the fused floor shines a little, broken by its own cracks; the build shows this
    # only through a soft lobe round the sun's reflection, so it lights as the glass turns through it
    gl = glass * (1 - crack * .8) * (.6 + .4 * smooth(-.3, .5, fbm(*S(18), octaves=3)))
    save('sheen.png', rgba(np.array(hexc('#fff2dc'), float), gl * .85), 'RGBA')
    from PIL import Image as _I
    _I.fromarray((np.clip(erg, 0, 1) * 255).astype(np.uint8), 'L').resize((512, 256), _I.BILINEAR).save(os.path.join(P.OUT, 'ergmask.png'))

# ---- the dust: "Rolling Sand Dunes, Dust Storms" (the world's terrain). Dust lifted off the sand seas and carried on the wind:
# streaks drawn out along the flow, billowing where it is thick, the sand's own colors, lit from the same sun. It blows faster
# than the ground turns.
X2, Y2, Z2 = swirl(CX, CY, CZ, [(a[0], a[1], a[2], a[3] * .8, a[4] * 1.3) for a in axes])  # gentler and wider: a tight eye wound the dust into a ring
w1 = fbm(X2 * 2, Y2 * 2, Z2 * 2, octaves=4)
streak = fbm(X2 * 2.6 + w1 * 1.1, Y2 * 2.6 - w1, Z2 * 10 + w1 * 1.6, octaves=6) * .5 + .5
billow = np.abs(fbm(X2 * 7 + w1, Y2 * 7, Z2 * 16, octaves=5))  # puffy heaps where the dust is thick
DSTORM = [(1.2, .25, 1.1, .2), (3.3, -.32, 1.3, .22), (5.6, .05, 1.0, .18)]  # longitude, latitude, length, width (radians)
storms = np.zeros_like(streak)
for lo0, la0, ln, wd in DSTORM:
    dlo = np.angle(np.exp(1j * (LON - lo0)))
    storms = np.maximum(storms, np.exp(-(dlo / ln) ** 2 - ((LAT - la0 - dlo * .18) / wd) ** 2))
if want('dust'):
    dens = storms * smooth(.3, .75, streak + billow * .5) * 1.25
    wisp = smooth(.6, .82, streak) * .32
    da = np.clip(np.maximum(dens, wisp), 0, .8)
    dh = fblur(da + billow * .25 * dens, 1.0 * K)
    dsh = np.clip(relief(dh, 14), .8, 1.18)
    dc = lerpc(hexc('#b8875a'), hexc('#e0bd8c'), smooth(.3, .9, streak)) * dsh[..., None]
    save('dust.png', rgba(dc, da), 'RGBA')

# ---- the dust fronts, the world's signature event: a wall of dust a thousand miles long rolling across the sand. One map holds a
# front at each of four sites; the build opens a window onto each in turn, from behind the wall forward, so the wall advances over
# the ground. A long bowed leading edge of dust in rows of billows, lit on its top and darker on its face, a body thinning behind it.
FRONTS = [(.5, .12, .5), (2.1, -.22, .44), (3.75, .3, .46), (5.1, -.08, .52)]  # longitude, latitude, half-length (radians)
if want('front'):
    fa = np.zeros_like(streak)
    pf = np.zeros_like(streak)
    puff = smooth(-.45, .55, fbm(X2 * 11 + 3, Y2 * 11, Z2 * 11, octaves=5))  # heaped dust, rounded, no creases
    lobe = 1 - np.abs(fbm(X2 * 7 + 7, Y2 * 7, Z2 * 7, octaves=3))  # rounded heads pushing out along the leading edge
    for lo0, la0, L in FRONTS:
        dx = np.angle(np.exp(1j * (LON - lo0))) * math.cos(la0)  # east of the site, radians on the sphere
        dy = LAT - la0
        u = dy / L
        edge = .2 * (1 - u ** 2) + fbm(X2 * 5, Y2 * 5, Z2 * 5 + lo0, octaves=3) * .035 + lobe ** 2 * .04  # a bowed arc, in rounded heads
        behind = edge - dx  # how far behind the leading edge
        span = smooth(1.1, .55, np.abs(u))
        wall = smooth(-.015, .03, behind)  # the edge, soft over a few pixels
        body = .95 * np.exp(-np.clip(behind - .12, 0, None) / .16)  # thick for a band behind it, then thinning
        rolls = fbm(dx * 26 + lo0 * 7, dy * 8, np.full_like(dx, lo0 * 3), octaves=4) * .5 + .5  # billows in rows along the wall
        pf = np.maximum(pf, rolls * smooth(.45, .1, np.abs(behind - .1)))
        fa = np.maximum(fa, np.clip(wall * body * span * smooth(.55, .3, behind), 0, 1))
    puff = puff * .45 + pf * .55
    fa = fblur(fa, .8 * K)
    fa = fa * (1 - smooth(.5, .1, fa) * smooth(.55, .15, puff) * .7)  # broken into heaps where it thins
    fh_ = fblur(fa * .3 + fa * puff * .6, 1.5 * K)
    fsh = np.clip(relief(fh_, 16), .9, 1.14)  # its billows lit from the upper left; the face only a little darker
    tone = puff * .7 + smooth(.2, .8, fa) * .3
    fc = lerpc(hexc('#dcbc8c'), hexc('#f6e4c0'), tone) * fsh[..., None]  # paler than the sand: the dust hides the dunes' shading
    out = rgba(fc, fa * .94)  # no drawn shadow along its edge: an outline shifted and subtracted reads as a die-cut rim
    save('front.png', out, 'RGBA')
    with open(os.path.join(P.OUT, 'fronts.txt'), 'w') as fh:
        for lo0, la0, L in FRONTS:
            fh.write('%.5f %.5f %.5f\n' % (lo0, la0, L))

# ---- by night, the well camps: "rogue fortune-seekers continued to drill haphazard wells" (p11), and "The Xalians who had made
# their living in Endessa's tunnels continued to drill, pumping Nightcap out barrel after barrel" (p17). Small scattered clusters
# of faint warm points along the old deep floors, where the Nightcap lies; seen from this far off, a few sparks and a glow.
if want('lights'):
    lr = np.random.default_rng(55)
    pts_ = np.zeros_like(bath)
    camps = 0
    while camps < 26:
        v = lr.normal(size=3)
        v /= np.linalg.norm(v)
        lo0, la0 = math.atan2(v[1], v[0]) % (2 * math.pi), math.asin(v[2])
        u_, w_ = int(lo0 / (2 * math.pi) * W) % W, int((la0 / math.pi + .5) * H)
        if abs(la0) > 1.0 or bath[w_, u_] > .45 or salt[w_, u_] > .3:
            continue
        camps += 1
        n = lr.integers(3, 9)
        for k in range(n):
            lo2, la2 = lo0 + lr.normal(0, .012) / max(.3, math.cos(la0)), la0 + lr.normal(0, .008)
            dlo = np.angle(np.exp(1j * (LON - lo2))) * math.cos(la2)
            pts_ = np.maximum(pts_, np.exp(-(dlo ** 2 + (LAT - la2) ** 2) / .0018 ** 2) * lr.uniform(.4, 1))
    cl = np.clip(pts_ * 1.3 + fblur(pts_, 3 * K) * 2.2, 0, 1)
    lc = lerpc(hexc('#ff9a48'), hexc('#ffd8a0'), smooth(.3, 1, pts_))
    save('lights.png', rgba(lc, cl * .9), 'RGBA')

if want('sun'):
    lens()
    # two suns: "the planet's twin suns" (p2), which "now blazed through a cloudless sky" (p11). The primary, white-gold, from the
    # upper left; its companion, smaller and orange, a little further round, so past the primary's terminator a band of the world
    # lies in the companion's light alone, a dim amber dusk, before the true night.
    A = np.array([-.8, -.32, .5])
    ang = math.radians(18)  # the companion's light comes from 18 degrees further round toward the night
    B = np.array([A[0] * math.cos(ang) + A[2] * math.sin(ang), A[1], -A[0] * math.sin(ang) + A[2] * math.cos(ang)])
    sun(direction=tuple(A), soft=(.06, .36), night_color='#05040a', night_alpha=.95, eased=True)
    A, B = A / np.linalg.norm(A), B / np.linalg.norm(B)
    xn, yn, r2 = P.xn, P.yn, P.r2
    zn = np.sqrt(np.clip(1 - r2, 0, 1))
    la_ = xn * A[0] + yn * A[1] + zn * A[2]
    lb_ = xn * B[0] + yn * B[1] + zn * B[2]
    dayA = smooth(-.06, .3, la_)
    dayB = smooth(-.05, .35, lb_)
    lit = np.maximum(dayA, dayB * .3)
    bonly = np.clip(dayB - dayA, 0, 1)
    N = P.N
    dark = np.zeros((N, N, 4))
    dark[..., :3] = lerpc(hexc('#05040a'), hexc('#3a1606'), smooth(.0, .6, bonly) * (1 - dayA))
    dark[..., 3] = (1 - lit) * .95 * smooth(1.0 + 1 / 256, .9938, np.sqrt(r2)) * 255
    save('night.png', dark, 'RGBA')
    nm = np.zeros((N, N, 4))
    nm[..., :3] = 255
    nm[..., 3] = np.clip(1 - np.maximum(dayA, dayB) * 1.6, 0, 1) * 255  # the night's own light only where neither sun reaches
    save('nightmask.png', nm, 'RGBA')
    # the glass's sheen: a broad lobe round the point where the primary's light reflects toward the viewer
    hv = A + np.array([0, 0, 1.0])
    hv /= np.linalg.norm(hv)
    nh = np.clip(xn * hv[0] + yn * hv[1] + zn * hv[2], 0, 1)
    lobe = nh ** 18 * (r2 < 1)
    sp = np.zeros((N, N, 4))
    sp[..., :3] = 255
    sp[..., 3] = np.clip(lobe, 0, 1) * 255
    save('speclobe.png', sp, 'RGBA')
print('ok')
