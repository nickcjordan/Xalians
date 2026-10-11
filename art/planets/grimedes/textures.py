"""Grimedes's maps for the living planet: flat cold rock under a black undergrowth, low fog lying in its shallow hollows, bare
ground and the scars of the last battle, the ominous haze in two layers drifting over everything, and the haze dragged into vortices where time and space misbehave; then the lens and the brown dwarf's dim red light
(planetlib).

Run from the repo root: python art/planets/grimedes/textures.py  (writes art/planets/grimedes/out/)
"""
import math
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from planetlib import *  # noqa: E402,F401,F403
import planetlib as P  # noqa: E402

use(os.path.dirname(os.path.abspath(__file__)))


def fblur(a, r):
    """A float blur that wraps east to west: wblur rounds to 8 bits, and shading a rounded height field terraces it."""
    return gaussian_filter(a, r, mode=('nearest', 'wrap'))


def ang(lo, la):
    """Distance in radians on the sphere from every map pixel to (lo, la)."""
    v = (math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la))
    return np.arccos(np.clip(CX * v[0] + CY * v[1] + CZ * v[2], -1, 1))


# ---- the ground: "What was once nothing but cold, flat rock came to be covered in a layer of thick, stalky undergrowth" (p5).
# Flat: the height field is gentle, a plain of shallow rises and hollows with no mountains anywhere.
warp = fbm(*S(1.3), octaves=3)
X, Y, Z = S(2.1)
h = pct(fbm(X + warp * .45, Y - warp * .35, Z + warp * .2, octaves=6), .5, 99.5)
h = fblur(h, 1.2 * K)
# the undergrowth: "Each and every leaf was colored pitch black" (p5). Thick and stalky: dense, very dark clumps of growth whose
# tops are a little lighter where the red light catches them, darker between, its density varying in broad fields. Several
# octaves of domain-warped noise (each on its own turned lattice), so nothing reads as speckle or a brushed grain.
dens = fbm(*S(7.0), octaves=4) * .5 + .5
cw = fbm(*S(6.0), octaves=3) * .45
X, Y, Z = S(17.0)
clumpf = fbm(X + cw, Y - cw, Z + cw, octaves=3) * .5 + .5
clump = smooth(.36, .7, clumpf)  # the clumps of growth
# rock showing through: coherent patches where the growth thins out to the old cold rock, at two scales
X, Y, Z = S(3.4)
barefield = pct(fbm(X - warp * .3, Y + warp * .5, Z, octaves=6), 0, 100)
gaps = smooth(.64, .78, fbm(*S(6.5), octaves=3) * .5 + .5) * smooth(.35, .7, 1 - dens)  # openings between the stands
bare = fblur(np.maximum(smooth(.8, .94, barefield + (dens - .5) * .1), gaps * .85) * (1 - clump * .4), 1.5 * K)

# ---- the battle: "the site of the final battle of the End Wars" (p9); "The casualties of the Battle of Grimedes were so high
# that little documentation exists" (p9). One wide region of the plain still scarred, in the ground's own rock and light, darker
# than the plain round it so it reads as a dark scar even small: a few big scorched craters, each in a halo of burnt ground,
# long gouges radiating from them, smaller pits between, the growth burnt back to rock, and the ground mist lying in the scars.
BATTLEFIELD = False
BATTLE = (2.35, .22, .48)  # longitude, latitude, radius of the field (radians)
br = np.random.default_rng(909)
field = smooth(BATTLE[2] * 1.15, BATTLE[2] * .45, ang(BATTLE[0], BATTLE[1]) + fbm(*S(5), octaves=3) * .12)  # ragged outline
torn = smooth(.48, .64, fbm(*S(9), octaves=4) * .5 + .5 + field * .2) * field
pit = np.zeros_like(h)
rimh = np.zeros_like(h)
burn = np.zeros_like(h)
ejecta = np.zeros_like(h)
jit = fbm(*S(14), octaves=3) * .25
cb = np.array([math.cos(BATTLE[0]) * math.cos(BATTLE[1]), math.sin(BATTLE[0]) * math.cos(BATTLE[1]), math.sin(BATTLE[1])])
e1 = np.cross(cb, [0, 0, 1.0])
e1 /= np.linalg.norm(e1)
e2 = np.cross(cb, e1)
U_ = CX * e1[0] + CY * e1[1] + CZ * e1[2]  # local plane coordinates round the field's centre (radians, near it)
V_ = CX * e2[0] + CY * e2[1] + CZ * e2[2]
near = (CX * cb[0] + CY * cb[1] + CZ * cb[2]) > math.cos(BATTLE[2] * 1.6)


mistfill = np.zeros_like(h)
brk = smooth(.38, .62, fbm(*S(34), octaves=3) * .5 + .5)  # breaks in the rims
wob = fbm(*S(10), octaves=3) * .38 + fbm(*S(26), octaves=2) * .16  # no clean circle anywhere


def mark(d, dep, lip=.8, fill=0.0):
    """Cut one scar given its normalised distance field: a floor, a broken lip, and mist lying in it to `fill`."""
    global pit, rimh, mistfill
    d = np.where(near, d, 9)
    fl = smooth(1.0, .35, d)
    pit = np.maximum(pit, fl * dep)
    rimh = np.maximum(rimh, np.exp(-((d - 1.1) / .38) ** 2) * dep * lip * (.25 + .75 * brk))
    mistfill = np.maximum(mistfill, fl * fill)
    return d


def ellipse(pu, pv, rr, aspect, bearing):
    du, dv = U_ - pu, V_ - pv
    al, ac = du * math.cos(bearing) + dv * math.sin(bearing), -du * math.sin(bearing) + dv * math.cos(bearing)
    return np.sqrt((al / (rr * aspect)) ** 2 + (ac / rr) ** 2)


# the big craters: each elongated along its own bearing, some overlapping a second, smaller bowl; floors burnt, not black
BIG = [(-.12, .08, .04, 1.7, .5, .6), (-.07, .11, .026, 1.3, 2.2, .0), (.1, -.05, .034, 2.1, 1.4, .35),
       (.03, .17, .024, 1.5, -.3, .8), (-.05, -.16, .03, 1.8, 2.8, .1), (-.01, -.13, .02, 1.4, .9, .5)]
for pu, pv, rr, asp, bear, fill in BIG:
    pu, pv, rr, fill = pu * 1.45, pv * 1.45, rr * 1.6, fill * .4  # scaled up so the field reads at map size; little mist, so the floors stay dark
    d = mark(ellipse(pu, pv, rr, asp, bear) + wob, br.uniform(.55, .9), .8, fill)
    burn = np.maximum(burn, smooth(1.7, .8, d))  # the scorched floor and inner wall
    rays = smooth(.35, .75, fbm(*S(22), octaves=3) * .5 + .5)
    ejecta = np.maximum(ejecta, smooth(3.0, 1.3, d) * smooth(.9, 1.3, d) * (.35 + .65 * rays) * br.uniform(.5, 1))  # rock thrown out round it, in rays
    for g in range(br.integers(2, 5)):  # gouges thrown out from it
        th = br.uniform(0, 2 * math.pi)
        ln, wd = br.uniform(.08, .2), br.uniform(.013, .024)
        du, dv = U_ - (pu + math.cos(th) * (rr + ln)), V_ - (pv + math.sin(th) * (rr + ln))
        al, ac = du * math.cos(th) + dv * math.sin(th), -du * math.sin(th) + dv * math.cos(th)
        dg = mark(np.sqrt((al / ln) ** 2 + (ac / (wd * (1.3 - .6 * np.clip((al / ln + 1) / 2, 0, 1)))) ** 2) + wob * .6, br.uniform(.4, .7), .45, br.uniform(0, .5))
        burn = np.maximum(burn, smooth(2.2, 1.0, dg) * .6)
# two blast scars: wide, shallow, irregular dark patches, no bowl
for pu, pv, rr in [(.09, .1, .11), (-.22, -.09, .09)]:
    bd = ellipse(pu, pv, rr, 1.4, br.uniform(0, math.pi)) + fbm(*S(8), octaves=4) * .55
    burn = np.maximum(burn, smooth(1.2, .5, np.where(near, bd, 9)))
    pit = np.maximum(pit, smooth(1.0, .3, np.where(near, bd, 9)) * .18)
for i in range(9):  # smaller pits between, each its own shape
    a_, r_ = br.uniform(0, 2 * math.pi), BATTLE[2] * math.sqrt(br.uniform(0, 1)) * .8
    mark(ellipse(math.cos(a_) * r_, math.sin(a_) * r_, br.uniform(.015, .03), br.uniform(1.1, 2.0), br.uniform(0, math.pi)) + wob,
         br.uniform(.4, .8), .7, br.uniform(0, .7))
pit = fblur(pit, 1.4 * K)
rimh = fblur(rimh, 2 * K)
burn = fblur(np.maximum(burn, torn * .7), 1.1 * K) * smooth(BATTLE[2] * 1.5, BATTLE[2] * .9, ang(BATTLE[0], BATTLE[1]))
h2 = h * .6 - pit * .16 + rimh * .07  # floors low and rims raised, so the red light finds the rims' sun sides
ejecta = fblur(ejecta, 1.5 * K)
# the battlefield is left out (Nick, 2026-10-11): at the planet's size even an enlarged field read only as a few dark spots under
# the haze, and at map size not at all. Kept here, switched off, in case a closer view ever wants it.
if not BATTLEFIELD:
    torn, burn, pit, rimh, ejecta, mistfill, field = (np.zeros_like(h),) * 7
    h2 = h * .6
growth = (1 - bare) * (1 - np.clip(torn * .7 + burn * .6 + pit + rimh * .6 + ejecta, 0, 1))  # where the undergrowth still stands

# low fog: the hollows of the plain hold a thin ground mist, and it lies in the battle's scars
fog = smooth(.36, .12, fblur(h, 4 * K)) * (.5 + .5 * (fbm(*S(11), octaves=3) * .5 + .5))
fog = np.maximum(fog * (1 - field * .7), fblur(mistfill * (.6 + .4 * (fbm(*S(20), octaves=3) * .5 + .5)), 1.5 * K) * .85)  # the field itself mostly clear of ground mist, so its scars show  # some scars half filled with mist, some clear

ug = lerpc(hexc('#140b0e'), hexc('#5a343c'), np.clip(clump ** 1.4 * .8 + dens * .2, 0, 1))  # pitch-black growth, its clumps' tops a little lit
ug = ug * (1 - (field * .6)[..., None])  # burnt and thin over the battlefield
rock = lerpc(hexc('#625a68'), hexc('#847c8e'), np.clip(fbm(*S(24), octaves=3) * .6 + .5, 0, 1))  # cold grey rock
scorched = lerpc(hexc('#0c0809'), hexc('#1c1517'), np.clip(fbm(*S(30), octaves=3) * .6 + .5, 0, 1))  # burnt rock
ground = rock + (scorched - rock) * np.clip(burn * .95 + torn * .6 + pit, 0, 1)[..., None]
ground = ground + (lerpc(hexc('#8e8696'), hexc('#b0a8b8'), np.clip(fbm(*S(36), octaves=2) * .6 + .5, 0, 1)) - ground) * np.clip(ejecta * 1.1, 0, 1)[..., None]  # pale rock thrown out in rays: it has to stand out against the lit growth
ground = ground * (1 - (pit * .5)[..., None])  # the floors a little darker than the burnt ground, never black
col = ground + (ug - ground) * growth[..., None]
col = col + (np.array(hexc('#4a3e56'), float) - col) * (fog * .34)[..., None]  # violet-grey mist in the hollows and the scars
relh = fblur(clump, 1.2 * K) * growth  # the clumps' own relief
shade = np.clip(relief(h2, 30), .7, 1.35) * np.clip(relief(relh, 10), .78, 1.28)
col = col * shade[..., None]
save('surface.png', col, 'RGB')
# for map-size planets (512-wide maps) the fine mottle is under a pixel and only costs bytes: a softened copy
save('surface-small.png', np.stack([fblur(col[..., i], 2 * K) for i in range(3)], -1), 'RGB')

# ---- the ominous haze: the terrain's "Ominous Haze". Two layers, as real haze has: a lower, denser layer of veils drawn out into
# streaks and filaments by the wind and wound by slow eddies, thick in their cores and thin and translucent at their edges, its
# tops lit by the red sun; and a thinner, streakier upper veil drifting at a slightly different speed. A violet-grey that the
# dying star's light turns to dull rose. Between the veils the ground shows.
EDDIES = [(.6, .5, .3, 1.4, .5), (-.5, -.6, .4, -1.2, .55), (.1, .9, -.3, 1.1, .45), (-.8, .3, -.2, -1.3, .5)]
HX, HY, HZ = swirl(CX, CY, CZ, EDDIES)


def hazef(x, y, z):
    w1 = fbm(x * 1.7 + 4, y * 1.7, z * 1.7, octaves=4)
    return fbm(x * 2.0 + w1 * 1.1, y * 2.0 - w1, z * 6.5 + w1 * 1.3, octaves=6) * .5 + .5  # stretched east-west: the wind


hz = hazef(HX, HY, HZ)
P20, P85 = np.percentile(hz, 20), np.percentile(hz, 92)


def mist_rgba(x, y, z, thin=None, fine=True):
    """The lower haze at (possibly wound) coordinates: colour, alpha and density. `thin` (0..1) thins it, for a vortex's eye.
    `fine=False` drops the finest octaves: wound coordinates sample the noise faster where the twist is strong, and the fine
    octaves alias there into shards and hatching."""
    hn = np.clip((hazef(x, y, z) - P20) / (P85 - P20), 0, 1)
    fil = fbm(x * 5 + 1, y * 5, z * 22, octaves=5 if fine else 3) * .5 + .5  # filaments drawn out along the flow
    fil2 = fbm(x * 12 + 7, y * 12, z * 44, octaves=4) * .5 + .5 if fine else fil  # finer streaks
    edge = fbm(x * 9 + 3, y * 9, z * 9, octaves=4 if fine else 2)  # every edge frayed by noise, so no veil ends in a clean cut
    stagger = fbm(x * 16 + 5, y * 16, z * 4, octaves=3) if fine else fbm(x * 8 + 5, y * 8, z * 2, octaves=2)  # varies fastest across the streaks' length: their ends run out at different places
    body = smooth(.06, .8, hn + edge * .16 + (fil - .5) * .45 + stagger * .16)  # where a veil is; its streaks run out at staggered points, so a veil's end is feathered, never a cut
    st = smooth(.3, .8, fil * .75 + fil2 * .25 + (hn - .5) * .55)
    a = body * (.3 + .7 * st)
    if thin is not None:
        a = a * (1 - thin)
    a = gaussian_filter(a, (1.4 * K, 2.6 * K), mode=('nearest', 'wrap'))  # softest along the flow, where the streaks end
    # toward the poles the map's columns crowd together, and the haze field has a few steep creases there that read as straight
    # cuts: soften along the flow much more at high latitude
    a = a + (gaussian_filter(a, (1.4 * K, 9 * K), mode=('nearest', 'wrap')) - a) * smooth(.55, 1.0, np.abs(LAT))
    ht = fblur(hn * .6 + fil * .3 + fil2 * .1, 2.2 * K)  # the haze's tops, lit by the red sun from the upper left: rounded, never faceted
    shade_ = np.clip(relief(ht, 16), .78, 1.2)
    c = lerpc(hexc('#3a2e4c'), hexc('#c09aa4'), np.clip(a * 1.1 + fil2 * .15, 0, 1)) * shade_[..., None]  # bright where thick: lit haze on black ground is the look small
    if not fine:  # a light float blur, so nothing of the twist's sampling is left in it; and no denser than the plain haze round it
        a = fblur(a, 1.4 * K) * .82
        c = np.stack([fblur(c[..., i], 1.4 * K) for i in range(3)], -1)
    return c, np.clip(a * .85, 0, .8), hn  # see-through: out of season a solid pale veil read as pink cotton


hc, ha, hzn = mist_rgba(HX, HY, HZ)
m = np.zeros((H, W, 4))
m[..., :3] = hc
m[..., 3] = ha * 255
save('mist.png', m, 'RGBA')
# the upper veil: thin streaks, more stretched, on eddies of its own
UX, UY, UZ = swirl(CX, CY, CZ, [(-.3, .7, .2, .9, .6), (.7, -.4, -.5, -1.0, .6), (-.2, -.8, .4, .8, .5)])
uw = fbm(UX * 1.3 + 9, UY * 1.3, UZ * 1.3, octaves=3)
u = fbm(UX * 2.6 + uw, UY * 2.6 - uw, UZ * 14 + uw, octaves=6) * .5 + .5
ua = smooth(.52, .78, pct(u, 0, 100)) * (.4 + .6 * smooth(.35, .7, fbm(UX * 1.1 + 3, UY * 1.1, UZ * 1.1, octaves=3) * .5 + .5)) * .34
ua = gaussian_filter(ua, (3.0 * K, 2.2 * K), mode=('nearest', 'wrap'))  # a thin high veil: soft, and cheap
v = np.zeros((H, W, 4))
v[..., :3] = lerpc(hexc('#6e6080'), hexc('#9a8494'), smooth(.0, .3, ua)) * np.clip(relief(fblur(u, 1.5 * K), 14), .85, 1.15)[..., None]
v[..., 3] = ua * 255
save('veil.png', v, 'RGBA')

# ---- the anomalies: "there were more than several reports of time falling inexplicably out of sync on the planet's surface" (p6),
# and its Xalians "could alter the gravitational waves around them, in effect bending space and time to create self-contained black
# holes" (p7). Weather gone wrong: the lower haze pulled round a point and sheared, wound more on one side than the other, its
# streaks dragged into ragged arms that break back into the surrounding veils, and thinned (not emptied) at the middle where the
# light gives out. The same haze function at coordinates wound by a lopsided, noisy twist, so the build can open a window onto it
# (closing the plain haze there) and the haze is seen to be dragged round rather than a picture to appear.
# the sites: where the haze is thickest around, one in each quarter of longitude, within the middle latitudes
thick = fblur(hzn, 30 * K)
VORT = []
for q in range(4):
    best = None
    for lo in np.linspace(q * math.pi / 2 + .2, (q + 1) * math.pi / 2 - .2, 24):
        for la in np.linspace(-.4, .4, 9):
            v_ = thick[int((la / math.pi + .5) * H), int(lo / (2 * math.pi) * W) % W]
            if best is None or v_ > best[0]:
                best = (v_, lo, la)
    VORT.append((best[1], best[2], (.2, .18, .22, .18)[q]))  # longitude, latitude, radius (radians), in the haze's own map
vr_ = np.random.default_rng(66)
jag = fbm(*S(4), octaves=2)  # only broad irregularity in the twist


def lopsided(x, y, z, lo, la, strength, size, phase, lop):
    """Turn the points round (lo, la) by an angle that falls off with distance, the fall-off stretched on one side (wound more
    there) and roughened by noise, so the twist is irregular and sheared, never a neat spiral."""
    k = np.array([math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la)])
    e1 = np.cross(k, [0, 0, 1.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(k, e1)
    d = np.arccos(np.clip(CX * k[0] + CY * k[1] + CZ * k[2], -1, 1))  # measured on the true sphere
    phi = np.arctan2(CX * e2[0] + CY * e2[1] + CZ * e2[2], CX * e1[0] + CY * e1[1] + CZ * e1[2])
    deff = d / (1 + lop * np.cos(phi - phase)) + jag * size * .25
    th = fblur(strength * np.exp(-(np.clip(deff, 0, None) / size) ** 2), 4 * K)  # a smooth twist: a steep one samples the haze into shards
    c, s_ = np.cos(th), np.sin(th)
    kx, ky, kz = k[1] * z - k[2] * y, k[2] * x - k[0] * z, k[0] * y - k[1] * x
    kd = k[0] * x + k[1] * y + k[2] * z
    return (x * c + kx * s_ + k[0] * kd * (1 - c), y * c + ky * s_ + k[1] * kd * (1 - c), z * c + kz * s_ + k[2] * kd * (1 - c)), deff


VX, VY, VZ = CX, CY, CZ
env = np.zeros_like(h)
thin_ = np.zeros_like(h)
for lo, la, r in VORT:
    ph = vr_.uniform(0, 2 * math.pi)
    (VX, VY, VZ), de = lopsided(VX, VY, VZ, lo, la, 1.8, r * .75, ph, .8)
    (VX, VY, VZ), _ = lopsided(VX, VY, VZ, lo, la, 1.1, r * 1.5, ph + 2.2, .35)
    env = np.maximum(env, smooth(2.4, 1.3, ang(lo, la) / r))
    thin_ = np.maximum(thin_, smooth(.42 * r, .0, de) * .55)  # the middle thinned, not emptied
VX, VY, VZ = swirl(VX, VY, VZ, EDDIES)  # then carried by the haze's own eddies, like the plain haze
vc, va, _ = mist_rgba(VX, VY, VZ, thin=fblur(thin_, 2 * K), fine=False)
on = env > 0
e = np.zeros((H, W, 4))
e[..., :3] = vc * on[..., None]
e[..., 3] = va * on * 255  # translucent, like the plain haze it stands in for: the ground shows through it
save('eddy.png', e, 'RGBA')
with open(os.path.join(P.OUT, 'vortices.txt'), 'w') as fh:
    for lo, la, r in VORT:
        fh.write('%.5f %.5f %.5f\n' % (lo, la, r))

lens()
# a dying brown dwarf: almost no visible light, "the shortest bands of infrared radiation, which seasonally dyes Grimedes' sky a
# deep, bloody red" (p1). A dim, red day with a wide soft terminator; the build multiplies a red light into it.
SUN = (-.8, -.36, .48)
sun(direction=SUN, soft=(.12, .7), night_color='#0c0306', night_alpha=.5, eased=True)  # perpetual dusk: the night keeps a dull red fill, the haze and ground just visible
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
s_ = np.array(SUN) / np.linalg.norm(SUN)
lam = xn * s_[0] + yn * s_[1] + np.sqrt(np.clip(1 - r2, 0, 1)) * s_[2]
# the red light, brightest where the dwarf is overhead, deepening to blood toward the terminator; rose at its palest, never white.
# It and the season's red are smooth, so they are drawn small (the build clips them to the disc and lets them be scaled up), and
# they run on past the disc's edge so the scaling never pulls white in at the limb
NS = 160
ys, xs = np.mgrid[0:NS, 0:NS]
EXT = 1.12  # the red maps cover a little more than the disc, so their edge never coincides with the disc's
xs_, ys_ = ((xs + .5) / NS * 2 - 1) * EXT, ((ys + .5) / NS * 2 - 1) * EXT
lam_s = xs_ * s_[0] + ys_ * s_[1] + np.sqrt(np.clip(1 - xs_ * xs_ - ys_ * ys_, 0, 1)) * s_[2]
t = smooth(-.05, .9, lam_s)
red = lerpc(hexc('#7a3c44'), hexc('#e8b4ac'), t)  # out of season: the dwarf's dull, brownish light; the season multiplies the blood red in
out_ = smooth(1.0, 1.1, np.sqrt(xs_ * xs_ + ys_ * ys_))[..., None]  # past the disc it eases to no effect, so it neither darkens space nor ends at an edge
red = red + (255 - red) * out_
save('redlight.png', red, 'RGB')
# the season: the sky dyed deeper red for part of the year, a red multiplied in over the lit side (the build fades it in and out)
s2 = np.ones((NS, NS, 3)) * 255
s2 = s2 + (np.array(hexc('#ff5a50'), float) - s2) * smooth(-.15, .3, lam_s)[..., None]  # in season the lit side goes blood red
s2 = s2 + (255 - s2) * out_
save('season.png', s2, 'RGB')
print('ok')
