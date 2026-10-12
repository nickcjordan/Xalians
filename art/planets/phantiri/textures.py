"""Phantiri's maps for the living planet: a pale, fog-covered rocky giant. Rocky cliffs and plateaus under the Dreadscape's bone-pale
blanket, shallow tarry seas with an oily sheen, thick drifting haze, and the spectral glow of the ghost Xalians on the night side;
then the lens and a cold sun (planetlib).

Run from the repo root: python art/planets/phantiri/textures.py  (writes art/planets/phantiri/out/)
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


def fshade(h, k, lo=.5, hi=1.5):
    """Relief from the upper left on a float height field."""
    gy, gx = np.gradient(h)
    return np.clip(1 + (gx * .55 + gy * .45) * k * K, lo, hi)


# ---- the shape of the world: "The fog-covered, rocky planet" (p13); terrain "Rocky Cliffs, Shallow Oceans" (data). A broken land of
# plateaus ending in cliffs, seas lying shallow between them. From orbit the land is carried by its pattern of tones (wind-streaked
# ash and bone, darker rock on the ridges, drainage and fracture lines, mottled plains, broad regional shifts); relief is only a
# subtle modulation, with a few long, sharp scarps and cliff lines as the one bold relief.
import scipy.ndimage as ndi  # noqa: E402

warp = fbm(*S(1.3), octaves=3)
X, Y, Z = S(2.5)
base = pct(fbm(X + warp * .55, Y - warp * .45, Z + warp * .35, octaves=7), .5, 99.5).astype(np.float32)
SEA = float(np.percentile(base, 47))
brk = .35 + .65 * smooth(.4, .7, fbm(*S(3.8), octaves=3) * .5 + .5)
X, Y, Z = S(40)
bs = fblur(base, .8 * K) + (fbm(X * .45 + warp, Y * .45, Z * .45, octaves=4) * .05 + fbm(X + warp, Y, Z, octaves=4) * .025
                            + fbm(X * 3.1, Y * 3.1, Z * 3.1, octaves=3) * .011) * brk  # coasts frayed at three scales: peninsulas, bays, a fine fray
# a few flooded basins of tar inland
X2, Y2, Z2 = S(3.2)
basin = smooth(.62, .7, fbm(X2 + 11, Y2, Z2, octaves=4) * .5 + .5)
bs = bs - basin * np.clip(bs - SEA, 0, .2) * 1.15
lab, nlab = ndi.label(bs > SEA)
sizes = ndi.sum(np.ones_like(bs), lab, index=np.arange(1, nlab + 1))
small = fblur(np.isin(lab, np.nonzero(sizes < 160 * K * K)[0] + 1).astype(np.float32), 1.0 * K)
bs = bs - small * np.clip(bs - SEA + .12, 0, None)  # small islets sunk to open tar
lab, nlab = ndi.label(bs <= SEA)
sizes = ndi.sum(np.ones_like(bs), lab, index=np.arange(1, nlab + 1))
pits = fblur(np.isin(lab, np.nonzero(sizes < 400 * K * K)[0] + 1).astype(np.float32), 1.0 * K)
bs = bs + pits * np.clip(SEA + .02 - bs, 0, None)  # tiny lakes filled
gb = np.gradient(bs)
gm = float(np.median(np.hypot(gb[0], gb[1])[np.abs(bs - SEA) < .01]))
shore = smooth(SEA - 3.5 * gm, SEA + 3.5 * gm, bs)  # sea and land blend over about 7 map pixels: a crisp coast read as a cut-out on the globe
e = np.clip((bs - SEA) / (1 - SEA), 0, 1)

# the wind's coordinates: a few broad eddies, so the streaks of ash curve across a continent
WV = [(.6, .5, .6, 1.1, .5), (-.5, -.4, .7, -1.0, .45), (-.3, .8, -.5, 1.0, .5), (.4, -.7, -.6, -.9, .45)]
wx, wy, wz = swirl(CX, CY, CZ, WV)
w2 = fbm(*S(3.0), octaves=4)

# relief: subtle rolling ground and ridges (a third of before), plus a few long, sharp scarps and the coastal cliffs
X, Y, Z = S(4.0)
chain = (1 - np.abs(fbm(X + w2 * .8, Y - w2 * .6, Z + w2 * .5, octaves=5))) ** 6
X, Y, Z = S(7.0)
und = fbm(X + w2 * .5, Y, Z - w2 * .5, octaves=4) * .5 + .5
X, Y, Z = S(10.0)
vall = (1 - np.abs(fbm(X + w2 * 1.1, Y + w2 * .7, Z - w2 * .9, octaves=4))) ** 12  # drainage, branching
X, Y, Z = S(16.0)
frac = (1 - np.abs(fbm(X * 1.2 + w2 * 2, Y, Z * .8, octaves=3))) ** 18  # fracture lines, thin and straight-ish
gate = smooth(.55, .75, fbm(*S(4.5), octaves=3) * .5 + .5)  # where the coast rises as a cliff (a few stretches)
scarpf = fbm(X * .2 + 7, Y * .2, Z * .2 + w2 * .3, octaves=3)  # a low-frequency field whose steps become long scarps
scarp = smooth(.0, .08, scarpf - .08) * smooth(.04, .15, e) * smooth(.5, .7, fbm(*S(2.2), octaves=2) * .5 + .5)  # a few, in places
hland = (smooth(0, .02 + .06 * (1 - gate), e) * (.03 + .14 * gate) + e * .12 + scarp * .07
         + chain * .04 * smooth(.02, .3, e) + und * .015 - vall * .02 * smooth(.03, .2, e))
h = fblur(hland.astype(np.float32), .5 * K)  # zero at sea level: one field running through the coast
gy, gx = np.gradient(h)
slope = np.sqrt(gx * gx + gy * gy)
lsl = slope[shore > .9]
cliff = smooth(np.percentile(lsl, 88), np.percentile(lsl, 99), slope) * shore

# ---- the land's tones. The Dreadscape: "a vast wasteland known as the Dreadscape, made up of the piled remains of Xalians so thick
# their bodies have formed islands of corpses" (p13): bone and ash over the whole land, in patterns, never in shapes
region = fbm(*S(1.6), octaves=3) * .5 + .5  # broad shifts: greyer and darker here, paler and warmer there
X, Y, Z = S(25)
mott = fbm(X, Y, Z, octaves=3)
land = lerpc(hexc('#4a4642'), hexc('#9a917f'), smooth(.2, .8, region))  # dark grey-brown country here, pale bone plains there
land = land + (lerpc(hexc('#3e3a37'), hexc('#4a4440'), mott * .5 + .5) - land) * (smooth(.35, .7, e + region * .25 - .1) * .55)[..., None]  # rock highlands
land = land * (1 + mott * .1)[..., None]  # mottled plains
streak = fbm(wx * 3 + 2, wy * 3, wz * 11, octaves=5) * .5 + .5  # wind streaks, drawn out along the flow
ashf = smooth(.46, .72, streak) * smooth(.02, .1, e)
land = land + (lerpc(hexc('#9d9585'), hexc('#b1a896'), mott * .5 + .5) - land) * (ashf * .75)[..., None]  # pale ash and bone in streaks
rockl = np.clip(smooth(.45, .8, chain) * .6 + cliff * .5, 0, 1) * smooth(.02, .1, e)
land = land + (lerpc(hexc('#3c3836'), hexc('#4c4642'), mott * .5 + .5) - land) * (rockl * .7)[..., None]  # darker rock on ridges and scarps
land = land * (1 - (fblur(vall.astype(np.float32), 2.5 * K) * .14) * smooth(.03, .15, e))[..., None]  # faint tonal channels down the valleys
land = land * (1 - smooth(.2, .0, e + fbm(*S(14), octaves=3) * .05) * .3)[..., None]  # tar-soaked ground inside the coast: a wide, soft darkening, so the land grades into the sea instead of ending at a pale edge

# the deepest piles: one or two large regions where the pattern is strongest, findable at map size: bleached bone-white patches
# in long drifts and grey ash fields between them, all streaky
Lb = fblur(shore.astype(np.float32), 18 * K) * smooth(1.2, .8, np.abs(LAT))
DREAD = []
for r in (.62, .5):
    i_ = np.unravel_index(np.argmax(Lb), Lb.shape)
    lo, la = LON[i_], LAT[i_]
    DREAD.append((lo, la, r))
    ax = (math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la))
    Lb = Lb * (np.arccos(np.clip(CX * ax[0] + CY * ax[1] + CZ * ax[2], -1, 1)) > 1.3)
dread = np.zeros_like(e)
dn_ = fbm(*S(5), octaves=3) * .3
for lo, la, r in DREAD:
    ax = (math.cos(lo) * math.cos(la), math.sin(lo) * math.cos(la), math.sin(la))
    d_ = np.arccos(np.clip(CX * ax[0] + CY * ax[1] + CZ * ax[2], -1, 1)) / r
    dread = np.maximum(dread, smooth(1.0, .5, d_ + dn_))
dread = dread * smooth(.01, .06, e)
drift = fbm(wx * 4 + 5, wy * 4, wz * 16, octaves=4) * .5 + .5  # long drifts along the wind
bonew = smooth(.48, .62, drift)
dcol = lerpc(hexc('#6e6b68'), hexc('#83807c'), mott * .5 + .5)  # grey ash fields
dcol = dcol + (lerpc(hexc('#c8c1b2'), hexc('#d6d0c2'), mott * .5 + .5) - dcol) * bonew[..., None]  # bleached bone in drifts
land = land + (dcol - land) * (dread * .92)[..., None]
land = land * fshade(h, 22, .8, 1.25)[..., None]  # subtle, except the scarps and cliffs, lit on one side
land = land * .9  # a little less bright against the tar

# ---- the seas: "deep, tarry oceans formed from the fluids that eek out from the ever-compressing layers of a planetwide mass grave"
# (p13), and "Shallow Oceans" (data): dark grey-violet tar with slow slicks and depth; at the shore a few pixels of tar flats and
# shallows in a tone between sea and land; shadows of the cliffs cast onto the sea away from the sun
depth = np.clip((SEA - bs) / SEA, 0, 1)
SV = [(.4, .7, .5, 1.6, .35), (-.6, -.3, -.6, -1.4, .3), (.1, -.9, .3, 1.2, .3), (-.7, .6, .2, -1.3, .28)]
sx, sy, sz = swirl(CX, CY, CZ, SV)
slick = fbm(sx * 3 + 4, sy * 3, sz * 9, octaves=5) * .5 + .5
slick2 = fbm(sx * 7 + 2, sy * 7, sz * 20, octaves=4) * .5 + .5
deepv = smooth(.0, .4, depth + fbm(*S(3), octaves=3) * .08)
sea = lerpc(hexc('#2e2a34'), hexc('#18161d'), deepv)  # tar: dark grey-violet, darker where deep
sea = sea * (1 + (smooth(.3, .8, slick) - .5) * .22 + (smooth(.55, .8, slick2) - .5) * .12)[..., None]  # slicks
flats = smooth(.07, .0, depth + fbm(*S(30), octaves=2) * .015)
sea = sea + (lerpc(hexc('#3e3833'), hexc('#48413a'), slick) - sea) * (flats * .7)[..., None]  # shallows and tar flats, grading into the shore
col = sea * (1 - shore[..., None]) + land * shore[..., None]
# soften everything that changes at the coast (tone, relief light, cliff rock) over a band either side of it: even blended over
# a few pixels, a pale land against dark tar read as a cut-out with a lit rim
cb = fblur(smooth(.06, .0, np.abs(bs - SEA) / (1 - SEA)).astype(np.float32), 2 * K)
col = col + (np.stack([fblur(col[..., i].astype(np.float32), 3 * K) for i in range(3)], -1) - col) * np.clip(cb * 1.4, 0, 1)[..., None]
# low fog that keeps to the ground: lying in valleys and lowlands, and across the coasts in places, hiding stretches of them
X, Y, Z = S(9)
mn = fbm(X + w2, Y, Z, octaves=4) * .5 + .5
coastz = smooth(.05, .0, np.abs(bs - SEA) / (1 - SEA) * 1.0)  # low ground either side of the shoreline, from the height, not the mask
mist = (vall * smooth(.03, .15, e) * .4 + coastz * smooth(.5, .7, mn) * .25) * smooth(.3, .7, mn)  # little mist along the coasts: following every shoreline it drew a pale halo round each island
mist = fblur(mist.astype(np.float32), 4 * K)
col = col + (lerpc(hexc('#8a8598'), hexc('#a29db0'), mn) - col) * (np.clip(mist, 0, .65))[..., None]
col += (fbm(*S(60), octaves=2) * 2)[..., None]
save('surface.png', col, 'RGB')

# the tar's oily sheen: shown only where the sun glints on the seas (build.py), colored as oil on still water
hue = fbm(sx * 5 + 1, sy * 5, sz * 12, octaves=4) * .5 + .5
sheen_c = lerpc(hexc('#8a82a6'), hexc('#7c8e98'), smooth(.3, .6, hue))  # oil on still tar: a cold grey sheen, a little violet
sheen_c = sheen_c + (np.array(hexc('#a09480'), float) - sheen_c) * (smooth(.62, .8, hue) * .7)[..., None]
sh = np.zeros((H, W, 4))
sh[..., :3] = sheen_c
sh[..., 3] = (1 - shore) * (.15 + .45 * smooth(.4, .85, slick)) * (1 - flats) * 255
save('sheen.png', sh, 'RGBA')

# ---- the haze: "The fog-covered, rocky planet" (p13); "Thick Haze" (data). Banks of pale lilac fog drawn out along the wind and
# curled by a few slow eddies, thick over much of the world, thin elsewhere, lightly shaded so it has body
FV = [(.8, .2, .55, 1.3, .32), (-.3, .9, -.3, -1.1, .3), (-.5, -.6, .6, 1.2, .26), (.2, -.4, -.9, -1.0, .3), (-.9, .1, -.2, 1.1, .25)]
fx, fy, fz = swirl(CX, CY, CZ, FV)
w1 = fbm(fx * 1.8, fy * 1.8, fz * 1.8, octaves=4)
streak = fbm(fx * 2.4 + w1 * 1.1, fy * 2.4 - w1, fz * 4.5 + w1 * 1.3, octaves=6) * .5 + .5  # stretched east-west, but not so far the poles stripe
banks = fbm(fx * 1.2 + 5, fy * 1.2, fz * 2.0, octaves=4) * .5 + .5
fa = np.clip(smooth(.36, .66, banks) * .7 + smooth(.42, .78, streak) * .45, 0, 1) * (.6 + .4 * smooth(.25, .7, streak))  # big banks, thin streaky edges
fa = fblur(fa.astype(np.float32), 1.0 * K)
fh = fblur((fa + streak * .25).astype(np.float32), 1.6 * K)
fog = np.zeros((H, W, 4))
fog[..., :3] = lerpc(hexc('#aca6bc'), hexc('#d8d4e2'), smooth(.3, .85, streak)) * fshade(fh, 6, .92, 1.05)[..., None]  # no fog top outshines the rest
fog[..., 3] = np.clip(fa * .9, 0, .86) * 255
save('fog.png', fog, 'RGBA')
fs = np.zeros((H, W, 4))
fs[..., 3] = np.clip(fa * 1.1, 0, 1) * 255  # black with the fog's cover: hides the tar's sheen under the fog
save('fogshade.png', fs, 'RGBA')

# ---- the ghosts' light: "ghost-like Xalians formed of spectral energy, with no corporeal bodies to speak of" (p14), "breathing life
# into the land of the dead" (p14). On the night side, a faint diffuse glow lying in the fog's own streaks, pale violet and cold
# cyan; the build reveals it through a slower drifting mask (glowpatch), so it gathers and thins in different places as it turns
POLE = smooth(1.38, 1.1, np.abs(LAT))
# brighter where the fog is thick, absent where it thins to show the ground, scattered into wisps along its streaks
wisp = smooth(.55, .85, fbm(fx * 9 + 3, fy * 9, fz * 20, octaves=4) * .5 + .5)
fil = smooth(.45, .8, streak) * (.3 + .7 * smooth(.4, .8, fbm(fx * 9 + 3, fy * 9, fz * 24, octaves=4) * .5 + .5))  # the fog's own filaments
g = POLE * smooth(.15, .6, fa) * fil  # faint glow inside them, never a patch
g = fblur(g.astype(np.float32), 1.6 * K)
gh = fbm(fx * 2 + 9, fy * 2, fz * 3, octaves=2) * .5 + .5
gl = np.zeros((H, W, 4))
gl[..., :3] = lerpc(hexc('#a2aab6'), hexc('#aaa4bc'), smooth(.35, .65, gh))  # dim, cold, desaturated
g = g / max(1e-3, float(np.percentile(g[g > .02], 99)))  # an even, faint glow: no one filament outshines the rest
gl[..., 3] = np.clip(g * .26, 0, .3) * 255
save('spectral.png', gl, 'RGBA')
gp = np.zeros((H, W, 4))
gp[..., :3] = 255
gp[..., 3] = (.55 + .45 * smooth(-.25, .35, fbm(*S(2.6), octaves=3))) * 255
Image.fromarray(gp.astype(np.uint8), 'RGBA').resize((512, 256), Image.BILINEAR).save(os.path.join(P.OUT, 'glowpatch.png'))

lens()
# (the lens's fold at its centre lines is now handled by the kit's fine lens pass, lensfine.png)
# a cold, pale sun through a thick, scattering haze: a wide soft terminator, curved
SUN = (-.78, -.32, .5)
sun(direction=SUN, soft=(.06, .42), night_color='#05060c', night_alpha=.94, eased=True)
N = 512
yy, xx = np.mgrid[0:N, 0:N]
xn, yn = (xx + .5) / N * 2 - 1, (yy + .5) / N * 2 - 1
r2 = xn * xn + yn * yn
s_ = np.array(SUN, float)
s_ /= np.linalg.norm(s_)
lam = xn * s_[0] + yn * s_[1] + np.sqrt(np.clip(1 - r2, 0, 1)) * s_[2]
dn = np.zeros((N, N, 4))
dn[..., :3] = 255
dn[..., 3] = np.clip((-.02 - lam) / .16, 0, 1) * (r2 < 1) * 255  # deep night only: the ghosts' light never shows by day
save('deepnight.png', dn, 'RGBA')
with open(os.path.join(P.OUT, 'sun.txt'), 'w') as fh_:
    fh_.write('%.5f %.5f %.5f\n' % tuple(s_))
print('ok')
